import sys
import os
import tempfile
import sqlite3

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.script_templates import ScriptTemplate, ScriptTemplateManager


class TestScriptTemplate:
    def test_dataclass_creation(self):
        t = ScriptTemplate(
            name="Test",
            description="Desc",
            style_instructions="Instruksi",
        )
        assert t.name == "Test"
        assert t.hook_patterns == []
        assert t.cta_patterns == []
        assert t.tone == "neutral"
        assert t.target_duration == "both"
        assert t.niche == "general"
        assert t.is_builtin is False
        assert t.created_at is None

    def test_dataclass_with_lists(self):
        t = ScriptTemplate(
            name="T",
            description="D",
            style_instructions="I",
            hook_patterns=["h1", "h2"],
            cta_patterns=["c1"],
        )
        assert t.hook_patterns == ["h1", "h2"]
        assert t.cta_patterns == ["c1"]


class TestBuiltinTemplates:
    def setup_method(self):
        self.manager = ScriptTemplateManager()

    def test_has_five_builtin_templates(self):
        templates = self.manager.get_templates()
        builtins = [t for t in templates if t.is_builtin]
        assert len(builtins) == 5

    def test_builtin_names(self):
        names = {t.name for t in self.manager.get_templates() if t.is_builtin}
        assert names == {"Misteri", "Bersahabat", "Dramatis", "Edukatif", "Tutorial"}

    def test_get_template_by_name(self):
        t = self.manager.get_template("Misteri")
        assert t is not None
        assert t.name == "Misteri"
        assert t.is_builtin is True

    def test_get_nonexistent_template(self):
        assert self.manager.get_template("DoesNotExist") is None

    def test_all_builtins_have_instructions(self):
        for t in self.manager.get_templates():
            if t.is_builtin:
                assert t.style_instructions, f"{t.name} missing instructions"
                assert len(t.hook_patterns) > 0, f"{t.name} missing hooks"
                assert len(t.cta_patterns) > 0, f"{t.name} missing CTAs"


class TestFiltering:
    def setup_method(self):
        self.manager = ScriptTemplateManager()

    def test_filter_by_niche(self):
        edu = self.manager.get_templates(niche="education")
        assert all(t.niche == "education" for t in edu)
        assert len(edu) >= 1

    def test_filter_by_duration_short(self):
        shorts = self.manager.get_templates(duration="short")
        assert all(t.target_duration in ("short", "both") for t in shorts)

    def test_filter_by_duration_long(self):
        longs = self.manager.get_templates(duration="long")
        assert all(t.target_duration in ("long", "both") for t in longs)

    def test_filter_no_match(self):
        result = self.manager.get_templates(niche="nonexistent")
        assert result == []


class TestGetStylePrompt:
    def setup_method(self):
        self.manager = ScriptTemplateManager()

    def test_prompt_includes_style(self):
        prompt = self.manager.get_style_prompt("Misteri", topic="Python")
        assert "Misteri" in prompt
        assert "Python" in prompt
        assert "Instruksi gaya" in prompt

    def test_prompt_includes_hook(self):
        prompt = self.manager.get_style_prompt("Misteri", topic="X")
        assert "Pernahkah kamu bertanya-tanya" in prompt

    def test_prompt_includes_cta(self):
        prompt = self.manager.get_style_prompt("Misteri", topic="X")
        assert "Subscribe" in prompt

    def test_prompt_with_script(self):
        prompt = self.manager.get_style_prompt("Misteri", topic="X", script="Existing script")
        assert "Existing script" in prompt
        assert "Tingkatkan naskah" in prompt

    def test_prompt_unknown_template(self):
        prompt = self.manager.get_style_prompt("FakeTemplate", topic="X")
        assert prompt == ""


class TestSaveAndDeleteTemplate:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.manager = ScriptTemplateManager(db_path=self._tmp.name)

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_save_custom_template(self):
        t = ScriptTemplate(
            name="CustomTest",
            description="Test",
            style_instructions="Do stuff",
            hook_patterns=["Hey"],
            cta_patterns=["Bye"],
            tone="fun",
            target_duration="short",
            niche="tech",
        )
        result = self.manager.save_template(t, db_path=self._tmp.name)
        assert result is True
        loaded = self.manager.get_template("CustomTest")
        assert loaded is not None
        assert loaded.tone == "fun"
        assert loaded.hook_patterns == ["Hey"]
        assert loaded.is_builtin is False

    def test_save_persists_to_db(self):
        t = ScriptTemplate(
            name="PersistTest",
            description="P",
            style_instructions="I",
        )
        self.manager.save_template(t, db_path=self._tmp.name)
        conn = sqlite3.connect(self._tmp.name)
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM script_templates WHERE name = ?", ("PersistTest",)).fetchone()
        conn.close()
        assert row is not None
        assert row["style_instructions"] == "I"

    def test_delete_custom_template(self):
        t = ScriptTemplate(
            name="ToDelete",
            description="D",
            style_instructions="I",
        )
        self.manager.save_template(t, db_path=self._tmp.name)
        result = self.manager.delete_template("ToDelete", db_path=self._tmp.name)
        assert result is True
        assert self.manager.get_template("ToDelete") is None

    def test_delete_builtin_returns_false(self):
        result = self.manager.delete_template("Misteri", db_path=self._tmp.name)
        assert result is False
        assert self.manager.get_template("Misteri") is not None

    def test_delete_nonexistent_returns_false(self):
        result = self.manager.delete_template("Ghost", db_path=self._tmp.name)
        assert result is False

    def test_overwrite_template(self):
        t1 = ScriptTemplate(name="Overwrite", description="v1", style_instructions="old")
        t2 = ScriptTemplate(name="Overwrite", description="v2", style_instructions="new")
        self.manager.save_template(t1, db_path=self._tmp.name)
        self.manager.save_template(t2, db_path=self._tmp.name)
        loaded = self.manager.get_template("Overwrite")
        assert loaded.style_instructions == "new"
