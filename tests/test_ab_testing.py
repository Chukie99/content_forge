import math
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.ab_testing import ABTestingManager


class TestABTestingInit:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.ab = ABTestingManager(db_path=self._tmp.name)

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_creates_database_file(self):
        assert os.path.exists(self._tmp.name)

    def test_creates_tests_table(self):
        import sqlite3
        conn = sqlite3.connect(self._tmp.name)
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = {row[0] for row in cursor.fetchall()}
        conn.close()
        assert "ab_tests" in tables

    def test_creates_variants_table(self):
        import sqlite3
        conn = sqlite3.connect(self._tmp.name)
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = {row[0] for row in cursor.fetchall()}
        conn.close()
        assert "ab_variants" in tables

    def test_idempotent_init(self):
        ab2 = ABTestingManager(db_path=self._tmp.name)
        import sqlite3
        conn = sqlite3.connect(self._tmp.name)
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = {row[0] for row in cursor.fetchall()}
        conn.close()
        assert "ab_tests" in tables
        assert "ab_variants" in tables


class TestCreateTest:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.ab = ABTestingManager(db_path=self._tmp.name)

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_create_test_returns_id(self):
        test_id = self.ab.create_test(
            video_id="vid001",
            titles=["Title A", "Title B"],
        )
        assert test_id is not None
        assert test_id.startswith("ab_")

    def test_create_test_with_description(self):
        test_id = self.ab.create_test(
            video_id="vid001",
            titles=["A", "B"],
            description="Testing titles",
        )
        results = self.ab.get_test_results(test_id)
        assert results["description"] == "Testing titles"

    def test_create_test_with_duration(self):
        test_id = self.ab.create_test(
            video_id="vid001",
            titles=["A", "B"],
            test_duration_days=14,
        )
        results = self.ab.get_test_results(test_id)
        assert results["test_duration_days"] == 14

    def test_create_test_with_three_variants(self):
        test_id = self.ab.create_test(
            video_id="vid001",
            titles=["A", "B", "C"],
        )
        results = self.ab.get_test_results(test_id)
        assert results["variant_count"] == 3

    def test_create_test_minimum_two_titles(self):
        try:
            self.ab.create_test(video_id="vid001", titles=["Only one"])
            assert False, "Should raise ValueError"
        except ValueError:
            pass

    def test_test_starts_active(self):
        test_id = self.ab.create_test(
            video_id="vid001",
            titles=["A", "B"],
        )
        results = self.ab.get_test_results(test_id)
        assert results["status"] == "active"


class TestRecordImpression:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.ab = ABTestingManager(db_path=self._tmp.name)
        self.test_id = self.ab.create_test(
            video_id="vid001",
            titles=["Title A", "Title B"],
        )

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_record_impression(self):
        result = self.ab.record_impression(self.test_id, "Title A")
        assert result is True

    def test_record_click(self):
        self.ab.record_impression(self.test_id, "Title A", clicked=True)
        results = self.ab.get_test_results(self.test_id)
        variant_a = next(v for v in results["variants"] if v["title"] == "Title A")
        assert variant_a["clicks"] == 1
        assert variant_a["impressions"] == 1

    def test_record_multiple_impressions(self):
        for _ in range(5):
            self.ab.record_impression(self.test_id, "Title A")
        for _ in range(3):
            self.ab.record_impression(self.test_id, "Title A", clicked=True)
        results = self.ab.get_test_results(self.test_id)
        variant_a = next(v for v in results["variants"] if v["title"] == "Title A")
        assert variant_a["impressions"] == 8
        assert variant_a["clicks"] == 3

    def test_ctr_calculation(self):
        for _ in range(10):
            self.ab.record_impression(self.test_id, "Title A")
        for _ in range(3):
            self.ab.record_impression(self.test_id, "Title A", clicked=True)
        results = self.ab.get_test_results(self.test_id)
        variant_a = next(v for v in results["variants"] if v["title"] == "Title A")
        expected_ctr = 3 / 13 * 100
        assert abs(variant_a["ctr"] - expected_ctr) < 0.01

    def test_record_for_nonexistent_test(self):
        result = self.ab.record_impression("nonexistent", "Title")
        assert result is False

    def test_record_for_completed_test(self):
        self.ab.end_test(self.test_id)
        result = self.ab.record_impression(self.test_id, "Title A")
        assert result is False


