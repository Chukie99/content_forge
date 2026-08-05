import json
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.timeline_engine import _parse_timeline


class TestParseTimeline:
    def test_clean_json_array(self):
        data = [{
            "segment": "First segment text",
            "duration_sec": 15,
            "footage_description": "Show a cat",
            "keywords_en": ["cat", "funny"],
            "keywords_id": ["kucing", "lucu"],
            "footage_type": "stock footage",
        }]
        result = _parse_timeline(json.dumps(data))
        assert len(result) == 1
        assert result[0]["segment"] == "First segment text"
        assert result[0]["duration_sec"] == 15
        assert result[0]["footage_type_label"] == "🎬 Stock"

    def test_json_in_code_block(self):
        data = [{"segment": "Segmen 1", "duration_sec": 10}]
        raw = f"```json\n{json.dumps(data)}\n```"
        result = _parse_timeline(raw)
        assert len(result) == 1

    def test_json_with_surrounding_text(self):
        data = [{"segment": "Segmen Extra", "duration_sec": 12}]
        raw = f"Hasil timeline:\n{json.dumps(data)}\nSelesai."
        result = _parse_timeline(raw)
        assert len(result) == 1

    def test_invalid_json(self):
        result = _parse_timeline("bukan json")
        assert result == []

    def test_empty_string(self):
        result = _parse_timeline("")
        assert result == []

    def test_non_list(self):
        result = _parse_timeline(json.dumps({"segment": "solo"}))
        assert result == []

    def test_missing_segment_key(self):
        data = [{"duration_sec": 10, "footage_description": "desc"}]
        result = _parse_timeline(json.dumps(data))
        assert len(result) == 0

    def test_default_values(self):
        data = [{"segment": "Minimal"}]
        result = _parse_timeline(json.dumps(data))
        assert len(result) == 1
        assert result[0]["duration_sec"] == 10
        assert result[0]["footage_description"] == ""
        assert result[0]["keywords_en"] == []
        assert result[0]["footage_type_label"] == "🎬 Stock"

    def test_footage_type_labels(self):
        from ui.components.icons import Icons
        type_map = {
            "stock footage": f"{Icons.FILM} Stock",
            "b-roll": f"{Icons.VIDEO} B-Roll",
            "text overlay": f"{Icons.FILE_TEXT} Text",
            "animation": f"{Icons.STAR} Anim",
            "screenshot": f"{Icons.LOCK} Screen",
            "real footage": f"{Icons.IMAGE} Real",
        }
        for ftype, label in type_map.items():
            data = [{"segment": "Test", "footage_type": ftype}]
            result = _parse_timeline(json.dumps(data))
            assert result[0]["footage_type_label"] == label

    def test_non_list_keywords(self):
        data = [{"segment": "Test", "keywords_en": "not a list", "keywords_id": "not a list"}]
        result = _parse_timeline(json.dumps(data))
        assert result[0]["keywords_en"] == []
        assert result[0]["keywords_id"] == []

    def test_multiple_segments(self):
        data = [{"segment": f"Segmen {i}"} for i in range(4)]
        result = _parse_timeline(json.dumps(data))
        assert len(result) == 4

    def test_list_with_invalid_items(self):
        data = [{"segment": "Valid"}, "string", 123, None]
        result = _parse_timeline(json.dumps(data))
        assert len(result) == 1
