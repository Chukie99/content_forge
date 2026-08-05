import json
import re
from pathlib import Path
from core.ai_client import chat_completion
from core.db import get_recent_topics, save_topic, get_niche_templates, seed_default_niche_template
from core.logger import get_logger

logger = get_logger("topic_engine")

VALID_SCORES = {"S+", "S", "A", "B", "C"}


def _safe_json_loads(s: str, default=None):
    try:
        return json.loads(s) if s else default
    except (json.JSONDecodeError, TypeError):
        return default


def _get_niche_data(template_id: int | None = None) -> tuple[list[str], list[str], str, str]:
    seed_default_niche_template()
    templates = get_niche_templates()
    if not templates:
        return [], [], "", ""

    template = None
    if template_id:
        for t in templates:
            if t["id"] == template_id:
                template = t
                break
    if not template:
        template = templates[0]

    clusters = _safe_json_loads(template.get("clusters_json", "[]"), [])
    emotions = _safe_json_loads(template.get("emotion_triggers_json", "[]"), [])
    description = template.get("description", "")
    hook_style = template.get("hook_style", "")
    return clusters, emotions, description, hook_style


def _build_system_prompt(clusters: list[str], emotions: list[str], description: str, hook_style: str, video_mode: str = "shorts") -> str:
    clusters_text = ""
    for i, c in enumerate(clusters, 1):
        clusters_text += f"{i}. {c}\n"

    emotions_text = ""
    for e in emotions:
        emotions_text += f"- {e}\n"

    niche_section = ""
    if description:
        niche_section = f"\n=== NICHE DESCRIPTION ===\n{description}\n"

    hook_section = ""
    if hook_style:
        hook_section = f"\n=== HOOK STYLE ===\n{hook_style}\n"

    if video_mode == "long":
        return f"""You are a content research expert specializing in LONG-FORM YouTube videos (8-15+ minutes).

Your job is to generate IDE TOPIK YANG MENDALAM, MULTI-ANGLE, DAN BISA DIBAGI MENJADI CHAPTER/BAB.
{niche_section}
=== SPEKTRUM EMOSI TOPIK (THE VIRAL TRIGGERS) ===
Setiap topik yang dihasilkan HARUS memicu salah satu atau kombinasi emosi berikut:
{emotions_text}
=== CLUSTER KATEGORI TOPIK ===
{clusters_text}
{hook_section}
=== FORMAT OUTPUT (WAJIB) ===
Reply with ONLY a valid JSON array. Each element MUST have these exact fields:
[
  {{
    "title": "Judul video mendalam, mengandung janji nilai/edukasi/hiburan, BAHASA INDONESIA",
    "summary": "Ringkasan konsep 3-5 kalimat, jelaskan angle utama dan sub-topik yang bisa dibahas",
    "viral_score": "S+ atau S atau A atau B atau C (S+=paling viral, C=paling rendah)",
    "emotion_trigger": "salah satu dari emotion triggers di atas",
    "angle": "salah satu: Investigasi / Eksplorasi Mendalam / Perbandingan / Storytelling / Edukatif / Dokumenter",
    "reason": "Alasan viral: kenapa audiens bakal nonton sampai habis dan komen",
    "chapters": ["Hook Opening", "Chapter 1: Judul Bab 1", "Chapter 2: Judul Bab 2", "Outro & CTA"],
    "target_duration_min": 10
  }}
]

=== ATURAN PENTING UNTUK LONG-FORM ===
- Topik harus dalam BAHASA INDONESIA.
- Topik HARUS mendalam dan bisa dipecah menjadi minimal 3-5 chapter/bab.
- Setiap chapter harus punya judul yang menarik dan deskriptif.
- Gunakan pendekatan storytelling, investigasi, atau edukasi mendalam.
- Target durasi 8-15+ menit (800-2000+ kata naskah).
- Hook opening harus kuat tapi tetap menginformasikan tentang keseluruhan video.
- Sertakan rencana CTA yang natural di akhir.
- HANYA balas JSON array. Tanpa teks lain, tanpa markdown, tanpa penjelasan."""

    return f"""You are a content research expert specializing in short-form video (YouTube Shorts / TikTok).

Your job is to generate IDE TOPIK YANG SANGAT SPESIFIK, UNIK, DAN MEMILIKI DAYA TARIK EMOSIONAL TINGGI (HOOK KUAT).
{niche_section}
=== SPEKTRUM EMOSI TOPIK (THE VIRAL TRIGGERS) ===
Setiap topik yang dihasilkan HARUS memicu salah satu atau kombinasi emosi berikut:
{emotions_text}
=== CLUSTER KATEGORI TOPIK ===
{clusters_text}
{hook_section}
=== FORMAT OUTPUT (WAJIB) ===
Reply with ONLY a valid JSON array. Each element MUST have these exact fields:
[
  {{
    "title": "Judul Hook max 5-7 kata, kontras/provokatif/angka ekstrem, BAHASA INDONESIA",
    "summary": "Ringkasan konsep 2-3 kalimat, penjelasan detail inti cerita",
    "viral_score": "S+ atau S atau A atau B atau C (S+=paling viral, C=paling rendah)",
    "emotion_trigger": "salah satu dari emotion triggers di atas",
    "angle": "salah satu: Sarcastic/Lucu / Ilmiah/Fakta / Mengkritik / Storytelling",
    "reason": "Alasan viral: kenapa audiens bakal nonton sampai habis dan komen"
  }}
]

=== ATURAN PENTING ===
- Topik harus dalam BAHASA INDONESIA.
- Kombinasikan EVERGREEN dan TOPIC TRENDING.
- JANGAN generik — harus spesifik, ada nama tempat/orang/angka konkret.
- Hook harus bikin orang GAK BISA skip kalau lihat di FYP.
- Setiap topik harus unik, jangan ada yang mirip satu sama lain.
- HANYA balas JSON array. Tanpa teks lain, tanpa markdown, tanpa penjelasan."""


