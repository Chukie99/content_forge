"""Tests for the RealtimeAnalyticsManager module."""

import os
import sys
import tempfile
import threading
import time
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.analytics import AnalyticsManager
from core.realtime_analytics import RealtimeAnalyticsManager


class TestClassInstantiation:
    def test_creates_instance(self):
        manager = RealtimeAnalyticsManager()
        assert manager is not None

    def test_youtube_service_starts_none(self):
        manager = RealtimeAnalyticsManager()
        assert manager.youtube_service is None

    def test_analytics_service_starts_none(self):
        manager = RealtimeAnalyticsManager()
        assert manager.analytics_service is None

    def test_credentials_starts_none(self):
        manager = RealtimeAnalyticsManager()
        assert manager.credentials is None

    def test_logger_is_set(self):
        manager = RealtimeAnalyticsManager()
        assert manager.logger is not None

    def test_auto_update_flags_default(self):
        manager = RealtimeAnalyticsManager()
        assert manager._auto_update_running is False
        assert manager._update_thread is None

    def test_is_running_false_initially(self):
        manager = RealtimeAnalyticsManager()
        assert manager.is_running is False


class TestMethodSignatures:
    def setup_method(self):
        self.manager = RealtimeAnalyticsManager()

    def test_authenticate_signature(self):
        import inspect
        sig = inspect.signature(self.manager.authenticate)
        params = list(sig.parameters.keys())
        assert "client_secrets_path" in params

    def test_fetch_video_metrics_signature(self):
        import inspect
        sig = inspect.signature(self.manager.fetch_video_metrics)
        params = list(sig.parameters.keys())
        assert "video_id" in params

    def test_fetch_channel_stats_signature(self):
        import inspect
        sig = inspect.signature(self.manager.fetch_channel_stats)
        assert len(sig.parameters) == 0

    def test_fetch_recent_videos_signature(self):
        import inspect
        sig = inspect.signature(self.manager.fetch_recent_videos)
        params = list(sig.parameters.keys())
        assert "max_results" in params

    def test_sync_all_videos_signature(self):
        import inspect
        sig = inspect.signature(self.manager.sync_all_videos)
        params = list(sig.parameters.keys())
        assert "analytics_manager" in params

    def test_auto_update_signature(self):
        import inspect
        sig = inspect.signature(self.manager.auto_update)
        params = list(sig.parameters.keys())
        assert "analytics_manager" in params
        assert "interval_minutes" in params

    def test_stop_auto_update_signature(self):
        import inspect
        sig = inspect.signature(self.manager.stop_auto_update)
        assert len(sig.parameters) == 0

    def test_fetch_youtube_analytics_signature(self):
        import inspect
        sig = inspect.signature(self.manager.fetch_youtube_analytics)
        params = list(sig.parameters.keys())
        assert "video_id" in params


class TestFetchVideoMetrics:
    def setup_method(self):
        self.manager = RealtimeAnalyticsManager()

    def test_returns_empty_without_service(self):
        result = self.manager.fetch_video_metrics("test123")
        assert result == {}

    @patch.object(RealtimeAnalyticsManager, "_build_services")
    def test_returns_metrics_dict_structure(self, mock_build):
        mock_service = MagicMock()
        mock_service.videos().list().execute.return_value = {
            "items": [
                {
                    "id": "abc123",
                    "snippet": {"title": "Test Video"},
                    "statistics": {
                        "viewCount": "1500",
                        "likeCount": "75",
                        "commentCount": "12",
                        "favoriteCount": "3",
                    },
                    "contentDetails": {"duration": "PT10M30S"},
                }
            ]
        }
        self.manager.youtube_service = mock_service

        result = self.manager.fetch_video_metrics("abc123")
        assert result["video_id"] == "abc123"
        assert result["title"] == "Test Video"
        assert result["views"] == 1500
        assert result["likes"] == 75
        assert result["comments"] == 12
        assert result["favorites"] == 3
        assert result["duration"] == "PT10M30S"

    def test_returns_empty_on_exception(self):
        mock_service = MagicMock()
        mock_service.videos().list().execute.side_effect = Exception("API error")
        self.manager.youtube_service = mock_service

        result = self.manager.fetch_video_metrics("bad_id")
        assert result == {}

    def test_returns_empty_when_no_items(self):
        mock_service = MagicMock()
        mock_service.videos().list().execute.return_value = {"items": []}
        self.manager.youtube_service = mock_service

        result = self.manager.fetch_video_metrics("nonexistent")
        assert result == {}


