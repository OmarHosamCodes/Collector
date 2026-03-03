from __future__ import annotations

from typing import Any

from youtube_comment_downloader import SORT_BY_POPULAR, YoutubeCommentDownloader

from .url_utils import canonical_youtube_url


class YoutubeScrapeError(RuntimeError):
    pass


def _parent_comment_id(cid: Any) -> str | None:
    if not isinstance(cid, str) or "." not in cid:
        return None
    return cid.split(".", 1)[0]


def scrape_youtube_comments(
    video_url: str,
    max_comments: int = 300,
    cookie: str | None = None,
) -> list[dict[str, Any]]:
    max_comments = max(1, int(max_comments))
    normalized_url = canonical_youtube_url(video_url)
    if not normalized_url:
        raise YoutubeScrapeError("Invalid YouTube URL")

    downloader = YoutubeCommentDownloader()
    if cookie and cookie.strip():
        downloader.session.headers["Cookie"] = cookie.strip()
    iterator = downloader.get_comments_from_url(normalized_url, sort_by=SORT_BY_POPULAR)

    comments: list[dict[str, Any]] = []
    top_level_count = 0

    for item in iterator:
        text = (item.get("text") or "").strip()
        if not text:
            continue

        is_reply = bool(item.get("reply"))
        parent_id = _parent_comment_id(item.get("cid"))
        comments.append(
            {
                "comment_id": item.get("cid"),
                "parent_comment_id": parent_id,
                "is_reply": is_reply,
                "author": item.get("author"),
                "channel": item.get("channel"),
                "comment": text,
                "time": item.get("time"),
                "votes": item.get("votes"),
                "replies_count": item.get("replies"),
            }
        )

        if not is_reply:
            top_level_count += 1
            if top_level_count >= max_comments:
                break

    if not comments:
        raise YoutubeScrapeError("No comments were extracted for this YouTube URL")

    return comments
