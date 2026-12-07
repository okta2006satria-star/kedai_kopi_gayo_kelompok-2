"""Validasi input dan pembersih output. Tidak ada streamlit di sini."""
import hmac
import re
import unicodedata
from datetime import datetime, timedelta

from . import config
from .db import get_conn, now_str

_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_TAGS = re.compile(r"<[^>]*>")
_MD_IMG = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_MD_LINK = re.compile(r"\[([^\]]*)\]\((?:https?|javascript|data):[^)]*\)", re.I)


def clean_text(value: str, max_len: int) -> str:
    """Normalisasi teks bebas: buang karakter kontrol, potong panjang, rapikan spasi."""
    value = unicodedata.normalize("NFKC", str(value))
    value = _CTRL.sub("", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value[:max_len]


def clean_customer_name(value: str) -> str:
    """Nama pelanggan disimpan apa adanya sebagai teks (tanpa tag), maksimal 40 karakter."""
    name = _TAGS.sub("", clean_text(value, 80))
    return name[:40].strip()


def sanitize_reply(text: str) -> str:
    """Jawaban model ditampilkan sebagai markdown. Buang tag HTML, gambar, dan tautan luar."""
    text = _CTRL.sub("", str(text))
    text = _TAGS.sub("", text)
    text = _MD_IMG.sub("", text)
    text = _MD_LINK.sub(r"\1", text)
    return text.strip()


def parse_int(value, lo: int, hi: int):
    """Ubah ke int dengan batas. Kembalikan None bila tidak valid."""
    if isinstance(value, bool):
        return None
    try:
        if isinstance(value, float):
            if value != int(value):
                return None
            value = int(value)
        n = int(str(value).strip())
    except (TypeError, ValueError):
        return None
    return n if lo <= n <= hi else None


def safe_sort(column: str, allowed: dict, default: str) -> str:
    """Nama kolom tidak boleh datang dari input. Hanya dari daftar putih."""
    return allowed.get(column, default)


def check_password_strength(pw: str) -> bool:
    return len(pw or "") >= config.MIN_PASSWORD_LEN


def verify_password(supplied: str, expected: str) -> bool:
    """Perbandingan waktu-konstan. Tolak bila password server terlalu lemah."""
    if not check_password_strength(expected):
        return False
    return hmac.compare_digest(supplied.encode("utf-8"), expected.encode("utf-8"))


# ---- pembatasan login (disimpan di DB, jadi tidak hilang saat halaman dimuat ulang) ----
def _since(minutes: int) -> str:
    from zoneinfo import ZoneInfo
    t = datetime.now(ZoneInfo(config.TIMEZONE)) - timedelta(minutes=minutes)
    return t.strftime("%Y-%m-%d %H:%M:%S")


def login_locked(db_path=None) -> bool:
    with get_conn(db_path) as c:
        last_ok = c.execute("SELECT MAX(created_at) FROM login_attempts WHERE ok = 1").fetchone()[0] or ""
        since = max(_since(config.LOGIN_LOCK_MINUTES), last_ok)
        fails = c.execute(
            "SELECT COUNT(*) FROM login_attempts WHERE ok = 0 AND created_at > ?", (since,)
        ).fetchone()[0]
    return fails >= config.LOGIN_MAX_FAILS


def record_login(ok: bool, db_path=None) -> None:
    with get_conn(db_path) as c:
        c.execute("INSERT INTO login_attempts (ok, created_at) VALUES (?, ?)", (1 if ok else 0, now_str()))
