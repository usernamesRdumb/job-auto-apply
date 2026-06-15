"""Browser session helpers for supervised login during job applications."""

import json
import os
import re
from urllib.parse import urlparse

from app.models import database as db
from app.utils.encryption import decrypt, encrypt

PROFILE_DIR = None  # resolved lazily in profile_dir()

LOGIN_URL_HINTS = (
    "login",
    "signin",
    "sign-in",
    "signup",
    "sign-up",
    "auth",
    "oauth",
    "account/create",
    "register",
)

LOGIN_TEXT_PATTERNS = (
    r"sign\s*in",
    r"log\s*in",
    r"create\s*an?\s*account",
    r"create\s*account",
    r"sign\s*up",
    r"continue\s*with\s*google",
    r"sign\s*in\s*with\s*google",
    r"join\s*linkedin",
    r"welcome\s*back",
)

PLATFORM_LOGIN_URLS = {
    "indeed": "https://secure.indeed.com/auth",
    "linkedin": "https://www.linkedin.com/login",
    "ziprecruiter": "https://www.ziprecruiter.com/login",
}


def profile_dir() -> str:
    global PROFILE_DIR
    if PROFILE_DIR is None:
        from app.utils.paths import data_dir
        PROFILE_DIR = os.path.join(data_dir(), "browser_profile")
    os.makedirs(PROFILE_DIR, exist_ok=True)
    return PROFILE_DIR


def platform_from_url(url: str) -> str:
    host = (urlparse(url).netloc or "").lower()
    if "indeed" in host:
        return "indeed"
    if "linkedin" in host:
        return "linkedin"
    if "ziprecruiter" in host:
        return "ziprecruiter"
    if "myworkdayjobs" in host or "workday" in host:
        return "workday"
    if "greenhouse" in host:
        return "greenhouse"
    if "lever.co" in host:
        return "lever"
    return "other"


async def is_login_page(page) -> bool:
    """Heuristic: does the current page require the user to sign in?"""
    url = (page.url or "").lower()
    if any(hint in url for hint in LOGIN_URL_HINTS):
        return True

    try:
        title = (await page.title() or "").lower()
        if any(hint in title for hint in ("sign in", "log in", "login", "create account")):
            return True
    except Exception:
        pass

    try:
        body = (await page.inner_text("body") or "").lower()[:8000]
        matches = sum(
            1 for pattern in LOGIN_TEXT_PATTERNS if re.search(pattern, body)
        )
        if matches >= 2:
            return True
        if matches == 1 and any(h in url for h in LOGIN_URL_HINTS):
            return True
    except Exception:
        pass

    return False


async def save_platform_session(context, platform: str) -> None:
    """Persist encrypted browser storage state for a platform."""
    if platform == "other":
        return
    try:
        state = await context.storage_state()
        db.save_session(platform, encrypt(json.dumps(state)))
    except Exception:
        pass


def load_storage_state(platform: str) -> dict | None:
    """Load saved storage state for a platform, if any."""
    raw = db.get_session(platform)
    if not raw:
        return None
    decrypted = decrypt(raw)
    if not decrypted:
        return None
    try:
        return json.loads(decrypted)
    except json.JSONDecodeError:
        return None


def clear_platform_session(platform: str) -> None:
    db.delete_session(platform)
