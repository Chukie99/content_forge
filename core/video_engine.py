"""Video generation engine for ContentForge.

Assembles video from timeline segments, images, and audio using MoviePy.
Supports Ken Burns effects, crossfade transitions, and subtitle overlay.
"""

from __future__ import annotations

import os
import random
from pathlib import Path
from typing import Callable

from core.logger import get_logger

logger = get_logger("video_engine")

_PLACEHOLDER_COLOR = (30, 30, 40)
_CROSSFADE_DURATION = 0.5
_MIN_SEGMENT_DURATION = 1.5
_MAX_SEGMENT_DURATION = 5.0
_KEN_BURNS_ZOOM_MIN = 1.0
_KEN_BURNS_ZOOM_MAX = 1.2
_KEN_BURNS_PAN_SHIFT = 0.1

_EFFECT_TYPES = ["zoom_in", "zoom_out", "pan_left", "pan_right"]


class VideoEngine:
    """Generates video from timeline segments, images, and audio."""

    def __init__(self) -> None:
        self.logger = logger

    def generate_video(
        self,
        timeline: list[dict],
        audio_path: str,
        image_dir: str,
        output_path: str,
        script_text: str | None = None,
        subtitles_enabled: bool = True,
        music_path: str | None = None,
        music_volume: float = 0.15,
        resolution: tuple[int, int] = (1920, 1080),
        fps: int = 30,
        effects: bool = True,
        progress_callback: Callable[[int], None] | None = None,
    ) -> dict:
        """Generate video from timeline + audio + images.

        Args:
            timeline: List of timeline segment dicts from the timeline engine.
            audio_path: Path to TTS audio file (mp3/wav).
            image_dir: Directory containing downloaded images/footage.
            output_path: Path for the output video file.
            script_text: Optional script text for subtitle generation.
            subtitles_enabled: Enable subtitle burn-in. Default True.
            music_path: Optional path to background music file (mp3/wav).
            music_volume: Background music volume (0.0-1.0). Default 0.15.
            resolution: Output video (width, height). Default (1920, 1080).
            fps: Frames per second. Default 30.
            effects: Enable Ken Burns zoom/pan effects. Default True.
            progress_callback: Optional callback receiving progress percent (0-100).

        Returns:
            dict with keys: success (bool), output_path (str),
            duration (float), error (str | None).
        """
        try:
            from moviepy.editor import (
                AudioFileClip,
                CompositeVideoClip,
                concatenate_videoclips,
            )
        except ImportError:
            msg = "moviepy tidak terinstall. Jalankan: pip install moviepy>=1.0.3"
            self.logger.error(msg)
            return {"success": False, "output_path": "", "duration": 0.0, "error": msg}

        if not timeline:
            return {"success": False, "output_path": "", "duration": 0.0, "error": "Timeline kosong"}

        image_dir_path = Path(image_dir)
        if not image_dir_path.is_dir():
            return {
                "success": False,
                "output_path": "",
                "duration": 0.0,
                "error": f"Image directory tidak ditemukan: {image_dir}",
            }

        audio_file = Path(audio_path)
        if not audio_file.is_file():
            return {
                "success": False,
                "output_path": "",
                "duration": 0.0,
                "error": f"Audio file tidak ditemukan: {audio_path}",
            }

        try:
            audio_clip = AudioFileClip(str(audio_file))
        except Exception as e:
            msg = f"Gagal load audio: {e}"
            self.logger.error(msg, exc_info=True)
            return {"success": False, "output_path": "", "duration": 0.0, "error": msg}

        audio_duration = audio_clip.duration
        self.logger.info("Audio duration: %.2fs", audio_duration)

        if music_path and os.path.exists(music_path):
            self.logger.info("Mixing background music from %s", music_path)
            mixed_path = self._add_background_music(audio_path, music_path, music_volume)
            if mixed_path != audio_path:
                audio_clip.close()
                audio_clip = AudioFileClip(mixed_path)
                audio_duration = audio_clip.duration

        if progress_callback:
            progress_callback(5)

        adjusted_timeline = self._calculate_segment_durations(timeline, audio_duration)
        image_map = self._match_images_to_segments(adjusted_timeline, str(image_dir_path))

        if progress_callback:
            progress_callback(15)

        clips = []
        total_segments = len(adjusted_timeline)
        for idx, seg in enumerate(adjusted_timeline):
            image_path = image_map.get(idx)
            if image_path is None:
                image_path = self._create_placeholder(str(image_dir_path), resolution)

            duration = seg.get("duration_sec", 3.0)
            effect = random.choice(_EFFECT_TYPES) if effects else None

            try:
                clip = self._create_segment_clip(image_path, duration, resolution, effect)
                clips.append(clip)
            except Exception as e:
                self.logger.warning("Segmen %d gagal, skip: %s", idx + 1, e)
                continue

            pct = int(15 + (idx + 1) / total_segments * 55)
            if progress_callback:
                progress_callback(pct)

        if not clips:
            audio_clip.close()
            return {
                "success": False,
                "output_path": "",
                "duration": 0.0,
                "error": "Tidak ada clip yang berhasil dibuat",
            }

        self.logger.info("Concatenating %d clips with crossfade", len(clips))
        if progress_callback:
            progress_callback(72)

        final_video = self._concatenate_with_crossfade(clips)
        final_video = final_video.set_duration(audio_duration)

        self.logger.info("Adding audio track")
        if progress_callback:
            progress_callback(82)

        final_video = final_video.set_audio(audio_clip)

        if subtitles_enabled and script_text:
            self.logger.info("Generating subtitles from script...")
            subtitles = self._generate_subtitles_from_script(script_text, audio_duration)
            if subtitles:
                final_video = self._burn_subtitles(final_video, subtitles, resolution)
            self.logger.info("Subtitle burn-in complete")

        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        self.logger.info("Rendering video to %s", output_path)
        if progress_callback:
            progress_callback(88)

        final_video.write_videofile(
            str(output_file),
            fps=fps,
            codec="libx264",
            audio_codec="aac",
            bitrate="8000k",
            preset="medium",
            threads=4,
            logger=None,
        )

        final_duration = final_video.duration
        final_video.close()
        audio_clip.close()

        for c in clips:
            try:
                c.close()
            except Exception:
                pass

        if progress_callback:
            progress_callback(100)

        self.logger.info("Video generated: %s (%.2fs)", output_path, final_duration)
        return {
            "success": True,
            "output_path": str(output_file),
            "duration": final_duration,
            "error": None,
        }

    def _calculate_segment_durations(
        self, timeline: list[dict], audio_duration: float
    ) -> list[dict]:
        """Adjust segment durations to match audio length proportionally.

        Ensures no segment is shorter than _MIN_SEGMENT_DURATION or
        longer than _MAX_SEGMENT_DURATION.
        """
        if not timeline:
            return []

        total_original = sum(seg.get("duration_sec", 3.0) for seg in timeline)
        if total_original <= 0:
            total_original = 1.0

        scale = audio_duration / total_original
        result = []
        for seg in timeline:
            adjusted = seg.get("duration_sec", 3.0) * scale
            adjusted = max(_MIN_SEGMENT_DURATION, min(_MAX_SEGMENT_DURATION, adjusted))
            new_seg = dict(seg)
            new_seg["duration_sec"] = adjusted
            result.append(new_seg)

        current_total = sum(s["duration_sec"] for s in result)
        if current_total > 0 and abs(current_total - audio_duration) > 0.1:
            factor = audio_duration / current_total
            for s in result:
                s["duration_sec"] = max(
                    _MIN_SEGMENT_DURATION, s["duration_sec"] * factor
                )

        return result

    def _match_images_to_segments(
        self, timeline: list[dict], image_dir: str
    ) -> dict[int, str | None]:
        """Match timeline segments to available images based on keywords.

        Returns a dict mapping segment index to image file path (or None).
        """
        image_dir_path = Path(image_dir)
        supported_ext = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
        all_images = sorted(
            [
                str(f)
                for f in image_dir_path.iterdir()
                if f.is_file() and f.suffix.lower() in supported_ext
            ]
        )

        if not all_images:
            self.logger.warning("No images found in %s", image_dir)
            return {i: None for i in range(len(timeline))}

        keyword_index: dict[str, list[str]] = {}
        for img_path in all_images:
            name = Path(img_path).stem.lower().replace("-", " ").replace("_", " ")
            for word in name.split():
                if len(word) > 2:
                    keyword_index.setdefault(word, []).append(img_path)

        used_images: set[str] = set()
        result: dict[int, str | None] = {}

        for idx, seg in enumerate(timeline):
            keywords = seg.get("keywords_en", [])
            best_image = None
            best_score = 0

            for kw in keywords:
                for token in kw.lower().split():
                    candidates = keyword_index.get(token, [])
                    for candidate in candidates:
                        if candidate in used_images:
                            continue
                        score = kw.lower().count(token)
                        if score > best_score:
                            best_score = score
                            best_image = candidate

            if best_image is None and all_images:
                for img in all_images:
                    if img not in used_images:
                        best_image = img
                        break

            if best_image is not None:
                used_images.add(best_image)
            result[idx] = best_image

        return result

    def _create_segment_clip(
        self,
        image_path: str,
        duration: float,
        resolution: tuple[int, int],
        effect: str | None,
    ):
        """Create a single segment clip with optional Ken Burns effect."""
        from moviepy.editor import ImageClip

        clip = self._load_and_resize_image(image_path, resolution)
        clip = clip.set_duration(duration)

        if effect:
            clip = self._apply_ken_burns(clip, effect)

        return clip

    def _load_and_resize_image(
        self, image_path: str, resolution: tuple[int, int]
    ):
        """Load image and resize to fit the target resolution."""
        from PIL import Image as PILImage

        try:
            img = PILImage.open(image_path)
        except Exception as e:
            self.logger.warning("Gagal load image %s: %s", image_path, e)
            return self._make_placeholder_clip(resolution)

        target_w, target_h = resolution
        img_w, img_h = img.size

        target_ratio = target_w / target_h
        img_ratio = img_w / img_h

        if img_ratio > target_ratio:
            new_h = target_h
            new_w = int(img_ratio * target_h)
        else:
            new_w = target_w
            new_h = int(target_w / img_ratio)

        img = img.resize((new_w, new_h), PILImage.Resampling.LANCZOS)

        left = (new_w - target_w) // 2
        top = (new_h - target_h) // 2
        img = img.crop((left, top, left + target_w, top + target_h))

        import numpy as np

        arr = np.array(img)
        if arr.ndim == 2:
            arr = np.stack([arr, arr, arr], axis=-1)
        if arr.shape[2] == 4:
            arr = arr[:, :, :3]

        from moviepy.editor import ImageClip

        return ImageClip(arr)

    def _make_placeholder_clip(self, resolution: tuple[int, int]):
        """Create a solid-color placeholder clip."""
        import numpy as np
        from moviepy.editor import ImageClip

        w, h = resolution
        arr = np.full((h, w, 3), _PLACEHOLDER_COLOR, dtype=np.uint8)
        return ImageClip(arr)

    def _create_placeholder(self, image_dir: str, resolution: tuple[int, int]) -> str:
        """Create and return path to a placeholder image file."""
        from PIL import Image as PILImage

        placeholder_path = Path(image_dir) / "_placeholder.png"
        try:
            img = PILImage.new("RGB", resolution, _PLACEHOLDER_COLOR)
            img.save(str(placeholder_path))
        except Exception as e:
            self.logger.error("Gagal buat placeholder: %s", e)
            return ""

        return str(placeholder_path)

    def _apply_ken_burns(self, clip, effect_type: str = "zoom_in"):
        """Apply Ken Burns zoom/pan effect to an image clip.

        Args:
            clip: MoviePy ImageClip.
            effect_type: One of "zoom_in", "zoom_out", "pan_left", "pan_right".

        Returns:
            Modified clip with Ken Burns effect.
        """
        duration = clip.duration
        w, h = clip.size

        if effect_type == "zoom_in":
            def zoom_in(get_frame, t):
                progress = t / duration if duration > 0 else 0
                scale = _KEN_BURNS_ZOOM_MIN + (_KEN_BURNS_ZOOM_MAX - _KEN_BURNS_ZOOM_MIN) * progress
                return _apply_zoom(clip, w, h, scale)

            from moviepy.editor import VideoClip
            return VideoClip(lambda t: zoom_in(None, t), duration=duration)

        elif effect_type == "zoom_out":
            def zoom_out(get_frame, t):
                progress = t / duration if duration > 0 else 0
                scale = _KEN_BURNS_ZOOM_MAX - (_KEN_BURNS_ZOOM_MAX - _KEN_BURNS_ZOOM_MIN) * progress
                return _apply_zoom(clip, w, h, scale)

            from moviepy.editor import VideoClip
            return VideoClip(lambda t: zoom_out(None, t), duration=duration)

        elif effect_type == "pan_left":
            def pan_left(get_frame, t):
                progress = t / duration if duration > 0 else 0
                x_offset = int(_KEN_BURNS_PAN_SHIFT * w * (1 - 2 * progress))
                return _apply_pan(clip, w, h, x_offset, 0)

            from moviepy.editor import VideoClip
            return VideoClip(lambda t: pan_left(None, t), duration=duration)

        elif effect_type == "pan_right":
            def pan_right(get_frame, t):
                progress = t / duration if duration > 0 else 0
                x_offset = int(_KEN_BURNS_PAN_SHIFT * w * (2 * progress - 1))
                return _apply_pan(clip, w, h, x_offset, 0)

            from moviepy.editor import VideoClip
            return VideoClip(lambda t: pan_right(None, t), duration=duration)

        return clip

    def _add_subtitles(
        self, video_clip, script_text: str, audio_path: str
    ):
        """Burn subtitles onto video using script text synced to audio.

        Splits the script into lines and distributes them evenly across
        the video duration.
        """
        from moviepy.editor import TextClip, CompositeVideoClip

        lines = [line.strip() for line in script_text.split("\n") if line.strip()]
        if not lines:
            return video_clip

        total_duration = video_clip.duration
        line_duration = total_duration / len(lines)

        subtitle_clips = []
        for i, line in enumerate(lines):
            start_time = i * line_duration
            try:
                txt_clip = TextClip(
                    line,
                    fontsize=24,
                    color="white",
                    font="Arial",
                    bg_color="rgba(0,0,0,0.6)",
                    size=(video_clip.w * 0.8, None),
                    method="caption",
                )
                txt_clip = txt_clip.set_position(("center", "bottom" if i % 2 == 0 else "top"))
                txt_clip = txt_clip.set_start(start_time).set_duration(line_duration)
                txt_clip = txt_clip.crossfadein(0.2).crossfadeout(0.2)
                subtitle_clips.append(txt_clip)
            except Exception as e:
                self.logger.warning("Gagal buat subtitle line %d: %s", i + 1, e)
                continue

        if not subtitle_clips:
            return video_clip

        return CompositeVideoClip([video_clip] + subtitle_clips)

    def _generate_subtitles_from_script(self, script_text: str, audio_duration: float) -> list:
        """Generate subtitle segments from script text.

        Splits script into sentences and distributes timing proportionally
        across the audio duration.

        Args:
            script_text: The full script text.
            audio_duration: Total audio duration in seconds.

        Returns:
            List of subtitle dicts with keys: start, end, text.
        """
        import re

        sentences = re.split(r'(?<=[.!?])\s+', script_text.strip())
        sentences = [s for s in sentences if s.strip()]

        if not sentences:
            return []

        total_chars = sum(len(s) for s in sentences)
        subtitles = []
        current_time = 0.0

        for sentence in sentences:
            char_ratio = len(sentence) / total_chars
            duration = char_ratio * audio_duration
            duration = max(duration, 1.5)

            subtitles.append({
                "start": current_time,
                "end": current_time + duration,
                "text": sentence.strip()
            })

            current_time += duration

        if subtitles:
            subtitles[-1]["end"] = audio_duration

        return subtitles

    def _create_subtitle_clips(self, subtitles: list, resolution: tuple) -> list:
        """Create TextClip for each subtitle.

        Args:
            subtitles: List of subtitle dicts with start, end, text.
            resolution: Video resolution (width, height).

        Returns:
            List of MoviePy TextClip objects.
        """
        from moviepy.editor import TextClip

        clips = []
        for sub in subtitles:
            try:
                txt_clip = TextClip(
                    sub["text"],
                    fontsize=24,
                    color='white',
                    bg_color='rgba(0, 0, 0, 0.7)',
                    font='Arial',
                    size=(resolution[0] - 100, None),
                    method='caption',
                    align='center'
                )
                txt_clip = txt_clip.set_position(('center', resolution[1] - 100))
                txt_clip = txt_clip.set_start(sub["start"])
                txt_clip = txt_clip.set_end(sub["end"])
                clips.append(txt_clip)
            except Exception as e:
                self.logger.warning("Gagal buat subtitle clip: %s", e)
                continue

        return clips

    def _burn_subtitles(self, video_clip, subtitles: list, resolution: tuple):
        """Burn subtitles onto video.

        Args:
            video_clip: The base video clip.
            subtitles: List of subtitle dicts.
            resolution: Video resolution (width, height).

        Returns:
            CompositeVideoClip with subtitles overlaid, or original clip if no subtitles.
        """
        from moviepy.editor import CompositeVideoClip

        subtitle_clips = self._create_subtitle_clips(subtitles, resolution)

        if subtitle_clips:
            final_clip = CompositeVideoClip([video_clip] + subtitle_clips)
            return final_clip

        return video_clip

    def _concatenate_with_crossfade(self, clips: list):
        """Concatenate clips with crossfade transitions.

        Uses MoviePy's crossfadein/crossfadeout for smooth transitions
        between segments.
        """
        if len(clips) == 1:
            return clips[0]

        from moviepy.editor import concatenate_videoclips

        try:
            return concatenate_videoclips(
                clips,
                method="compose",
                padding=-_CROSSFADE_DURATION,
            )
        except Exception as e:
            self.logger.warning("Crossfade gagal (%s), gunakan concat biasa", e)
            return concatenate_videoclips(clips, method="compose")

    def _add_background_music(self, main_audio_path: str, music_path: str,
                               music_volume: float = 0.15) -> str:
        """Mix background music with main audio at lower volume.

        Args:
            main_audio_path: Path to the main TTS audio file.
            music_path: Path to the background music file.
            music_volume: Volume level for background music (0.0-1.0).

        Returns:
            Path to the mixed audio file, or original path if mixing fails.
        """
        try:
            from moviepy.editor import AudioFileClip, concatenate_audioclips

            main_audio = AudioFileClip(main_audio_path)
            main_duration = main_audio.duration

            bg_music = AudioFileClip(music_path)

            if bg_music.duration < main_duration:
                loops_needed = int(main_duration / bg_music.duration) + 1
                bg_music = concatenate_audioclips([bg_music] * loops_needed)

            bg_music = bg_music.subclip(0, main_duration)
            bg_music = bg_music.volumex(music_volume)

            mixed = main_audio.overlay(bg_music)

            temp_path = main_audio_path.replace(".mp3", "_mixed.mp3")
            if temp_path == main_audio_path:
                temp_path = main_audio_path + "_mixed.mp3"
            mixed.write_audiofile(temp_path, logger=None)

            main_audio.close()
            bg_music.close()
            mixed.close()

            return temp_path
        except Exception as e:
            self.logger.error("Background music mixing failed: %s", e)
            return main_audio_path

    def get_free_music_suggestions(self, mood: str = "upbeat") -> list:
        """Get suggestions for free background music sources.

        Args:
            mood: Mood/genre filter (e.g., "upbeat", "calm", "dramatic").

        Returns:
            List of free music resource URLs.
        """
        return [
            "https://pixabay.com/music/",
            "https://freemusicarchive.org/",
            "https://www.bensound.com/",
        ]


