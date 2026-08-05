"""Unit tests for core.youtube_uploader module."""
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.youtube_uploader import (
    YouTubeUploader,
    _build_upload_result,
    DEFAULT_CATEGORY,
    SUPPORTED_FORMATS,
    THUMBNAIL_SIZE,
    YOUTUBE_SCOPES,
)


class TestBuildUploadResult:
    def test_success_with_id(self):
        result = _build_upload_result(success=True, video_id="abc123", url="https://yt/abc123")
        assert result["success"] is True
        assert result["video_id"] == "abc123"
        assert result["url"] == "https://yt/abc123"
        assert result["error"] == ""

    def test_failure_with_error(self):
        result = _build_upload_result(success=False, error="not found")
        assert result["success"] is False
        assert result["video_id"] == ""
        assert result["error"] == "not found"

    def test_default_empty_values(self):
        result = _build_upload_result(success=False)
        assert result["success"] is False
        assert result["video_id"] == ""
        assert result["url"] == ""
        assert result["error"] == ""


class TestYouTubeUploaderInstantiation:
    def test_creates_instance(self):
        uploader = YouTubeUploader()
        assert uploader is not None

    def test_logger_is_set(self):
        uploader = YouTubeUploader()
        assert uploader.logger is not None
        assert "youtube_uploader" in uploader.logger.name.lower() or "youtube" in uploader.logger.name.lower()

    def test_credentials_none_by_default(self):
        uploader = YouTubeUploader()
        assert uploader.credentials is None


class TestMethodSignatures:
    def setup_method(self):
        self.uploader = YouTubeUploader()

    def test_authenticate_accepts_optional_path(self):
        import inspect
        sig = inspect.signature(self.uploader.authenticate)
        params = list(sig.parameters.keys())
        assert "client_secrets_path" in params

    def test_upload_video_accepts_expected_params(self):
        import inspect
        sig = inspect.signature(self.uploader.upload_video)
        params = list(sig.parameters.keys())
        assert "video_path" in params
        assert "title" in params
        assert "description" in params
        assert "tags" in params
        assert "category_id" in params
        assert "privacy_status" in params
        assert "thumbnail_path" in params
        assert "progress_callback" in params

    def test_set_thumbnail_accepts_video_id_and_path(self):
        import inspect
        sig = inspect.signature(self.uploader.set_thumbnail)
        params = list(sig.parameters.keys())
        assert "video_id" in params
        assert "thumbnail_path" in params

    def test_upload_with_seo_accepts_expected_params(self):
        import inspect
        sig = inspect.signature(self.uploader.upload_with_seo)
        params = list(sig.parameters.keys())
        assert "video_path" in params
        assert "seo_data" in params
        assert "thumbnail_path" in params
        assert "privacy_status" in params
        assert "progress_callback" in params


class TestUploadResultStructure:
    def test_upload_video_missing_file(self):
        uploader = YouTubeUploader()
        result = uploader.upload_video(
            video_path="/nonexistent/video.mp4",
            title="Test",
            description="Desc",
            tags=["tag1"],
        )
        assert isinstance(result, dict)
        assert "success" in result
        assert "video_id" in result
        assert "url" in result
        assert "error" in result
        assert result["success"] is False
        assert "not found" in result["error"].lower()

    def test_upload_video_unsupported_format(self):
        uploader = YouTubeUploader()
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
            f.write(b"not a video")
            tmp_path = f.name
        try:
            result = uploader.upload_video(
                video_path=tmp_path,
                title="Test",
                description="Desc",
                tags=["tag1"],
            )
            assert result["success"] is False
            assert "unsupported" in result["error"].lower() or "format" in result["error"].lower()
        finally:
            os.unlink(tmp_path)

    def test_upload_video_invalid_privacy_status(self):
        uploader = YouTubeUploader()
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as f:
            f.write(b"\x00" * 100)
            tmp_path = f.name
        try:
            result = uploader.upload_video(
                video_path=tmp_path,
                title="Test",
                description="Desc",
                tags=[],
                privacy_status="INVALID",
            )
            assert result["success"] is False
            assert "privacy" in result["error"].lower() or "invalid" in result["error"].lower()
        finally:
            os.unlink(tmp_path)


