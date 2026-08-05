import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from unittest.mock import MagicMock, patch

from core.batch_renderer import (
    BatchRenderer,
    STATUS_COMPLETED,
    STATUS_FAILED,
    STATUS_PENDING,
    STATUS_PROCESSING,
)


def _make_item():
    """Return minimal kwargs for add_to_queue."""
    return {
        "script_text": "Hello world",
        "timeline": [{"segment": "Seg 1", "duration_sec": 3}],
        "audio_path": "/tmp/audio.mp3",
        "image_dir": "/tmp/images",
        "output_path": "/tmp/output.mp4",
    }


class TestQueueManagement:
    def test_add_to_queue_returns_index(self):
        renderer = BatchRenderer()
        idx = renderer.add_to_queue(**_make_item())
        assert idx == 0

    def test_add_multiple_returns_sequential_indices(self):
        renderer = BatchRenderer()
        i0 = renderer.add_to_queue(**_make_item())
        i1 = renderer.add_to_queue(**_make_item())
        assert i0 == 0
        assert i1 == 1

    def test_add_to_queue_stores_title(self):
        renderer = BatchRenderer()
        renderer.add_to_queue(**_make_item(), title="My Video")
        assert renderer.get_queue()[0]["title"] == "My Video"

    def test_add_to_queue_default_title(self):
        renderer = BatchRenderer()
        renderer.add_to_queue(**_make_item())
        assert renderer.get_queue()[0]["title"] == "Video 1"

    def test_remove_pending_item(self):
        renderer = BatchRenderer()
        renderer.add_to_queue(**_make_item())
        assert renderer.remove_from_queue(0) is True
        assert len(renderer.get_queue()) == 0

    def test_remove_nonexistent_index(self):
        renderer = BatchRenderer()
        assert renderer.remove_from_queue(99) is False

    def test_remove_processing_item_fails(self):
        renderer = BatchRenderer()
        renderer.add_to_queue(**_make_item())
        renderer.queue[0]["status"] = STATUS_PROCESSING
        assert renderer.remove_from_queue(0) is False

    def test_remove_completed_item_fails(self):
        renderer = BatchRenderer()
        renderer.add_to_queue(**_make_item())
        renderer.queue[0]["status"] = STATUS_COMPLETED
        assert renderer.remove_from_queue(0) is False

    def test_remove_failed_item(self):
        renderer = BatchRenderer()
        renderer.add_to_queue(**_make_item())
        renderer.queue[0]["status"] = STATUS_FAILED
        assert renderer.remove_from_queue(0) is True
        assert len(renderer.get_queue()) == 0

    def test_clear_queue_removes_pending(self):
        renderer = BatchRenderer()
        renderer.add_to_queue(**_make_item())
        renderer.add_to_queue(**_make_item())
        renderer.clear_queue()
        assert len(renderer.get_queue()) == 0

    def test_clear_queue_keeps_processing(self):
        renderer = BatchRenderer()
        renderer.add_to_queue(**_make_item())
        renderer.add_to_queue(**_make_item())
        renderer.queue[0]["status"] = STATUS_PROCESSING
        renderer.clear_queue()
        assert len(renderer.get_queue()) == 1

    def test_clear_queue_keeps_completed(self):
        renderer = BatchRenderer()
        renderer.add_to_queue(**_make_item())
        renderer.queue[0]["status"] = STATUS_COMPLETED
        renderer.clear_queue()
        assert len(renderer.get_queue()) == 1

    def test_reindex_after_remove(self):
        renderer = BatchRenderer()
        renderer.add_to_queue(**_make_item())
        renderer.add_to_queue(**_make_item())
        renderer.add_to_queue(**_make_item())
        renderer.remove_from_queue(1)
        indices = [item["index"] for item in renderer.get_queue()]
        assert indices == [0, 1]


class TestQueueStatus:
    def test_initial_status_is_pending(self):
        renderer = BatchRenderer()
        renderer.add_to_queue(**_make_item())
        assert renderer.get_queue()[0]["status"] == STATUS_PENDING

    def test_initial_progress_is_zero(self):
        renderer = BatchRenderer()
        renderer.add_to_queue(**_make_item())
        assert renderer.get_queue()[0]["progress"] == 0

    def test_initial_result_is_none(self):
        renderer = BatchRenderer()
        renderer.add_to_queue(**_make_item())
        assert renderer.get_queue()[0]["result"] is None

    def test_initial_error_is_none(self):
        renderer = BatchRenderer()
        renderer.add_to_queue(**_make_item())
        assert renderer.get_queue()[0]["error"] is None

    def test_get_queue_returns_copies(self):
        renderer = BatchRenderer()
        renderer.add_to_queue(**_make_item())
        q1 = renderer.get_queue()
        q2 = renderer.get_queue()
        q1[0]["title"] = "modified"
        assert q2[0]["title"] != "modified"


