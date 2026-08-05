import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.analytics import AnalyticsManager


class TestAnalyticsInit:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.analytics = AnalyticsManager(db_path=self._tmp.name)

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_creates_database_file(self):
        assert os.path.exists(self._tmp.name)

    def test_creates_videos_table(self):
        import sqlite3
        conn = sqlite3.connect(self._tmp.name)
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = {row[0] for row in cursor.fetchall()}
        conn.close()
        assert "analytics_videos" in tables

    def test_creates_metrics_table(self):
        import sqlite3
        conn = sqlite3.connect(self._tmp.name)
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = {row[0] for row in cursor.fetchall()}
        conn.close()
        assert "analytics_metrics" in tables

    def test_idempotent_init(self):
        analytics2 = AnalyticsManager(db_path=self._tmp.name)
        import sqlite3
        conn = sqlite3.connect(self._tmp.name)
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = {row[0] for row in cursor.fetchall()}
        conn.close()
        assert "analytics_videos" in tables
        assert "analytics_metrics" in tables


class TestAddVideoRecord:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.analytics = AnalyticsManager(db_path=self._tmp.name)

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_add_video_record(self):
        result = self.analytics.add_video_record(
            video_id="vid001",
            title="Test Video",
            platform="youtube",
            publish_date="2026-08-05",
        )
        assert result is True

    def test_add_video_with_tags(self):
        self.analytics.add_video_record(
            video_id="vid002",
            title="Tagged Video",
            platform="tiktok",
            publish_date="2026-08-05",
            tags=["misteri", "viral"],
            template_used="Misteri",
        )
        stats = self.analytics.get_video_stats("vid002")
        assert stats is not None
        assert stats["tags"] == ["misteri", "viral"]
        assert stats["template_used"] == "Misteri"

    def test_duplicate_video_returns_false(self):
        self.analytics.add_video_record(
            video_id="vid003",
            title="First",
            platform="youtube",
            publish_date="2026-08-01",
        )
        result = self.analytics.add_video_record(
            video_id="vid003",
            title="Second",
            platform="youtube",
            publish_date="2026-08-01",
        )
        assert result is False

    def test_add_multiple_videos(self):
        self.analytics.add_video_record("v1", "Video 1", "youtube", "2026-08-01")
        self.analytics.add_video_record("v2", "Video 2", "tiktok", "2026-08-02")
        self.analytics.add_video_record("v3", "Video 3", "youtube", "2026-08-03")
        videos = self.analytics.get_all_videos()
        assert len(videos) == 3


class TestUpdateMetrics:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.analytics = AnalyticsManager(db_path=self._tmp.name)
        self.analytics.add_video_record(
            "vid001", "Test Video", "youtube", "2026-08-05"
        )

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_add_metrics(self):
        result = self.analytics.update_metrics(
            "vid001", views=1000, likes=50, comments=10, shares=5
        )
        assert result is True

    def test_upsert_same_date(self):
        self.analytics.update_metrics("vid001", views=100, record_date="2026-08-05")
        self.analytics.update_metrics("vid001", views=500, record_date="2026-08-05")
        stats = self.analytics.get_video_stats("vid001")
        assert stats["latest_metrics"]["views"] == 500

    def test_update_partial_fields(self):
        self.analytics.update_metrics("vid001", views=100, likes=10, record_date="2026-08-05")
        self.analytics.update_metrics("vid001", views=200, record_date="2026-08-05")
        stats = self.analytics.get_video_stats("vid001")
        assert stats["latest_metrics"]["views"] == 200
        assert stats["latest_metrics"]["likes"] == 10

    def test_metrics_different_dates(self):
        self.analytics.update_metrics("vid001", views=100, record_date="2026-08-01")
        self.analytics.update_metrics("vid001", views=200, record_date="2026-08-02")
        trend = self.analytics.get_trend("vid001", days=30)
        assert len(trend) == 2
        assert trend[0]["views"] == 100
        assert trend[1]["views"] == 200


class TestGetVideoStats:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.analytics = AnalyticsManager(db_path=self._tmp.name)
        self.analytics.add_video_record(
            "vid001", "Test Video", "youtube", "2026-08-05",
            tags=["tag1"], template_used="Misteri",
        )
        self.analytics.update_metrics("vid001", views=1000, likes=50)

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_get_existing_video(self):
        stats = self.analytics.get_video_stats("vid001")
        assert stats is not None
        assert stats["video_id"] == "vid001"
        assert stats["title"] == "Test Video"
        assert stats["platform"] == "youtube"

    def test_get_nonexistent_video(self):
        stats = self.analytics.get_video_stats("nonexistent")
        assert stats is None

    def test_includes_latest_metrics(self):
        stats = self.analytics.get_video_stats("vid001")
        assert stats["latest_metrics"] is not None
        assert stats["latest_metrics"]["views"] == 1000
        assert stats["latest_metrics"]["likes"] == 50

    def test_engagement_rate_calculation(self):
        stats = self.analytics.get_video_stats("vid001")
        # (50 + 0 + 0) / 1000 * 100 = 5.0
        assert stats["engagement_rate"] == 5.0

    def test_tags_parsed_as_list(self):
        stats = self.analytics.get_video_stats("vid001")
        assert isinstance(stats["tags"], list)
        assert "tag1" in stats["tags"]


