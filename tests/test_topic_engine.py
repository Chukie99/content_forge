import json
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.topic_engine import _parse_topics


class TestParseTopics:
    def test_clean_json_array(self):
        raw = json.dumps([{"title": "Topik 1", "summary": "Ringkasan", "reason": "Alasan", "viral_score": "S+", "emotion_trigger": "Kuriositas Ekstrem", "angle": "Sarcastic/Lucu"}])
        result = _parse_topics(raw)
        assert len(result) == 1
        assert result[0]["title"] == "Topik 1"
        assert result[0]["viral_score"] == "S+"

    def test_json_in_code_block(self):
        data = [{"title": "Topik Code Block", "summary": "RB", "reason": "R"}]
        raw = f"```json\n{json.dumps(data)}\n```"
        result = _parse_topics(raw)
        assert len(result) == 1
        assert result[0]["title"] == "Topik Code Block"

    def test_json_with_surrounding_text(self):
        data = [{"title": "Topik Extra", "summary": "S", "reason": "R", "viral_score": "A"}]
        raw = f"Berikut adalah hasilnya:\n{json.dumps(data)}\nSemoga membantu!"
        result = _parse_topics(raw)
        assert len(result) == 1
        assert result[0]["title"] == "Topik Extra"

    def test_invalid_json(self):
        raw = "ini bukan JSON sama sekali"
        result = _parse_topics(raw)
        assert result == []

    def test_empty_string(self):
        result = _parse_topics("")
        assert result == []

    def test_non_list_json(self):
        raw = json.dumps({"title": "bukan array"})
        result = _parse_topics(raw)
        assert result == []

    def test_list_with_invalid_items(self):
        data = [{"title": "Valid"}, "string", 123, None, {"no_title": "skip"}]
        raw = json.dumps(data)
        result = _parse_topics(raw)
        assert len(result) == 1
        assert result[0]["title"] == "Valid"

    def test_missing_optional_fields(self):
        data = [{"title": "Minimal"}]
        raw = json.dumps(data)
        result = _parse_topics(raw)
        assert len(result) == 1
        assert result[0]["summary"] == ""
        assert result[0]["reason"] == ""
        assert result[0]["viral_score"] == "C"

    def test_invalid_viral_score(self):
        data = [{"title": "Test", "viral_score": "X"}]
        raw = json.dumps(data)
        result = _parse_topics(raw)
        assert result[0]["viral_score"] == "C"

    def test_valid_viral_scores(self):
        for score in ["S+", "S", "A", "B", "C"]:
            data = [{"title": f"Test {score}", "viral_score": score}]
            raw = json.dumps(data)
            result = _parse_topics(raw)
            assert result[0]["viral_score"] == score

    def test_viral_reason_alias(self):
        data = [{"title": "Alias", "viral_reason": "alasan viral"}]
        raw = json.dumps(data)
        result = _parse_topics(raw)
        assert len(result) == 1
        assert result[0]["title"] == "Alias"

    def test_multiple_topics(self):
        data = [{"title": f"Topik {i}"} for i in range(5)]
        raw = json.dumps(data)
        result = _parse_topics(raw)
        assert len(result) == 5