class TestGetTestResults:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.ab = ABTestingManager(db_path=self._tmp.name)

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_get_existing_test(self):
        test_id = self.ab.create_test(
            video_id="vid001",
            titles=["A", "B"],
        )
        results = self.ab.get_test_results(test_id)
        assert results is not None
        assert results["test_id"] == test_id
        assert results["video_id"] == "vid001"

    def test_get_nonexistent_test(self):
        results = self.ab.get_test_results("nonexistent")
        assert results is None

    def test_results_include_variants(self):
        test_id = self.ab.create_test(
            video_id="vid001",
            titles=["A", "B", "C"],
        )
        results = self.ab.get_test_results(test_id)
        assert len(results["variants"]) == 3

    def test_variant_count(self):
        test_id = self.ab.create_test(
            video_id="vid001",
            titles=["A", "B"],
        )
        results = self.ab.get_test_results(test_id)
        assert results["variant_count"] == 2


class TestGetWinner:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.ab = ABTestingManager(db_path=self._tmp.name)

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_no_winner_with_insufficient_impressions(self):
        test_id = self.ab.create_test(
            video_id="vid001",
            titles=["A", "B"],
        )
        for _ in range(10):
            self.ab.record_impression(test_id, "A", clicked=True)
            self.ab.record_impression(test_id, "B")
        winner = self.ab.get_winner(test_id)
        assert winner is None

    def test_no_winner_without_significance(self):
        test_id = self.ab.create_test(
            video_id="vid001",
            titles=["A", "B"],
        )
        for _ in range(150):
            self.ab.record_impression(test_id, "A", clicked=True)
            self.ab.record_impression(test_id, "B", clicked=True)
        winner = self.ab.get_winner(test_id)
        assert winner is None

    def test_winner_with_high_ctr(self):
        test_id = self.ab.create_test(
            video_id="vid001",
            titles=["Winner", "Loser"],
        )
        for _ in range(200):
            self.ab.record_impression(test_id, "Winner", clicked=True)
        for _ in range(200):
            self.ab.record_impression(test_id, "Loser")
        winner = self.ab.get_winner(test_id)
        assert winner is not None
        assert winner["winner_title"] == "Winner"
        assert winner["confidence"] > 0.95

    def test_winner_result_structure(self):
        test_id = self.ab.create_test(
            video_id="vid001",
            titles=["A", "B"],
        )
        for _ in range(200):
            self.ab.record_impression(test_id, "A", clicked=True)
        for _ in range(200):
            self.ab.record_impression(test_id, "B")
        winner = self.ab.get_winner(test_id)
        assert "test_id" in winner
        assert "winner_title" in winner
        assert "winner_ctr" in winner
        assert "confidence" in winner
        assert "all_variants" in winner
        assert len(winner["all_variants"]) == 2

    def test_no_winner_for_completed_test(self):
        test_id = self.ab.create_test(
            video_id="vid001",
            titles=["A", "B"],
        )
        self.ab.end_test(test_id)
        winner = self.ab.get_winner(test_id)
        assert winner is None


class TestGetAllTests:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.ab = ABTestingManager(db_path=self._tmp.name)

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_empty_result(self):
        tests = self.ab.get_all_tests()
        assert tests == []

    def test_returns_all_tests(self):
        self.ab.create_test(video_id="v1", titles=["A", "B"])
        self.ab.create_test(video_id="v2", titles=["C", "D"])
        tests = self.ab.get_all_tests()
        assert len(tests) == 2

    def test_filter_by_active(self):
        t1 = self.ab.create_test(video_id="v1", titles=["A", "B"])
        t2 = self.ab.create_test(video_id="v2", titles=["C", "D"])
        self.ab.end_test(t2)
        active = self.ab.get_all_tests(status="active")
        assert len(active) == 1
        assert active[0]["test_id"] == t1

    def test_filter_by_completed(self):
        t1 = self.ab.create_test(video_id="v1", titles=["A", "B"])
        t2 = self.ab.create_test(video_id="v2", titles=["C", "D"])
        self.ab.end_test(t2)
        completed = self.ab.get_all_tests(status="completed")
        assert len(completed) == 1
        assert completed[0]["test_id"] == t2


