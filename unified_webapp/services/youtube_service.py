from __future__ import annotations

from itertools import islice
from typing import Any

from youtube_comment_downloader import SORT_BY_POPULAR, YoutubeCommentDownloader


class YoutubeScrapeError(RuntimeError):
    pass


def scrape_youtube_comments(
    video_url: str, max_comments: int = 300
) -> list[dict[str, Any]]:
    max_comments = max(1, int(max_comments))
    downloader = YoutubeCommentDownloader()
    iterator = downloader.get_comments_from_url(video_url, sort_by=SORT_BY_POPULAR)

    comments: list[dict[str, Any]] = []
    for item in islice(iterator, max_comments):
        text = (item.get("text") or "").strip()
        if not text:
            continue

        comments.append(
            {
                "author": item.get("author"),
                "channel": item.get("channel"),
                "comment": text,
            }
        )

    if not comments:
        raise YoutubeScrapeError("No comments were extracted for this YouTube URL")

    return comments
