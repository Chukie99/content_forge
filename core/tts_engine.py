import asyncio
import tempfile
from pathlib import Path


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

XTTS_VOICE_ID = "xtts-clone"
XTTS_DISPLAY_NAME = "XTTS v2 - Clone Suara Lo"


def is_xtts_available() -> bool:
    try:
        from TTS.api import TTS as _TTS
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
    if is_xtts_available():
        result.append((XTTS_VOICE_ID, XTTS_DISPLAY_NAME))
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

    if voice_id == XTTS_VOICE_ID:
        return None, "XTTS Clone memerlukan voice sample. Klik 'Load Sample' dulu."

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
    if not text.strip():
        return None, "Teks kosong"

    if not sample_path or not Path(sample_path).exists():
        return None, "File sample suara tidak ditemukan"

    if output_path is None:
        output_path = str(Path(tempfile.gettempdir()) / "contentforge_clone_output.wav")

    try:
        from TTS.api import TTS as TTSModel

        model = TTSModel(model_name="tts_models/multilingual/multi-dataset/xtts_v2")

        wav_path = output_path
        if not wav_path.endswith(".wav"):
            wav_path = wav_path.rsplit(".", 1)[0] + ".wav"

        model.tts_to_file(
            text=text,
            speaker_wav=sample_path,
            language=language,
            file_path=wav_path,
        )

        return wav_path, None
    except ImportError:
        return None, "TTS (Coqui) tidak terinstall. Jalankan: pip install TTS"
    except Exception as e:
        return None, f"XTTS error: {e}"
