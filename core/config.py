# -*- coding: utf-8 -*-
"""Konfigurasi aplikasi Kedai Kopi Gayo."""
import os


def get_secret(name: str, default: str = "") -> str:
    """Ambil nilai dari environment, lalu dari .env file jika ada."""
    val = os.environ.get(name)
    if val:
        return val
    # Baca .env di root project
    import pathlib
    env_path = pathlib.Path(__file__).parent.parent / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if k == name:
                return v
    return default


# ── Path & Model Gemini (cloud fallback) ─────────────────────
DB_PATH    = os.environ.get("KEDAI_DB", os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "data", "kedai.db"
))
MODEL_NAME = os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite")
TIMEZONE   = "Asia/Jakarta"

# ── Ollama (lokal, default) ───────────────────────────────────
OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL    = os.environ.get("OLLAMA_MODEL",    "qwen2.5:3b")

# ── Batas keamanan chat ───────────────────────────────────────
MAX_MESSAGE_CHARS           = 500
MAX_MESSAGES_PER_SESSION    = 60
MAX_ORDERS_PER_SESSION      = 10
MIN_SECONDS_BETWEEN_MESSAGES = 1.0
MAX_ITEMS_PER_ORDER         = 10
MAX_QTY_PER_ITEM            = 20
MAX_TOOL_ROUNDS             = 3

# ── Batas admin & session ─────────────────────────────────────
LOGIN_MAX_FAILS       = 5
LOGIN_LOCK_MINUTES    = 15
ADMIN_SESSION_MINUTES = 30
MIN_PASSWORD_LEN      = 12

# ── Batas produk ──────────────────────────────────────────────
PRICE_MAX           = 10_000_000
STOCK_MAX           = 100_000
LOW_STOCK_THRESHOLD = 5

# ── Enum ──────────────────────────────────────────────────────
STATUSES   = ("baru", "diproses", "selesai", "batal")
CATEGORIES = ("Biji", "Minuman", "Makanan", "Alat")

# ── Alias (kompatibilitas backward) ───────────────────────────
# Dideklarasikan setelah get_secret didefinisikan
GEMINI_API_KEY    = get_secret("GEMINI_API_KEY", "")
MAX_USER_MSG_LEN  = MAX_MESSAGE_CHARS
MAX_HISTORY_LEN   = MAX_MESSAGES_PER_SESSION
RATE_LIMIT_SECONDS = MIN_SECONDS_BETWEEN_MESSAGES
