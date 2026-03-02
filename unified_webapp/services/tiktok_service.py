from __future__ import annotations

import re
import time
from typing import Any
from urllib.parse import urlparse

import requests


class TikTokError(RuntimeError):
    pass


def _extract_video_id(post_url: str) -> str:
    parsed = urlparse(post_url)
    match = re.search(r"/video/(\d+)", parsed.path)
    if match:
        return match.group(1)

    # Some copied URLs keep ID as the final path segment.
    last_segment = parsed.path.rstrip("/").split("/")[-1]
    if last_segment.isdigit():
        return last_segment

    raise TikTokError("Could not extract TikTok video ID from URL")


def _build_api_url(video_id: str, cursor: int) -> str:
    return (
        "https://www.tiktok.com/api/comment/list/?"
        "WebIdLastTime=1730120021&aid=1988&app_language=en&app_name=tiktok_web"
        f"&aweme_id={video_id}"
        "&browser_language=en-US&browser_name=Mozilla&browser_online=true"
        "&browser_platform=Win32&channel=tiktok_web&cookie_enabled=true&count=20"
        f"&cursor={cursor}"
        "&data_collection_enabled=false&device_platform=web_pc&from_page=video"
        "&is_page_visible=true&os=windows&region=US&screen_height=973&screen_width=1279"
        "&tz_name=Africa%2FCairo&user_is_login=false&webcast_language=en"
    )


def _extract_text(comment_payload: dict[str, Any]) -> str:
    share_desc = (comment_payload.get("share_info") or {}).get("desc")
    if isinstance(share_desc, str) and share_desc.strip():
        return share_desc.strip()

    text = comment_payload.get("text")
    return text.strip() if isinstance(text, str) else ""


def scrape_tiktok_comments(post_url: str, max_comments: int = 200) -> list[dict[str, Any]]:
    video_id = _extract_video_id(post_url)
    cursor = 0
    comments: list[dict[str, Any]] = []
    max_comments = max(1, int(max_comments))

    headers = {
        "accept": "*/*",
        "accept-language": "en-US,en;q=0.9",
        "cache-control": "no-cache",
        "pragma": "no-cache",
        "referer": post_url,
        "sec-fetch-dest": "empty",
        "sec-fetch-mode": "cors",
        "sec-fetch-site": "same-origin",
        "user-agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
        ),
    }

    while len(comments) < max_comments:
        api_url = _build_api_url(video_id=video_id, cursor=cursor)
        response = requests.get(api_url, headers=headers, timeout=20)
        if response.status_code != 200:
            raise TikTokError(f"TikTok API request failed (HTTP {response.status_code})")

        payload = response.json()
        chunk = payload.get("comments") or []
        if not chunk:
            break

        for item in chunk:
            text = _extract_text(item)
            comments.append(
                {
                    "text": text,
                    "comment_id": item.get("cid"),
                    "create_time": item.get("create_time"),
                    "author_nickname": (item.get("user") or {}).get("nickname"),
                }
            )
            if len(comments) >= max_comments:
                break

        has_more = payload.get("has_more")
        if has_more != 1:
            break

        cursor += 20
        time.sleep(0.4)

    if not comments:
        raise TikTokError(
            "No comments returned. TikTok frequently blocks unsigned requests; try another URL or run again later."
        )

    return comments
