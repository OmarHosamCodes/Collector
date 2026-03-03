from __future__ import annotations

from typing import Any

try:
    from facebook_scraper import get_posts
except ImportError as import_error:
    get_posts = None
    _FACEBOOK_IMPORT_ERROR = import_error
else:
    _FACEBOOK_IMPORT_ERROR = None

from .url_utils import canonical_facebook_url


class FacebookScrapeError(RuntimeError):
    pass


def _coerce_comment(
    raw: dict[str, Any], parent_id: str | None = None
) -> dict[str, Any]:
    text = (raw.get("comment_text") or raw.get("text") or "").strip()
    return {
        "comment_id": raw.get("comment_id") or raw.get("commentId"),
        "parent_comment_id": parent_id,
        "is_reply": parent_id is not None,
        "author": raw.get("commenter_name") or raw.get("author"),
        "comment": text,
        "time": raw.get("comment_time") or raw.get("time"),
        "likes": raw.get("comment_reactions") or raw.get("comment_reaction_count"),
    }


def scrape_facebook_comments(
    post_url: str,
    max_comments: int = 200,
) -> list[dict[str, Any]]:
    if get_posts is None:
        raise FacebookScrapeError(
            "facebook-scraper dependency is incomplete. Install with: "
            "pip install lxml_html_clean (or pip install 'lxml[html_clean]'). "
            f"Original error: {_FACEBOOK_IMPORT_ERROR}"
        )

    normalized_url = canonical_facebook_url(post_url)
    max_comments = max(1, int(max_comments))

    try:
        posts = get_posts(
            post_urls=[normalized_url],
            options={
                "comments": max_comments,
                "allow_extra_requests": False,
            },
            timeout=20,
        )
        first_post = next(posts, None)
    except Exception as exc:
        raise FacebookScrapeError(str(exc)) from exc

    if not first_post:
        raise FacebookScrapeError("Could not resolve the Facebook post from this URL")

    raw_comments = first_post.get("comments_full") or first_post.get("comments") or []
    if not raw_comments:
        raise FacebookScrapeError(
            "No comments were extracted. This post may require login or restricted visibility."
        )

    comments: list[dict[str, Any]] = []
    for item in raw_comments:
        top = _coerce_comment(item)
        comments.append(top)

        top_id = top.get("comment_id")
        replies = item.get("replies") or item.get("comment_replies") or []
        for reply in replies:
            comments.append(
                _coerce_comment(
                    reply, parent_id=top_id if isinstance(top_id, str) else None
                )
            )

        if len(comments) >= max_comments:
            break

    return comments[:max_comments]
