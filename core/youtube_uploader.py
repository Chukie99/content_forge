"""
YouTube Upload Module for ContentForge

Automates video uploads to YouTube using Data API v3 with OAuth 2.0 authentication.
Supports resumable chunked uploads, thumbnail setting, and SEO metadata integration.

Usage:
    from core.youtube_uploader import YouTubeUploader

    uploader = YouTubeUploader()
    if uploader.authenticate():
        result = uploader.upload_video(
            video_path="output.mp4",
            title="My Video",
            description="Description here",
            tags=["tag1", "tag2"],
        )
"""

import json
import logging
import os
import time
from pathlib import Path
from typing import Any, Callable, Optional

from core.logger import get_logger
from core.secure_store import secure_get, secure_set

logger = get_logger(__name__)

YOUTUBE_SCOPES = ["https://www.googleapis.com/auth/youtube.upload",
                   "https://www.googleapis.com/auth/youtube"]
CLIENT_SECRETS_KEY = "youtube_client_secrets"
CREDENTIALS_KEY = "youtube_credentials"
UPLOAD_API_SERVICE = "youtube"
UPLOAD_API_VERSION = "v3"
DEFAULT_CATEGORY = "22"  # People & Blogs
SUPPORTED_FORMATS = {".mp4", ".avi", ".mov", ".mkv", ".webm", ".flv", ".wmv"}
THUMBNAIL_SIZE = (1280, 720)
THUMBNAIL_MAX_BYTES = 2 * 1024 * 1024  # 2 MB
UPLOAD_CHUNK_SIZE = 10 * 1024 * 1024  # 10 MB
MAX_RETRIES = 3
RETRY_BASE_DELAY = 5  # seconds


def _build_upload_result(
    success: bool,
    video_id: str = "",
    url: str = "",
    error: str = "",
) -> dict:
    """Build a standardized upload result dict."""
    return {
        "success": success,
        "video_id": video_id,
        "url": url,
        "error": error,
    }


