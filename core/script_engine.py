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


def _build_user_prompt(
    title: str,
    summary: str,
    reason: str,
    style: str,
    custom_style: str = "",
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
) -> tuple[str | None, str | None, str | None]:
    user_prompt = _build_user_prompt(title, summary, reason, style, custom_style)

    raw, provider, error = chat_completion(SYSTEM_PROMPT, user_prompt)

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
