import asyncio
import tempfile
from pathlib import Path

from core.secure_store import secure_get


AVAILABLE_VOICES = {
    "id-ID-ArdiNeural": ("Indonesian (ID) - Ardi (Male)", "id"),
    "id-ID-GadisNeural": ("Indonesian (ID) - Gadis (Female)", "id"),
    "en-US-GuyNeural": ("English (US) - Guy (Male)", "en"),
    "en-US-JennyNeural": ("English (US) - Jenny (Female)", "en"),
    "en-GB-RyanNeural": ("English (UK) - Ryan (Male)", "en"),
    "en-GB-SoniaNeural": ("English (UK) - Sonia (Female)", "en"),
    "ja-JP-KeitaNeural": ("Japanese (JP) - Keita (Male)", "ja"),
    "ja-JP-NanamiNeural": ("Japanese (JP) - Nanami (Female)", "ja"),
    "ko-KR-InJoonNeural": ("Korean (KR) - InJoon (Male)", "ko"),
    "ko-KR-SunHiNeural": ("Korean (KR) - SunHi (Female)", "ko"),
    "zh-CN-YunxiNeural": ("Chinese (CN) - Yunxi (Male)", "zh"),
    "zh-CN-XiaoxiaoNeural": ("Chinese (CN) - Xiaoxiao (Female)", "zh"),
    "ms-MY-OsmanNeural": ("Malay (MY) - Osman (Male)", "ms"),
    "ms-MY-YasminNeural": ("Malay (MY) - Yasmin (Female)", "ms"),
    "th-PRM-NiwatNeural": ("Thai - Niwat (Male)", "th"),
    "th-PRM-PremwadeeNeural": ("Thai - Premwadee (Female)", "th"),
    "vi-VN-HoaiMyNeural": ("Vietnamese - HoaiMy (Female)", "vi"),
    "vi-VN-NamMinhNeural": ("Vietnamese - NamMinh (Male)", "vi"),
}

CHATTERBOX_VOICE_ID = "chatterbox-clone"
CHATTERBOX_DISPLAY_NAME = "ChatterBox - Clone Suara Lo"


def is_chatterbox_available() -> bool:
    try:
        from chatterbox.tts import ChatterboxTTS
        return True
    except ImportError:
        return False


def get_voices_for_lang(lang_code: str) -> list[tuple[str, str]]:
    voices = []
    for voice_id, (label, lang) in AVAILABLE_VOICES.items():
        if lang == lang_code:
            voices.append((voice_id, label))
    return voices


def get_all_voices() -> list[tuple[str, str]]:
    result = [(vid, label) for vid, (label, _) in AVAILABLE_VOICES.items()]
    if is_chatterbox_available():
        result.append((CHATTERBOX_VOICE_ID, CHATTERBOX_DISPLAY_NAME))
    return result


async def _generate_tts(text: str, voice_id: str, output_path: str) -> None:
    import edge_tts
    communicate = edge_tts.Communicate(text, voice_id)
    await communicate.save(output_path)


def generate_voice_over(
    text: str,
    voice_id: str = "id-ID-ArdiNeural",
    output_path: str | None = None,
) -> tuple[str | None, str | None]:
    if not text.strip():
        return None, "Teks kosong"

    if output_path is None:
        output_path = str(Path(tempfile.gettempdir()) / "contentforge_tts_output.mp3")

    try:
        import edge_tts
        loop = asyncio.new_event_loop()
        try:
            loop.run_until_complete(_generate_tts(text, voice_id, output_path))
        finally:
            loop.close()
        return output_path, None
    except ImportError:
        return None, "edge-tts tidak terinstall. Jalankan: pip install edge-tts"
    except Exception as e:
        return None, f"TTS error: {e}"


def generate_voice_clone(
    text: str,
    sample_path: str,
    output_path: str | None = None,
    language: str = "multi",
) -> tuple[str | None, str | None]:
    """Local voice cloning via ChatterBox TTS (CPU-friendly)."""
    if not text.strip():
        return None, "Teks kosong"

    if not sample_path or not Path(sample_path).exists():
        return None, "File sample suara tidak ditemukan"

    if output_path is None:
        output_path = str(Path(tempfile.gettempdir()) / "contentforge_clone_output.wav")

    try:
        import torch
        import torchaudio as ta
        from chatterbox.tts import ChatterboxTTS

        device = "cuda" if torch.cuda.is_available() else "cpu"
        model = ChatterboxTTS.from_pretrained(device=device)

        wav_path = output_path
        if not wav_path.endswith(".wav"):
            wav_path = wav_path.rsplit(".", 1)[0] + ".wav"

        wav = model.generate(text, audio_prompt_path=sample_path)
        ta.save(wav_path, wav, model.sr)

        return wav_path, None
    except ImportError:
        return None, "chatterbox-tts tidak terinstall. Jalankan: pip install chatterbox-tts"
    except Exception as e:
        return None, f"ChatterBox error: {e}"


def generate_voice(
    text: str,
    voice_id: str = "id-ID-ArdiNeural",
    sample_path: str | None = None,
    engine: str | None = None,
) -> tuple[str | None, str | None]:
    """Generate voice over, dispatching by selected TTS engine.

    engine: "edge" (default), "coqui", "chatterbox", "elevenlabs", or "openrouter".
    Falls back to the saved setting. Selecting the ChatterBox clone voice in the
    voice combo always uses local ChatterBox cloning.
    """
    if engine is None:
        engine = secure_get("tts_engine") or "edge"
    if engine == "chatterbox" or voice_id == CHATTERBOX_VOICE_ID:
        return generate_voice_clone(text, sample_path)
    if engine == "coqui":
        from core.tts_coqui import generate_coqui_clone
        return generate_coqui_clone(text, sample_path, language="id", device="cpu")
    if engine == "elevenlabs":
        from core.tts_api import generate_elevenlabs
        api_key = secure_get("tts_elevenlabs_api_key") or ""
        voice = secure_get("tts_elevenlabs_voice") or ""
        return generate_elevenlabs(text, api_key, voice)
    if engine == "openrouter":
        from core.tts_api import generate_openrouter_tts
        api_key = secure_get("openrouter_api_key") or ""
        model = secure_get("tts_openrouter_model") or ""
        voice = secure_get("tts_openrouter_voice") or ""
        return generate_openrouter_tts(text, api_key, model, voice, sample_path=sample_path)
    return generate_voice_over(text, voice_id)
