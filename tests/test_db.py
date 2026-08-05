import sys
import os
import tempfile
import sqlite3

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import core.db as db
from core.db import (
    init_db,
    get_connection,
    get_setting,
    set_setting,
    delete_setting,
    get_recent_topics,
    save_topic,
    mark_topic_used,
    save_script,
    get_script_versions,
    save_session,
    update_session,
    get_sessions,
    get_session,
    delete_session,
    get_all_topics_with_scripts,
    get_niche_templates,
    get_niche_template,
    save_niche_template,
    update_niche_template,
    delete_niche_template,
    seed_default_niche_template,
)


class TestDatabaseInit:
    def setup_method(self):
        self._orig_db = db.DB_PATH
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        db.DB_PATH = self._tmp.name
        self._tmp.close()
        init_db()

    def teardown_method(self):
        db.DB_PATH = self._orig_db
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_init_db_creates_tables(self):
        conn = get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = {row[0] for row in cursor.fetchall()}
            assert "topics" in tables
            assert "scripts" in tables
            assert "sessions" in tables
            assert "settings" in tables
            assert "niche_templates" in tables
        finally:
            conn.close()

    def test_init_db_idempotent(self):
        init_db()
        init_db()
        conn = get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = {row[0] for row in cursor.fetchall()}
            assert "topics" in tables
        finally:
            conn.close()


class TestSettings:
    def setup_method(self):
        self._orig_db = db.DB_PATH
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        db.DB_PATH = self._tmp.name
        self._tmp.close()
        init_db()

    def teardown_method(self):
        db.DB_PATH = self._orig_db
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_set_and_get_setting(self):
        set_setting("test_key", "test_value")
        result = get_setting("test_key")
        assert result == "test_value"

    def test_get_nonexistent_setting(self):
        result = get_setting("nonexistent")
        assert result is None

    def test_overwrite_setting(self):
        set_setting("key", "value1")
        set_setting("key", "value2")
        assert get_setting("key") == "value2"

    def test_delete_setting(self):
        set_setting("to_delete", "data")
        delete_setting("to_delete")
        assert get_setting("to_delete") is None

    def test_delete_nonexistent_setting(self):
        delete_setting("ghost")
        assert get_setting("ghost") is None


class TestTopics:
    def setup_method(self):
        self._orig_db = db.DB_PATH
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        db.DB_PATH = self._tmp.name
        self._tmp.close()
        init_db()

    def teardown_method(self):
        db.DB_PATH = self._orig_db
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def _make_topic(self, **overrides):
        topic = {
            "title": "Test Topic",
            "summary": "Summary",
            "reason": "Reason",
            "viral_score": "A",
            "category": "tech",
            "language": "id",
            "is_used": 0,
            "emotion_trigger": "Kuriositas",
            "angle": "Ilmiah",
            "viral_reason": "Karena menarik",
        }
        topic.update(overrides)
        return topic

    def test_save_topic(self):
        topic_id = save_topic(self._make_topic())
        assert topic_id > 0

    def test_save_multiple_topics(self):
        id1 = save_topic(self._make_topic(title="Topic 1"))
        id2 = save_topic(self._make_topic(title="Topic 2"))
        assert id1 != id2

    def test_get_recent_topics(self):
        save_topic(self._make_topic(title="Recent 1"))
        save_topic(self._make_topic(title="Recent 2"))
        topics = get_recent_topics(30)
        assert len(topics) >= 2

    def test_get_recent_topics_with_used(self):
        tid = save_topic(self._make_topic())
        mark_topic_used(tid)
        topics = get_recent_topics(0)
        used_topics = [t for t in topics if t["id"] == tid]
        assert len(used_topics) == 1
        assert used_topics[0]["is_used"] == 1

    def test_mark_topic_used(self):
        tid = save_topic(self._make_topic())
        mark_topic_used(tid)
        topics = get_recent_topics(30)
        topic = next(t for t in topics if t["id"] == tid)
        assert topic["is_used"] == 1


class TestScripts:
    def setup_method(self):
        self._orig_db = db.DB_PATH
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        db.DB_PATH = self._tmp.name
        self._tmp.close()
        init_db()

    def teardown_method(self):
        db.DB_PATH = self._orig_db
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def _make_script(self, topic_id, version=1):
        return {
            "topic_id": topic_id,
            "style": "Misteri",
            "content": "Ini adalah naskah test.",
            "char_count": 25,
            "version": version,
        }

    def test_save_script(self):
        tid = save_topic({
            "title": "T", "summary": "", "reason": "", "viral_score": "B",
            "category": "", "language": "id", "is_used": 0,
            "emotion_trigger": "", "angle": "", "viral_reason": "",
        })
        sid = save_script(self._make_script(tid))
        assert sid > 0

    def test_get_script_versions(self):
        tid = save_topic({
            "title": "T", "summary": "", "reason": "", "viral_score": "B",
            "category": "", "language": "id", "is_used": 0,
            "emotion_trigger": "", "angle": "", "viral_reason": "",
        })
        save_script(self._make_script(tid, version=1))
        save_script(self._make_script(tid, version=2))
        versions = get_script_versions(tid)
        assert len(versions) == 2
        assert versions[0]["version"] == 2