class TestFetchChannelStats:
    def setup_method(self):
        self.manager = RealtimeAnalyticsManager()

    def test_returns_empty_without_service(self):
        result = self.manager.fetch_channel_stats()
        assert result == {}

    def test_returns_channel_dict_structure(self):
        mock_service = MagicMock()
        mock_service.channels().list().execute.return_value = {
            "items": [
                {
                    "id": "UC_test",
                    "snippet": {"title": "Test Channel"},
                    "statistics": {
                        "subscriberCount": "12500",
                        "viewCount": "500000",
                        "videoCount": "42",
                    },
                }
            ]
        }
        self.manager.youtube_service = mock_service

        result = self.manager.fetch_channel_stats()
        assert result["channel_id"] == "UC_test"
        assert result["channel_title"] == "Test Channel"
        assert result["subscribers"] == 12500
        assert result["total_views"] == 500000
        assert result["total_videos"] == 42

    def test_returns_empty_when_no_channel(self):
        mock_service = MagicMock()
        mock_service.channels().list().execute.return_value = {"items": []}
        self.manager.youtube_service = mock_service

        result = self.manager.fetch_channel_stats()
        assert result == {}

    def test_returns_empty_on_exception(self):
        mock_service = MagicMock()
        mock_service.channels().list().execute.side_effect = Exception("fail")
        self.manager.youtube_service = mock_service

        result = self.manager.fetch_channel_stats()
        assert result == {}


class TestFetchRecentVideos:
    def setup_method(self):
        self.manager = RealtimeAnalyticsManager()

    def test_returns_empty_without_service(self):
        result = self.manager.fetch_recent_videos()
        assert result == []

    def test_returns_empty_when_no_videos(self):
        mock_service = MagicMock()
        mock_service.search().list().execute.return_value = {"items": []}
        self.manager.youtube_service = mock_service

        result = self.manager.fetch_recent_videos()
        assert result == []

    def test_returns_list_of_video_dicts(self):
        mock_service = MagicMock()
        mock_service.search().list().execute.return_value = {
            "items": [
                {
                    "id": {"videoId": "v1"},
                    "snippet": {"title": "Video 1", "publishedAt": "2026-08-01"},
                },
                {
                    "id": {"videoId": "v2"},
                    "snippet": {"title": "Video 2", "publishedAt": "2026-08-02"},
                },
            ]
        }
        mock_service.videos().list().execute.return_value = {
            "items": [
                {
                    "id": "v1",
                    "statistics": {"viewCount": "100", "likeCount": "5", "commentCount": "2"},
                },
                {
                    "id": "v2",
                    "statistics": {"viewCount": "200", "likeCount": "10", "commentCount": "4"},
                },
            ]
        }
        self.manager.youtube_service = mock_service

        result = self.manager.fetch_recent_videos(max_results=10)
        assert len(result) == 2
        assert result[0]["video_id"] == "v1"
        assert result[0]["views"] == 100
        assert result[1]["video_id"] == "v2"
        assert result[1]["views"] == 200

    def test_max_results_capped_at_50(self):
        mock_service = MagicMock()
        mock_service.search().list().execute.return_value = {"items": []}
        self.manager.youtube_service = mock_service

        self.manager.fetch_recent_videos(max_results=100)
        call_args = mock_service.search().list.call_args
        assert call_args[1]["maxResults"] == 50


