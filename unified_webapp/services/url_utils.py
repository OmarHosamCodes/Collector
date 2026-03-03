from __future__ import annotations

import re
from urllib.parse import parse_qs, urlparse

import requests

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
)

_SHORT_TIKTOK_HOSTS = {"vm.tiktok.com", "vt.tiktok.com"}
_YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
    "www.youtu.be",
}
_HOSTNAME_RE = re.compile(r"^[a-z0-9.-]+$")


def _normalized_host(netloc: str) -> str:
    host = (netloc or "").strip().lower()
    if "@" in host:
        host = host.rsplit("@", 1)[1]
    if ":" in host:
        host = host.split(":", 1)[0]
    return host


def ensure_http_url(raw_url: str) -> str:
    candidate = (raw_url or "").strip()
    if not candidate:
        return ""
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", candidate):
        return f"https://{candidate}"
    return candidate


def resolve_final_url(url: str, timeout: int = 20) -> str:
    normalized = ensure_http_url(url)
    if not normalized:
        return ""
    response = requests.get(
        normalized,
        allow_redirects=True,
        timeout=timeout,
        headers={"user-agent": USER_AGENT},
    )
    return response.url


def extract_instagram_shortcode(url: str) -> str | None:
    normalized = ensure_http_url(url)
    parsed = urlparse(normalized)
    host = parsed.netloc.lower()
    if "instagram.com" not in host and "instagr.am" not in host:
        return None

    match = re.search(r"/(?:reel|reels|p|tv)/([^/?#]+)/?", parsed.path)
    if match:
        return match.group(1)
    return None


def extract_tiktok_video_id(url: str) -> str | None:
    normalized = ensure_http_url(url)
    if not normalized:
        return None

    parsed = urlparse(normalized)
    query = parse_qs(parsed.query)

    for key in ("aweme_id", "item_id", "video_id"):
        val = (query.get(key) or [""])[0]
        if val.isdigit():
            return val

    path = parsed.path or ""
    for pattern in (r"/video/(\d+)", r"/v/(\d+)(?:\.html)?"):
        match = re.search(pattern, path)
        if match:
            return match.group(1)

    last_segment = path.rstrip("/").split("/")[-1]
    if last_segment.isdigit():
        return last_segment

    host = parsed.netloc.lower()
    short_path = path.startswith("/t/") or "/share/video/" in path
    if host in _SHORT_TIKTOK_HOSTS or short_path:
        try:
            redirected = resolve_final_url(normalized)
        except requests.RequestException:
            return None
        if redirected != normalized:
            return extract_tiktok_video_id(redirected)

    return None


def extract_youtube_video_id(url: str) -> str | None:
    normalized = ensure_http_url(url)
    if not normalized:
        return None

    parsed = urlparse(normalized)
    host = parsed.netloc.lower()
    if host not in _YOUTUBE_HOSTS and not host.endswith("youtube.com"):
        return None

    if host.endswith("youtu.be"):
        candidate = parsed.path.strip("/").split("/")[0]
        if candidate:
            return candidate

    query = parse_qs(parsed.query)
    v = (query.get("v") or [""])[0]
    if v:
        return v

    for pattern in (
        r"/shorts/([^/?#]+)",
        r"/live/([^/?#]+)",
        r"/embed/([^/?#]+)",
        r"/v/([^/?#]+)",
    ):
        match = re.search(pattern, parsed.path)
        if match:
            return match.group(1)

    return None


def canonical_youtube_url(url: str) -> str | None:
    video_id = extract_youtube_video_id(url)
    if not video_id:
        return None
    return f"https://www.youtube.com/watch?v={video_id}"


def canonical_facebook_url(url: str) -> str:
    normalized = ensure_http_url(url)
    parsed = urlparse(normalized)
    host = _normalized_host(parsed.netloc)

    if (
        not normalized
        or parsed.scheme not in {"http", "https"}
        or not host
        or " " in host
        or _HOSTNAME_RE.fullmatch(host) is None
    ):
        raise ValueError(
            "post_url must be a valid Facebook URL "
            "(example: https://www.facebook.com/...)"
        )

    if host != "facebook.com" and not host.endswith(".facebook.com"):
        raise ValueError(
            "post_url must point to facebook.com "
            "(example: https://www.facebook.com/...)"
        )

    return normalized
