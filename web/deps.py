import secrets
import hmac
import time
from fastapi import Request, HTTPException, Depends
from fastapi.responses import RedirectResponse
from core import config

SESSION_COOKIE = "admin_session"
CSRF_COOKIE = "csrf_token"

# State login lockout
_failed_attempts = 0
_locked_until = 0.0

def verify_password(plain_pwd: str) -> bool:
    global _failed_attempts, _locked_until
    now = time.time()
    if now < _locked_until:
        return False
    
    # hmac compare
    expected = (config.get_secret("OWNER_PASSWORD", "kedaigayoadmin2026")).encode("utf-8")
    actual = plain_pwd.encode("utf-8")
    is_valid = hmac.compare_digest(expected, actual)

    if is_valid:
        _failed_attempts = 0
        _locked_until = 0.0
        return True
    else:
        _failed_attempts += 1
        if _failed_attempts >= 5:
            _locked_until = now + 900  # 15 menit
        return False

def is_locked() -> tuple[bool, int]:
    global _locked_until
    now = time.time()
    if now < _locked_until:
        return True, int(_locked_until - now)
    return False, 0

def create_admin_token() -> str:
    secret = config.get_secret("SESSION_SECRET", "dev-secret-key-12345")
    token = secrets.token_hex(24)
    sig = hmac.new(secret.encode("utf-8"), token.encode("utf-8"), digestmod="sha256").hexdigest()
    return f"{token}.{sig}"

def verify_admin_token(cookie_val: str | None) -> bool:
    if not cookie_val or "." not in cookie_val:
        return False
    token, sig = cookie_val.split(".", 1)
    secret = config.get_secret("SESSION_SECRET", "dev-secret-key-12345")
    expected = hmac.new(secret.encode("utf-8"), token.encode("utf-8"), digestmod="sha256").hexdigest()
    return hmac.compare_digest(expected, sig)

def get_csrf_token(request: Request) -> str:
    token = request.cookies.get(CSRF_COOKIE)
    if not token:
        token = secrets.token_hex(16)
    return token

def require_admin(request: Request):
    cookie = request.cookies.get(SESSION_COOKIE)
    if not verify_admin_token(cookie):
        raise HTTPException(status_code=303, detail="Unauthorized", headers={"Location": "/admin/login"})
    return True

def require_admin_api(request: Request):
    """
    API version of require_admin that returns JSON 401 instead of HTML redirect.
    Use this for /api/ endpoints where frontend expects JSON response.
    """
    cookie = request.cookies.get(SESSION_COOKIE)
    if not verify_admin_token(cookie):
        raise HTTPException(status_code=401, detail="Unauthorized - Please login")
    return True
