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


def generate_keywords(script_text: str) -> tuple[list[str], dict, str | None, str | None]:
    system_prompt = (
        "You are a video production assistant. Your job is to generate search keywords "
        "for finding stock footage, b-roll, and visual references for a video.\n\n"
        "From the given script, generate 15-20 keywords across these categories:\n"
        "1. VISUAL OBJECTS (5-6): Specific objects, people, animals, items visible on screen\n"
        "2. ACTIONS (4-5): What is happening, movements, activities\n"
        "3. SETTINGS (3-4): Locations, environments, backgrounds\n"
        "4. MOOD (2-3): Atmosphere, emotions, tones\n\n"
        "Output ONLY a JSON object with these 4 arrays. Nothing else.\n"
        'Example: {"visual": ["car crash", "police car"], "action": ["running", "arrested"], '
        '"setting": ["street night", "courtroom"], "mood": ["tense", "dramatic"]}'
    )
    user_prompt = f"Generate footage search keywords from this video script:\n\n{script_text[:2000]}"

    raw, provider, error = chat_completion(system_prompt, user_prompt, temperature=0.3)
    if raw is None:
        return [], {}, provider, error

    code_block = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL)
    search_text = code_block.group(1) if code_block else raw

    match = re.search(r"\{.*\}", search_text, re.DOTALL)
    if not match:
        return [], {}, provider, None

    try:
        data = json.loads(match.group(0))
        if isinstance(data, dict):
            categorized = {}
            all_kws = []
            for key in ("visual", "action", "setting", "mood"):
                items = data.get(key, [])
                if isinstance(items, list):
                    kws = [str(k) for k in items if k]
                    categorized[key] = kws
                    all_kws.extend(kws)
            if all_kws:
                return all_kws, categorized, provider, None
    except json.JSONDecodeError:
        pass

    return [], {}, provider, None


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
    from core.secure_store import secure_get
    if secure_get("scraping_tiktok_enabled") != "1":
        return [{"error": "TikTok scraping dinonaktifkan. Aktifkan di Settings untuk menggunakannya.", "platform": "TikTok"}]

    selectors_config = _load_selectors().get("tiktok", {})
    base_url = selectors_config.get("base_url", "https://www.tiktok.com")
    search_url = selectors_config.get("search_url", "").replace("{query}", quote_plus(query))
    sel = selectors_config.get("selectors", {})

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return [{"error": "Playwright tidak terinstall. Jalankan: pip install playwright && playwright install chromium", "platform": "TikTok"}]

    results = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                context = browser.new_context(
                    user_agent=random.choice(USER_AGENTS),
                    viewport={"width": 1280, "height": 720},
                )
                page = context.new_page()
                try:
                    page.goto(search_url, timeout=REQUEST_TIMEOUT * 1000)
                except Exception as e:
                    return [{"error": f"TikTok: Gagal memuat halaman ({e}). Fitur ini bergantung pada struktur website pihak ketiga dan bisa gagal sewaktu-waktu.", "platform": "TikTok"}]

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
            finally:
                browser.close()

    except Exception as e:
        return [{"error": f"TikTok scraping gagal: {str(e)}. Fitur ini bergantung pada struktur website pihak ketiga dan bisa gagal sewaktu-waktu.", "platform": "TikTok"}]

    if not results:
        return [{"error": "TikTok: Tidak ditemukan hasil. Struktur website mungkin berubah. Coba lagi nanti.", "platform": "TikTok"}]

    return results


def scrape_instagram(query: str, max_results: int = 10) -> list[dict]:
    from core.secure_store import secure_get
    if secure_get("scraping_instagram_enabled") != "1":
        return [{"error": "Instagram scraping dinonaktifkan. Aktifkan di Settings untuk menggunakannya.", "platform": "Instagram"}]

    selectors_config = _load_selectors().get("instagram", {})
    base_url = selectors_config.get("base_url", "https://www.instagram.com")
    hashtag = quote_plus(query.lstrip("#").replace(" ", ""))
    search_url = f"{base_url}/explore/tags/{hashtag}/"
    sel = selectors_config.get("selectors", {})

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return [{"error": "Playwright tidak terinstall. Jalankan: pip install playwright && playwright install chromium", "platform": "Instagram"}]

    results = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                context = browser.new_context(
                    user_agent=random.choice(USER_AGENTS),
                    viewport={"width": 1280, "height": 720},
                )
                page = context.new_page()
                try:
                    page.goto(search_url, timeout=REQUEST_TIMEOUT * 1000)
                except Exception as e:
                    return [{"error": f"Instagram: Gagal memuat halaman ({e}). Fitur ini bergantung pada struktur website pihak ketiga dan bisa gagal sewaktu-waktu.", "platform": "Instagram"}]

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
            finally:
                browser.close()

    except Exception as e:
        return [{"error": f"Instagram scraping gagal: {str(e)}. Fitur ini bergantung pada struktur website pihak ketiga dan bisa gagal sewaktu-waktu.", "platform": "Instagram"}]

    if not results:
        return [{"error": "Instagram: Tidak ditemukan hasil. Struktur website mungkin berubah. Coba lagi nanti.", "platform": "Instagram"}]

    return results


