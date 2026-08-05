import json
import re
import logging
import requests
from pathlib import Path
from datetime import datetime
from core.ai_client import chat_completion
from core.logger import get_logger

logger = get_logger("trending_engine")

TRENDING_SYSTEM_PROMPT = """You are a trending content analyst. Given a list of trending topics from various sources, suggest 5-8 video topic ideas that are viral-worthy.

For each topic, provide:
- title: catchy hook (max 7 words, Indonesian)
- summary: 2-3 sentence concept
- viral_score: S+, S, A, B, or C
- emotion_trigger: one of Kuriositas Ekstrem / Gemes / Mind-Blowing / Momen Lucu / Empathy
- angle: one of Sarcastic/Lucu / Ilmiah/Fakta / Mengkritik / Storytelling
- reason: why it will go viral
- source: where the trend is from

Output ONLY a JSON array. Nothing else.
"""


def fetch_google_trends() -> list[dict]:
    results = []
    try:
        url = "https://trends.google.com/trending?geo=ID&hours=24"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        resp = requests.get(url, headers=headers, timeout=15)
        if resp.status_code == 200:
            titles = re.findall(r'"title":"([^"]+)"', resp.text)
            results = [{"title": t, "source": "Google Trends"} for t in titles[:10]]
            logger.info("Google Trends: %d results", len(results))
        else:
            logger.warning("Google Trends: HTTP %d", resp.status_code)
    except requests.Timeout:
        logger.warning("Google Trends: timeout")
    except requests.ConnectionError:
        logger.warning("Google Trends: connection error")
    except Exception as e:
        logger.error("Google Trends: unexpected error: %s", e)
    return results


def fetch_youtube_trending() -> list[dict]:
    results = []
    try:
        import yt_dlp
        ydl_opts = {"quiet": True, "no_warnings": True, "skip_download": True, "extract_flat": True}
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info("https://www.youtube.com/feed/trending?gl=ID", download=False)
            if info and "entries" in info:
                results = [{"title": e.get("title", ""), "source": "YouTube Trending"} for e in info["entries"][:10] if e]
                logger.info("YouTube Trending: %d results", len(results))
    except ImportError:
        logger.warning("YouTube Trending: yt-dlp not installed")
    except Exception as e:
        logger.error("YouTube Trending: error: %s", e)
    return results


def analyze_trends(trends: list[dict], topic: str = "") -> tuple[list[dict], str | None, str | None]:
    """Analyze trending topics and suggest video ideas.

    Args:
        trends: List of trend dicts with 'title' and optional 'source'.
        topic: Optional focus area to narrow suggestions.

    Returns:
        Tuple of (suggested_topics, provider_name, error_message).
    """
    if not trends:
        return [], None, "Tidak ada trending data ditemukan"

    trend_text = "\n".join(f"- {t['title']} ({t.get('source', '')})" for t in trends[:15])
    user_prompt = f"Analyze these trending topics and suggest video ideas:\n\n{trend_text}"
    if topic:
        user_prompt += f"\n\nFocus area: {topic}"

    raw, provider, error = chat_completion(TRENDING_SYSTEM_PROMPT, user_prompt, temperature=0.5)
    if raw is None:
        return [], provider, error

    code_block = re.search(r"```(?:json)?\s*(\[.*?\])\s*```", raw, re.DOTALL)
    search_text = code_block.group(1) if code_block else raw

    match = re.search(r"\[.*\]", search_text, re.DOTALL)
    if not match:
        return [], provider, None

    try:
        data = json.loads(match.group(0))
        if isinstance(data, list):
            valid = []
            for item in data:
                if isinstance(item, dict) and "title" in item:
                    item.setdefault("viral_score", "B")
                    item.setdefault("emotion_trigger", "")
                    item.setdefault("angle", "")
                    item.setdefault("reason", "")
                    item.setdefault("summary", "")
                    item.setdefault("source", "AI Suggestion")
                    valid.append(item)
            return valid, provider, None
    except json.JSONDecodeError:
        logger.warning("Trending parse: invalid JSON response")

    return [], provider, None
