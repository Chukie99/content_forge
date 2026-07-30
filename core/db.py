import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "content_forge.db"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), timeout=10)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db() -> None:
    conn = get_connection()
    try:
        cursor = conn.cursor()

        cursor.executescript("""
            CREATE TABLE IF NOT EXISTS topics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                summary TEXT DEFAULT '',
                reason TEXT DEFAULT '',
                viral_score TEXT DEFAULT 'C',
                category TEXT DEFAULT '',
                language TEXT DEFAULT 'id',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_used BOOLEAN DEFAULT 0,
                emotion_trigger TEXT DEFAULT '',
                angle TEXT DEFAULT '',
                viral_reason TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS scripts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                topic_id INTEGER NOT NULL,
                style TEXT DEFAULT '',
                content TEXT DEFAULT '',
                char_count INTEGER DEFAULT 0,
                version INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT DEFAULT '',
                topic_id INTEGER,
                script_id INTEGER,
                seo_json TEXT DEFAULT '{}',
                timeline_json TEXT DEFAULT '[]',
                keywords_json TEXT DEFAULT '{}',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE SET NULL,
                FOREIGN KEY (script_id) REFERENCES scripts(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS niche_templates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                clusters_json TEXT DEFAULT '[]',
                emotion_triggers_json TEXT DEFAULT '[]',
                description TEXT DEFAULT '',
                hook_style TEXT DEFAULT '',
                is_default BOOLEAN DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        cols = {row[1] for row in cursor.execute("PRAGMA table_info(topics)").fetchall()}
        valid_columns = {
            "emotion_trigger": "TEXT DEFAULT ''",
            "angle": "TEXT DEFAULT ''",
            "viral_reason": "TEXT DEFAULT ''",
        }
        for col, col_def in valid_columns.items():
            if col not in cols:
                cursor.execute(f"ALTER TABLE topics ADD COLUMN {col} {col_def}")

        script_cols = {row[1] for row in cursor.execute("PRAGMA table_info(scripts)").fetchall()}
        if "version" not in script_cols:
            cursor.execute("ALTER TABLE scripts ADD COLUMN version INTEGER DEFAULT 1")

        conn.commit()
    finally:
        conn.close()


def get_setting(key: str) -> str | None:
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT value FROM settings WHERE key = ?", (key,))
        row = cursor.fetchone()
        return row[0] if row else None
    finally:
        conn.close()


def set_setting(key: str, value: str) -> None:
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
            (key, value),
        )
        conn.commit()
    finally:
        conn.close()


def delete_setting(key: str) -> None:
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM settings WHERE key = ?", (key,))
        conn.commit()
    finally:
        conn.close()


def get_recent_topics(limit_days: int = 30) -> list[dict]:
    conn = get_connection()
    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, title, summary, reason, viral_score, category, language, created_at, is_used,
                   emotion_trigger, angle, viral_reason
            FROM topics
            WHERE is_used = 1
               OR created_at >= datetime('now', ?)
            ORDER BY created_at DESC
            """,
            (f"-{limit_days} days",),
        )
        rows = [dict(r) for r in cursor.fetchall()]
        return rows
    finally:
        conn.close()


def save_topic(topic: dict) -> int:
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO topics (title, summary, reason, viral_score, category, language, is_used, emotion_trigger, angle, viral_reason)
            VALUES (:title, :summary, :reason, :viral_score, :category, :language, :is_used, :emotion_trigger, :angle, :viral_reason)
            """,
            topic,
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def mark_topic_used(topic_id: int) -> None:
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("UPDATE topics SET is_used = 1 WHERE id = ?", (topic_id,))
        conn.commit()
    finally:
        conn.close()


def save_script(script: dict) -> int:
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO scripts (topic_id, style, content, char_count, version)
            VALUES (:topic_id, :style, :content, :char_count, :version)
            """,
            script,
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def get_script_versions(topic_id: int) -> list[dict]:
    conn = get_connection()
    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM scripts WHERE topic_id = ? ORDER BY version DESC",
            (topic_id,),
        )
        rows = [dict(r) for r in cursor.fetchall()]
        return rows
    finally:
        conn.close()


