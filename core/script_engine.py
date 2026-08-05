from core.ai_client import chat_completion
from core.db import save_script, get_script_versions

STYLE_INSTRUCTIONS = {
    "Misteri": (
        "Gunakan gaya penuh misteri dan ketegangan. "
        "Buka dengan pertanyaan provokatif atau fakta mengejutkan. "
        "Bangun rasa penasaran di setiap kalimat. "
        "Gunakan kalimat pendek untuk efek dramatis."
    ),
    "Bersahabat": (
        "Gunakan gaya santai, ramah, seperti berbicara dengan teman. "
        "Gunakan bahasa sehari-hari, sedikit humor ringan. "
        "Sapa penonton secara langsung. "
        "Buat suasana hangat dan menyenangkan."
    ),
    "Dramatis": (
        "Gunakan gaya bercerita yang penuh emosi dan intens. "
        "Gunakan metafora, perbandingan dramatis, dan ritme yang kuat. "
        "Bangun klimaks secara bertahap. "
        "Cocok untuk topik sejarah atau kisah luar biasa."
    ),
    "Edukatif": (
        "Gunakan gaya jelas, terstruktur, mudah dipahami. "
        "Jelaskan konsep dari dasar ke lanjutan. "
        "Gunakan analogi sederhana. "
        "Fokus pada pemahaman dan retensi informasi."
    ),
    "Custom": "",
}

SYSTEM_PROMPT = """You are an expert video script writer for YouTube and TikTok Shorts.
Write a complete voice-over script based on the topic provided.

RULES:
- Write in the SAME LANGUAGE as the topic (Indonesian if topic is in Indonesian, English if English).
- Output MUST be plain text only. No JSON, no markdown formatting, no bullet points.
- Script length: 200-600 characters for short-form, or 1000-3000 for longer content.
- Include a strong hook in the first 1-2 sentences.
- Include a clear call-to-action or thought-provoking closing.
- Use natural spoken language (voice-over style).
- Do NOT include stage directions, scene descriptions, or speaker labels.
- Just the spoken words, ready to be read aloud."""

LONG_FORM_SYSTEM_PROMPT = """You are an expert long-form YouTube script writer.
Write a complete, structured voice-over script with chapters based on the topic provided.

RULES:
- Write in the SAME LANGUAGE as the topic (Indonesian if topic is in Indonesian, English if English).
- Output MUST use this EXACT chapter structure format:

[HOOK]
(sp opening hook 1-2 kalimat yang bikin penasaran)

[INTRO]
(salam pembuka + overview apa yang akan dibahas di video ini)

[CHAPTER 1: Judul Bab 1]
(konten bab 1, 150-300 kata)

[CHAPTER 2: Judul Bab 2]
(konten bab 2, 150-300 kata)

[CHAPTER 3: Judul Bab 3]
(konten bab 3, 150-300 kata)

(Tambahkan CHAPTER 4, 5, dst jika topik membutuhkan)

[OUTRO & CTA]
(rangkuman singkat + call to action)

SCRIPT LENGTH:
- Minimum 800 kata, optimal 1200-2000 kata untuk video 8-15 menit.
- Setiap chapter minimal 150 kata.
- Hook harus kuat tapi tetap informatif.

STYLE:
- Gunakan bahasa percakapan alami (voice-over style).
- Variasikan ritme: kalimat pendek untuk penekanan, kalimat panjang untuk penjelasan.
- Sisipkan transisi antar chapter yang natural.
- Gunakan angka, fakta, atau contoh konkret untuk kredibilitas.
- Akhiri dengan CTA yang relevan dengan topik.

Do NOT include stage directions, scene descriptions, or speaker labels.
Just the spoken words with chapter markers."""


def _build_user_prompt(
    title: str,
    summary: str,
    reason: str,
    style: str,
    custom_style: str = "",
    video_mode: str = "shorts",
    chapters: list[str] | None = None,
) -> str:
    style_instruction = STYLE_INSTRUCTIONS.get(style, "")
    if style == "Custom" and custom_style:
        style_instruction = custom_style

    parts = [
        f"Topik: {title}",
        f"Ringkasan: {summary}",
        f"Alasan menarik: {reason}",
        "",
        f"Gaya penulisan: {style}",
    ]

    if style_instruction:
        parts.append(f"Instruksi gaya: {style_instruction}")

    if video_mode == "long":
        if chapters:
            parts.append(f"\nChapter yang direncanakan: {', '.join(chapters)}")
        parts.extend([
            "",
            "Tulis naskah LENGKAP SIAP VOICE-OVER untuk video YouTube long-form (8-15+ menit).",
            "Gunakan format [HOOK], [INTRO], [CHAPTER 1: Judul], [CHAPTER 2: Judul], ..., [OUTRO & CTA].",
            "Minimal 800 kata, optimal 1200-2000 kata.",
            "HANYA teks naskah dengan chapter markers. Tanpa penjelasan lain.",
        ])
    else:
        parts.extend([
            "",
            "Tulis naskah lengkap siap voice-over dalam bahasa yang sama dengan topik.",
            "HANYA teks naskah saja. Tanpa penjelasan lain.",
        ])

    return "\n".join(parts)


def generate_script(
    title: str,
    summary: str,
    reason: str,
    style: str,
    custom_style: str = "",
    video_mode: str = "shorts",
    chapters: list[str] | None = None,
) -> tuple[str | None, str | None, str | None]:
    """Generate a voice-over script for a video topic.

    Args:
        title: Video topic title.
        summary: Topic summary from topic generation.
        reason: Why this topic is interesting/viral.
        style: Writing style (Misteri, Bersahabat, Dramatis, Edukatif, Custom).
        custom_style: Custom style instructions when style="Custom".
        video_mode: "shorts" for 200-600 chars, "long" for 800-2000+ words.
        chapters: List of chapter titles for long-form scripts.

    Returns:
        Tuple of (script_text, provider_name, error_message).
    """
    user_prompt = _build_user_prompt(title, summary, reason, style, custom_style, video_mode, chapters)
    system = LONG_FORM_SYSTEM_PROMPT if video_mode == "long" else SYSTEM_PROMPT

    raw, provider, error = chat_completion(system, user_prompt)

    if raw is None:
        return None, None, error

    script_text = raw.strip()

    return script_text, provider, None


def save_script_to_db(
    topic_id: int,
    style: str,
    content: str,
) -> int:
    versions = get_script_versions(topic_id)
    next_version = (versions[0]["version"] + 1) if versions else 1
    return save_script({
        "topic_id": topic_id,
        "style": style,
        "content": content,
        "char_count": len(content),
        "version": next_version,
    })
