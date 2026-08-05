import json
import re
import requests
from core.ai_client import chat_completion

COMPETITOR_SYSTEM = """You are a YouTube competitor analyst. Analyze the given video titles and content in this niche.

For each competitor, provide:
- title: video title (original)
- views: estimated view count or range
- engagement: engagement level (high/medium/low)
- strengths: what they do well
- weaknesses: gaps you can exploit
- style: content style (educational/entertainment/news/vlog)
- thumbnail: thumbnail style description

Then provide overall analysis:
- niche_gaps: gaps in the market
- trending_hooks: what hooks are working
- content_ideas: 3-5 video ideas based on competitor gaps
- unique_angle: suggested unique angle to stand out

Output ONLY a JSON object with "competitors" array and "analysis" object. Nothing else.
"""


def search_youtube_competitors(query: str, max_results: int = 5) -> list[dict]:
    """Search YouTube for competitor videos using yt-dlp."""
    results = []
    try:
        import yt_dlp
        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "extract_flat": True,
            "default_search": "ytsearch",
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(f"ytsearch{max_results}:{query}", download=False)
            if info and "entries" in info:
                for entry in info["entries"]:
                    if entry:
                        results.append({
                            "title": entry.get("title", ""),
                            "url": entry.get("url", entry.get("id", "")),
                            "channel": entry.get("channel", entry.get("uploader", "")),
                            "duration": entry.get("duration", 0),
                            "views": entry.get("view_count", 0),
                        })
    except Exception:
        pass
    return results


def analyze_competitors(query: str, niche: str = "") -> tuple[dict, str | None, str | None]:
    """Analyze YouTube competitors for a given query/niche.

    Args:
        query: Search query to find competitor videos.
        niche: Optional niche focus for more specific analysis.

    Returns:
        Tuple of (analysis_dict, provider_name, error_message).
        analysis_dict contains competitors list and overall analysis.
    """
    competitors = search_youtube_competitors(query, max_results=8)

    if not competitors:
        return {}, None, "Tidak ditemukan kompetitor. Coba query lain."

    comp_text = "\n".join(
        f"- {c['title']} | Channel: {c.get('channel', 'N/A')} | Views: {c.get('views', 'N/A')}"
        for c in competitors
    )
    user_prompt = f"Analyze these YouTube competitors:\n\n{comp_text}"
    if niche:
        user_prompt += f"\n\nNiche focus: {niche}"

    raw, provider, error = chat_completion(COMPETITOR_SYSTEM, user_prompt, temperature=0.4)
    if raw is None:
        return {}, provider, error

    code_block = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL)
    search_text = code_block.group(1) if code_block else raw

    match = re.search(r"\{.*\}", search_text, re.DOTALL)
    if not match:
        return {}, provider, None

    try:
        data = json.loads(match.group(0))
        if isinstance(data, dict):
            data.setdefault("competitors", [])
            data.setdefault("analysis", {})
            data["raw_competitors"] = competitors
            return data, provider, None
    except json.JSONDecodeError:
        pass

    return {}, provider, None
