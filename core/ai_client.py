import time
import requests
from core.db import get_setting

TIMEOUT = 30
MAX_RETRIES = 2
RETRY_DELAY = 2

PROVIDERS = {
    "openrouter": {
        "name": "OpenRouter",
        "url": "https://openrouter.ai/api/v1/chat/completions",
        "key_setting": "openrouter_api_key",
        "model_setting": "openrouter_model",
        "default_model": "google/gemma-4-26b-a4b-it:free",
    },
    "groq": {
        "name": "Groq",
        "url": "https://api.groq.com/openai/v1/chat/completions",
        "key_setting": "groq_api_key",
        "model_setting": "groq_model",
        "default_model": "llama-3.1-70b-versatile",
    },
}


def has_api_key() -> bool:
    for pk in PROVIDERS:
        key = get_setting(PROVIDERS[pk]["key_setting"])
        if key and key.strip():
            return True
    return False


def _get_provider_order() -> list[str]:
    default = get_setting("default_provider") or "openrouter"
    if default == "groq":
        return ["groq", "openrouter"]
    return ["openrouter", "groq"]


def _call_api(
    provider_key: str,
    messages: list[dict],
    temperature: float = 0.7,
    max_tokens: int = 4096,
) -> tuple[dict | None, str | None]:
    provider = PROVIDERS[provider_key]
    api_key = get_setting(provider["key_setting"])

    if not api_key:
        return None, f"API key {provider['name']} belum diisi"

    model = get_setting(provider["model_setting"]) or provider["default_model"]

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = requests.post(
                provider["url"],
                headers=headers,
                json=payload,
                timeout=TIMEOUT,
            )
            if resp.status_code == 429 or resp.status_code >= 500:
                if attempt < MAX_RETRIES:
                    time.sleep(RETRY_DELAY * attempt)
                    continue
                return None, f"{provider['name']}: HTTP {resp.status_code}"
            resp.raise_for_status()
            return resp.json(), None
        except (requests.Timeout, requests.ConnectionError):
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAY * attempt)
                continue
            return None, f"{provider['name']}: Koneksi gagal/timeout"
        except requests.HTTPError as e:
            return None, f"{provider['name']}: {e}"

    return None, f"{provider['name']}: Semua retry gagal"


def chat_completion(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.7,
    max_tokens: int = 4096,
) -> tuple[str | None, str | None, str | None]:
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    order = _get_provider_order()
    errors = []

    for pk in order:
        result, err = _call_api(pk, messages, temperature, max_tokens)
        if err:
            errors.append(err)
            continue
        if result and "choices" in result and result["choices"]:
            provider_name = PROVIDERS[pk]["name"]
            content = result["choices"][0].get("message", {}).get("content", "")
            return content, provider_name, None

    error_msg = "; ".join(errors) if errors else "Tidak ada response dari AI"
    return None, None, error_msg
