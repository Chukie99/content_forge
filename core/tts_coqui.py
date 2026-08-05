import json
import shutil
import subprocess
import tempfile
from pathlib import Path

COQUI_MODEL_YOURTTS = "tts_models/multilingual/multi-dataset/yourtts"
COQUI_MODEL_XTTS = "tts_models/multilingual/multi-dataset/xtts_v2"

YOURTTS_LANGUAGES = {"en", "fr", "pt-br", "es", "hi", "zh-cn"}

_models = {}


def is_coqui_available() -> bool:
    try:
        from TTS.api import TTS  # noqa: F401
        return True
    except ImportError:
        return False


def _resolve_model(language: str, device: str) -> tuple[str, str | None]:
    """Pick lightest model that supports the language. Falls back to XTTS v2."""
    if not is_coqui_available():
        return "", "Coqui TTS belum terinstall. Jalankan: pip install TTS"
    if (language or "en").lower() in YOURTTS_LANGUAGES:
        return COQUI_MODEL_YOURTTS, None
    return COQUI_MODEL_XTTS, None


def _load_model(model_name: str, device: str):
    key = (model_name, device)
    if key in _models:
        return _models[key], None
    from TTS.api import TTS
    try:
        _models[key] = TTS(model_name=model_name, device=device)
        return _models[key], None
    except Exception as e:
        return None, f"Gagal load Coqui model ({model_name}): {e}"


def _ensure_wav(sample_path: str) -> str:
    """Convert non-wav sample to wav via ffmpeg when possible."""
    path = Path(sample_path)
    if path.suffix.lower() == ".wav":
        return sample_path
    tmp = Path(tempfile.gettempdir()) / "contentforge_sample_ref.wav"
    try:
        result = subprocess.run(
            ["ffmpeg", "-y", "-i", sample_path, "-ar", "22050", "-ac", "1", str(tmp)],
            capture_output=True, timeout=60,
        )
        if result.returncode == 0 and tmp.exists():
            return str(tmp)
    except Exception:
        pass
    return sample_path


def generate_coqui_clone(
    text: str,
    sample_path: str,
    output_path: str | None = None,
    language: str = "id",
    device: str = "cpu",
) -> tuple[str | None, str | None]:
    """Zero-shot voice cloning with Coqui TTS, forced CPU.

    Uses YourTTS when the language is supported (lightest), otherwise XTTS v2.
    Returns (output_path, error).
    """
    if not text.strip():
        return None, "Teks kosong"
    if not sample_path or not Path(sample_path).exists():
        return None, "File sample suara tidak ditemukan"

    model_name, err = _resolve_model(language, device)
    if err:
        return None, err

    if output_path is None:
        output_path = str(Path(tempfile.gettempdir()) / "contentforge_coqui_output.wav")
    out = Path(output_path)
    if out.suffix.lower() != ".wav":
        out = out.with_suffix(".wav")
        output_path = str(out)

    model, err = _load_model(model_name, device)
    if err:
        return None, err

    ref = _ensure_wav(sample_path)
    try:
        model.tts_to_file(
            text=text,
            speaker_wav=ref,
            language=language,
            file_path=str(out),
        )
    except Exception as e:
        return None, f"Coqui TTS error: {e}"

    if not out.exists() or out.stat().st_size == 0:
        return None, "Coqui tidak menghasilkan file audio"
    return str(out), None


def get_audio_duration(path: str) -> float:
    """Return audio duration in seconds. Uses ffprobe, falls back to mutagen."""
    if not path or not Path(path).exists():
        return 0.0

    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "json", path],
            capture_output=True, text=True, timeout=30,
        )
        if result.returncode == 0 and result.stdout:
            data = json.loads(result.stdout or "{}")
            dur = float(data.get("format", {}).get("duration", 0) or 0)
            if dur > 0:
                return dur
    except Exception:
        pass

    try:
        from mutagen.mp3 import MP3
        return float(MP3(path).info.length)
    except Exception:
        pass
    try:
        from mutagen.wave import WAVE
        return float(WAVE(path).info.length)
    except Exception:
        pass
    return 0.0


def rescale_timeline_to_audio(timeline: list[dict], audio_path: str) -> list[dict]:
    """Rescale segment durations so the total timeline matches the real audio duration.

    AI-proposed proportions between segments are preserved. Returns a new list.
    """
    if not timeline:
        return timeline
    duration = get_audio_duration(audio_path)
    if duration <= 0:
        return timeline

    total = sum((seg.get("duration_sec", 10) or 10) for seg in timeline)
    if total <= 0:
        return timeline

    scale = duration / total
    out = []
    cumul = 0.0
    for seg in timeline:
        new_seg = dict(seg)
        dur = (seg.get("duration_sec", 10) or 10) * scale
        new_seg["duration_sec"] = round(dur, 2)
        new_seg["start_sec"] = round(cumul, 2)
        cumul += dur
        new_seg["end_sec"] = round(cumul, 2)
        out.append(new_seg)
    return out


def unload_models():
    _models.clear()