def _apply_zoom(clip, w: int, h: int, scale: float):
    """Apply zoom transformation to a frame."""
    import numpy as np

    frame = clip.get_frame(0) if hasattr(clip, "get_frame") else clip.frame
    if frame is None:
        frame = clip.get_frame(0)

    src_h, src_w = frame.shape[:2]
    new_w = int(src_w * scale)
    new_h = int(src_h * scale)

    new_w = max(new_w, w)
    new_h = max(new_h, h)

    from PIL import Image as PILImage

    img = PILImage.fromarray(frame)
    img = img.resize((new_w, new_h), PILImage.Resampling.LANCZOS)

    left = (new_w - w) // 2
    top = (new_h - h) // 2
    img = img.crop((left, top, left + w, top + h))

    return np.array(img)


def _apply_pan(clip, w: int, h: int, x_offset: int, y_offset: int = 0):
    """Apply pan (translate) transformation to a frame."""
    import numpy as np

    frame = clip.get_frame(0) if hasattr(clip, "get_frame") else clip.frame
    if frame is None:
        frame = clip.get_frame(0)

    from PIL import Image as PILImage

    img = PILImage.fromarray(frame)
    src_w, src_h = img.size

    padded = PILImage.new("RGB", (src_w + abs(x_offset) * 2, src_h + abs(y_offset) * 2), _PLACEHOLDER_COLOR)
    paste_x = abs(x_offset) if x_offset < 0 else 0
    paste_y = abs(y_offset) if y_offset < 0 else 0
    padded.paste(img, (paste_x, paste_y))

    crop_left = (padded.width - w) // 2
    crop_top = (padded.height - h) // 2
    cropped = padded.crop((crop_left, crop_top, crop_left + w, crop_top + h))

    return np.array(cropped)
