import re
from core.ai_client import chat_completion

DETECT_SYSTEM = """Detect the language of the following text. Return ONLY the language code in lowercase.

Common codes: id (Indonesian), en (English), ms (Malay), ja (Japanese), ko (Korean), zh (Chinese), ar (Arabic), es (Spanish), pt (Portuguese), fr (French), de (German), hi (Hindi), th (Thai), vi (Vietnamese).

Examples:
- "Halo dunia" → id
- "Hello world" → en
- "Selamat pagi" → id

Output ONLY the 2-letter language code. Nothing else.
"""

TRANSLATE_SYSTEM = """You are a professional translator. Translate the given text to the target language.

Rules:
- Maintain the original tone and meaning
- For short-form video content, keep translations natural and catchy
- Preserve any formatting, line breaks, and structure
- If the text is already in the target language, return it unchanged
- Output ONLY the translated text. Nothing else.
"""


def detect_language(text: str) -> tuple[str, str | None, str | None]:
    """Detect the language of given text using AI.

    Args:
        text: Text to detect language for.

    Returns:
        Tuple of (language_code, provider_name, error_message).
        language_code is a 2-letter ISO code (e.g., "id", "en").
    """
    if not text.strip():
        return "id", None, "Text is empty"

    sample = text[:500]
    raw, provider, error = chat_completion(DETECT_SYSTEM, sample, temperature=0.1)
    if raw is None:
        return "id", provider, error

    lang = raw.strip().lower().strip('"').strip("'")[:2]
    if len(lang) == 2 and lang.isalpha():
        return lang, provider, None
    return "id", provider, None


def translate_text(text: str, target_lang: str = "id") -> tuple[str, str | None, str | None]:
    """Translate text to target language using AI.

    Args:
        text: Text to translate.
        target_lang: Target language code (e.g., "id", "en", "ja").

    Returns:
        Tuple of (translated_text, provider_name, error_message).
    """
    if not text.strip():
        return text, None, "Text is empty"

    user_prompt = f"Target language: {target_lang}\n\nText to translate:\n{text}"
    raw, provider, error = chat_completion(TRANSLATE_SYSTEM, user_prompt, temperature=0.3)
    if raw is None:
        return text, provider, error

    code_block = re.search(r"```(?:\w+)?\s*(.*?)\s*```", raw, re.DOTALL)
    result = code_block.group(1).strip() if code_block else raw.strip()
    return result, provider, None


LANG_NAMES = {
    "id": "Bahasa Indonesia",
    "en": "English",
    "ms": "Bahasa Melayu",
    "ja": "Japanese (日本語)",
    "ko": "Korean (한국어)",
    "zh": "Chinese (中文)",
    "ar": "Arabic (العربية)",
    "es": "Spanish (Español)",
    "pt": "Portuguese (Português)",
    "fr": "French (Français)",
    "de": "German (Deutsch)",
    "hi": "Hindi (हिन्दी)",
    "th": "Thai (ไทย)",
    "vi": "Vietnamese (Tiếng Việt)",
}

TARGET_LANGS = [
    ("id", "Bahasa Indonesia"),
    ("en", "English"),
    ("ms", "Bahasa Melayu"),
    ("ja", "Japanese"),
    ("ko", "Korean"),
    ("zh", "Chinese"),
    ("es", "Spanish"),
    ("pt", "Portuguese"),
    ("fr", "French"),
    ("de", "German"),
    ("ar", "Arabic"),
    ("hi", "Hindi"),
    ("th", "Thai"),
    ("vi", "Vietnamese"),
]
