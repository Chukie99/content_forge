"""Real-time analytics module for ContentForge.

Fetches live metrics from YouTube Data API v3 and YouTube Analytics API,
syncing them into the local analytics database managed by AnalyticsManager.
"""

from __future__ import annotations

import threading
import time
from typing import TYPE_CHECKING, Optional

from core.logger import get_logger

if TYPE_CHECKING:
    from core.analytics import AnalyticsManager

logger = get_logger(__name__)

YOUTUBE_DATA_SCOPES = [
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/youtube",
]
YOUTUBE_ANALYTICS_SCOPES = [
    "https://www.googleapis.com/auth/yt-analytics.readonly",
    "https://www.googleapis.com/auth/yt-analytics-monetary.readonly",
]

API_SERVICE = "youtube"
API_VERSION = "v3"
ANALYTICS_API_SERVICE = "youtubeAnalytics"
ANALYTICS_API_VERSION = "v2"

CREDENTIALS_KEY = "youtube_realtime_credentials"


class RealtimeAnalyticsManager:
    """Fetches live YouTube metrics and syncs to local analytics storage."""

    def __init__(self) -> None:
        self.logger = logger
        self.youtube_service = None
        self.analytics_service = None
        self.credentials = None
        self._auto_update_running = False
        self._update_thread: Optional[threading.Thread] = None

    # ── Authentication ────────────────────────────────────────────────

    def authenticate(self, client_secrets_path: str | None = None) -> bool:
        """Authenticate with YouTube API using OAuth 2.0.

        Args:
            client_secrets_path: Path to client_secrets.json. If None,
                attempts to restore stored credentials.

        Returns:
            True if authentication succeeded.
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

        if not client_secrets_path:
            if self._load_stored_credentials():
                return True
            self.logger.warning("No stored credentials and no secrets path provided.")
            return False

        from pathlib import Path

        secrets_path = Path(client_secrets_path)
        if not secrets_path.exists():
            self.logger.error("Client secrets file not found: %s", client_secrets_path)
            return False

        try:
            flow = InstalledAppFlow.from_client_secrets_file(
                str(secrets_path), scopes=YOUTUBE_DATA_SCOPES
            )
            self.credentials = flow.run_local_server(
                port=0,
                prompt="consent",
                authorization_prompt_message="Authorize ContentForge to read your YouTube analytics.",
            )
            self._store_credentials()
            self._build_services()
            self.logger.info("YouTube analytics authentication successful.")
            return True
        except Exception as exc:
            self.logger.error("YouTube analytics auth failed: %s", exc, exc_info=True)
            return False

    def _load_stored_credentials(self) -> bool:
        """Restore credentials from secure_store and refresh if expired."""
        try:
            from google.oauth2.credentials import Credentials
            from google.auth.transport.requests import Request
        except ImportError:
            return False

        from core.secure_store import secure_get

        raw = secure_get(CREDENTIALS_KEY)
        if not raw:
            return False

        import json

        try:
            info = json.loads(raw)
            self.credentials = Credentials(
                token=info.get("token"),
                refresh_token=info.get("refresh_token"),
                token_uri=info.get("token_uri", "https://oauth2.googleapis.com/token"),
                client_id=info.get("client_id"),
                client_secret=info.get("client_secret"),
                scopes=info.get("scopes", YOUTUBE_DATA_SCOPES),
            )
            if self.credentials.expired and self.credentials.refresh_token:
                self.credentials.refresh(Request())
                self._store_credentials()
                self.logger.info("Refreshed expired YouTube analytics credentials.")
            if self.credentials.valid:
                self._build_services()
                return True
        except Exception as exc:
            self.logger.debug("Failed to restore stored analytics credentials: %s", exc)

        self.credentials = None
        return False

    def _store_credentials(self) -> None:
        """Persist current credentials to secure_store."""
        if not self.credentials:
            return
        import json
        from core.secure_store import secure_set

        try:
            info = {
                "token": self.credentials.token,
                "refresh_token": self.credentials.refresh_token,
                "token_uri": self.credentials.token_uri,
                "client_id": self.credentials.client_id,
                "client_secret": self.credentials.client_secret,
                "scopes": list(self.credentials.scopes or YOUTUBE_DATA_SCOPES),
            }
            secure_set(CREDENTIALS_KEY, json.dumps(info))
        except Exception as exc:
            self.logger.warning("Could not persist analytics credentials: %s", exc)

    def _build_services(self) -> None:
        """Build authenticated YouTube Data and Analytics API services."""
        if not self.credentials or not self.credentials.valid:
            return
        try:
            from googleapiclient.discovery import build

            self.youtube_service = build(
                API_SERVICE, API_VERSION, credentials=self.credentials
            )
            self.analytics_service = build(
                ANALYTICS_API_SERVICE,
                ANALYTICS_API_VERSION,
                credentials=self.credentials,
            )
        except Exception as exc:
            self.logger.error("Failed to build YouTube services: %s", exc)

    # ── Single video fetch ────────────────────────────────────────────

    def fetch_video_metrics(self, video_id: str) -> dict:
        """Fetch current metrics for a single video from YouTube.

        Returns:
            dict with views, likes, comments, favorites, duration, and
            title. Empty dict on failure.
        """
        if not self.youtube_service:
            self.logger.error("Not authenticated. Call authenticate() first.")
            return {}

        try:
            result = self.youtube_service.videos().list(
                part="statistics,contentDetails,snippet",
                id=video_id,
            ).execute()

            if not result.get("items"):
                self.logger.warning("No video found for ID: %s", video_id)
                return {}

            item = result["items"][0]
            stats = item.get("statistics", {})
            return {
                "video_id": video_id,
                "title": item.get("snippet", {}).get("title", ""),
                "views": int(stats.get("viewCount", 0)),
                "likes": int(stats.get("likeCount", 0)),
                "comments": int(stats.get("commentCount", 0)),
                "favorites": int(stats.get("favoriteCount", 0)),
                "duration": item.get("contentDetails", {}).get("duration", ""),
            }
        except Exception as e:
            self.logger.error("Failed to fetch metrics for %s: %s", video_id, e)
            return {}

    # ── Channel stats ─────────────────────────────────────────────────

    def fetch_channel_stats(self) -> dict:
        """Fetch channel-level statistics for the authenticated user.

        Returns:
            dict with subscribers, total_views, total_videos, and
            channel_title. Empty dict on failure.
        """
        if not self.youtube_service:
            self.logger.error("Not authenticated. Call authenticate() first.")
            return {}

        try:
            result = self.youtube_service.channels().list(
                part="statistics,snippet",
                mine=True,
            ).execute()

            if not result.get("items"):
                self.logger.warning("No channel found for authenticated user.")
                return {}

            item = result["items"][0]
            stats = item.get("statistics", {})
            return {
                "channel_id": item.get("id", ""),
                "channel_title": item.get("snippet", {}).get("title", ""),
                "subscribers": int(stats.get("subscriberCount", 0)),
                "total_views": int(stats.get("viewCount", 0)),
                "total_videos": int(stats.get("videoCount", 0)),
            }
        except Exception as e:
            self.logger.error("Failed to fetch channel stats: %s", e)
            return {}

    # ── Recent videos ─────────────────────────────────────────────────

    def fetch_recent_videos(self, max_results: int = 10) -> list[dict]:
        """Fetch recent uploaded videos with their metrics.

        Returns:
            List of dicts, each containing video_id, title, views,
            likes, comments, published_at.
        """
        if not self.youtube_service:
            self.logger.error("Not authenticated. Call authenticate() first.")
            return []

        try:
            result = self.youtube_service.search().list(
                part="snippet",
                forMine=True,
                type="video",
                order="date",
                maxResults=min(max_results, 50),
            ).execute()

            items = result.get("items", [])
            if not items:
                return []

            video_ids = [item["id"]["videoId"] for item in items]
            video_details = self._fetch_video_details_batch(video_ids)

            videos = []
            for item in items:
                vid = item["id"]["videoId"]
                snippet = item.get("snippet", {})
                details = video_details.get(vid, {})
                videos.append({
                    "video_id": vid,
                    "title": snippet.get("title", ""),
                    "published_at": snippet.get("publishedAt", ""),
                    "views": details.get("views", 0),
                    "likes": details.get("likes", 0),
                    "comments": details.get("comments", 0),
                })

            return videos
        except Exception as e:
            self.logger.error("Failed to fetch recent videos: %s", e)
            return []

    def _fetch_video_details_batch(self, video_ids: list[str]) -> dict:
        """Fetch statistics for multiple videos in one API call.

        Returns:
            Dict mapping video_id to its stats sub-dict.
        """
        if not video_ids or not self.youtube_service:
            return {}

        try:
            result = self.youtube_service.videos().list(
                part="statistics",
                id=",".join(video_ids),
            ).execute()

            details = {}
            for item in result.get("items", []):
                vid = item["id"]
                stats = item.get("statistics", {})
                details[vid] = {
                    "views": int(stats.get("viewCount", 0)),
                    "likes": int(stats.get("likeCount", 0)),
                    "comments": int(stats.get("commentCount", 0)),
                }
            return details
        except Exception as e:
            self.logger.error("Failed to fetch video details batch: %s", e)
            return {}

    # ── Batch sync ────────────────────────────────────────────────────

    def sync_all_videos(self, analytics_manager: AnalyticsManager) -> dict:
        """Sync all uploaded videos' metrics to the local analytics DB.

        Returns:
            dict with synced count, error count, total processed, and
            per-video details.
        """
        videos = self.fetch_recent_videos(max_results=50)
        synced = 0
        errors = 0
        details = []

        for video in videos:
            try:
                video_id = video["video_id"]
                metrics = self.fetch_video_metrics(video_id)

                if metrics:
                    analytics_manager.add_video_record(
                        video_id=video_id,
                        title=metrics.get("title", video.get("title", "")),
                        platform="youtube",
                        publish_date=video.get("published_at", "")[:10],
                    )
                    analytics_manager.update_metrics(
                        video_id=video_id,
                        views=metrics.get("views", 0),
                        likes=metrics.get("likes", 0),
                        comments=metrics.get("comments", 0),
                    )
                    synced += 1
                    details.append({"video_id": video_id, "status": "synced"})
                else:
                    errors += 1
                    details.append({"video_id": video_id, "status": "no_data"})
            except Exception as e:
                self.logger.error("Failed to sync %s: %s", video.get("video_id", "?"), e)
                errors += 1
                details.append({"video_id": video.get("video_id", "?"), "status": "error", "error": str(e)})

        result = {
            "synced": synced,
            "errors": errors,
            "total": len(videos),
            "details": details,
        }
        self.logger.info("Sync complete: %d synced, %d errors, %d total", synced, errors, len(videos))
        return result

    # ── YouTube Analytics API (advanced metrics) ──────────────────────

    def fetch_youtube_analytics(self, video_id: str) -> dict:
        """Fetch detailed analytics via the YouTube Analytics API.

        Requires the YouTube Analytics API to be enabled in Google Cloud.

        Returns:
            dict with watch_time_minutes, avg_view_duration,
            retention_rate, estimated_minutes_watched, and
            average_view_percentage. Empty dict on failure.
        """
        if not self.analytics_service:
            self.logger.error("Analytics service not available. Authenticate first.")
            return {}

        try:
            from datetime import datetime, timedelta

            end_date = datetime.now().strftime("%Y-%m-%d")
            start_date = (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")

            result = self.analytics_service.reports().query(
                ids="channel==MINE",
                startDate=start_date,
                endDate=end_date,
                metrics="estimatedMinutesWatched,averageViewDuration,averageViewPercentage,views,likes,comments",
                filters=f"video=={video_id}",
            ).execute()

            rows = result.get("rows", [])
            if not rows:
                return {}

            headers = [col["name"] for col in result.get("columnHeaders", [])]
            values = rows[0]

            data = dict(zip(headers, values))
            return {
                "video_id": video_id,
                "estimated_minutes_watched": data.get("estimatedMinutesWatched", 0),
                "avg_view_duration": data.get("averageViewDuration", 0),
                "avg_view_percentage": data.get("averageViewPercentage", 0),
                "views": data.get("views", 0),
                "likes": data.get("likes", 0),
                "comments": data.get("comments", 0),
            }
        except Exception as e:
            self.logger.error("Failed to fetch YouTube analytics for %s: %s", video_id, e)
            return {}

    # ── Background auto-update ────────────────────────────────────────

    def auto_update(
        self,
        analytics_manager: AnalyticsManager,
        interval_minutes: int = 60,
    ) -> None:
        """Start a background thread that periodically syncs metrics.

        Args:
            analytics_manager: The local analytics manager to update.
            interval_minutes: Minutes between sync cycles.
        """
        if self._auto_update_running:
            self.logger.warning("Auto-update already running.")
            return

        self._auto_update_running = True

        def _update_loop() -> None:
            while self._auto_update_running:
                try:
                    self.sync_all_videos(analytics_manager)
                except Exception as e:
                    self.logger.error("Auto-update sync failed: %s", e)

                # Sleep in small increments so we can respond to stop
                elapsed = 0
                sleep_seconds = interval_minutes * 60
                while elapsed < sleep_seconds and self._auto_update_running:
                    time.sleep(min(5, sleep_seconds - elapsed))
                    elapsed += 5

        self._update_thread = threading.Thread(
            target=_update_loop, daemon=True, name="realtime-analytics-updater"
        )
        self._update_thread.start()
        self.logger.info("Auto-update started (interval: %d minutes)", interval_minutes)

    def stop_auto_update(self) -> None:
        """Signal the auto-update thread to stop."""
        if not self._auto_update_running:
            return
        self._auto_update_running = False
        if self._update_thread and self._update_thread.is_alive():
            self._update_thread.join(timeout=10)
        self._update_thread = None
        self.logger.info("Auto-update stopped.")

    @property
    def is_running(self) -> bool:
        """Whether the auto-update thread is currently active."""
        return self._auto_update_running and self._update_thread is not None and self._update_thread.is_alive()