class TestSyncAllVideos:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.analytics = AnalyticsManager(db_path=self._tmp.name)
        self.manager = RealtimeAnalyticsManager()

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_sync_returns_structure(self):
        mock_service = MagicMock()
        mock_service.search().list().execute.return_value = {"items": []}
        self.manager.youtube_service = mock_service

        result = self.manager.sync_all_videos(self.analytics)
        assert "synced" in result
        assert "errors" in result
        assert "total" in result
        assert "details" in result
        assert result["synced"] == 0
        assert result["errors"] == 0
        assert result["total"] == 0

    def test_sync_updates_local_db(self):
        mock_service = MagicMock()
        mock_service.search().list().execute.return_value = {
            "items": [
                {"id": {"videoId": "sync1"}, "snippet": {"title": "Synced", "publishedAt": "2026-08-05T00:00:00Z"}},
            ]
        }
        mock_service.videos().list().execute.return_value = {
            "items": [
                {
                    "id": "sync1",
                    "snippet": {"title": "Synced"},
                    "statistics": {"viewCount": "500", "likeCount": "25", "commentCount": "8"},
                    "contentDetails": {"duration": "PT5M"},
                }
            ]
        }
        self.manager.youtube_service = mock_service

        result = self.manager.sync_all_videos(self.analytics)
        assert result["synced"] == 1
        assert result["errors"] == 0

        stats = self.analytics.get_video_stats("sync1")
        assert stats is not None
        assert stats["title"] == "Synced"

    def test_sync_handles_fetch_error(self):
        mock_service = MagicMock()
        mock_service.search().list().execute.side_effect = Exception("API down")
        self.manager.youtube_service = mock_service

        result = self.manager.sync_all_videos(self.analytics)
        assert result["synced"] == 0


class TestAutoUpdate:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.analytics = AnalyticsManager(db_path=self._tmp.name)
        self.manager = RealtimeAnalyticsManager()

    def teardown_method(self):
        self.manager.stop_auto_update()
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_start_auto_update_creates_thread(self):
        mock_service = MagicMock()
        mock_service.search().list().execute.return_value = {"items": []}
        self.manager.youtube_service = mock_service

        self.manager.auto_update(self.analytics, interval_minutes=1)
        assert self.manager.is_running

    def test_stop_auto_update(self):
        mock_service = MagicMock()
        mock_service.search().list().execute.return_value = {"items": []}
        self.manager.youtube_service = mock_service

        self.manager.auto_update(self.analytics, interval_minutes=1)
        time.sleep(0.1)
        self.manager.stop_auto_update()
        time.sleep(0.2)
        assert not self.manager.is_running

    def test_stop_when_not_running_is_safe(self):
        self.manager.stop_auto_update()
        assert not self.manager.is_running

    def test_double_start_ignores(self):
        mock_service = MagicMock()
        mock_service.search().list().execute.return_value = {"items": []}
        self.manager.youtube_service = mock_service

        self.manager.auto_update(self.analytics, interval_minutes=60)
        first_thread = self.manager._update_thread

        self.manager.auto_update(self.analytics, interval_minutes=60)
        assert self.manager._update_thread is first_thread


class TestFetchYoutubeAnalytics:
    def setup_method(self):
        self.manager = RealtimeAnalyticsManager()

    def test_returns_empty_without_service(self):
        result = self.manager.fetch_youtube_analytics("vid123")
        assert result == {}

    def test_returns_analytics_dict_structure(self):
        mock_service = MagicMock()
        mock_service.reports().query().execute.return_value = {
            "columnHeaders": [
                {"name": "estimatedMinutesWatched"},
                {"name": "averageViewDuration"},
                {"name": "averageViewPercentage"},
                {"name": "views"},
                {"name": "likes"},
                {"name": "comments"},
            ],
            "rows": [[120.5, 185, 65.3, 500, 25, 8]],
        }
        self.manager.analytics_service = mock_service

        result = self.manager.fetch_youtube_analytics("vid123")
        assert result["video_id"] == "vid123"
        assert result["estimated_minutes_watched"] == 120.5
        assert result["avg_view_duration"] == 185
        assert result["avg_view_percentage"] == 65.3

    def test_returns_empty_when_no_rows(self):
        mock_service = MagicMock()
        mock_service.reports().query().execute.return_value = {
            "columnHeaders": [],
            "rows": [],
        }
        self.manager.analytics_service = mock_service

        result = self.manager.fetch_youtube_analytics("vid123")
        assert result == {}

    def test_returns_empty_on_exception(self):
        mock_service = MagicMock()
        mock_service.reports().query().execute.side_effect = Exception("Analytics API error")
        self.manager.analytics_service = mock_service

        result = self.manager.fetch_youtube_analytics("vid123")
        assert result == {}
