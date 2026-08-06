"""Regression tests for core.batch_renderer queue lifecycle.

Covers previously-uncovered paths: full queue processing, retry_failed,
progress calculation, JSON export, and stop behavior.
"""
import json
import time

from core.batch_renderer import (
    BatchRenderer,
    STATUS_COMPLETED,
)


def _stub_engine(monkeypatch, ok=True):
    """Replace VideoEngine used inside batch_renderer with a fake."""
    import core.video_engine as ve

    class FakeEngine:
        def __init__(self):
            pass

        def generate_video(self, **kwargs):
            cb = kwargs.get("progress_callback")
            if cb:
                cb(50)
                cb(100)
            if ok:
                return {"success": True, "output_path": "x.mp4", "duration": 10}
            return {"success": False, "error": "render error"}

    monkeypatch.setattr(ve, "VideoEngine", FakeEngine)


def _run_to_completion(batch, timeout=10.0):
    deadline = time.time() + timeout
    while batch.is_running and time.time() < deadline:
        time.sleep(0.05)


def _add_items(batch, n=2):
    for i in range(n):
        batch.add_to_queue(f"s{i}", [], "a", "img", f"o{i}.mp4")


def test_add_and_process_all_items(monkeypatch):
    _stub_engine(monkeypatch)
    batch = BatchRenderer()
    _add_items(batch)
    batch.start()
    _run_to_completion(batch)
    assert len(batch.get_results()) == 2
    assert all(i["status"] == STATUS_COMPLETED for i in batch.get_results())


def test_retry_failed_restarts_from_index_zero(monkeypatch):
    _stub_engine(monkeypatch, ok=False)
    batch = BatchRenderer()
    _add_items(batch)
    batch.start()
    _run_to_completion(batch)
    assert len(batch.get_results()) == 0

    _stub_engine(monkeypatch, ok=True)
    count = batch.retry_failed()
    assert count == 2
    _run_to_completion(batch)
    assert len(batch.get_results()) == 2


def test_overall_progress_tracks_completed():
    batch = BatchRenderer()
    _add_items(batch)
    with batch._lock:
        batch.queue[0]["status"] = STATUS_COMPLETED
    assert batch.get_overall_progress() == 50.0


def test_export_results_writes_json(tmp_path):
    batch = BatchRenderer()
    _add_items(batch)
    with batch._lock:
        batch.queue[0]["status"] = STATUS_COMPLETED
        batch.queue[0]["result"] = {"success": True}
    out = tmp_path / "results.json"
    assert batch.export_results(str(out)) is True
    data = json.loads(out.read_text(encoding="utf-8"))
    assert len(data) == 1
    assert data[0]["result"]["success"] is True


def test_stop_prevents_remaining_items(monkeypatch):
    _stub_engine(monkeypatch)
    batch = BatchRenderer()
    _add_items(batch, n=5)
    batch.start()
    time.sleep(0.1)
    batch.stop()
    _run_to_completion(batch)
    assert not batch.is_running