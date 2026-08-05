from pathlib import Path


def is_whisper_available() -> bool:
    try:
        from faster_whisper import WhisperModel  # noqa: F401
        return True
    except ImportError:
        return False


def transcribe_audio(
    audio_path: str,
    model_size: str = "base",
    device: str = "cpu",
    language: str = "id",
) -> tuple[list[dict] | None, str | None]:
    """Transcribe audio to timestamped segments using faster-whisper (local, CPU).

    Returns (segments, error). Each segment: {"start": s, "end": e, "text": str}.
    """
    if not audio_path or not Path(audio_path).exists():
        return None, "File audio tidak ditemukan"
    if not is_whisper_available():
        return None, "faster-whisper belum terinstall. Jalankan: pip install faster-whisper"

    try:
        from faster_whisper import WhisperModel

        model = WhisperModel(model_size, device=device, compute_type="int8")
        segments, _info = model.transcribe(audio_path, language=language, beam_size=1)

        result = []
        for seg in segments:
            text = (seg.text or "").strip()
            if text:
                result.append({
                    "start": float(seg.start),
                    "end": float(seg.end),
                    "text": text,
                })
        if not result:
            return None, "Whisper tidak menemukan teks (periksa volume/kualitas audio)"
        return result, None
    except Exception as e:
        return None, f"Whisper error: {e}"


def _fmt_srt(sec: float) -> str:
    ms = int(round(sec * 1000))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def build_srt(segments: list[dict]) -> str:
    lines = []
    for i, seg in enumerate(segments, 1):
        start = _fmt_srt(seg["start"])
        end = _fmt_srt(seg["end"])
        lines.append(f"{i}\n{start} --> {end}\n{seg['text']}\n")
    return "\n".join(lines)


def save_srt(segments: list[dict], output_path: str) -> tuple[str | None, str | None]:
    if not segments:
        return None, "Tidak ada segmen untuk disimpan"
    try:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_text(build_srt(segments), encoding="utf-8")
        return output_path, None
    except Exception as e:
        return None, f"Gagal simpan SRT: {e}"