class TestSessions:
    def setup_method(self):
        self._orig_db = db.DB_PATH
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        db.DB_PATH = self._tmp.name
        self._tmp.close()
        init_db()

    def teardown_method(self):
        db.DB_PATH = self._orig_db
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_save_session(self):
        sid = save_session({
            "name": "Test Session",
            "topic_id": None,
            "script_id": None,
            "seo_json": "{}",
            "timeline_json": "[]",
            "keywords_json": "{}",
        })
        assert sid > 0

    def test_get_session(self):
        sid = save_session({
            "name": "Get Me",
            "topic_id": None,
            "script_id": None,
            "seo_json": "{}",
            "timeline_json": "[]",
            "keywords_json": "{}",
        })
        session = get_session(sid)
        assert session is not None
        assert session["name"] == "Get Me"

    def test_get_nonexistent_session(self):
        session = get_session(99999)
        assert session is None

    def test_get_sessions_list(self):
        save_session({
            "name": "S1", "topic_id": None, "script_id": None,
            "seo_json": "{}", "timeline_json": "[]", "keywords_json": "{}",
        })
        save_session({
            "name": "S2", "topic_id": None, "script_id": None,
            "seo_json": "{}", "timeline_json": "[]", "keywords_json": "{}",
        })
        sessions = get_sessions()
        assert len(sessions) == 2

    def test_update_session(self):
        sid = save_session({
            "name": "Before", "topic_id": None, "script_id": None,
            "seo_json": "{}", "timeline_json": "[]", "keywords_json": "{}",
        })
        update_session(sid, {"name": "After"})
        session = get_session(sid)
        assert session["name"] == "After"

    def test_update_session_ignores_invalid_keys(self):
        sid = save_session({
            "name": "Original", "topic_id": None, "script_id": None,
            "seo_json": "{}", "timeline_json": "[]", "keywords_json": "{}",
        })
        update_session(sid, {"name": "Valid", "hacker_field": "inject"})
        session = get_session(sid)
        assert session["name"] == "Valid"

    def test_delete_session(self):
        sid = save_session({
            "name": "Delete Me", "topic_id": None, "script_id": None,
            "seo_json": "{}", "timeline_json": "[]", "keywords_json": "{}",
        })
        delete_session(sid)
        assert get_session(sid) is None


class TestNicheTemplates:
    def setup_method(self):
        self._orig_db = db.DB_PATH
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        db.DB_PATH = self._tmp.name
        self._tmp.close()
        init_db()

    def teardown_method(self):
        db.DB_PATH = self._orig_db
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_save_and_get_template(self):
        tid = save_niche_template({
            "name": "Test Niche",
            "clusters_json": "[]",
            "emotion_triggers_json": "[]",
            "description": "Desc",
            "hook_style": "Hook",
            "is_default": 0,
        })
        assert tid > 0
        template = get_niche_template(tid)
        assert template is not None
        assert template["name"] == "Test Niche"

    def test_get_nonexistent_template(self):
        assert get_niche_template(99999) is None

    def test_get_niche_templates_list(self):
        save_niche_template({
            "name": "A", "clusters_json": "[]", "emotion_triggers_json": "[]",
            "description": "", "hook_style": "", "is_default": 0,
        })
        save_niche_template({
            "name": "B", "clusters_json": "[]", "emotion_triggers_json": "[]",
            "description": "", "hook_style": "", "is_default": 1,
        })
        templates = get_niche_templates()
        assert len(templates) == 2
        assert templates[0]["is_default"] == 1

    def test_update_template(self):
        tid = save_niche_template({
            "name": "Old", "clusters_json": "[]", "emotion_triggers_json": "[]",
            "description": "", "hook_style": "", "is_default": 0,
        })
        update_niche_template(tid, {"name": "New"})
        template = get_niche_template(tid)
        assert template["name"] == "New"

    def test_delete_template(self):
        tid = save_niche_template({
            "name": "Delete", "clusters_json": "[]", "emotion_triggers_json": "[]",
            "description": "", "hook_style": "", "is_default": 0,
        })
        delete_niche_template(tid)
        assert get_niche_template(tid) is None

    def test_seed_default_niche_template(self):
        seed_default_niche_template()
        templates = get_niche_templates()
        assert len(templates) == 1
        assert templates[0]["is_default"] == 1

    def test_seed_does_not_duplicate(self):
        seed_default_niche_template()
        seed_default_niche_template()
        templates = get_niche_templates()
        assert len(templates) == 1


class TestGetAllTopicsWithScripts:
    def setup_method(self):
        self._orig_db = db.DB_PATH
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        db.DB_PATH = self._tmp.name
        self._tmp.close()
        init_db()

    def teardown_method(self):
        db.DB_PATH = self._orig_db
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_empty(self):
        result = get_all_topics_with_scripts()
        assert result == []

    def test_with_script(self):
        tid = save_topic({
            "title": "With Script", "summary": "", "reason": "",
            "viral_score": "A", "category": "", "language": "id",
            "is_used": 0, "emotion_trigger": "", "angle": "", "viral_reason": "",
        })
        save_script({
            "topic_id": tid, "style": "Bersahabat",
            "content": "Script content", "char_count": 14, "version": 1,
        })
        result = get_all_topics_with_scripts()
        assert len(result) == 1
        assert result[0]["script_content"] == "Script content"

    def test_without_script(self):
        save_topic({
            "title": "No Script", "summary": "", "reason": "",
            "viral_score": "C", "category": "", "language": "id",
            "is_used": 0, "emotion_trigger": "", "angle": "", "viral_reason": "",
        })
        result = get_all_topics_with_scripts()
        assert len(result) == 1
        assert result[0]["script_content"] is None