def save_session(session: dict) -> int:
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO sessions (name, topic_id, script_id, seo_json, timeline_json, keywords_json)
            VALUES (:name, :topic_id, :script_id, :seo_json, :timeline_json, :keywords_json)
            """,
            session,
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def update_session(session_id: int, data: dict) -> None:
    ALLOWED_SESSION_KEYS = {"name", "topic_id", "script_id", "seo_json", "timeline_json", "keywords_json"}
    conn = get_connection()
    try:
        cursor = conn.cursor()
        sets = []
        vals = []
        for k, v in data.items():
            if k not in ALLOWED_SESSION_KEYS:
                continue
            sets.append(f"{k} = ?")
            vals.append(v)
        if not sets:
            return
        vals.append(session_id)
        cursor.execute(f"UPDATE sessions SET {', '.join(sets)}, updated_at = CURRENT_TIMESTAMP WHERE id = ?", vals)
        conn.commit()
    finally:
        conn.close()


def get_sessions(limit: int = 50) -> list[dict]:
    conn = get_connection()
    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT s.*, t.title as topic_title
            FROM sessions s
            LEFT JOIN topics t ON s.topic_id = t.id
            ORDER BY s.updated_at DESC
            LIMIT ?
            """,
            (limit,),
        )
        rows = [dict(r) for r in cursor.fetchall()]
        return rows
    finally:
        conn.close()


def get_session(session_id: int) -> dict | None:
    conn = get_connection()
    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM sessions WHERE id = ?", (session_id,))
        row = cursor.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def delete_session(session_id: int) -> None:
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
        conn.commit()
    finally:
        conn.close()


def get_all_topics_with_scripts() -> list[dict]:
    conn = get_connection()
    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT t.*, s.content as script_content, s.style as script_style, s.id as script_id
            FROM topics t
            LEFT JOIN scripts s ON s.topic_id = t.id
            ORDER BY t.created_at DESC
            """
        )
        rows = [dict(r) for r in cursor.fetchall()]
        return rows
    finally:
        conn.close()


def get_niche_templates() -> list[dict]:
    conn = get_connection()
    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM niche_templates ORDER BY is_default DESC, name ASC")
        rows = [dict(r) for r in cursor.fetchall()]
        return rows
    finally:
        conn.close()


def get_niche_template(template_id: int) -> dict | None:
    conn = get_connection()
    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM niche_templates WHERE id = ?", (template_id,))
        row = cursor.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def save_niche_template(template: dict) -> int:
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO niche_templates (name, clusters_json, emotion_triggers_json, description, hook_style, is_default)
            VALUES (:name, :clusters_json, :emotion_triggers_json, :description, :hook_style, :is_default)
            """,
            template,
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def update_niche_template(template_id: int, data: dict) -> None:
    ALLOWED_TEMPLATE_KEYS = {"name", "clusters_json", "emotion_triggers_json", "description", "hook_style", "is_default"}
    conn = get_connection()
    try:
        cursor = conn.cursor()
        sets = []
        vals = []
        for k, v in data.items():
            if k not in ALLOWED_TEMPLATE_KEYS:
                continue
            sets.append(f"{k} = ?")
            vals.append(v)
        if not sets:
            return
        vals.append(template_id)
        cursor.execute(f"UPDATE niche_templates SET {', '.join(sets)} WHERE id = ?", vals)
        conn.commit()
    finally:
        conn.close()


def delete_niche_template(template_id: int) -> None:
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM niche_templates WHERE id = ?", (template_id,))
        conn.commit()
    finally:
        conn.close()


def seed_default_niche_template() -> None:
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM niche_templates")
        count = cursor.fetchone()[0]
    finally:
        conn.close()
    if count == 0:
        import json
        save_niche_template({
            "name": "Commentary & Drama (Issei Nugroho)",
            "clusters_json": json.dumps([
                "Anomali Manusia",
                "Tradisi & Aturan Gila",
                "Kejahatan / Kejadian Konyol",
                "Drama & Isu Netizen",
                "Pekerjaan Terekstrem / Teraneh",
                "Eksperimen / Aksi Nekat",
            ]),
            "emotion_triggers_json": json.dumps([
                "Kuriositas Ekstrem",
                "Gemes / Kekesalan",
                "Mind-Blowing",
                "Momen Lucu",
                "Empathy / Respect",
            ]),
            "description": "Niche Commentary, Fact, & Drama — gaya Issei Nugroho. Cocok untuk konten komentar sosial, fakta unik, dan drama viral.",
            "hook_style": "Judul Hook max 5-7 kata, kontras/provokatif/angka ekstrem, BAHASA INDONESIA. Gaya Issei Nugroho: sarcastic, kritis, tapi edukatif.",
            "is_default": 1,
        })
