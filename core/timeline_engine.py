import json
import re
from core.ai_client import chat_completion
from ui.components.icons import Icons

SYSTEM_PROMPT = """You are a professional video editor assistant specializing in SHORT-FORM videos (TikTok, YouTube Shorts, Instagram Reels).

Your job is to create a detailed FOOTAGE TIMELINE that covers the ENTIRE script with proper video storytelling structure.

EVERY short-form video MUST follow this storytelling arc:
1. HOOK (0-3 sec) — The very first frame must grab attention. Suggest shocking visuals, bold text overlay, or dramatic footage.
2. PROBLEM/SETUP (3-10 sec) — Establish context. What is this video about? Show relatable scenes.
3. BUILD-UP (10-30 sec) — Main content. Show evidence, examples, data, comparisons. Multiple segments here.
4. CLIMAX/TWIST (30-45 sec) — The most impactful moment. Reveal, transformation, or surprising result.
5. RESOLUTION (45-55 sec) — Wrap up the story. Show the outcome or lesson.
6. CTA (55-60 sec) — Call to action. Remind, subscribe, or leave a thought-provoking question.

Split the script into 8-15 segments minimum. More segments = better footage coverage.

For EACH segment, provide:
- The exact text from the script this segment covers
- Specific VISUAL description (what the viewer SEES on screen, not what is said)
- English keywords for stock footage search
- Estimated duration in seconds
- Footage type (stock footage, b-roll, text overlay, animation, screenshot, real footage)

RULES:
- Each segment should cover 1-3 sentences of voice-over (~3-10 seconds)
- Include BOTH literal visuals (what is literally described) AND conceptual visuals (metaphors, mood shots)
- Keywords MUST be in English for better stock footage search results
- Be SPECIFIC: "person counting money at desk" is better than "money scene"
- Cover the ENTIRE script from start to finish — do NOT skip any part

Output ONLY a JSON array. Nothing else.

Example:
[
  {
    "segment": "Lo tau gak ternyata 90% orang Indonesia gak tau fakta ini...",
    "duration_sec": 3,
    "footage_description": "Close-up of shocked person looking at phone screen with dramatic lighting, zoom-in effect",
    "keywords_en": ["shocked person phone", "dramatic reveal", "surprise reaction close up"],
    "keywords_id": ["orang kaget lihat hp", "pengungkapan dramatis"],
    "footage_type": "stock footage",
    "stage": "hook"
  },
  {
    "segment": "Bayangin kamu bangun pagi...",
    "duration_sec": 5,
    "footage_description": "Morning routine montage: alarm clock, sunrise through window, person stretching in bed",
    "keywords_en": ["morning routine", "sunrise window", "waking up alarm clock"],
    "keywords_id": ["rutinitas pagi", "matahari terbit"],
    "footage_type": "b-roll",
    "stage": "setup"
  }
]

footage_type must be one of: "stock footage", "b-roll", "text overlay", "animation", "screenshot", "real footage"
stage must be one of: "hook", "setup", "build", "climax", "resolution", "cta"
"""

FOOTAGE_TYPE_MAP = {
    "stock footage": f"{Icons.FILM} Stock",
    "b-roll": f"{Icons.VIDEO} B-Roll",
    "text overlay": f"{Icons.FILE_TEXT} Text",
    "animation": f"{Icons.STAR} Anim",
    "screenshot": f"{Icons.LOCK} Screen",
    "real footage": f"{Icons.IMAGE} Real",
}

