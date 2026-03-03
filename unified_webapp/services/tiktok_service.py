from __future__ import annotations

import json
import random
import re
import time
from typing import Any

import requests

from .url_utils import ensure_http_url, extract_tiktok_video_id, resolve_final_url


class TikTokError(RuntimeError):
    pass


def _build_api_url() -> str:
    return "https://www.tiktok.com/api/comment/list/"


def _generate_device_id() -> str:
    return "".join(random.choice("0123456789") for _ in range(19))


def _build_api_params(
    video_id: str, cursor: int, count: int, device_id: str
) -> dict[str, str]:
    return {
        "aid": "1988",
        "app_language": "ja-JP",
        "app_name": "tiktok_web",
        "aweme_id": video_id,
        "browser_language": "en-US",
        "browser_name": "Mozilla",
        "browser_online": "true",
        "browser_platform": "Linux x86_64",
        "browser_version": "5.0 (X11)",
        "channel": "tiktok_web",
        "cookie_enabled": "true",
        "count": str(max(1, min(50, count))),
        "cursor": str(max(0, cursor)),
        "device_id": device_id,
        "os": "linux",
        "region": "ID",
        "screen_height": "768",
        "screen_width": "1366",
    }


def _extract_text(comment_payload: dict[str, Any]) -> str:
    text = comment_payload.get("text")
    if isinstance(text, str) and text.strip():
        return text.strip()

    share_desc = (comment_payload.get("share_info") or {}).get("desc")
    if isinstance(share_desc, str) and share_desc.strip():
        return share_desc.strip()

    return ""


def _coerce_comment(
    item: dict[str, Any], parent_comment_id: str | None = None
) -> dict[str, Any]:
    return {
        "text": _extract_text(item),
        "comment_id": item.get("cid") or item.get("id"),
        "parent_comment_id": parent_comment_id,
        "is_reply": parent_comment_id is not None,
        "create_time": item.get("create_time"),
        "author_nickname": (item.get("user") or {}).get("nickname")
        or item.get("author"),
    }


def _parse_sigi_state_comments(html: str) -> list[dict[str, Any]]:
    match = re.search(r'<script id="SIGI_STATE"[^>]*>(.*?)</script>', html, re.DOTALL)
    if not match:
        return []

    try:
        payload = json.loads(match.group(1))
    except json.JSONDecodeError:
        return []

    comments = []
    comment_module = payload.get("CommentModule") or {}
    for cid, item in comment_module.items():
        if not isinstance(item, dict):
            continue
        parent_id = item.get("reply_comment_id") or item.get("replyToCommentId")
        comment = _coerce_comment(
            item, parent_comment_id=parent_id if isinstance(parent_id, str) else None
        )
        if comment["text"]:
            comment["comment_id"] = comment["comment_id"] or cid
            comments.append(comment)
    return comments


def _parse_universal_data_comments(html: str) -> list[dict[str, Any]]:
    match = re.search(
        r'<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>',
        html,
        re.DOTALL,
    )
    if not match:
        return []

    try:
        payload = json.loads(match.group(1))
    except json.JSONDecodeError:
        return []

    comments = []
    default_scope = payload.get("__DEFAULT_SCOPE__") or {}
    for value in default_scope.values():
        if not isinstance(value, dict):
            continue
        comment_bucket = value.get("comment") or {}
        for item in comment_bucket.get("comments") or []:
            if isinstance(item, dict):
                comment = _coerce_comment(item)
                if comment["text"]:
                    comments.append(comment)
    return comments


def _parse_universal_data_comment_count(html: str) -> int | None:
    match = re.search(
        r'<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>',
        html,
        re.DOTALL,
    )
    if not match:
        return None

    try:
        payload = json.loads(match.group(1))
    except json.JSONDecodeError:
        return None

    default_scope = payload.get("__DEFAULT_SCOPE__") or {}
    video_detail = default_scope.get("webapp.video-detail") or {}
    if not isinstance(video_detail, dict):
        return None

    item_info = video_detail.get("itemInfo") or {}
    item_struct = item_info.get("itemStruct") if isinstance(item_info, dict) else {}
    stats = item_struct.get("stats") if isinstance(item_struct, dict) else {}
    if not isinstance(stats, dict):
        return None

    raw_count = stats.get("commentCount")
    try:
        return int(raw_count)
    except (TypeError, ValueError):
        return None


