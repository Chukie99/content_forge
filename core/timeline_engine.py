import json
import re
from core.ai_client import chat_completion

SYSTEM_PROMPT = """You are a video editor assistant. Your job is to create a FOOTAGE TIMELINE for a video script.

Split the script into 4-6 segments. For each segment, suggest:
1. What footage/visual to show
2. Search keywords to find that footage
3. Estimated duration in seconds

RULES:
- Each segment should be 2-5 sentences or ~10-20 seconds of voice-over
- Footage suggestions should be SPECIFIC and VISUAL (what the viewer SEES, not what is said)
- Keywords should be in ENGLISH for better stock footage search
- Include both literal and conceptual visual suggestions

Output ONLY a JSON array. Nothing else.

Example:
[
  {
    "segment": "First 1-2 sentences of the script",
    "duration_sec": 12,
    "footage_description": "What to show on screen",
    "keywords_en": ["money transfer", "bank account notification", "shocked person"],
    "keywords_id": ["transfer uang", "notifikasi bank", "orang kaget"],
    "footage_type": "stock footage"
  }
]

footage_type must be one of: "stock footage", "b-roll", "text overlay", "animation", "screenshot", "real footage"
"""

FOOTAGE_TYPE_MAP = {
    "stock footage": "🎬 Stock",
    "b-roll": "🎥 B-Roll",
    "text overlay": "📝 Text",
    "animation": "✨ Anim",
    "screenshot": "📱 Screen",
    "real footage": "📹 Real",
}

LONG_FORM_SYSTEM_PROMPT = """You are a video editor assistant for LONG-FORM YouTube videos (8-15+ minutes).
Your job is to create a FOOTAGE TIMELINE grouped by CHAPTERS.

The script will have [CHAPTER X: Title] markers. Create segments for each chapter.

RULES:
- Group segments by chapter
- Each chapter should have 3-6 segments
- Each segment should be 15-45 seconds of voice-over
- Footage suggestions should be SPECIFIC and VISUAL
- Keywords should be in ENGLISH for better stock footage search
- Estimate total chapter duration

Output ONLY a JSON array. Nothing else.

Example:
[
  {
    "chapter": "Hook & Intro",
    "chapter_index": 0,
    "segment": "Opening hook sentences",
    "duration_sec": 15,
    "footage_description": "What to show on screen",
    "keywords_en": ["dramatic opening", "attention grabber"],
    "keywords_id": ["pembukaan dramatis"],
    "footage_type": "stock footage"
  }
]

footage_type must be one of: "stock footage", "b-roll", "text overlay", "animation", "screenshot", "real footage"
"""


def _parse_timeline(raw: str) -> list[dict]:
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
        if "segment" not in item:
            continue

        item.setdefault("duration_sec", 10)
        item.setdefault("footage_description", "")
        item.setdefault("keywords_en", [])
        item.setdefault("keywords_id", [])
        item.setdefault("footage_type", "stock footage")
        item.setdefault("chapter", "")
        item.setdefault("chapter_index", 0)

        if not isinstance(item["keywords_en"], list):
            item["keywords_en"] = []
        if not isinstance(item["keywords_id"], list):
            item["keywords_id"] = []

        item["footage_type_label"] = FOOTAGE_TYPE_MAP.get(item["footage_type"], "🎬 Stock")

        valid.append(item)

    return valid


def generate_timeline(script_text: str, video_mode: str = "shorts") -> tuple[list[dict], str | None, str | None]:
    if not script_text.strip():
        return [], None, "Naskah kosong"

    if video_mode == "long":
        system = LONG_FORM_SYSTEM_PROMPT
        user_prompt = (
            f"Create a footage timeline for this LONG-FORM YouTube script:\n\n"
            f"{script_text[:6000]}\n\n"
            f"Group segments by chapter. 3-6 segments per chapter."
        )
    else:
        system = SYSTEM_PROMPT
        user_prompt = (
            f"Create a footage timeline for this video script:\n\n"
            f"{script_text[:3000]}\n\n"
            f"Split into 4-6 segments with footage suggestions for each."
        )

    raw, provider, error = chat_completion(system, user_prompt, temperature=0.4)

    if raw is None:
        return [], provider, error

    timeline = _parse_timeline(raw)

    if not timeline:
        retry_prompt = user_prompt + "\n\nPENTING: HANYA balas JSON array [{...}]. Tanpa penjelasan."
        raw, provider, error = chat_completion(system, retry_prompt, temperature=0.4)
        if raw:
            timeline = _parse_timeline(raw)

    if not timeline:
        return [], provider, error or "AI tidak menghasilkan timeline yang valid"

    total_dur = sum(t.get("duration_sec", 10) for t in timeline)
    cumul = 0
    for t in timeline:
        t["start_sec"] = cumul
        cumul += t.get("duration_sec", 10)
        t["end_sec"] = cumul

    return timeline, provider, None