class YouTubeUploader:
    """Handles OAuth 2.0 authentication and video uploads to YouTube.

    Attributes:
        logger: Module-level logger instance.
        credentials: Active Google OAuth credentials, or None.
    """

    def __init__(self) -> None:
        self.logger = get_logger(__name__)
        self.credentials = None

    # ── Authentication ────────────────────────────────────────────────

    def authenticate(self, client_secrets_path: Optional[str] = None) -> bool:
        """Authenticate with YouTube API using OAuth 2.0.

        Args:
            client_secrets_path: Path to client_secrets.json downloaded from
                Google Cloud Console. If None, looks for stored credentials.

        Returns:
            True if authentication succeeded, False otherwise.
        """
        try:
            from google_auth_oauthlib.flow import InstalledAppFlow
            from google.auth.transport.requests import Request
        except ImportError:
            self.logger.error(
                "google-auth-oauthlib not installed. "
                "Run: pip install google-auth-oauthlib"
            )
            return False

        # Attempt to restore previously stored credentials
        if not client_secrets_path:
            if self._load_stored_credentials():
                return True
            self.logger.warning("No stored credentials found and no secrets path provided.")
            return False

        secrets_path = Path(client_secrets_path)
        if not secrets_path.exists():
            self.logger.error("Client secrets file not found: %s", client_secrets_path)
            return False

        try:
            flow = InstalledAppFlow.from_client_secrets_file(
                str(secrets_path), scopes=YOUTUBE_SCOPES
            )
            self.credentials = flow.run_local_server(
                port=0,
                prompt="consent",
                authorization_prompt_message="Authorize ContentForge to access your YouTube account.",
            )
            self._store_credentials()
            self.logger.info("YouTube authentication successful.")
            return True
        except Exception as exc:
            self.logger.error("YouTube authentication failed: %s", exc, exc_info=True)
            return False

    def _load_stored_credentials(self) -> bool:
        """Try to load credentials from secure_store and refresh if expired."""
        try:
            from google.oauth2.credentials import Credentials
            from google.auth.transport.requests import Request
        except ImportError:
            return False

        raw = secure_get(CREDENTIALS_KEY)
        if not raw:
            return False

        try:
            info = json.loads(raw)
            self.credentials = Credentials(
                token=info.get("token"),
                refresh_token=info.get("refresh_token"),
                token_uri=info.get("token_uri", "https://oauth2.googleapis.com/token"),
                client_id=info.get("client_id"),
                client_secret=info.get("client_secret"),
                scopes=info.get("scopes", YOUTUBE_SCOPES),
            )
            if self.credentials.expired and self.credentials.refresh_token:
                self.credentials.refresh(Request())
                self._store_credentials()
                self.logger.info("Refreshed expired YouTube credentials.")
            if self.credentials.valid:
                return True
        except Exception as exc:
            self.logger.debug("Failed to restore stored credentials: %s", exc)

        self.credentials = None
        return False

    def _store_credentials(self) -> None:
        """Persist current credentials to secure_store."""
        if not self.credentials:
            return
        try:
            info = {
                "token": self.credentials.token,
                "refresh_token": self.credentials.refresh_token,
                "token_uri": self.credentials.token_uri,
                "client_id": self.credentials.client_id,
                "client_secret": self.credentials.client_secret,
                "scopes": list(self.credentials.scopes or YOUTUBE_SCOPES),
            }
            secure_set(CREDENTIALS_KEY, json.dumps(info))
        except Exception as exc:
            self.logger.warning("Could not persist YouTube credentials: %s", exc)

    # ── Service builder ───────────────────────────────────────────────

    def _get_authenticated_service(self):
        """Get an authenticated YouTube API service object.

        Returns:
            googleapiclient.discovery.Resource for the YouTube Data API v3.

        Raises:
            RuntimeError: If authentication has not been performed.
        """
        if not self.credentials or not self.credentials.valid:
            raise RuntimeError("Not authenticated. Call authenticate() first.")

        from googleapiclient.discovery import build

        return build(UPLOAD_API_SERVICE, UPLOAD_API_VERSION, credentials=self.credentials)

    # ── Video upload ──────────────────────────────────────────────────

    def upload_video(
        self,
        video_path: str,
        title: str,
        description: str,
        tags: list[str],
        category_id: str = DEFAULT_CATEGORY,
        privacy_status: str = "private",
        thumbnail_path: Optional[str] = None,
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ) -> dict:
        """Upload a video file to YouTube.

        Args:
            video_path: Local path to the video file.
            title: Video title (max 100 chars).
            description: Video description.
            tags: List of keyword tags.
            category_id: YouTube category ID (default 22 = People & Blogs).
            privacy_status: One of 'private', 'unlisted', or 'public'.
            thumbnail_path: Optional path to a thumbnail image (JPG/PNG/GIF).
            progress_callback: Optional ``fn(bytes_sent, total_bytes)`` called
                during chunked upload.

        Returns:
            dict with keys: success, video_id, url, error.
        """
        video_file = Path(video_path)
        if not video_file.exists():
            msg = f"Video file not found: {video_path}"
            self.logger.error(msg)
            return _build_upload_result(success=False, error=msg)

        suffix = video_file.suffix.lower()
        if suffix not in SUPPORTED_FORMATS:
            msg = f"Unsupported video format: {suffix}. Supported: {', '.join(sorted(SUPPORTED_FORMATS))}"
            self.logger.error(msg)
            return _build_upload_result(success=False, error=msg)

        if privacy_status not in ("private", "unlisted", "public"):
            msg = f"Invalid privacy_status: {privacy_status!r}. Must be private, unlisted, or public."
            self.logger.error(msg)
            return _build_upload_result(success=False, error=msg)

        try:
            youtube = self._get_authenticated_service()
        except RuntimeError as exc:
            return _build_upload_result(success=False, error=str(exc))

        body = {
            "snippet": {
                "title": (title or "Untitled")[:100],
                "description": description or "",
                "tags": tags or [],
                "categoryId": category_id,
            },
            "status": {
                "privacyStatus": privacy_status,
                "selfDeclaredMadeForKids": False,
            },
        }

        try:
            from googleapiclient.http import MediaFileUpload
        except ImportError:
            msg = "google-api-python-client not installed."
            self.logger.error(msg)
            return _build_upload_result(success=False, error=msg)

        media = MediaFileUpload(
            str(video_file),
            mimetype=f"video/{suffix.lstrip('.')}",
            resumable=True,
            chunksize=UPLOAD_CHUNK_SIZE,
        )

        request = youtube.videos().insert(
            part="snippet,status",
            body=body,
            media_body=media,
        )

        video_id, error = self._upload_with_retries(request, progress_callback)

        if not video_id:
            return _build_upload_result(success=False, error=error or "Upload failed with no error.")

        url = f"https://www.youtube.com/watch?v={video_id}"
        self.logger.info("Upload successful: %s", url)

        # Optionally set thumbnail
        if thumbnail_path:
            thumb_ok = self.set_thumbnail(video_id, thumbnail_path)
            if not thumb_ok:
                self.logger.warning("Thumbnail upload failed for %s.", video_id)

        return _build_upload_result(success=True, video_id=video_id, url=url)

    def _upload_with_retries(
        self,
        request,
        progress_callback: Optional[Callable[[int, int], None]] = None,
        retries: int = MAX_RETRIES,
    ) -> tuple[str, str]:
        """Execute a resumable upload with retry logic.

        Args:
            request: A ``MediaIoBaseUpload`` request from the YouTube client.
            progress_callback: Optional progress callback.
            retries: Maximum number of retry attempts.

        Returns:
            Tuple of (video_id, error_message). On success error_message is empty.
        """
        response = None
        error = None

        for attempt in range(retries):
            try:
                status, response = request.next_chunk()
                if progress_callback and response:
                    total = response.get("contentDetails", {}).get("videoDetails", {}).get("lengthSeconds", 0)
                    progress_callback(0, int(total) if total else 0)
                if response:
                    video_id = response.get("id", "")
                    if video_id:
                        return video_id, ""
                    return "", "Upload completed but no video ID in response."
            except Exception as exc:
                error = str(exc)
                self.logger.warning("Upload attempt %d/%d failed: %s", attempt + 1, retries, exc)

                if attempt < retries - 1:
                    delay = RETRY_BASE_DELAY * (2 ** attempt)
                    self.logger.info("Retrying in %d seconds...", delay)
                    time.sleep(delay)

        return "", error or "Upload failed after all retries."

    # ── Thumbnail ─────────────────────────────────────────────────────

    def set_thumbnail(self, video_id: str, thumbnail_path: str) -> bool:
        """Set a custom thumbnail for an uploaded video.

        Args:
            video_id: The YouTube video ID.
            thumbnail_path: Path to a JPG, PNG, or GIF image.

        Returns:
            True if the thumbnail was set successfully.
        """
        thumb_file = Path(thumbnail_path)
        if not thumb_file.exists():
            self.logger.error("Thumbnail file not found: %s", thumbnail_path)
            return False

        valid_exts = {".jpg", ".jpeg", ".png", ".gif"}
        if thumb_file.suffix.lower() not in valid_exts:
            self.logger.error("Unsupported thumbnail format: %s", thumb_file.suffix)
            return False

        try:
            from PIL import Image
        except ImportError:
            self.logger.warning("Pillow not installed; skipping thumbnail resize.")
            resized_path = str(thumb_file)
        else:
            resized_path = self._resize_thumbnail(thumb_file)

        try:
            youtube = self._get_authenticated_service()
            from googleapiclient.http import MediaFileUpload

            media = MediaFileUpload(resized_path, mimetype="image/jpeg", resumable=False)
            youtube.thumbnails().set(videoId=video_id, media_body=media).execute()
            self.logger.info("Thumbnail set for video %s.", video_id)
            return True
        except Exception as exc:
            self.logger.error("Failed to set thumbnail: %s", exc, exc_info=True)
            return False
        finally:
            if resized_path != str(thumb_file) and os.path.exists(resized_path):
                os.remove(resized_path)

    def _resize_thumbnail(self, source_path: Path) -> str:
        """Resize thumbnail to YouTube specs (1280x720) and return temp path.

        Args:
            source_path: Path to the source image.

        Returns:
            Path to the resized JPEG image (caller should clean up).
        """
        import tempfile
        from PIL import Image

        img = Image.open(source_path)
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGB")

        img = img.resize(THUMBNAIL_SIZE, Image.Resampling.LANCZOS)

        tmp = tempfile.NamedTemporaryFile(suffix=".jpg", delete=False)
        tmp.close()

        # Convert RGBA to RGB for JPEG compatibility
        if img.mode == "RGBA":
            background = Image.new("RGB", img.size, (0, 0, 0))
            background.paste(img, mask=img.split()[3])
            img = background

        img.save(tmp.name, "JPEG", quality=90)
        return tmp.name

    # ── SEO integration ───────────────────────────────────────────────

    def upload_with_seo(
        self,
        video_path: str,
        seo_data: dict[str, Any],
        thumbnail_path: Optional[str] = None,
        privacy_status: str = "private",
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ) -> dict:
        """Upload a video using SEO metadata generated by ContentForge.

        Args:
            video_path: Local path to the video file.
            seo_data: SEO dict with keys: titles, description, keywords, hashtags.
            thumbnail_path: Optional thumbnail image path.
            privacy_status: YouTube privacy setting.
            progress_callback: Optional progress callback.

        Returns:
            Standard upload result dict.
        """
        titles = seo_data.get("titles", ["Untitled"])
        title = titles[0] if titles else "Untitled"

        description = seo_data.get("description", "")
        keywords = seo_data.get("keywords", [])
        hashtags = seo_data.get("hashtags", [])

        # Append hashtags to description for discoverability
        if hashtags:
            hashtag_str = " ".join(f"#{h}" for h in hashtags)
            description = f"{description}\n\n{hashtag_str}".strip()

        tags = keywords + [f"#{h}" for h in hashtags]
        # Deduplicate while preserving order
        seen: set[str] = set()
        unique_tags: list[str] = []
        for t in tags:
            if t.lower() not in seen:
                seen.add(t.lower())
                unique_tags.append(t)

        return self.upload_video(
            video_path=video_path,
            title=title,
            description=description,
            tags=unique_tags,
            thumbnail_path=thumbnail_path,
            privacy_status=privacy_status,
            progress_callback=progress_callback,
        )
