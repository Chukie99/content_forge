import json
import re
from core.ai_client import chat_completion, has_api_key

SYSTEM_PROMPT = """You are an SEO expert for YouTube and TikTok Shorts.
Generate optimized metadata for a video based on its title and script.

You MUST reply with ONLY a valid JSON object. No explanation, no markdown, no extra text.

The JSON must have exactly these fields:
{
  "titles": ["title1", "title2", "title3", "title4", "title5"],
  "description": "string - SEO-optimized video description, 100-300 chars",
  "keywords": ["keyword1", "keyword2", ..., "keyword10"],
  "hashtags": ["hashtag1", "hashtag2", ..., "hashtag10"]
}

RULES:
- titles: 5 alternative catchy titles, each under 70 chars, include power words
- description: compelling, keyword-rich, include call-to-action
- keywords: 8-12 relevant search keywords, lowercase, no spaces
- hashtags: 8-12 trending + niche hashtags, lowercase, no # symbol in the string
- Write in the SAME LANGUAGE as the topic"""


def _build_user_prompt(title: str, summary: str, script_text: str) -> str:
    return (
        f"Judul Video: {title}\n"
        f"Ringkasan: {summary}\n\n"
        f"Naskah (excerpt):\n{script_text[:1500]}\n\n"
        "Generate SEO metadata: 5 title variants, description, keywords, hashtags.\n"
        "HANYA balas JSON object. Tanpa teks lain."
    )


def _parse_seo_response(raw: str) -> dict | None:
    cleaned = raw.strip()

    code_block = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if code_block:
        cleaned = code_block.group(1)
    else:
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if match:
            cleaned = match.group(0)

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        return None

    if not isinstance(data, dict):
        return None

    required = ("titles", "description", "keywords", "hashtags")
    if not all(k in data for k in required):
        return None

    if not isinstance(data["titles"], list) or len(data["titles"]) == 0:
        return None
    if not isinstance(data["description"], str) or not data["description"]:
        return None
    if not isinstance(data["keywords"], list):
        data["keywords"] = []
    if not isinstance(data["hashtags"], list):
        data["hashtags"] = []

    data["titles"] = [str(t) for t in data["titles"][:5]]
    data["keywords"] = [str(k).lower().strip() for k in data["keywords"][:12]]
    data["hashtags"] = [str(h).lower().strip().lstrip("#") for h in data["hashtags"][:12]]

    return data


def generate_seo(
    title: str,
    summary: str,
    script_text: str,
) -> tuple[dict | None, str | None, str | None]:
    """Generate YouTube SEO metadata for a video.

    Args:
        title: Video title/topic.
        summary: Topic summary.
        script_text: The video script (used for keyword extraction).

    Returns:
        Tuple of (seo_dict, provider_name, error_message).
        seo_dict contains titles, description, keywords, hashtags.
    """
    if not has_api_key():
        return None, None, "API key belum diisi"

    user_prompt = _build_user_prompt(title, summary, script_text)

    raw, provider, error = chat_completion(SYSTEM_PROMPT, user_prompt)

    if raw is None:
        return None, provider, error

    result = _parse_seo_response(raw)

    if result is None:
        retry_prompt = user_prompt + "\n\nHANYA balas JSON object murni. Tanpa penjelasan apapun."
        raw, provider, error = chat_completion(SYSTEM_PROMPT, retry_prompt)
        if raw:
            result = _parse_seo_response(raw)

    if result is None:
        return None, provider, error or "Response AI tidak menghasilkan SEO yang valid"

    return result, provider, None