LONG_FORM_SYSTEM_PROMPT = """You are a professional video editor assistant for LONG-FORM YouTube videos (8-15+ minutes).

Your job is to create a detailed FOOTAGE TIMELINE grouped by CHAPTERS, covering the ENTIRE script.

The script will have markers like [HOOK], [INTRO], [CHAPTER 1: Title], [CHAPTER 2: Title], ..., [OUTRO & CTA].

EVERY chapter MUST follow this internal structure:
1. CHAPTER HOOK (5-10 sec) — Open the chapter with a attention-grabbing visual or question
2. CONTENT BLOCKS (15-45 sec each) — Main content segments, 3-6 per chapter
3. TRANSITION (3-5 sec) — Visual transition to next chapter

For the OVERALL video:
- HOOK (0-5 sec) — First frame must be attention-grabbing
- INTRO (5-15 sec) — Set expectations, show what will be covered
- CHAPTERS — Each chapter broken into multiple segments
- OUTRO & CTA (15-30 sec) — Wrap up and call to action

Split the ENTIRE script into segments. Each chapter should have 4-8 segments minimum.

For EACH segment, provide:
- The exact text from the script this segment covers
- Specific VISUAL description (what the viewer SEES on screen)
- English keywords for stock footage search
- Estimated duration in seconds
- Footage type
- Which chapter it belongs to

RULES:
- Each segment should cover 1-3 sentences (~5-20 seconds)
- Include BOTH literal AND conceptual visual suggestions
- Keywords MUST be in English
- Be SPECIFIC with footage descriptions
- Cover the ENTIRE script — do NOT skip any chapter or section
- Group segments by chapter_index (0=hook/intro, 1=chapter1, 2=chapter2, etc.)

Output ONLY a JSON array. Nothing else.

Example:
[
  {
    "chapter": "Hook & Intro",
    "chapter_index": 0,
    "segment": "Opening hook text from script",
    "duration_sec": 5,
    "footage_description": "Dramatic aerial shot of city skyline at golden hour, slowly zooming in",
    "keywords_en": ["city skyline golden hour", "aerial city shot", "dramatic opening"],
    "keywords_id": ["langit kota senja"],
    "footage_type": "stock footage",
    "stage": "hook"
  },
  {
    "chapter": "Chapter 1: Sejarah",
    "chapter_index": 1,
    "segment": "Content from chapter 1",
    "duration_sec": 20,
    "footage_description": "Black and white historical footage with film grain effect",
    "keywords_en": ["historical footage", "vintage film", "old documentary"],
    "keywords_id": ["footage sejarah"],
    "footage_type": "stock footage",
    "stage": "content"
  }
]

footage_type must be one of: "stock footage", "b-roll", "text overlay", "animation", "screenshot", "real footage"
stage must be one of: "hook", "content", "transition", "cta"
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
        item.setdefault("stage", "content")

        if not isinstance(item["keywords_en"], list):
            item["keywords_en"] = []
        if not isinstance(item["keywords_id"], list):
            item["keywords_id"] = []

        item["footage_type_label"] = FOOTAGE_TYPE_MAP.get(item["footage_type"], "🎬 Stock")

        valid.append(item)

    return valid


def generate_timeline(script_text: str, video_mode: str = "shorts") -> tuple[list[dict], str | None, str | None]:
    """Generate a footage timeline from a video script.

    Args:
        script_text: The complete video script.
        video_mode: "shorts" for 8-15 segments, "long" for 20-40 segments.

    Returns:
        Tuple of (timeline_list, provider_name, error_message).
        timeline_list contains segment dicts with timing, footage descriptions, and keywords.
    """
    if not script_text.strip():
        return [], None, "Naskah kosong"

    if video_mode == "long":
        system = LONG_FORM_SYSTEM_PROMPT
        user_prompt = (
            f"Create a DETAILED footage timeline for this LONG-FORM YouTube script:\n\n"
            f"{script_text[:6000]}\n\n"
            f"Break down EVERY chapter into 4-8 segments. Total should be 20-40 segments. "
            f"Cover the ENTIRE script from start to finish."
        )
    else:
        system = SYSTEM_PROMPT
        user_prompt = (
            f"Create a DETAILED footage timeline for this short-form video script:\n\n"
            f"{script_text[:4000]}\n\n"
            f"Split into 8-15 segments with footage suggestions for EACH part. "
            f"Follow the storytelling arc: hook → setup → build-up → climax → resolution → CTA. "
            f"Cover the ENTIRE script from first word to last word."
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
