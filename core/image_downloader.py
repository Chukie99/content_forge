"""Image downloader module for ContentForge.

Downloads images from free stock photo APIs (Pexels, Pixabay)
based on timeline keywords for video rendering.
"""

from __future__ import annotations

import os
import re
import time
from pathlib import Path
from typing import Callable

from core.logger import get_logger
from core.secure_store import secure_get

logger = get_logger("image_downloader")

_MIN_FILE_SIZE = 10 * 1024  # 10 KB
_MAX_WIDTH = 1920
_REQUEST_DELAY = 0.5  # seconds between API requests
_ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png"}


class ImageDownloader:
    """Downloads images from free stock photo APIs for video segments."""

    def __init__(self, download_dir: str = "output/images") -> None:
        self.download_dir = download_dir
        self.logger = logger
        os.makedirs(download_dir, exist_ok=True)

    def download_for_timeline(
        self,
        timeline: list[dict],
        keywords_per_segment: int = 3,
        progress_callback: Callable[[int, int, int], None] | None = None,
    ) -> dict:
        """Download images for all timeline segments.

        Args:
            timeline: List of timeline segment dicts from timeline engine.
            keywords_per_segment: Max keywords to search per segment.
            progress_callback: Called with (percent, segment_idx, total_segments).

        Returns:
            dict with keys: success, total_images, segments (mapping segment idx
            to list of image paths), error.
        """
        if not timeline:
            return {
                "success": False,
                "total_images": 0,
                "segments": {},
                "error": "Timeline kosong",
            }

        pexels_key = secure_get("pexels_api_key") or ""
        pixabay_key = secure_get("pixabay_api_key") or ""

        if not pexels_key and not pixabay_key:
            return {
                "success": False,
                "total_images": 0,
                "segments": {},
                "error": (
                    "Tidak ada API key. Set Pexels atau Pixabay API key "
                    "di Settings."
                ),
            }

        segments: dict[int, list[str]] = {}
        total_images = 0
        total = len(timeline)

        for idx, seg in enumerate(timeline):
            if progress_callback:
                pct = int((idx / total) * 100) if total > 0 else 0
                progress_callback(pct, idx, total)

            keywords = seg.get("keywords_en", [])[:keywords_per_segment]
            if not keywords:
                desc = seg.get("footage_description", "")
                if desc:
                    keywords = desc.split()[:keywords_per_segment]

            seg_dir = os.path.join(self.download_dir, f"segment_{idx + 1:02d}")
            os.makedirs(seg_dir, exist_ok=True)

            downloaded = self._download_for_keywords(
                keywords, seg_dir, pexels_key, pixabay_key
            )
            segments[idx] = downloaded
            total_images += len(downloaded)

        if progress_callback:
            progress_callback(100, total, total)

        self.logger.info(
            "Downloaded %d images across %d segments", total_images, total
        )
        return {
            "success": total_images > 0,
            "total_images": total_images,
            "segments": segments,
            "error": None if total_images > 0 else "Tidak ada gambar terunduh",
        }

    def download_by_keywords(
        self,
        keywords: list[str],
        max_images: int = 10,
    ) -> list[str]:
        """Download images by keywords from free sources.

        Args:
            keywords: List of search keywords.
            max_images: Maximum total images to download.

        Returns:
            List of downloaded file paths.
        """
        pexels_key = secure_get("pexels_api_key") or ""
        pixabay_key = secure_get("pixabay_api_key") or ""

        if not pexels_key and not pixabay_key:
            self.logger.warning("No API keys configured")
            return []

        all_paths: list[str] = []
        remaining = max_images

        for kw in keywords:
            if remaining <= 0:
                break
            count = min(remaining, 5)
            batch = self._download_for_keywords(
                [kw], self.download_dir, pexels_key, pixabay_key, count=count
            )
            all_paths.extend(batch)
            remaining -= len(batch)
            time.sleep(_REQUEST_DELAY)

        self.logger.info("download_by_keywords: %d images downloaded", len(all_paths))
        return all_paths

    # ── Internal helpers ──────────────────────────────────────────────

    def _download_for_keywords(
        self,
        keywords: list[str],
        target_dir: str,
        pexels_key: str,
        pixabay_key: str,
        count: int = 3,
    ) -> list[str]:
        """Try downloading images for a list of keywords, deduplicating."""
        downloaded: list[str] = []
        seen_names: set[str] = set()

        for kw in keywords:
            if len(downloaded) >= count:
                break

            results: list[dict] = []

            if pexels_key:
                results = self._download_from_pexels(kw, count=3, api_key=pexels_key)
                time.sleep(_REQUEST_DELAY)

            if not results and pixabay_key:
                results = self._download_from_pixabay(kw, count=3, api_key=pixabay_key)
                time.sleep(_REQUEST_DELAY)

            for item in results:
                if len(downloaded) >= count:
                    break
                url = item.get("url", "")
                if not url:
                    continue
                filename = self._get_unique_filename(kw, len(downloaded) + 1, seen_names)
                local_path = self._save_image(url, filename, target_dir)
                if local_path:
                    downloaded.append(local_path)

        return downloaded

    def _download_from_pexels(
        self, query: str, count: int = 5, api_key: str = ""
    ) -> list[dict]:
        """Search and download images from Pexels API.

        Free tier: 200 requests/month.
        """
        import requests as req

        if not api_key:
            return []

        try:
            resp = req.get(
                "https://api.pexels.com/v1/search",
                headers={"Authorization": api_key},
                params={"query": query, "per_page": count, "orientation": "landscape"},
                timeout=15,
            )
            if resp.status_code == 429:
                self.logger.warning("Pexels rate limit hit")
                return []
            if resp.status_code != 200:
                self.logger.warning("Pexels API %d for query '%s'", resp.status_code, query)
                return []

            data = resp.json()
            results = []
            for photo in data.get("photos", []):
                src = photo.get("src", {})
                url = src.get("large") or src.get("medium") or src.get("original")
                if url:
                    results.append({"url": url, "source": "pexels"})
            return results
        except Exception as e:
            self.logger.warning("Pexels request failed: %s", e)
            return []

    def _download_from_pixabay(
        self, query: str, count: int = 5, api_key: str = ""
    ) -> list[dict]:
        """Search and download images from Pixabay API.

        Free tier: 5000 requests/day.
        """
        import requests as req

        if not api_key:
            return []

        try:
            resp = req.get(
                "https://pixabay.com/api/",
                params={
                    "key": api_key,
                    "q": query,
                    "per_page": count,
                    "image_type": "photo",
                    "orientation": "horizontal",
                    "min_width": 800,
                },
                timeout=15,
            )
            if resp.status_code == 429:
                self.logger.warning("Pixabay rate limit hit")
                return []
            if resp.status_code != 200:
                self.logger.warning(
                    "Pixabay API %d for query '%s'", resp.status_code, query
                )
                return []

            data = resp.json()
            results = []
            for hit in data.get("hits", []):
                url = hit.get("largeImageURL") or hit.get("webformatURL")
                if url:
                    results.append({"url": url, "source": "pixabay"})
            return results
        except Exception as e:
            self.logger.warning("Pixabay request failed: %s", e)
            return []

    def _save_image(
        self, url: str, filename: str, target_dir: str
    ) -> str:
        """Download and save image, return local path or empty string."""
        import requests as req

        try:
            resp = req.get(url, stream=True, timeout=30)
            resp.raise_for_status()

            content_type = resp.headers.get("content-type", "")
            if "image" not in content_type and "octet-stream" not in content_type:
                self.logger.debug("Non-image content-type: %s", content_type)

            content = resp.content
            if len(content) < _MIN_FILE_SIZE:
                self.logger.debug("Skipping small file (%d bytes): %s", len(content), url)
                return ""

            ext = self._detect_extension(url, content_type)
            if ext not in _ALLOWED_EXTENSIONS:
                ext = ".jpg"

            save_path = os.path.join(target_dir, f"{filename}{ext}")
            with open(save_path, "wb") as f:
                f.write(content)

            self._resize_if_needed(save_path)
            self.logger.debug("Saved: %s", save_path)
            return save_path
        except req.exceptions.HTTPError as e:
            if e.response is not None and e.response.status_code == 429:
                self.logger.warning("Rate limit downloading: %s", url)
            else:
                self.logger.warning("HTTP error downloading %s: %s", url, e)
            return ""
        except Exception as e:
            self.logger.warning("Failed to download %s: %s", url, e)
            return ""

    def _get_unique_filename(
        self, keyword: str, index: int, seen: set[str]
    ) -> str:
        """Generate unique filename from keyword."""
        slug = re.sub(r"[^a-z0-9]+", "_", keyword.lower()).strip("_")
        slug = slug[:40]
        name = f"{slug}_{index:02d}"
        while name in seen:
            name = f"{slug}_{index:02d}_{len(seen)}"
        seen.add(name)
        return name

    def _detect_extension(self, url: str, content_type: str) -> str:
        """Detect file extension from URL or content-type."""
        ct_map = {
            "image/jpeg": ".jpg",
            "image/png": ".png",
            "image/webp": ".webp",
        }
        for ct, ext in ct_map.items():
            if ct in content_type:
                return ext

        url_path = url.split("?")[0]
        for ext in _ALLOWED_EXTENSIONS:
            if url_path.lower().endswith(ext):
                return ext

        return ".jpg"

    def _resize_if_needed(self, filepath: str) -> None:
        """Resize image if width exceeds max, skip tiny files."""
        try:
            from PIL import Image

            with Image.open(filepath) as img:
                w, h = img.size
                if w <= _MAX_WIDTH:
                    return
                ratio = _MAX_WIDTH / w
                new_size = (_MAX_WIDTH, int(h * ratio))
                img = img.resize(new_size, Image.Resampling.LANCZOS)
                img.save(filepath, quality=90, optimize=True)
                self.logger.debug("Resized %s to %dx%d", filepath, *new_size)
        except Exception as e:
            self.logger.debug("Resize failed for %s: %s", filepath, e)
