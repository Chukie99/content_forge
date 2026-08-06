from core.db import get_setting, set_setting, delete_setting, get_connection
from core.logger import get_logger

logger = get_logger("secure_store")

SERVICE_NAME = "ContentForge"

_SENSITIVE_KEYS = {
    "openrouter_api_key",
    "groq_api_key",
    "gemini_api_key",
    "openai_api_key",
    "deepseek_api_key",
    "qwen_api_key",
    "pexels_api_key",
    "pixabay_api_key",
    "tts_elevenlabs_api_key",
    "youtube_credentials",
    "youtube_realtime_credentials",
    "x_api_key",
}

_keyring_available = None


def _is_keyring_available() -> bool:
    global _keyring_available
    if _keyring_available is not None:
        return _keyring_available
    try:
        import keyring
        keyring.get_password(SERVICE_NAME, "__test__")
        _keyring_available = True
    except Exception:
        try:
            import keyring
            keyring.set_password(SERVICE_NAME, "__test_probe__", "1")
            keyring.delete_password(SERVICE_NAME, "__test_probe__")
            _keyring_available = True
        except Exception:
            _keyring_available = False
    return _keyring_available


def secure_get(key: str) -> str | None:
    if key not in _SENSITIVE_KEYS:
        return get_setting(key)

    if _is_keyring_available():
        try:
            import keyring
            value = keyring.get_password(SERVICE_NAME, key)
            if value:
                return value
        except Exception:
            pass
    return get_setting(key)


def secure_set(key: str, value: str) -> None:
    if key not in _SENSITIVE_KEYS:
        set_setting(key, value)
        return

    if _is_keyring_available():
        try:
            import keyring
            if value:
                keyring.set_password(SERVICE_NAME, key, value)
            else:
                try:
                    keyring.delete_password(SERVICE_NAME, key)
                except keyring.errors.PasswordDeleteError:
                    pass
            delete_setting(key)
            return
        except Exception:
            pass
    set_setting(key, value)


def migrate_keys_to_keyring() -> int:
    if not _is_keyring_available():
        return 0

    migrated = 0
    conn = get_connection()
    cursor = conn.cursor()
    for key in _SENSITIVE_KEYS:
        cursor.execute("SELECT value FROM settings WHERE key = ?", (key,))
        row = cursor.fetchone()
        if row and row[0]:
            try:
                import keyring
                existing = keyring.get_password(SERVICE_NAME, key)
                if not existing:
                    keyring.set_password(SERVICE_NAME, key, row[0])
                cursor.execute("DELETE FROM settings WHERE key = ?", (key,))
                migrated += 1
            except Exception:
                pass
    conn.commit()
    conn.close()
    return migrated
