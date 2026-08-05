import json
import logging
import sqlite3
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path

from core.db import DB_PATH


@dataclass
class ScriptTemplate:
    name: str
    description: str
    style_instructions: str
    hook_patterns: list = field(default_factory=list)
    cta_patterns: list = field(default_factory=list)
    tone: str = "neutral"
    target_duration: str = "both"
    niche: str = "general"
    is_builtin: bool = False
    created_at: str = None


BUILTIN_TEMPLATES = [
    ScriptTemplate(
        name="Misteri",
        description="Gaya misterius dan penuh teka-teki",
        style_instructions=(
            "Buat naskah dengan gaya misterius. "
            "Mulai dengan pertanyaan membingungkan, ungkapkan fakta-fakta mengejutkan, "
            "dan akhiri dengan cliffhanger."
        ),
        hook_patterns=[
            "Pernahkah kamu bertanya-tanya...",
            "Tahukah kamu bahwa...",
            "Fakta ini akan mengubah cara pandangmu...",
        ],
        cta_patterns=[
            "Subscribe untuk mengetahui kelanjutannya!",
            "Like jika kamu penasaran!",
            "Comment jawabanmu di bawah!",
        ],
        tone="mysterious",
        target_duration="both",
        niche="general",
        is_builtin=True,
    ),
    ScriptTemplate(
        name="Bersahabat",
        description="Gaya ramah dan santai seperti teman ngobrol",
        style_instructions=(
            "Buat naskah dengan gaya santai dan ramai. "
            "Gunakan bahasa sehari-hari, sapa penonton langsung, "
            "dan buat seperti sedang ngobrol dengan teman."
        ),
        hook_patterns=[
            "Hai guys! Kali ini kita bahas...",
            "Guys, pernah nggak sih kamu...",
            "Oke, jadi gini ceritanya...",
        ],
        cta_patterns=[
            "Jangan lupa subscribe ya, guys!",
            "Like kalau setuju!",
            "Share ke teman kamu yang perlu tahu ini!",
        ],
        tone="casual",
        target_duration="short",
        niche="general",
        is_builtin=True,
    ),
    ScriptTemplate(
        name="Dramatis",
        description="Gaya dramatis dan emosional",
        style_instructions=(
            "Buat naskah dengan gaya dramatis. "
            "Gunakan bahasa yang kuat, bangun ketegangan, "
            "dan mainkan emosi penonton."
        ),
        hook_patterns=[
            "Ini adalah kisah yang akan membuatmu terhenyak...",
            "Tidak ada yang menyangka...",
            "Saat itu terjadi, semuanya berubah...",
        ],
        cta_patterns=[
            "Tonton sampai habis untuk mengetahui akhirnya!",
            "Like jika kamu tersentuh!",
            "Subscribe untuk cerita lainnya!",
        ],
        tone="dramatic",
        target_duration="both",
        niche="general",
        is_builtin=True,
    ),
    ScriptTemplate(
        name="Edukatif",
        description="Gaya informatif dan edukatif",
        style_instructions=(
            "Buat naskah yang informatif dan mudah dipahami. "
            "Jelaskan konsep dengan sederhana, berikan contoh, "
            "dan pastikan penonton mendapat nilai tambah."
        ),
        hook_patterns=[
            "Dalam video ini, kamu akan belajar tentang...",
            "Hari ini kita akan membahas...",
            "Pernah bertanya-tanya bagaimana cara kerjanya?",
        ],
        cta_patterns=[
            "Subscribe untuk tips edukatif lainnya!",
            "Like kalau video ini bermanfaat!",
            "Comment topik yang ingin dibahas selanjutnya!",
        ],
        tone="informative",
        target_duration="long",
        niche="education",
        is_builtin=True,
    ),
    ScriptTemplate(
        name="Tutorial",
        description="Langkah demi langkah tutorial",
        style_instructions=(
            "Buat naskah tutorial step-by-step. "
            "Jelaskan setiap langkah dengan jelas, berikan konteks, "
            "dan pastikan penonton bisa mengikuti."
        ),
        hook_patterns=[
            "Hari ini saya akan tunjukkan cara...",
            "Step by step, kita akan belajar...",
            "Ikuti langkah-langkah ini...",
        ],
        cta_patterns=[
            "Subscribe untuk tutorial lainnya!",
            "Like kalau berhasil!",
            "Comment jika ada pertanyaan!",
        ],
        tone="instructional",
        target_duration="long",
        niche="tech",
        is_builtin=True,
    ),
]


