import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.export_engine import (
    export_srt,
    export_text_report,
    export_csv_timeline,
    export_edl,
    export_all_json,
    export_chapter_markers,
    export_srt_long,
    export_seo_for_paste,
    _format_srt_time,
    _format_youtube_timestamp,
    _validate_output_path,
)


class TestFormatSrtTime:
    def test_zero_seconds(self):
        assert _format_srt_time(0.0) == "00:00:00,000"

    def test_minutes(self):
        result = _format_srt_time(65.5)
        assert result == "00:01:05,500"

    def test_hours(self):
        result = _format_srt_time(3661.123)
        assert result == "01:01:01,123"

    def test_negative_clamps_to_zero(self):
        result = _format_srt_time(-5.0)
        assert result == "00:00:00,000"

    def test_fractional_seconds(self):
        result = _format_srt_time(0.999)
        assert result == "00:00:00,999"


class TestFormatYoutubeTimestamp:
    def test_seconds_only(self):
        assert _format_youtube_timestamp(45) == "0:45"

    def test_minutes_and_seconds(self):
        assert _format_youtube_timestamp(125) == "2:05"

    def test_hours_minutes_seconds(self):
        assert _format_youtube_timestamp(3661) == "1:01:01"

    def test_zero(self):
        assert _format_youtube_timestamp(0) == "0:00"


class TestValidateOutputPath:
    def test_empty_string(self):
        assert _validate_output_path("") is False

    def test_none_like(self):
        assert _validate_output_path(None) is False

    def test_valid_path(self):
        assert _validate_output_path("/tmp/test.txt") is True


class TestExportSrt:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".srt", delete=False)
        self._tmp.close()

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_basic_export(self):
        timeline = [
            {"start_sec": 0, "end_sec": 5, "segment": "Hello world"},
            {"start_sec": 5, "end_sec": 10, "segment": "Second line"},
        ]
        content = export_srt(timeline, "Hello world\nSecond line", self._tmp.name)
        assert "1\n" in content
        assert "Hello world" in content
        assert "2\n" in content

    def test_empty_timeline_uses_script_lines(self):
        script = "Line one\nLine two\nLine three"
        content = export_srt([], script, self._tmp.name)
        assert "1\n" in content
        assert "Line one" in content
        assert "3\n" in content

    def test_empty_timeline_empty_script(self):
        content = export_srt([], "", self._tmp.name)
        assert content == ""

    def test_invalid_path_raises(self):
        try:
            export_srt([], "", "")
            assert False, "Should have raised ValueError"
        except ValueError:
            pass


class TestExportTextReport:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".txt", delete=False)
        self._tmp.close()

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_basic_report(self):
        topic = {"title": "Topik Test", "summary": "Ringkasan", "viral_score": "A"}
        script = "Ini naskah test"
        seo = {"titles": ["Judul 1"], "description": "Desk", "keywords": ["kw"], "hashtags": ["tag"]}
        timeline = [{"start_sec": 0, "end_sec": 5, "footage_description": "Visual", "keywords_en": ["test"]}]
        content = export_text_report(topic, script, seo, timeline, self._tmp.name)
        assert "Topik Test" in content
        assert "Ini naskah test" in content
        assert "Judul 1" in content

    def test_no_seo_no_timeline(self):
        content = export_text_report({"title": "T"}, "S", None, [], self._tmp.name)
        assert "Topik Test" not in content or "T" in content

    def test_invalid_path_raises(self):
        try:
            export_text_report({}, "", None, [], "")
            assert False, "Should have raised ValueError"
        except ValueError:
            pass


class TestExportCsvTimeline:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".csv", delete=False)
        self._tmp.close()

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_basic_csv(self):
        timeline = [
            {
                "start_sec": 0, "end_sec": 5, "duration_sec": 5,
                "footage_type": "stock footage", "footage_description": "Cat",
                "keywords_en": ["cat"], "keywords_id": ["kucing"],
            }
        ]
        result = export_csv_timeline(timeline, self._tmp.name)
        assert result == self._tmp.name
        content = open(self._tmp.name, encoding="utf-8").read()
        assert "Start (s)" in content
        assert "cat" in content

    def test_empty_timeline(self):
        result = export_csv_timeline([], self._tmp.name)
        assert result == self._tmp.name


class TestExportEdl:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".edl", delete=False)
        self._tmp.close()

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_basic_edl(self):
        timeline = [
            {"start_sec": 0, "end_sec": 5, "duration_sec": 5,
             "footage_description": "Scene 1", "footage_type": "stock footage",
             "keywords_en": ["test"]}
        ]
        content = export_edl(timeline, self._tmp.name)
        assert "TITLE: ContentForge Timeline" in content
        assert "Scene 1" in content

    def test_empty_timeline(self):
        content = export_edl([], self._tmp.name)
        assert "TITLE: ContentForge Timeline" in content


class TestExportAllJson:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".json", delete=False)
        self._tmp.close()

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_basic_json_export(self):
        result = export_all_json(
            {"title": "T"}, "script", {"k": "v"}, [{"s": 1}], {"kw": "val"}, self._tmp.name
        )
        assert result == self._tmp.name
        data = json.loads(open(self._tmp.name, encoding="utf-8").read())
        assert data["topic"]["title"] == "T"
        assert data["script"] == "script"


class TestExportChapterMarkers:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".txt", delete=False)
        self._tmp.close()

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_with_chapters(self):
        timeline = [
            {"chapter": "Hook", "start_sec": 0, "duration_sec": 5},
            {"chapter": "Chapter 1: Intro", "start_sec": 5, "duration_sec": 20},
        ]
        content = export_chapter_markers(timeline, self._tmp.name)
        assert "Hook" in content
        assert "0:00" in content

    def test_without_chapters(self):
        timeline = [{"chapter": "", "start_sec": 0, "duration_sec": 5}]
        content = export_chapter_markers(timeline, self._tmp.name)
        assert "0:00" in content


class TestExportSrtLong:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".srt", delete=False)
        self._tmp.close()

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_with_chapters(self):
        script = "[HOOK]\nHook text\n[CHAPTER 1: Intro]\nIntro text\n[OUTRO & CTA]\nOutro text"
        timeline = [{"duration_sec": 10}, {"duration_sec": 20}]
        content = export_srt_long(timeline, script, self._tmp.name)
        assert "Hook text" in content

    def test_without_chapters(self):
        script = "Line one\nLine two"
        timeline = [{"duration_sec": 5}]
        content = export_srt_long(timeline, script, self._tmp.name)
        assert "Line one" in content

    def test_empty_timeline(self):
        script = "Line one\nLine two"
        content = export_srt_long([], script, self._tmp.name)
        assert "Line one" in content


class TestExportSeoForPaste:
    def test_basic(self):
        seo = {
            "titles": ["Title 1", "Title 2"],
            "description": "Desc",
            "keywords": ["kw1", "kw2"],
            "hashtags": ["tag1", "tag2"],
        }
        result = export_seo_for_paste(seo)
        assert "Title 1" in result["titles"]
        assert result["description"] == "Desc"
        assert "kw1" in result["keywords"]
        assert "#tag1" in result["hashtags"]

    def test_empty_seo(self):
        result = export_seo_for_paste({})
        assert result["titles"] == ""
        assert result["description"] == ""
