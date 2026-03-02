from __future__ import annotations

from datetime import datetime
from typing import Any

from facebook_scraper import get_posts


def _serialize_datetime(value: Any) -> str | None:
    if isinstance(value, datetime):
        return value.isoformat()
    if value is None:
        return None
    return str(value)


def fetch_facebook_posts(
    page_name: str,
    pages: int = 3,
    include_comments: bool = False,
    comments_limit: int | bool = 10,
):
    options = {}
    if include_comments:
        options["comments"] = comments_limit

    posts = []
    for post in get_posts(page_name, pages=max(1, pages), options=options):
        comments_preview = []
        if include_comments:
            for comment in (post.get("comments_full") or [])[:10]:
                comments_preview.append(
                    {
                        "commenter_name": comment.get("commenter_name"),
                        "comment_text": comment.get("comment_text"),
                        "comment_time": _serialize_datetime(comment.get("comment_time")),
                    }
                )

        posts.append(
            {
                "post_id": post.get("post_id"),
                "post_url": post.get("post_url"),
                "text": post.get("text") or post.get("post_text"),
                "time": _serialize_datetime(post.get("time")),
                "likes": post.get("likes"),
                "comments": post.get("comments"),
                "shares": post.get("shares"),
                "reactions": post.get("reactions") or {},
                "comments_preview": comments_preview,
            }
        )

    return posts