class TestGetAllVideos:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.analytics = AnalyticsManager(db_path=self._tmp.name)

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_empty_result(self):
        videos = self.analytics.get_all_videos()
        assert videos == []

    def test_returns_all_videos(self):
        self.analytics.add_video_record("v1", "V1", "youtube", "2026-08-01")
        self.analytics.add_video_record("v2", "V2", "tiktok", "2026-08-02")
        videos = self.analytics.get_all_videos()
        assert len(videos) == 2

    def test_limit_parameter(self):
        for i in range(10):
            self.analytics.add_video_record(f"v{i}", f"V{i}", "youtube", "2026-08-01")
        videos = self.analytics.get_all_videos(limit=5)
        assert len(videos) == 5

    def test_includes_engagement_rate(self):
        self.analytics.add_video_record("v1", "V1", "youtube", "2026-08-01")
        self.analytics.update_metrics("v1", views=100, likes=10, comments=5, shares=5)
        videos = self.analytics.get_all_videos()
        assert "engagement_rate" in videos[0]
        # (10 + 5 + 5) / 100 * 100 = 20.0
        assert videos[0]["engagement_rate"] == 20.0


class TestGetTopPerforming:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.analytics = AnalyticsManager(db_path=self._tmp.name)

        self.analytics.add_video_record("v1", "Low", "youtube", "2026-08-01")
        self.analytics.add_video_record("v2", "Mid", "youtube", "2026-08-01")
        self.analytics.add_video_record("v3", "High", "youtube", "2026-08-01")

        self.analytics.update_metrics("v1", views=100, record_date="2026-08-01")
        self.analytics.update_metrics("v2", views=500, record_date="2026-08-01")
        self.analytics.update_metrics("v3", views=1000, record_date="2026-08-01")

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_top_by_views(self):
        top = self.analytics.get_top_performing(metric="views", limit=2)
        assert len(top) == 2
        assert top[0]["video_id"] == "v3"
        assert top[1]["video_id"] == "v2"

    def test_top_by_likes(self):
        self.analytics.update_metrics("v1", likes=10, record_date="2026-08-01")
        self.analytics.update_metrics("v3", likes=100, record_date="2026-08-01")
        top = self.analytics.get_top_performing(metric="likes")
        assert top[0]["video_id"] == "v3"
        assert top[0]["likes"] == 100

    def test_invalid_metric_fallback(self):
        top = self.analytics.get_top_performing(metric="invalid_metric")
        assert top[0]["video_id"] == "v3"

    def test_top_by_engagement_rate(self):
        self.analytics.update_metrics("v1", views=10, likes=5, record_date="2026-08-01")
        self.analytics.update_metrics("v3", views=1000, likes=10, record_date="2026-08-01")
        top = self.analytics.get_top_performing(metric="engagement_rate")
        assert top[0]["video_id"] == "v1"


class TestGetPerformanceByTemplate:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.analytics = AnalyticsManager(db_path=self._tmp.name)

        self.analytics.add_video_record("v1", "V1", "youtube", "2026-08-01", template_used="Misteri")
        self.analytics.add_video_record("v2", "V2", "youtube", "2026-08-01", template_used="Misteri")
        self.analytics.add_video_record("v3", "V3", "youtube", "2026-08-01", template_used="Bersahabat")

        self.analytics.update_metrics("v1", views=100)
        self.analytics.update_metrics("v2", views=300)
        self.analytics.update_metrics("v3", views=200)

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_groups_by_template(self):
        perf = self.analytics.get_performance_by_template()
        assert "Misteri" in perf
        assert "Bersahabat" in perf

    def test_calculates_averages(self):
        perf = self.analytics.get_performance_by_template()
        assert perf["Misteri"]["video_count"] == 2
        assert perf["Misteri"]["avg_views"] == 200.0
        assert perf["Bersahabat"]["video_count"] == 1
        assert perf["Bersahabat"]["avg_views"] == 200.0

    def test_ignores_empty_template(self):
        self.analytics.add_video_record("v4", "V4", "youtube", "2026-08-01")
        self.analytics.update_metrics("v4", views=500)
        perf = self.analytics.get_performance_by_template()
        for template in perf:
            assert template != ""