class TestEndTest:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.ab = ABTestingManager(db_path=self._tmp.name)

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_end_active_test(self):
        test_id = self.ab.create_test(video_id="v1", titles=["A", "B"])
        result = self.ab.end_test(test_id)
        assert result is not None
        assert result["status"] == "completed"
        assert result["ended_at"] is not None

    def test_end_nonexistent_test(self):
        result = self.ab.end_test("nonexistent")
        assert result is None

    def test_end_already_completed_test(self):
        test_id = self.ab.create_test(video_id="v1", titles=["A", "B"])
        self.ab.end_test(test_id)
        result = self.ab.end_test(test_id)
        assert result is None


class TestSuggestTitles:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.ab = ABTestingManager(db_path=self._tmp.name)

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_suggest_returns_list(self):
        titles = self.ab.suggest_titles("Python Programming")
        assert isinstance(titles, list)

    def test_suggest_default_count(self):
        titles = self.ab.suggest_titles("Python Programming")
        assert len(titles) == 5

    def test_suggest_custom_count(self):
        titles = self.ab.suggest_titles("Python Programming", count=3)
        assert len(titles) == 3

    def test_suggest_no_duplicates(self):
        titles = self.ab.suggest_titles("Python Programming", count=5)
        assert len(titles) == len(set(titles))

    def test_suggest_includes_topic(self):
        titles = self.ab.suggest_titles("Machine Learning")
        for t in titles:
            assert "Machine Learning" in t

    def test_suggest_cleans_trailing_punctuation(self):
        titles_with = self.ab.suggest_titles("AI?")
        titles_without = self.ab.suggest_titles("AI")
        assert titles_with == titles_without

    def test_suggest_many_titles(self):
        titles = self.ab.suggest_titles("Topic", count=12)
        assert len(titles) == 12


class TestCalculateSignificance:
    def test_identical_variants(self):
        p = ABTestingManager._calculate_significance(
            {"impressions": 200, "clicks": 20},
            {"impressions": 200, "clicks": 20},
        )
        assert p == 1.0

    def test_highly_different_variants(self):
        p = ABTestingManager._calculate_significance(
            {"impressions": 500, "clicks": 100},
            {"impressions": 500, "clicks": 10},
        )
        assert p < 0.001

    def test_zero_impressions(self):
        p = ABTestingManager._calculate_significance(
            {"impressions": 0, "clicks": 0},
            {"impressions": 200, "clicks": 20},
        )
        assert p == 1.0

    def test_both_zero_impressions(self):
        p = ABTestingManager._calculate_significance(
            {"impressions": 0, "clicks": 0},
            {"impressions": 0, "clicks": 0},
        )
        assert p == 1.0

    def test_one_hundred_percent_ctr(self):
        p = ABTestingManager._calculate_significance(
            {"impressions": 200, "clicks": 200},
            {"impressions": 200, "clicks": 100},
        )
        assert p < 0.001

    def test_zero_percent_ctr(self):
        p = ABTestingManager._calculate_significance(
            {"impressions": 200, "clicks": 0},
            {"impressions": 200, "clicks": 50},
        )
        assert p < 0.001

    def test_normal_cdf_at_zero(self):
        cdf = ABTestingManager._normal_cdf(0.0)
        assert abs(cdf - 0.5) < 0.0001

    def test_normal_cdf_symmetry(self):
        cdf_pos = ABTestingManager._normal_cdf(1.96)
        cdf_neg = ABTestingManager._normal_cdf(-1.96)
        assert abs(cdf_pos + cdf_neg - 1.0) < 0.0001
