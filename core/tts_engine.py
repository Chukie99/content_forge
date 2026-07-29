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


def get_voices_for_lang(lang_code: str) -> list[tuple[str, str]]:
    voices = []
    for voice_id, (label, lang) in AVAILABLE_VOICES.items():
        if lang == lang_code:
            voices.append((voice_id, label))
    return voices


def get_all_voices() -> list[tuple[str, str]]:
    return [(vid, label) for vid, (label, _) in AVAILABLE_VOICES.items()]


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
        asyncio.run(_generate_tts(text, voice_id, output_path))
        return output_path, None
    except ImportError:
        return None, "edge-tts tidak terinstall. Jalankan: pip install edge-tts"
    except Exception as e:
        return None, f"TTS error: {e}"