def scrape_pexels(query: str, max_results: int = 10) -> list[dict]:
    from core.secure_store import secure_get
    api_key = secure_get("pexels_api_key")
    if not api_key or not api_key.strip():
        return [{"error": "Pexels API key belum diisi. Buka File \u2192 Settings untuk mengatur API key.", "platform": "Pexels"}]

    try:
        resp = requests.get(
            "https://api.pexels.com/videos/search",
            headers={"Authorization": api_key.strip()},
            params={"query": query, "per_page": max_results},
            timeout=REQUEST_TIMEOUT,
        )
        if resp.status_code == 401:
            return [{"error": "Pexels API key tidak valid. Periksa di Settings.", "platform": "Pexels"}]
        if resp.status_code == 429:
            return [{"error": "Pexels API rate limit terlampaui. Coba lagi nanti.", "platform": "Pexels"}]
        resp.raise_for_status()
        data = resp.json()
        results = []
        for video in data.get("videos", []):
            video_files = video.get("video_files", [])
            direct_url = ""
            for vf in video_files:
                if vf.get("file_type", "").startswith("video/mp4") and vf.get("quality") == "hd":
                    direct_url = vf.get("link", "")
                    break
            if not direct_url and video_files:
                direct_url = video_files[0].get("link", "")

            duration = video.get("duration", 0)
            mins = int(duration) // 60
            secs = int(duration) % 60
            duration_str = f"{mins}:{secs:02d}" if mins > 0 else f"{secs}s"

            tags = video.get("tags", [])

            results.append({
                "platform": "Pexels",
                "title": f"{query} \u2014 Pexels Video",
                "url": video.get("url", ""),
                "channel": "Pexels (Free Stock Videos)",
                "thumbnail": video.get("image", ""),
                "views": None,
                "duration": duration_str,
                "direct_video_url": direct_url,
                "video_id": video.get("id"),
                "tags": tags,
                "downloadable": bool(direct_url),
            })
        return results
    except requests.Timeout:
        return [{"error": "Pexels API timeout. Coba lagi.", "platform": "Pexels"}]
    except requests.ConnectionError:
        return [{"error": "Koneksi ke Pexels API gagal.", "platform": "Pexels"}]
    except requests.HTTPError as e:
        return [{"error": f"Pexels API error: {e}", "platform": "Pexels"}]
    except Exception as e:
        return [{"error": f"Unexpected error: {e}", "platform": "Pexels"}]


def scrape_pixabay(query: str, max_results: int = 10) -> list[dict]:
    from core.secure_store import secure_get
    api_key = secure_get("pixabay_api_key")
    if not api_key or not api_key.strip():
        return [{"error": "Pixabay API key belum diisi. Buka File \u2192 Settings untuk mengatur API key.", "platform": "Pixabay"}]

    try:
        resp = requests.get(
            "https://pixabay.com/api/videos/",
            params={"key": api_key.strip(), "q": query, "per_page": max_results},
            timeout=REQUEST_TIMEOUT,
        )
        if resp.status_code == 400:
            return [{"error": "Pixabay API key tidak valid. Periksa di Settings.", "platform": "Pixabay"}]
        resp.raise_for_status()
        data = resp.json()
        results = []
        for hit in data.get("hits", []):
            videos = hit.get("videos", {})
            direct_url = ""
            for quality in ("large", "medium", "small", "tiny"):
                vid = videos.get(quality, {})
                if vid.get("url"):
                    direct_url = vid["url"]
                    break

            duration = hit.get("duration", 0)
            mins = int(duration) // 60
            secs = int(duration) % 60
            duration_str = f"{mins}:{secs:02d}" if mins > 0 else f"{secs}s"

            results.append({
                "platform": "Pixabay",
                "title": hit.get("tags", query),
                "url": hit.get("pageURL", ""),
                "channel": "Pixabay (Free Stock Videos)",
                "thumbnail": hit.get("userImageURL", ""),
                "views": hit.get("views"),
                "duration": duration_str,
                "direct_video_url": direct_url,
                "video_id": hit.get("id"),
                "tags": hit.get("tags", "").split(", ") if isinstance(hit.get("tags"), str) else hit.get("tags", []),
                "downloadable": bool(direct_url),
            })
        return results
    except requests.Timeout:
        return [{"error": "Pixabay API timeout. Coba lagi.", "platform": "Pixabay"}]
    except requests.ConnectionError:
        return [{"error": "Koneksi ke Pixabay API gagal.", "platform": "Pixabay"}]
    except requests.HTTPError as e:
        return [{"error": f"Pixabay API error: {e}", "platform": "Pixabay"}]
    except Exception as e:
        return [{"error": f"Unexpected error: {e}", "platform": "Pixabay"}]


def scrape_x(query: str, max_results: int = 10) -> list[dict]:
    url = f"https://x.com/search?q={quote_plus(query)}&src=typed_query&f=video"
    return [{
        "platform": "X",
        "title": f"X/Twitter: {query}",
        "url": url,
        "channel": "X/Twitter Search",
        "thumbnail": "",
        "views": None,
        "duration": "",
    }]


SCRAPERS = {
    "YouTube": scrape_youtube,
    "TikTok": scrape_tiktok,
    "Instagram": scrape_instagram,
    "Pexels": scrape_pexels,
    "Pixabay": scrape_pixabay,
    "X": scrape_x,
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
