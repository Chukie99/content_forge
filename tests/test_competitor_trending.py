import json
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.competitor_engine import analyze_competitors
from core.trending_engine import analyze_trends, fetch_google_trends


class TestCompetitorParse:
    def test_parse_valid_json_response(self):
        from core.competitor_engine import analyze_competitors
        import core.competitor_engine as ce
        original = ce.chat_completion
        mock_data = {
            "competitors": [{"title": "Comp 1", "views": 1000}],
            "analysis": {"niche_gaps": "gap info"},
        }
        ce.chat_completion = lambda *a, **kw: (json.dumps(mock_data), "TestProvider", None)
        try:
            result, prov, err = analyze_competitors("test query")
            assert "competitors" in result
            assert len(result["competitors"]) == 1
            assert result["analysis"]["niche_gaps"] == "gap info"
        finally:
            ce.chat_completion = original

    def test_parse_json_in_code_block(self):
        import core.competitor_engine as ce
        original = ce.chat_completion
        mock_data = {"competitors": [], "analysis": {"trending_hooks": "hooks"}}
        raw = f"```json\n{json.dumps(mock_data)}\n```"
        ce.chat_completion = lambda *a, **kw: (raw, "Test", None)
        try:
            result, _, _ = analyze_competitors("q")
            assert result["analysis"]["trending_hooks"] == "hooks"
        finally:
            ce.chat_completion = original

    def test_parse_json_with_surrounding_text(self):
        import core.competitor_engine as ce
        original = ce.chat_completion
        mock_data = {"competitors": [{"title": "C1"}], "analysis": {}}
        raw = f"Hasil analisis:\n{json.dumps(mock_data)}\nSelesai."
        ce.chat_completion = lambda *a, **kw: (raw, "T", None)
        try:
            result, _, _ = analyze_competitors("q")
            assert len(result["competitors"]) == 1
        finally:
            ce.chat_completion = original

    def test_parse_invalid_json(self):
        import core.competitor_engine as ce
        original = ce.chat_completion
        ce.chat_completion = lambda *a, **kw: ("not json at all", "T", None)
        try:
            result, _, _ = analyze_competitors("q")
            assert result == {}
        finally:
            ce.chat_completion = original

    def test_parse_empty_response(self):
        import core.competitor_engine as ce
        original = ce.chat_completion
        ce.chat_completion = lambda *a, **kw: (None, "T", "error")
        try:
            result, _, err = analyze_competitors("q")
            assert result == {}
            assert err is not None
        finally:
            ce.chat_completion = original


class TestTrendingParse:
    def test_parse_valid_json(self):
        import core.trending_engine as te
        original = te.chat_completion
        mock_data = [{"title": "Trend 1", "source": "Google Trends", "viral_score": "A"}]
        te.chat_completion = lambda *a, **kw: (json.dumps(mock_data), "Test", None)
        try:
            result, _, _ = analyze_trends([{"title": "t", "source": "s"}])
            assert len(result) == 1
            assert result[0]["title"] == "Trend 1"
        finally:
            te.chat_completion = original

    def test_parse_json_in_code_block(self):
        import core.trending_engine as te
        original = te.chat_completion
        mock_data = [{"title": "T2"}]
        raw = f"```json\n{json.dumps(mock_data)}\n```"
        te.chat_completion = lambda *a, **kw: (raw, "T", None)
        try:
            result, _, _ = analyze_trends([{"title": "t"}])
            assert len(result) == 1
        finally:
            te.chat_completion = original

    def test_parse_invalid_json(self):
        import core.trending_engine as te
        original = te.chat_completion
        te.chat_completion = lambda *a, **kw: ("garbage", "T", None)
        try:
            result, _, _ = analyze_trends([{"title": "t"}])
            assert result == []
        finally:
            te.chat_completion = original

    def test_parse_with_surrounding_text(self):
        import core.trending_engine as te
        original = te.chat_completion
        mock_data = [{"title": "T3", "source": "YouTube"}]
        raw = f"Berikut ide kontennya:\n{json.dumps(mock_data)}\nSemoga bermanfaat!"
        te.chat_completion = lambda *a, **kw: (raw, "T", None)
        try:
            result, _, _ = analyze_trends([{"title": "t"}])
            assert len(result) == 1
            assert result[0]["title"] == "T3"
        finally:
            te.chat_completion = original

    def test_empty_trends(self):
        result, _, err = analyze_trends([])
        assert result == []
        assert err is not None

    def test_default_fields(self):
        import core.trending_engine as te
        original = te.chat_completion
        mock_data = [{"title": "Minimal"}]
        te.chat_completion = lambda *a, **kw: (json.dumps(mock_data), "T", None)
        try:
            result, _, _ = analyze_trends([{"title": "t"}])
            assert result[0]["viral_score"] == "B"
            assert result[0]["source"] == "AI Suggestion"
        finally:
            te.chat_completion = original
