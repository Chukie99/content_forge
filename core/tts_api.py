import base64
import tempfile
from pathlib import Path

import requests

ELEVENLABS_URL = "https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
ELEVENLABS_VOICES_URL = "https://api.elevenlabs.io/v1/voices"
OPENROUTER_SPEECH_URL = "https://openrouter.ai/api/v1/audio/speech"
OPENROUTER_MODELS_URL = "https://openrouter.ai/api/v1/models"

DEFAULT_OPENROUTER_TTS_MODEL = "openai/gpt-4o-mini-tts-2025-12-15"
DEFAULT_ELEVENLABS_MODEL = "eleven_multilingual_v2"


def generate_elevenlabs(
    text: str,
    api_key: str,
    voice_id: str,
    output_path: str | None = None,
    model_id: str = DEFAULT_ELEVENLABS_MODEL,
) -> tuple[str | None, str | None]:
    if not text.strip():
        return None, "Teks kosong"
    if not api_key:
        return None, "API key ElevenLabs belum diisi di Settings."
    if not voice_id:
        return None, "Pilih voice ElevenLabs dulu di Settings (bagian TTS)."
    if output_path is None:
        output_path = str(Path(tempfile.gettempdir()) / "contentforge_elevenlabs.mp3")

    try:
        resp = requests.post(
            ELEVENLABS_URL.format(voice_id=voice_id),
            headers={"xi-api-key": api_key, "Content-Type": "application/json"},
            json={"text": text, "model_id": model_id},
            timeout=120,
        )
    except requests.RequestException as e:
        return None, f"ElevenLabs network error: {e}"

    if resp.status_code != 200:
        return None, _elevenlabs_error(resp)
    try:
        Path(output_path).write_bytes(resp.content)
    except OSError as e:
        return None, f"Gagal simpan audio: {e}"
    return output_path, None


def list_elevenlabs_voices(api_key: str) -> tuple[list[tuple[str, str]], str | None]:
    if not api_key:
        return [], "API key ElevenLabs kosong."
    try:
        resp = requests.get(
            ELEVENLABS_VOICES_URL,
            headers={"xi-api-key": api_key},
            timeout=30,
        )
    except requests.RequestException as e:
        return [], f"ElevenLabs network error: {e}"

    if resp.status_code != 200:
        return [], _elevenlabs_error(resp)
    data = resp.json()
    voices = data.get("voices", [])
    result = [(v.get("voice_id", ""), v.get("name", "?") or "?") for v in voices if v.get("voice_id")]
    return result, None


def _elevenlabs_error(resp) -> str:
    try:
        detail = resp.json().get("detail", "")
        if isinstance(detail, dict):
            detail = detail.get("message", "")
        return f"ElevenLabs HTTP {resp.status_code}: {detail}"
    except Exception:
        return f"ElevenLabs HTTP {resp.status_code}"


def generate_openrouter_tts(
    text: str,
    api_key: str,
    model: str,
    voice: str,
    output_path: str | None = None,
    sample_path: str | None = None,
) -> tuple[str | None, str | None]:
    if not text.strip():
        return None, "Teks kosong"
    if not api_key:
        return None, "API key OpenRouter belum diisi di Settings."
    model = model or DEFAULT_OPENROUTER_TTS_MODEL
    if output_path is None:
        output_path = str(Path(tempfile.gettempdir()) / "contentforge_openrouter.mp3")

    payload: dict = {
        "model": model,
        "input": text,
        "voice": voice,
        "response_format": "mp3",
    }
    if sample_path and Path(sample_path).exists():
        ext = Path(sample_path).suffix.lstrip(".").lower()
        if ext not in ("mp3", "wav", "ogg", "flac", "opus"):
            ext = "wav"
        payload["input_references"] = [
            {
                "input_audio": {
                    "data": base64.b64encode(Path(sample_path).read_bytes()).decode(),
                    "format": ext,
                }
            }
        ]

    try:
        resp = requests.post(
            OPENROUTER_SPEECH_URL,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json=payload,
            timeout=120,
        )
    except requests.RequestException as e:
        return None, f"OpenRouter network error: {e}"

    if resp.status_code != 200:
        return None, _openrouter_error(resp)
    try:
        Path(output_path).write_bytes(resp.content)
    except OSError as e:
        return None, f"Gagal simpan audio: {e}"
    return output_path, None


def list_openrouter_tts_models(api_key: str) -> tuple[list[dict], str | None]:
    if not api_key:
        return [], "API key OpenRouter kosong."
    try:
        resp = requests.get(
            OPENROUTER_MODELS_URL,
            params={"output_modalities": "speech"},
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=30,
        )
    except requests.RequestException as e:
        return [], f"OpenRouter network error: {e}"

    if resp.status_code != 200:
        return [], _openrouter_error(resp)
    data = resp.json()
    models = []
    for m in data.get("data", []):
        mid = m.get("id")
        if mid:
            models.append({
                "id": mid,
                "name": m.get("name") or mid,
                "voices": m.get("supported_voices") or [],
            })
    return models, None


def _openrouter_error(resp) -> str:
    try:
        err = resp.json().get("error", "")
        if isinstance(err, dict):
            err = err.get("message", "")
        return f"OpenRouter HTTP {resp.status_code}: {err}"
    except Exception:
        return f"OpenRouter HTTP {resp.status_code}"