class TestUploadWithSeo:
    def test_upload_with_seo_passes_seo_data(self):
        uploader = YouTubeUploader()
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as f:
            f.write(b"\x00" * 100)
            tmp_path = f.name
        try:
            # Not authenticated — will fail with RuntimeError, but verifies SEO parsing
            result = uploader.upload_with_seo(
                video_path=tmp_path,
                seo_data={
                    "titles": ["Title 1", "Title 2"],
                    "description": "A great video",
                    "keywords": ["python", "tutorial"],
                    "hashtags": ["coding", "dev"],
                },
            )
            assert isinstance(result, dict)
            assert result["success"] is False
            # The error should NOT be about missing file or invalid format
            assert "not found" not in result["error"].lower()
            assert "unsupported" not in result["error"].lower()
        finally:
            os.unlink(tmp_path)

    def test_upload_with_seo_uses_first_title(self):
        uploader = YouTubeUploader()
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as f:
            f.write(b"\x00" * 100)
            tmp_path = f.name
        try:
            # Patch upload_video to capture arguments
            original_upload = uploader.upload_video

            captured_args = {}

            def mock_upload(**kwargs):
                captured_args.update(kwargs)
                return {"success": False, "video_id": "", "url": "", "error": "mock"}

            uploader.upload_video = mock_upload

            uploader.upload_with_seo(
                video_path=tmp_path,
                seo_data={
                    "titles": ["My Great Title", "Alternative"],
                    "description": "Description",
                    "keywords": ["kw1"],
                    "hashtags": ["tag1"],
                },
            )

            assert captured_args.get("title") == "My Great Title"
        finally:
            os.unlink(tmp_path)

    def test_upload_with_seo_empty_titles_defaults(self):
        uploader = YouTubeUploader()
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as f:
            f.write(b"\x00" * 100)
            tmp_path = f.name
        try:
            captured_args = {}

            def mock_upload(**kwargs):
                captured_args.update(kwargs)
                return {"success": False, "video_id": "", "url": "", "error": "mock"}

            uploader.upload_video = mock_upload

            uploader.upload_with_seo(
                video_path=tmp_path,
                seo_data={"titles": [], "description": "D", "keywords": [], "hashtags": []},
            )

            assert captured_args.get("title") == "Untitled"
        finally:
            os.unlink(tmp_path)


class TestConstants:
    def test_default_category_is_people_and_blogs(self):
        assert DEFAULT_CATEGORY == "22"

    def test_supported_formats_include_common_types(self):
        assert ".mp4" in SUPPORTED_FORMATS
        assert ".mov" in SUPPORTED_FORMATS
        assert ".avi" in SUPPORTED_FORMATS

    def test_thumbnail_size_is_720p(self):
        assert THUMBNAIL_SIZE == (1280, 720)

    def test_scopes_include_upload(self):
        assert any("youtube.upload" in s for s in YOUTUBE_SCOPES)

    def test_scopes_include_read(self):
        assert "https://www.googleapis.com/auth/youtube" in YOUTUBE_SCOPES


class TestResizeThumbnail:
    def test_resize_creates_jpeg(self):
        try:
            from PIL import Image
        except ImportError:
            return  # Skip if Pillow not installed

        uploader = YouTubeUploader()

        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            img = Image.new("RGB", (1920, 1080), color=(255, 0, 0))
            img.save(f.name, "PNG")
            src_path = f.name

        resized = None
        try:
            resized = uploader._resize_thumbnail(Path(src_path))
            assert os.path.exists(resized)
            with Image.open(resized) as result_img:
                assert result_img.size == THUMBNAIL_SIZE
                assert result_img.format == "JPEG"
        finally:
            os.unlink(src_path)
            # Allow GC to close file handles before deleting
            import gc
            gc.collect()
            if resized and os.path.exists(resized):
                os.unlink(resized)