class ScriptTemplateManager:
    def __init__(self, db_path: str = None):
        self.logger = logging.getLogger(__name__)
        self.templates: dict[str, ScriptTemplate] = {}
        self._load_builtin_templates()
        if db_path:
            self._load_from_db(db_path)

    def _load_builtin_templates(self):
        for t in BUILTIN_TEMPLATES:
            self.templates[t.name] = t

    def _load_from_db(self, db_path: str):
        conn = sqlite3.connect(db_path, timeout=10)
        try:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS script_templates (
                    name TEXT PRIMARY KEY,
                    description TEXT DEFAULT '',
                    style_instructions TEXT DEFAULT '',
                    hook_patterns_json TEXT DEFAULT '[]',
                    cta_patterns_json TEXT DEFAULT '[]',
                    tone TEXT DEFAULT 'neutral',
                    target_duration TEXT DEFAULT 'both',
                    niche TEXT DEFAULT 'general',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()
            cursor.execute("SELECT * FROM script_templates")
            for row in cursor.fetchall():
                t = ScriptTemplate(
                    name=row["name"],
                    description=row["description"],
                    style_instructions=row["style_instructions"],
                    hook_patterns=json.loads(row["hook_patterns_json"]),
                    cta_patterns=json.loads(row["cta_patterns_json"]),
                    tone=row["tone"],
                    target_duration=row["target_duration"],
                    niche=row["niche"],
                    is_builtin=False,
                    created_at=row["created_at"],
                )
                self.templates[t.name] = t
        finally:
            conn.close()

    def get_template(self, name: str) -> ScriptTemplate | None:
        return self.templates.get(name)

    def get_templates(self, niche: str = None, duration: str = None) -> list[ScriptTemplate]:
        result = list(self.templates.values())
        if niche:
            result = [t for t in result if t.niche == niche]
        if duration:
            result = [t for t in result if t.target_duration == duration or t.target_duration == "both"]
        return result

    def save_template(self, template: ScriptTemplate, db_path: str = None) -> bool:
        path = db_path or str(DB_PATH)
        conn = sqlite3.connect(path, timeout=10)
        try:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS script_templates (
                    name TEXT PRIMARY KEY,
                    description TEXT DEFAULT '',
                    style_instructions TEXT DEFAULT '',
                    hook_patterns_json TEXT DEFAULT '[]',
                    cta_patterns_json TEXT DEFAULT '[]',
                    tone TEXT DEFAULT 'neutral',
                    target_duration TEXT DEFAULT 'both',
                    niche TEXT DEFAULT 'general',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            now = template.created_at or datetime.now().isoformat()
            cursor.execute(
                """
                INSERT OR REPLACE INTO script_templates
                    (name, description, style_instructions, hook_patterns_json,
                     cta_patterns_json, tone, target_duration, niche, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    template.name,
                    template.description,
                    template.style_instructions,
                    json.dumps(template.hook_patterns),
                    json.dumps(template.cta_patterns),
                    template.tone,
                    template.target_duration,
                    template.niche,
                    now,
                ),
            )
            conn.commit()
            template.created_at = now
            template.is_builtin = False
            self.templates[template.name] = template
            return True
        except Exception as e:
            self.logger.error("Failed to save template: %s", e)
            return False
        finally:
            conn.close()

    def delete_template(self, name: str, db_path: str = None) -> bool:
        t = self.templates.get(name)
        if t and t.is_builtin:
            return False
        path = db_path or str(DB_PATH)
        conn = sqlite3.connect(path, timeout=10)
        try:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM script_templates WHERE name = ?", (name,))
            conn.commit()
            self.templates.pop(name, None)
            return cursor.rowcount > 0
        except Exception as e:
            self.logger.error("Failed to delete template: %s", e)
            return False
        finally:
            conn.close()

    def get_style_prompt(self, template_name: str, topic: str, script: str = None) -> str:
        t = self.templates.get(template_name)
        if not t:
            return ""

        parts = [
            f"Gaya: {t.name} ({t.tone})",
            f"Instruksi gaya: {t.style_instructions}",
            "",
            f"Topik: {topic}",
        ]

        if t.hook_patterns:
            parts.append(f"Contoh hook: {t.hook_patterns[0]}")

        if t.cta_patterns:
            parts.append(f"Contoh CTA: {t.cta_patterns[0]}")

        if script:
            parts.extend(["", "Naskah yang sudah ada:", script, "", "Tingkatkan naskah di atas sesuai gaya yang ditentukan."])

        return "\n".join(parts)
