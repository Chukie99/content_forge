import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "content_forge.db"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    conn = get_connection()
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
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
    """)

    cols = {row[1] for row in cursor.execute("PRAGMA table_info(topics)").fetchall()}
    for col, default in [
        ("emotion_trigger", ""),
        ("angle", ""),
        ("viral_reason", ""),
    ]:
        if col not in cols:
            cursor.execute(f"ALTER TABLE topics ADD COLUMN {col} TEXT DEFAULT '{default}'")

    conn.commit()
    conn.close()


def get_setting(key: str) -> str | None:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT value FROM settings WHERE key = ?", (key,))
    row = cursor.fetchone()
    conn.close()
    return row[0] if row else None


def set_setting(key: str, value: str) -> None:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
        (key, value),
    )
    conn.commit()
    conn.close()


def get_recent_topics(limit_days: int = 30) -> list[dict]:
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, title, summary, reason, viral_score, category, language, created_at, is_used
        FROM topics
        WHERE is_used = 1
           OR created_at >= datetime('now', ?)
        ORDER BY created_at DESC
        """,
        (f"-{limit_days} days",),
    )
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return rows


def save_topic(topic: dict) -> int:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO topics (title, summary, reason, viral_score, category, language, is_used, emotion_trigger, angle, viral_reason)
        VALUES (:title, :summary, :reason, :viral_score, :category, :language, :is_used, :emotion_trigger, :angle, :viral_reason)
        """,
        topic,
    )
    conn.commit()
    topic_id = cursor.lastrowid
    conn.close()
    return topic_id


def mark_topic_used(topic_id: int) -> None:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE topics SET is_used = 1 WHERE id = ?", (topic_id,))
    conn.commit()
    conn.close()


def save_script(script: dict) -> int:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO scripts (topic_id, style, content, char_count)
        VALUES (:topic_id, :style, :content, :char_count)
        """,
        script,
    )
    conn.commit()
    script_id = cursor.lastrowid
    conn.close()
    return script_id