def _build_user_prompt(
    mode: str,
    language: str,
    categories: list[str],
    target_audience: str,
    count: int,
    existing_titles: list[str],
    video_mode: str = "shorts",
) -> str:
    if video_mode == "long":
        parts = [
            f"Generate {count} LONG-FORM YouTube video topic ideas (8-15+ menit).",
            f"Mode: {mode} {'(fokus topik yang sedang trending/hot saat ini)' if mode == 'Trending' else '(fokus topik evergreen/berlaku kapan saja)'}",
            "Format: Deep-dive, multi-chapter, investigasi/edukasi mendalam.",
        ]
    else:
        parts = [
            f"Generate {count} video topic ideas for YouTube Shorts / TikTok.",
            f"Mode: {mode} {'(fokus topik yang sedang trending/hot saat ini)' if mode == 'Trending' else '(fokus topik evergreen/berlaku kapan saja)'}",
        ]

    if categories:
        parts.append(f"Kategori: {', '.join(categories)}")

    if target_audience:
        parts.append(f"Target audiens: {target_audience}")

    if existing_titles:
        titles_str = "; ".join(existing_titles[:20])
        parts.append(f"\nJANGAN buat topik yang mirip dengan daftar berikut:\n{titles_str}")

    parts.append("\nHANYA balas JSON array murni. Tanpa penjelasan apapun.")
    return "\n".join(parts)


def _parse_topics(raw: str) -> list[dict]:
    cleaned = raw.strip()

    code_block = re.search(r"```(?:json)?\s*(\[.*?\])\s*```", cleaned, re.DOTALL)
    if code_block:
        cleaned = code_block.group(1)
    else:
        match = re.search(r"\[.*\]", cleaned, re.DOTALL)
        if match:
            cleaned = match.group(0)

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        return []

    if not isinstance(data, list):
        return []

    valid = []
    for item in data:
        if not isinstance(item, dict):
            continue
        if "title" not in item:
            continue

        score = str(item.get("viral_score", "C")).upper()
        if score not in VALID_SCORES:
            score = "C"
        item["viral_score"] = score

        item.setdefault("summary", "")
        item.setdefault("reason", "")
        item.setdefault("emotion_trigger", "")
        item.setdefault("angle", "")
        item.setdefault("chapters", [])
        item.setdefault("target_duration_min", 10)

        if not isinstance(item["chapters"], list):
            item["chapters"] = []

        if "viral_reason" in item and "reason" not in item:
            item["reason"] = item.pop("viral_reason")

        valid.append(item)

    return valid


def generate_topics(
    mode: str,
    language: str,
    categories: list[str],
    target_audience: str,
    count: int,
    template_id: int | None = None,
    video_mode: str = "shorts",
) -> tuple[list[dict], str | None, str | None]:
    """Generate viral video topic ideas using AI.

    Args:
        mode: "Trending" or "Evergreen" - determines topic freshness.
        language: Language code (e.g., "id", "en").
        categories: List of content categories to focus on.
        target_audience: Target audience description.
        count: Number of topics to generate.
        template_id: Niche template ID for custom clusters/emotions.
        video_mode: "shorts" for <60s content, "long" for 8-15+ min videos.

    Returns:
        Tuple of (topics_list, provider_name, error_message).
        topics_list contains dicts with title, summary, viral_score, etc.
    """
    clusters, emotions, description, hook_style = _get_niche_data(template_id)
    system_prompt = _build_system_prompt(clusters, emotions, description, hook_style, video_mode)

    existing = get_recent_topics(30)
    existing_titles = [t["title"] for t in existing]

    user_prompt = _build_user_prompt(
        mode, language, categories, target_audience, count, existing_titles, video_mode,
    )

    raw, provider, error = chat_completion(system_prompt, user_prompt)

    if raw is None:
        return [], None, error

    topics = _parse_topics(raw)

    if not topics:
        retry_prompt = user_prompt + "\n\nPENTING: HANYA balas JSON array murni [{...}]. Tanpa penjelasan apapun."
        raw, provider, error = chat_completion(system_prompt, retry_prompt)
        if raw:
            topics = _parse_topics(raw)

    if not topics:
        logger.warning("AI response produced no valid topics. Provider: %s, Error: %s", provider, error)
        return [], provider, error or "Response AI tidak menghasilkan topik yang valid. Cek debug_ai_response.txt"

    saved = []
    for t in topics[:count]:
        record = {
            "title": t["title"],
            "summary": t.get("summary", ""),
            "reason": t.get("reason", ""),
            "viral_score": t.get("viral_score", "C"),
            "category": ", ".join(categories) if categories else "",
            "language": language,
            "is_used": 0,
            "emotion_trigger": t.get("emotion_trigger", ""),
            "angle": t.get("angle", ""),
            "viral_reason": t.get("viral_reason", t.get("reason", "")),
        }
        topic_id = save_topic(record)
        record["id"] = topic_id
        record["chapters"] = t.get("chapters", [])
        record["target_duration_min"] = t.get("target_duration_min", 10)
        record["video_mode"] = video_mode
        saved.append(record)

    return saved, provider, None
