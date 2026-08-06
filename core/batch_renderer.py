"""Batch video rendering engine for ContentForge.

Manages a queue of video render jobs, processing them sequentially
with pause/resume support and per-item progress tracking.
"""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any, Callable

from core.logger import get_logger

logger = get_logger("batch_renderer")

STATUS_PENDING = "pending"
STATUS_PROCESSING = "processing"
STATUS_COMPLETED = "completed"
STATUS_FAILED = "failed"
STATUS_PAUSED = "paused"


class BatchRenderer:
    """Queues and processes multiple video renders sequentially."""

    def __init__(self) -> None:
        self.logger = logger
        self.queue: list[dict[str, Any]] = []
        self.results: list[dict[str, Any]] = []
        self.is_running: bool = False
        self._current_index: int = 0
        self._paused: bool = False
        self._stop_requested: bool = False
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None

    def add_to_queue(
        self,
        script_text: str,
        timeline: list,
        audio_path: str,
        image_dir: str,
        output_path: str,
        title: str | None = None,
        music_path: str | None = None,
        subtitles: bool = True,
    ) -> int:
        """Add a video render job to the queue.

        Returns:
            Queue index of the added item.
        """
        with self._lock:
            index = len(self.queue)
            item = {
                "index": index,
                "title": title or f"Video {index + 1}",
                "script_text": script_text,
                "timeline": timeline,
                "audio_path": audio_path,
                "image_dir": image_dir,
                "output_path": output_path,
                "music_path": music_path,
                "subtitles": subtitles,
                "status": STATUS_PENDING,
                "progress": 0,
                "result": None,
                "error": None,
            }
            self.queue.append(item)
            self.logger.info("Added to queue: %s (index %d)", item["title"], index)
            return index

    def remove_from_queue(self, index: int) -> bool:
        """Remove an item from the queue by index.

        Only pending items can be removed. Returns True on success.
        """
        with self._lock:
            if index < 0 or index >= len(self.queue):
                self.logger.warning("Invalid queue index: %d", index)
                return False

            item = self.queue[index]
            if item["status"] not in (STATUS_PENDING, STATUS_FAILED):
                self.logger.warning(
                    "Cannot remove item at index %d with status '%s'",
                    index,
                    item["status"],
                )
                return False

            self.queue.pop(index)
            self._reindex_queue()
            self.logger.info("Removed from queue index %d", index)
            return True

    def clear_queue(self) -> None:
        """Remove all pending items from the queue.

        Items currently processing or completed are kept.
        """
        with self._lock:
            self.queue = [
                item
                for item in self.queue
                if item["status"] not in (STATUS_PENDING, STATUS_FAILED)
            ]
            self._reindex_queue()
            self.logger.info("Queue cleared of pending/failed items")

    def start(
        self, progress_callback: Callable[[dict[str, Any]], None] | None = None
    ) -> None:
        """Start processing the queue in a background thread.

        Args:
            progress_callback: Called with the current queue item dict
                whenever progress changes.
        """
        if self.is_running:
            self.logger.warning("Batch renderer already running")
            return

        self._stop_requested = False
        self._paused = False
        self._current_index = 0
        self.is_running = True
        self._thread = threading.Thread(
            target=self._run_queue,
            args=(progress_callback,),
            daemon=True,
        )
        self._thread.start()
        self.logger.info("Batch processing started")

    def pause(self) -> None:
        """Pause processing after the current item completes."""
        if not self.is_running:
            return
        self._paused = True
        self.logger.info("Batch processing paused")

    def resume(self) -> None:
        """Resume paused processing."""
        if not self._paused:
            return
        self._paused = False
        self.logger.info("Batch processing resumed")

    def stop(self) -> None:
        """Stop processing entirely."""
        self._stop_requested = True
        self._paused = False
        self.logger.info("Batch processing stopped")

    def get_queue(self) -> list[dict[str, Any]]:
        """Return a snapshot of the current queue."""
        with self._lock:
            return [dict(item) for item in self.queue]

    def get_results(self) -> list[dict[str, Any]]:
        """Return results for all completed renders."""
        with self._lock:
            return [
                dict(item)
                for item in self.queue
                if item["status"] == STATUS_COMPLETED
            ]

    def retry_failed(self, progress_callback: Callable[[dict[str, Any]], None] | None = None) -> int:
        """Reset all failed items to pending and restart processing.

        Returns:
            Number of items reset to pending.
        """
        with self._lock:
            count = 0
            for item in self.queue:
                if item["status"] == STATUS_FAILED:
                    item["status"] = STATUS_PENDING
                    item["progress"] = 0
                    item["error"] = None
                    item["result"] = None
                    count += 1
            self._reindex_queue()

        if count > 0 and not self.is_running:
            self.start(progress_callback)
        self.logger.info("Retried %d failed items", count)
        return count

    def get_overall_progress(self) -> float:
        """Return overall progress as 0-100."""
        with self._lock:
            if not self.queue:
                return 0.0
            total = len(self.queue)
            completed = sum(
                1 for item in self.queue if item["status"] == STATUS_COMPLETED
            )
            current = 0.0
            for item in self.queue:
                if item["status"] == STATUS_PROCESSING:
                    current += item["progress"] / 100.0
                elif item["status"] == STATUS_COMPLETED:
                    current += 1.0
            return (current / total) * 100.0 if total > 0 else 0.0

    def export_results(self, output_path: str) -> bool:
        """Export results to a JSON file.

        Returns:
            True if export succeeded.
        """
        try:
            results = self.get_results()
            export_data = []
            for item in results:
                export_data.append({
                    "index": item["index"],
                    "title": item["title"],
                    "status": item["status"],
                    "result": item["result"],
                    "error": item["error"],
                })

            out = Path(output_path)
            out.parent.mkdir(parents=True, exist_ok=True)
            with open(out, "w", encoding="utf-8") as f:
                json.dump(export_data, f, indent=2, ensure_ascii=False)

            self.logger.info("Results exported to %s", output_path)
            return True
        except Exception as e:
            self.logger.error("Failed to export results: %s", e, exc_info=True)
            return False

    # -- Internal helpers --

    def _run_queue(
        self, progress_callback: Callable[[dict[str, Any]], None] | None = None
    ) -> None:
        """Main loop that processes queue items sequentially."""
        while self._current_index < len(self.queue):
            if self._stop_requested:
                break

            if self._paused:
                time.sleep(0.2)
                continue

            with self._lock:
                if self._current_index >= len(self.queue):
                    break
                item = self.queue[self._current_index]

            if item["status"] == STATUS_PENDING:
                self._process_item(item, progress_callback)

            with self._lock:
                self._current_index += 1

        self.is_running = False
        self.logger.info("Batch processing finished")

    def _process_item(
        self,
        item: dict[str, Any],
        progress_callback: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        """Render a single queue item."""
        item["status"] = STATUS_PROCESSING
        item["progress"] = 0
        self.logger.info("Processing: %s", item["title"])

        if progress_callback:
            progress_callback(dict(item))

        def render_progress(pct: int) -> None:
            item["progress"] = pct
            if progress_callback:
                progress_callback(dict(item))

        try:
            from core.video_engine import VideoEngine

            engine = VideoEngine()
            result = engine.generate_video(
                timeline=item["timeline"],
                audio_path=item["audio_path"],
                image_dir=item["image_dir"],
                output_path=item["output_path"],
                script_text=item["script_text"],
                subtitles_enabled=item["subtitles"],
                music_path=item["music_path"],
                progress_callback=render_progress,
            )

            if result.get("success"):
                item["status"] = STATUS_COMPLETED
                item["progress"] = 100
                item["result"] = result
                self.logger.info("Completed: %s", item["title"])
            else:
                item["status"] = STATUS_FAILED
                item["error"] = result.get("error", "Unknown error")
                self.logger.error(
                    "Failed: %s - %s", item["title"], item["error"]
                )
        except Exception as e:
            item["status"] = STATUS_FAILED
            item["error"] = str(e)
            self.logger.error(
                "Exception processing %s: %s", item["title"], e, exc_info=True
            )

        if progress_callback:
            progress_callback(dict(item))

    def _reindex_queue(self) -> None:
        """Reassign sequential indices after removal."""
        for i, item in enumerate(self.queue):
            item["index"] = i