def _extract_comments_from_video_page(
    post_url: str, headers: dict[str, str], max_comments: int
) -> tuple[list[dict[str, Any]], int | None]:
    response = requests.get(post_url, headers=headers, timeout=20)
    if response.status_code != 200:
        return [], None

    html = response.text
    lower_html = html.lower()
    if "please wait..." in lower_html and "waf" in lower_html:
        raise TikTokError(
            "TikTok WAF challenge blocked the request. Provide TikTok web cookies (ttwid/msToken/sessionid) or use a residential proxy."
        )

    comments = _parse_sigi_state_comments(html)
    if not comments:
        comments = _parse_universal_data_comments(html)

    comment_count = _parse_universal_data_comment_count(html)
    return comments[:max_comments], comment_count


def scrape_tiktok_comments(
    post_url: str,
    max_comments: int = 200,
    cookie: str | None = None,
) -> list[dict[str, Any]]:
    normalized_url = ensure_http_url(post_url)
    try:
        resolved_url = resolve_final_url(normalized_url)
    except requests.RequestException:
        resolved_url = normalized_url

    video_id = extract_tiktok_video_id(resolved_url)
    if not video_id:
        raise TikTokError("Could not extract TikTok video ID from URL")

    cursor = 0
    comments: list[dict[str, Any]] = []
    empty_api_body_seen = False
    max_comments = max(1, int(max_comments))
    device_id = _generate_device_id()

    headers = {
        "accept": "application/json, text/plain, */*",
        "referer": resolved_url,
        "user-agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/89.0.4389.114 Safari/537.36"
        ),
    }
    if cookie and cookie.strip():
        headers["cookie"] = cookie.strip()

    while len(comments) < max_comments:
        api_url = _build_api_url()
        api_params = _build_api_params(
            video_id=video_id,
            cursor=cursor,
            count=max_comments - len(comments),
            device_id=device_id,
        )
        response = requests.get(api_url, params=api_params, headers=headers, timeout=20)
        if response.status_code != 200:
            raise TikTokError(
                f"TikTok API request failed (HTTP {response.status_code})"
            )

        if not response.content.strip():
            empty_api_body_seen = True
            break

        try:
            payload = response.json()
        except json.JSONDecodeError:
            payload = {}

        status_code = payload.get("status_code")
        if status_code not in (None, 0):
            if status_code == 5 and not headers.get("cookie"):
                raise TikTokError(
                    "TikTok denied unauthenticated comment access (status_code=5). Provide TikTok web cookies (ttwid/msToken/sessionid)."
                )
            raise TikTokError(
                f"TikTok API blocked this request (status_code={status_code}, status_msg={payload.get('status_msg')!r})"
            )

        chunk = payload.get("comments") or []
        for item in chunk:
            comments.append(_coerce_comment(item))
            for reply in item.get("reply_comment") or []:
                comments.append(
                    _coerce_comment(reply, parent_comment_id=item.get("cid"))
                )
            if len(comments) >= max_comments:
                break

        if len(comments) >= max_comments:
            break

        has_more = payload.get("has_more")
        if has_more != 1:
            break

        next_cursor = payload.get("cursor")
        if isinstance(next_cursor, int) and next_cursor >= 0:
            cursor = next_cursor
        else:
            cursor += min(50, max_comments - len(comments))
        time.sleep(0.4)

    if comments:
        return comments[:max_comments]

    fallback_comments, page_comment_count = _extract_comments_from_video_page(
        post_url=resolved_url,
        headers=headers,
        max_comments=max_comments,
    )
    if fallback_comments:
        return fallback_comments

    if page_comment_count == 0:
        return []

    if empty_api_body_seen:
        if page_comment_count and page_comment_count > 0:
            raise TikTokError(
                f"TikTok returned an empty body for /api/comment/list while the page reports {page_comment_count} comments. "
                "This indicates signed browser query params are required (for example X-Bogus/X-Gnarly/msToken), and cookie-only requests are blocked."
            )
        raise TikTokError(
            "TikTok returned an empty body for /api/comment/list. "
            "This indicates signed browser query params are required (for example X-Bogus/X-Gnarly/msToken), and cookie-only requests are blocked."
        )

    raise TikTokError(
        "No comments returned. TikTok may be blocking unauthenticated API access for this URL."
    )
