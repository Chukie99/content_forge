import time
import requests
from core.secure_store import secure_get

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
    "gemini": {
        "name": "Gemini",
        "url": "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
        "key_setting": "gemini_api_key",
        "model_setting": "gemini_model",
        "default_model": "gemini-2.0-flash",
        "native_format": True,
    },
    "openai": {
        "name": "OpenAI",
        "url": "https://api.openai.com/v1/chat/completions",
        "key_setting": "openai_api_key",
        "model_setting": "openai_model",
        "default_model": "gpt-4o-mini",
    },
    "deepseek": {
        "name": "DeepSeek",
        "url": "https://api.deepseek.com/chat/completions",
        "key_setting": "deepseek_api_key",
        "model_setting": "deepseek_model",
        "default_model": "deepseek-chat",
    },
    "qwen": {
        "name": "Qwen",
        "url": "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
        "key_setting": "qwen_api_key",
        "model_setting": "qwen_model",
        "default_model": "qwen-plus",
    },
}


def has_api_key() -> bool:
    for pk in PROVIDERS:
        key = secure_get(PROVIDERS[pk]["key_setting"])
        if key and key.strip():
            return True
    return False


def _get_provider_order() -> list[str]:
    default = secure_get("default_provider") or "openrouter"
    all_providers = list(PROVIDERS.keys())
    if default in all_providers:
        all_providers.remove(default)
        return [default] + all_providers
    return all_providers


def _call_api(
    provider_key: str,
    messages: list[dict],
    temperature: float = 0.7,
    max_tokens: int = 4096,
) -> tuple[dict | None, str | None]:
    provider = PROVIDERS[provider_key]
    api_key = secure_get(provider["key_setting"])

    if not api_key:
        return None, f"API key {provider['name']} belum diisi"

    model = secure_get(provider["model_setting"]) or provider["default_model"]

    if provider.get("native_format"):
        return _call_gemini(provider, api_key, model, messages, temperature, max_tokens)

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


def fetch_models(provider_key: str) -> tuple[list[str] | None, str | None]:
    provider = PROVIDERS[provider_key]
    api_key = secure_get(provider["key_setting"])
    if not api_key:
        return None, f"API key {provider['name']} belum diisi"

    if provider_key == "gemini":
        try:
            base_url = "https://generativelanguage.googleapis.com/v1beta/models"
            resp = requests.get(
                f"{base_url}?key={api_key}",
                timeout=TIMEOUT,
            )
            resp.raise_for_status()
            data = resp.json()
            models = [m["name"].split("/")[-1] for m in data.get("models", []) if m.get("name")]
            return sorted(models), None
        except Exception as e:
            return None, f"Gemini: {e}"

    if provider_key == "openrouter":
        try:
            resp = requests.get(
                "https://openrouter.ai/api/v1/models",
                headers={"Authorization": f"Bearer {api_key}"},
                timeout=TIMEOUT,
            )
            resp.raise_for_status()
            data = resp.json()
            models = [m["id"] for m in data.get("data", []) if m.get("id")]
            return sorted(models), None
        except Exception as e:
            return None, f"OpenRouter: {e}"

    for base_url, path in [
        ("https://api.groq.com/openai", "/v1/models"),
        ("https://api.openai.com/v1", "/models"),
        ("https://api.deepseek.com", "/v1/models"),
        ("https://dashscope.aliyuncs.com/compatible-mode/v1", "/models"),
    ]:
        if provider_key in ("groq", "openai", "deepseek", "qwen"):
            try:
                resp = requests.get(
                    base_url + path,
                    headers={"Authorization": f"Bearer {api_key}"},
                    timeout=TIMEOUT,
                )
                resp.raise_for_status()
                data = resp.json()
                models = [m["id"] for m in data.get("data", []) if m.get("id")]
                return sorted(models), None
            except Exception as e:
                return None, f"{provider['name']}: {e}"

    return None, f"{provider['name']}: Tidak support fetch models"


def _call_gemini(
    provider: dict,
    api_key: str,
    model: str,
    messages: list[dict],
    temperature: float,
    max_tokens: int,
) -> tuple[dict | None, str | None]:
    base_url = provider["url"].split("?")[0]
    url = f"{base_url}?key={api_key}"

    contents = []
    for msg in messages:
        role = "user" if msg["role"] == "user" else "model"
        contents.append({"role": role, "parts": [{"text": msg["content"]}]})

    payload = {
        "contents": contents,
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
        },
    }

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = requests.post(url, json=payload, timeout=TIMEOUT)
            if resp.status_code == 429 or resp.status_code >= 500:
                if attempt < MAX_RETRIES:
                    time.sleep(RETRY_DELAY * attempt)
                    continue
                return None, f"Gemini: HTTP {resp.status_code}"
            resp.raise_for_status()
            data = resp.json()
            candidates = data.get("candidates", [])
            if candidates:
                content_obj = candidates[0].get("content", {})
                parts = content_obj.get("parts", [])
                content = parts[0].get("text", "") if parts else ""
                return {"choices": [{"message": {"content": content}}]}, None
            return None, "Gemini: No candidates"
        except (requests.Timeout, requests.ConnectionError):
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAY * attempt)
                continue
            return None, "Gemini: Koneksi gagal/timeout"
        except requests.HTTPError as e:
            return None, f"Gemini: {e}"

    return None, "Gemini: Semua retry gagal"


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
