import json
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.seo_engine import _parse_seo_response


class TestParseSeoResponse:
    def test_clean_json(self):
        data = {
            "titles": ["Title 1", "Title 2"],
            "description": "Deskripsi SEO",
            "keywords": ["keyword1", "keyword2"],
            "hashtags": ["tag1", "tag2"],
        }
        result = _parse_seo_response(json.dumps(data))
        assert result is not None
        assert len(result["titles"]) == 2
        assert result["description"] == "Deskripsi SEO"

    def test_json_in_code_block(self):
        data = {
            "titles": ["T1"],
            "description": "Desc",
            "keywords": ["k1"],
            "hashtags": ["h1"],
        }
        raw = f"```json\n{json.dumps(data)}\n```"
        result = _parse_seo_response(raw)
        assert result is not None
        assert result["titles"] == ["T1"]

    def test_json_with_surrounding_text(self):
        data = {
            "titles": ["Title"],
            "description": "Deskripsi",
            "keywords": ["kw"],
            "hashtags": ["ht"],
        }
        raw = f"Berikut SEO-nya:\n{json.dumps(data)}\nSelesai."
        result = _parse_seo_response(raw)
        assert result is not None

    def test_invalid_json(self):
        result = _parse_seo_response("bukan json")
        assert result is None

    def test_empty_string(self):
        result = _parse_seo_response("")
        assert result is None

    def test_missing_required_field(self):
        data = {"titles": ["T1"], "description": "D"}
        result = _parse_seo_response(json.dumps(data))
        assert result is None

    def test_empty_titles_list(self):
        data = {
            "titles": [],
            "description": "D",
            "keywords": ["k"],
            "hashtags": ["h"],
        }
        result = _parse_seo_response(json.dumps(data))
        assert result is None

    def test_empty_description(self):
        data = {
            "titles": ["T"],
            "description": "",
            "keywords": ["k"],
            "hashtags": ["h"],
        }
        result = _parse_seo_response(json.dumps(data))
        assert result is None

    def test_keywords_lowercased(self):
        data = {
            "titles": ["T"],
            "description": "D",
            "keywords": ["KEYWORD1", "KeyWord2"],
            "hashtags": ["TAG1"],
        }
        result = _parse_seo_response(json.dumps(data))
        assert result["keywords"] == ["keyword1", "keyword2"]

    def test_hashtags_stripped_hash(self):
        data = {
            "titles": ["T"],
            "description": "D",
            "keywords": ["k"],
            "hashtags": ["#tag1", "#tag2"],
        }
        result = _parse_seo_response(json.dumps(data))
        assert result["hashtags"] == ["tag1", "tag2"]

    def test_titles_truncated_to_5(self):
        data = {
            "titles": [f"Title {i}" for i in range(10)],
            "description": "D",
            "keywords": ["k"],
            "hashtags": ["h"],
        }
        result = _parse_seo_response(json.dumps(data))
        assert len(result["titles"]) == 5

    def test_non_dict_json(self):
        result = _parse_seo_response(json.dumps(["not", "a", "dict"]))
        assert result is None

    def test_non_list_keywords(self):
        data = {
            "titles": ["T"],
            "description": "D",
            "keywords": "single keyword",
            "hashtags": ["h"],
        }
        result = _parse_seo_response(json.dumps(data))
        assert result is not None
        assert result["keywords"] == []
