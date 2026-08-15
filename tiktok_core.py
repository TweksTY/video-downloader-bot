"""Pure helpers for TikTok URL handling and page parsing (no Telegram side effects)."""

from __future__ import annotations

import json
import re
from typing import Any

from bs4 import BeautifulSoup

URL_REGEX: str = r"(?<=\.com/)(.+?)(?=\?|$)"
TIKTOK_URL_REGEX: str = r"(?:www\.|vt\.|vm\.)?tiktok\.com\S*"
INVALID_REDIRECT_MARKER: str = "https://www.tiktok.com/?_r=1"
MAX_VIDEO_BYTES: int = 52_428_800
REHYDRATION_SCRIPT_ID: str = "__UNIVERSAL_DATA_FOR_REHYDRATION__"


def extract_tiktok_url(text: str) -> str | None:
    """Return the first TikTok URL fragment found in text, or None."""
    match = re.search(TIKTOK_URL_REGEX, text or "")
    return match.group() if match else None


def is_invalid_redirect(redirect_url: str) -> bool:
    """True when a short link resolves to the TikTok home page."""
    return INVALID_REDIRECT_MARKER in (redirect_url or "")


def is_slideshow_url(url: str) -> bool:
    """True when the resolved TikTok URL points to a photo slideshow."""
    return "photo" in (url or "")


def build_video_filename(video_url: str) -> str:
    """Build a local .mp4 filename from a full TikTok watch URL."""
    parts = re.findall(URL_REGEX, video_url)
    if not parts:
        raise ValueError(f"Cannot derive filename from URL: {video_url}")
    return parts[0].replace("/", "_") + ".mp4"


def parse_rehydration_json(html: str) -> dict[str, Any] | None:
    """Parse __UNIVERSAL_DATA_FOR_REHYDRATION__ from a TikTok HTML page."""
    soup = BeautifulSoup(html or "", "html.parser")
    script = soup.find("script", attrs={"id": REHYDRATION_SCRIPT_ID})
    if script is None or not script.string:
        return None
    try:
        data = json.loads(script.string)
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def extract_media_url(tt_json: dict[str, Any]) -> str:
    """
    Pick a downloadable media URL from rehydration JSON.
    Prefer playAddr; fall back to downloadAddr.
    """
    try:
        video = tt_json["__DEFAULT_SCOPE__"]["webapp.video-detail"]["itemInfo"][
            "itemStruct"
        ]["video"]
    except (KeyError, TypeError) as exc:
        raise ValueError("Unable to get tiktok download URL") from exc

    play_addr = video.get("playAddr") or ""
    if play_addr:
        return play_addr

    download_addr = video.get("downloadAddr") or ""
    if download_addr:
        return download_addr

    raise ValueError("Unable to get tiktok download URL")


def assert_within_telegram_limit(content_length: int | str | None) -> None:
    """Raise Exception('413') when Content-Length exceeds Telegram's upload limit."""
    if content_length is None:
        return
    if int(content_length) >= MAX_VIDEO_BYTES:
        raise Exception("413")


def choose_download_handler(url: str) -> str:
    """Return 'slideshow' or 'video' for the given resolved URL."""
    return "slideshow" if is_slideshow_url(url) else "video"