class TestGetPerformanceByPlatform:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.analytics = AnalyticsManager(db_path=self._tmp.name)

        self.analytics.add_video_record("v1", "V1", "youtube", "2026-08-01")
        self.analytics.add_video_record("v2", "V2", "youtube", "2026-08-01")
        self.analytics.add_video_record("v3", "V3", "tiktok", "2026-08-01")

        self.analytics.update_metrics("v1", views=100)
        self.analytics.update_metrics("v2", views=300)
        self.analytics.update_metrics("v3", views=500)

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_groups_by_platform(self):
        perf = self.analytics.get_performance_by_platform()
        assert "youtube" in perf
        assert "tiktok" in perf

    def test_calculates_averages(self):
        perf = self.analytics.get_performance_by_platform()
        assert perf["youtube"]["video_count"] == 2
        assert perf["youtube"]["avg_views"] == 200.0
        assert perf["tiktok"]["video_count"] == 1
        assert perf["tiktok"]["avg_views"] == 500.0


class TestGetTrend:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.analytics = AnalyticsManager(db_path=self._tmp.name)
        self.analytics.add_video_record("v1", "V1", "youtube", "2026-08-01")

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_returns_daily_data(self):
        self.analytics.update_metrics("v1", views=10, record_date="2026-08-01")
        self.analytics.update_metrics("v1", views=20, record_date="2026-08-02")
        self.analytics.update_metrics("v1", views=30, record_date="2026-08-03")
        trend = self.analytics.get_trend("v1", days=30)
        assert len(trend) == 3

    def test_empty_for_no_data(self):
        trend = self.analytics.get_trend("v1", days=30)
        assert trend == []

    def test_respects_date_range(self):
        self.analytics.update_metrics("v1", views=10, record_date="2026-07-01")
        self.analytics.update_metrics("v1", views=20, record_date="2026-08-05")
        trend = self.analytics.get_trend("v1", days=7)
        assert len(trend) == 1
        assert trend[0]["record_date"] == "2026-08-05"


class TestGetSummary:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.analytics = AnalyticsManager(db_path=self._tmp.name)

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_empty_summary(self):
        summary = self.analytics.get_summary()
        assert summary["total_videos"] == 0
        assert summary["total_views"] == 0

    def test_calculates_totals(self):
        self.analytics.add_video_record("v1", "V1", "youtube", "2026-08-01")
        self.analytics.add_video_record("v2", "V2", "tiktok", "2026-08-01")
        self.analytics.update_metrics("v1", views=100, likes=10)
        self.analytics.update_metrics("v2", views=200, likes=20)
        summary = self.analytics.get_summary()
        assert summary["total_videos"] == 2
        assert summary["total_views"] == 300
        assert summary["total_likes"] == 30


class TestGetDashboardData:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.analytics = AnalyticsManager(db_path=self._tmp.name)

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_dashboard_returns_all_keys(self):
        dashboard = self.analytics.get_dashboard_data()
        expected_keys = {
            "total_videos", "total_views", "total_likes",
            "avg_engagement_rate", "top_video", "recent_videos",
            "performance_by_template", "performance_by_platform",
            "views_trend",
        }
        assert expected_keys == set(dashboard.keys())

    def test_dashboard_with_data(self):
        self.analytics.add_video_record(
            "v1", "Popular Video", "youtube", "2026-08-05",
            template_used="Misteri",
        )
        self.analytics.update_metrics("v1", views=5000, likes=200)
        dashboard = self.analytics.get_dashboard_data()
        assert dashboard["total_videos"] == 1
        assert dashboard["total_views"] == 5000
        assert dashboard["top_video"]["video_id"] == "v1"

    def test_dashboard_top_video_none_when_empty(self):
        dashboard = self.analytics.get_dashboard_data()
        assert dashboard["top_video"] is None

    def test_dashboard_views_trend(self):
        self.analytics.add_video_record("v1", "V1", "youtube", "2026-08-01")
        self.analytics.update_metrics("v1", views=100, record_date="2026-08-03")
        self.analytics.update_metrics("v1", views=200, record_date="2026-08-04")
        dashboard = self.analytics.get_dashboard_data()
        assert len(dashboard["views_trend"]) == 2


class TestExportReport:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.analytics = AnalyticsManager(db_path=self._tmp.name)
        self.analytics.add_video_record(
            "v1", "Exported Video", "youtube", "2026-08-05",
            tags=["test"], template_used="Misteri",
        )
        self.analytics.update_metrics("v1", views=1000, likes=50)

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_export_json(self):
        report = self.analytics.export_report(format="json")
        data = json.loads(report)
        assert "exported_at" in data
        assert "summary" in data
        assert data["summary"]["total_videos"] == 1

    def test_export_csv(self):
        report = self.analytics.export_report(format="csv")
        assert "video_id" in report
        assert "Exported Video" in report
        assert "1000" in report

    def test_export_text(self):
        report = self.analytics.export_report(format="text")
        assert "CONTENTFORGE - ANALYTICS REPORT" in report
        assert "Exported Video" in report

    def test_export_unknown_format_defaults_to_json(self):
        report = self.analytics.export_report(format="unknown")
        data = json.loads(report)
        assert "summary" in data

    def test_export_json_valid_structure(self):
        report = self.analytics.export_report(format="json")
        data = json.loads(report)
        assert "videos" in data
        assert "performance_by_template" in data
        assert "performance_by_platform" in data
        assert len(data["videos"]) == 1
