import json
import random
import re
import time
from pathlib import Path
from urllib.parse import quote_plus

import requests
from core.ai_client import chat_completion

SELECTORS_PATH = Path(__file__).parent.parent / "config" / "selectors.json"

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
]

REQUEST_TIMEOUT = 30
SCRAPE_DELAY_MIN = 2
SCRAPE_DELAY_MAX = 5


def _load_selectors() -> dict:
    with open(SELECTORS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _random_delay():
    time.sleep(random.uniform(SCRAPE_DELAY_MIN, SCRAPE_DELAY_MAX))


def _get_headers() -> dict:
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate",
        "Connection": "keep-alive",
    }


def generate_keywords(script_text: str) -> tuple[list[str], str | None]:
    system_prompt = (
        "You are an SEO expert. Extract 3-5 short search keywords from the video script. "
        "Output ONLY a JSON array of strings, nothing else. "
        'Example: ["keyword1", "keyword2", "keyword3"]'
    )
    user_prompt = f"Extract 3-5 search keywords from this script:\n\n{script_text[:2000]}"

    raw, provider = chat_completion(system_prompt, user_prompt, temperature=0.3)
    if raw is None:
        return [], None

    match = re.search(r"\[.*?\]", raw, re.DOTALL)
    if not match:
        return [], provider

    try:
        keywords = json.loads(match.group(0))
        if isinstance(keywords, list):
            return [str(k) for k in keywords if k], provider
    except json.JSONDecodeError:
        pass

    return [], provider


def scrape_youtube(query: str, max_results: int = 10) -> list[dict]:
    try:
        import yt_dlp
    except ImportError:
        return [{"error": "yt-dlp tidak terinstall. Jalankan: pip install yt-dlp"}]

    results = []
    try:
        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "extract_flat": True,
        }

        search_url = f"ytsearch{max_results}:{query}"

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(search_url, download=False)

            if not info or "entries" not in info:
                return []

            for entry in info["entries"]:
                if not entry:
                    continue
                results.append({
                    "platform": "YouTube",
                    "title": entry.get("title", "Unknown"),
                    "url": f"https://www.youtube.com/watch?v={entry.get('id', '')}",
                    "channel": entry.get("channel", entry.get("uploader", "Unknown")),
                    "thumbnail": f"https://img.youtube.com/vi/{entry.get('id', '')}/mqdefault.jpg",
                    "views": entry.get("view_count"),
                    "duration": entry.get("duration_string", ""),
                })

    except Exception as e:
        return [{"error": f"YouTube scraping gagal: {str(e)}", "platform": "YouTube"}]

    return results


def scrape_tiktok(query: str, max_results: int = 10) -> list[dict]:
    selectors_config = _load_selectors().get("tiktok", {})
    base_url = selectors_config.get("base_url", "https://www.tiktok.com")
    search_url = selectors_config.get("search_url", "").replace("{query}", quote_plus(query))
    sel = selectors_config.get("selectors", {})

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return [{"error": "Playwright tidak terinstall. Jalankan: pip install playwright && playwright install chromium"}]

    results = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                user_agent=random.choice(USER_AGENTS),
                viewport={"width": 1280, "height": 720},
            )
            page = context.new_page()
            page.goto(search_url, timeout=REQUEST_TIMEOUT * 1000)
            _random_delay()
            page.wait_for_timeout(3000)

            container_sel = sel.get("video_container", "div")
            containers = page.query_selector_all(container_sel)

            for container in containers[:max_results]:
                try:
                    title_el = container.query_selector(sel.get("title", "span"))
                    title = title_el.inner_text() if title_el else ""

                    url_el = container.query_selector(sel.get("url", "a"))
                    url = url_el.get_attribute(sel.get("url_attr", "href")) if url_el else ""
                    if url and not url.startswith("http"):
                        url = base_url + url

                    author_el = container.query_selector(sel.get("author", "span"))
                    channel = author_el.inner_text() if author_el else ""

                    thumb_el = container.query_selector(sel.get("thumbnail", "img"))
                    thumbnail = thumb_el.get_attribute(sel.get("thumbnail_attr", "src")) if thumb_el else ""

                    results.append({
                        "platform": "TikTok",
                        "title": title,
                        "url": url,
                        "channel": channel,
                        "thumbnail": thumbnail,
                        "views": None,
                        "duration": "",
                    })
                except Exception:
                    continue

            browser.close()

    except Exception as e:
        return [{"error": f"TikTok scraping gagal: {str(e)}", "platform": "TikTok"}]

    return results


def scrape_instagram(query: str, max_results: int = 10) -> list[dict]:
    selectors_config = _load_selectors().get("instagram", {})
    base_url = selectors_config.get("base_url", "https://www.instagram.com")
    hashtag = query.lstrip("#").replace(" ", "")
    search_url = f"{base_url}/explore/tags/{hashtag}/"
    sel = selectors_config.get("selectors", {})

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return [{"error": "Playwright tidak terinstall. Jalankan: pip install playwright && playwright install chromium"}]

    results = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                user_agent=random.choice(USER_AGENTS),
                viewport={"width": 1280, "height": 720},
            )
            page = context.new_page()
            page.goto(search_url, timeout=REQUEST_TIMEOUT * 1000)
            _random_delay()
            page.wait_for_timeout(3000)

            container_sel = sel.get("video_container", "article div div div div a")
            containers = page.query_selector_all(container_sel)

            for container in containers[:max_results]:
                try:
                    title_el = container.query_selector(sel.get("title", "span"))
                    title = title_el.inner_text() if title_el else ""

                    url = container.get_attribute(sel.get("url_attr", "href")) or ""
                    if url and not url.startswith("http"):
                        url = base_url + url

                    thumb_el = container.query_selector(sel.get("thumbnail", "img"))
                    thumbnail = thumb_el.get_attribute(sel.get("thumbnail_attr", "src")) if thumb_el else ""

                    results.append({
                        "platform": "Instagram",
                        "title": title,
                        "url": url,
                        "channel": "",
                        "thumbnail": thumbnail,
                        "views": None,
                        "duration": "",
                    })
                except Exception:
                    continue

            browser.close()

    except Exception as e:
        return [{"error": f"Instagram scraping gagal: {str(e)}", "platform": "Instagram"}]

    return results


SCRAPERS = {
    "YouTube": scrape_youtube,
    "TikTok": scrape_tiktok,
    "Instagram": scrape_instagram,
}


def search_videos(
    query: str,
    platforms: list[str],
    max_results_per_platform: int = 10,
) -> dict[str, list[dict]]:
    all_results = {}

    for platform in platforms:
        scraper = SCRAPERS.get(platform)
        if not scraper:
            all_results[platform] = [{"error": f"Platform '{platform}' tidak didukung.", "platform": platform}]
            continue

        try:
            results = scraper(query, max_results_per_platform)
            all_results[platform] = results
        except Exception as e:
            all_results[platform] = [{"error": f"Unexpected error: {str(e)}", "platform": platform}]

    return all_results