class TestPauseResume:
    def test_pause_sets_paused(self):
        renderer = BatchRenderer()
        renderer.is_running = True
        renderer.pause()
        assert renderer._paused is True

    def test_resume_clears_paused(self):
        renderer = BatchRenderer()
        renderer._paused = True
        renderer.resume()
        assert renderer._paused is False

    def test_pause_when_not_running(self):
        renderer = BatchRenderer()
        renderer.pause()
        assert renderer._paused is False

    def test_resume_when_not_paused(self):
        renderer = BatchRenderer()
        renderer.resume()
        assert renderer._paused is False

    def test_stop_sets_stop_requested(self):
        renderer = BatchRenderer()
        renderer.stop()
        assert renderer._stop_requested is True


class TestProgressTracking:
    def test_overall_progress_empty_queue(self):
        renderer = BatchRenderer()
        assert renderer.get_overall_progress() == 0.0

    def test_overall_progress_all_pending(self):
        renderer = BatchRenderer()
        renderer.add_to_queue(**_make_item())
        renderer.add_to_queue(**_make_item())
        assert renderer.get_overall_progress() == 0.0

    def test_overall_progress_all_completed(self):
        renderer = BatchRenderer()
        renderer.add_to_queue(**_make_item())
        renderer.add_to_queue(**_make_item())
        renderer.queue[0]["status"] = STATUS_COMPLETED
        renderer.queue[1]["status"] = STATUS_COMPLETED
        assert renderer.get_overall_progress() == 100.0

    def test_overall_progress_half_completed(self):
        renderer = BatchRenderer()
        renderer.add_to_queue(**_make_item())
        renderer.add_to_queue(**_make_item())
        renderer.queue[0]["status"] = STATUS_COMPLETED
        assert renderer.get_overall_progress() == 50.0

    def test_overall_progress_with_processing(self):
        renderer = BatchRenderer()
        renderer.add_to_queue(**_make_item())
        renderer.add_to_queue(**_make_item())
        renderer.queue[0]["status"] = STATUS_COMPLETED
        renderer.queue[1]["status"] = STATUS_PROCESSING
        renderer.queue[1]["progress"] = 50
        assert renderer.get_overall_progress() == 75.0


class TestErrorHandling:
    @patch("core.video_engine.VideoEngine")
    def test_failed_item_continues_queue(self, mock_engine_cls):
        mock_engine = MagicMock()
        mock_engine.generate_video.return_value = {
            "success": False,
            "error": "Render failed",
            "output_path": "",
            "duration": 0,
        }
        mock_engine_cls.return_value = mock_engine

        renderer = BatchRenderer()
        idx0 = renderer.add_to_queue(**_make_item())
        idx1 = renderer.add_to_queue(**_make_item())

        renderer._current_index = 0
        renderer._process_item(renderer.queue[0])
        assert renderer.queue[0]["status"] == STATUS_FAILED
        assert renderer.queue[0]["error"] == "Render failed"
        assert renderer.queue[1]["status"] == STATUS_PENDING

    def test_retry_failed_items(self):
        renderer = BatchRenderer()
        renderer.add_to_queue(**_make_item())
        renderer.add_to_queue(**_make_item())
        renderer.queue[0]["status"] = STATUS_FAILED
        renderer.queue[0]["error"] = "some error"
        renderer.queue[1]["status"] = STATUS_COMPLETED
        renderer.is_running = True

        count = renderer.retry_failed()
        assert count == 1
        assert renderer.queue[0]["status"] == STATUS_PENDING
        assert renderer.queue[0]["error"] is None
        assert renderer.queue[1]["status"] == STATUS_COMPLETED


class TestResultsStorage:
    def test_get_results_only_completed(self):
        renderer = BatchRenderer()
        renderer.add_to_queue(**_make_item())
        renderer.add_to_queue(**_make_item())
        renderer.queue[0]["status"] = STATUS_COMPLETED
        renderer.queue[0]["result"] = {"output_path": "/tmp/out.mp4", "duration": 10.0}
        renderer.queue[1]["status"] = STATUS_PENDING

        results = renderer.get_results()
        assert len(results) == 1
        assert results[0]["result"]["output_path"] == "/tmp/out.mp4"

    def test_export_results_json(self):
        renderer = BatchRenderer()
        renderer.add_to_queue(**_make_item(), title="Test Video")
        renderer.queue[0]["status"] = STATUS_COMPLETED
        renderer.queue[0]["result"] = {"output_path": "/tmp/out.mp4"}

        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
            path = f.name

        try:
            assert renderer.export_results(path) is True
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            assert len(data) == 1
            assert data[0]["title"] == "Test Video"
        finally:
            os.unlink(path)

    def test_export_results_returns_false_on_bad_path(self):
        renderer = BatchRenderer()
        result = renderer.export_results("Z:\\nonexistent\\dir\\file.json")
        assert result is False
