from __future__ import annotations

import re
from typing import Any
from urllib.parse import parse_qs, urlparse

try:
    from facebook_scraper import get_posts
except ImportError as import_error:
    get_posts = None
    _FACEBOOK_IMPORT_ERROR = import_error
else:
    _FACEBOOK_IMPORT_ERROR = None

try:
    from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
    from playwright.sync_api import sync_playwright
except ImportError as import_error:
    sync_playwright = None
    PlaywrightTimeoutError = RuntimeError
    _PLAYWRIGHT_IMPORT_ERROR = import_error
else:
    _PLAYWRIGHT_IMPORT_ERROR = None

from .url_utils import canonical_facebook_url


class FacebookScrapeError(RuntimeError):
    pass


_SHORT_TIME_RE = re.compile(
    r"^\d+\s*(?:s|m|min|mins|h|hr|hrs|d|day|days|w|wk|wks|mo|month|months|y|yr|yrs)$",
    re.IGNORECASE,
)
_TRAILING_TIME_RE = re.compile(
    (
        r"(?P<time>(?:\d+\s+(?:second|minute|hour|day|week|month|year)s?\s+ago|"
        r"\d+\s*(?:s|min|mins|m|h|hr|hrs|d|w|wk|wks|mo|y|yr|yrs)|"
        r"yesterday|just now))$"
    ),
    re.IGNORECASE,
)
_ACTION_RE = re.compile(
    r"^(?:like|reply|share|see translation|write a reply|most relevant|newest|all comments)$",
    re.IGNORECASE,
)


def _parse_cookie_header(cookie_header: str) -> dict[str, str]:
    cookies: dict[str, str] = {}
    for chunk in cookie_header.split(";"):
        part = chunk.strip()
        if not part or "=" not in part:
            continue
        key, value = part.split("=", 1)
        key = key.strip()
        value = value.strip()
        if key:
            cookies[key] = value
    return cookies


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


def _extract_comment_ids_from_links(links: list[str]) -> tuple[str | None, str | None]:
    comment_id: str | None = None
    reply_comment_id: str | None = None
    for href in links:
        query = parse_qs(urlparse(href).query)
        candidate_comment = (query.get("comment_id") or [""])[0]
        candidate_reply = (query.get("reply_comment_id") or [""])[0]
        if not comment_id and candidate_comment.isdigit():
            comment_id = candidate_comment
        if not reply_comment_id and candidate_reply.isdigit():
            reply_comment_id = candidate_reply
    return comment_id, reply_comment_id


def _is_metadata_line(line: str) -> bool:
    candidate = line.strip()
    if not candidate:
        return True
    lowered = candidate.lower()
    if _ACTION_RE.match(lowered):
        return True
    if _SHORT_TIME_RE.match(lowered):
        return True
    if lowered.endswith("ago"):
        return True
    return False


def _extract_author_time_reply(
    aria_label: str | None, lines: list[str]
) -> tuple[str | None, str | None, bool]:
    def split_author_and_time(blob: str) -> tuple[str | None, str | None]:
        cleaned = blob.strip()
        time_match = _TRAILING_TIME_RE.search(cleaned)
        if not time_match:
            return (cleaned or None), None
        author = cleaned[: time_match.start()].strip() or None
        time_label = time_match.group("time").strip()
        return author, time_label

    if aria_label:
        normalized = aria_label.strip()
        lowered = normalized.lower()

        if lowered.startswith("reply by "):
            payload = normalized[len("Reply by ") :]
            author_blob, _, target_blob = payload.partition(" to ")
            author = author_blob.strip() or None
            _, time_label = split_author_and_time(target_blob)
            return author, time_label, True

        if lowered.startswith("comment by "):
            payload = normalized[len("Comment by ") :]
            author, time_label = split_author_and_time(payload)
            return author, time_label, False

    author = lines[0] if lines else None
    time_hint = next((line for line in lines if _is_metadata_line(line)), None)
    return author, time_hint, False


def _extract_comment_text(lines: list[str]) -> str:
    if len(lines) < 2:
        return ""
    body: list[str] = []
    for line in lines[1:]:
        if _is_metadata_line(line):
            break
        body.append(line)
    return "\n".join(body).strip()


def _scrape_facebook_comments_with_playwright(
    post_url: str, cookie_dict: dict[str, str] | None, max_comments: int
) -> list[dict[str, Any]]:
    if sync_playwright is None:
        raise FacebookScrapeError(
            "Playwright fallback is unavailable. Install with: "
            "pip install playwright && playwright install chromium. "
            f"Original error: {_PLAYWRIGHT_IMPORT_ERROR}"
        )

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/130.0.0.0 Safari/537.36"
            )
        )
        if cookie_dict:
            context.add_cookies(
                [
                    {
                        "name": key,
                        "value": value,
                        "domain": ".facebook.com",
                        "path": "/",
                    }
                    for key, value in cookie_dict.items()
                    if key and value
                ]
            )

        page = context.new_page()
        try:
            page.goto(post_url, wait_until="domcontentloaded", timeout=90_000)
            page.wait_for_timeout(8_000)
            rendered_comments: list[dict[str, Any]] = page.evaluate(
                """
                () => {
                  const isCommentCard = (label) => /comment by|reply by/i.test(label || "");
                  return [...document.querySelectorAll('div[role="article"][aria-label]')]
                    .filter((node) => isCommentCard(node.getAttribute('aria-label')))
                    .map((node) => ({
                      ariaLabel: node.getAttribute('aria-label') || '',
                      text: (node.innerText || '').trim(),
                      links: [...node.querySelectorAll('a[href]')].map((a) => a.getAttribute('href') || ''),
                    }));
                }
                """
            )
        except PlaywrightTimeoutError as exc:
            raise FacebookScrapeError(
                "Timed out while loading Facebook post in browser fallback."
            ) from exc
        finally:
            browser.close()

    comments: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    for item in rendered_comments:
        raw_text = item.get("text") or ""
        lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
        if not lines:
            continue

        aria_label = item.get("ariaLabel")
        author, time_label, is_reply = _extract_author_time_reply(aria_label, lines)
        comment_text = _extract_comment_text(lines)
        if not comment_text:
            continue

        comment_id, reply_comment_id = _extract_comment_ids_from_links(
            [link for link in (item.get("links") or []) if isinstance(link, str)]
        )
        final_comment_id = reply_comment_id or comment_id
        parent_comment_id = comment_id if reply_comment_id else None
        is_reply = is_reply or parent_comment_id is not None

        dedupe_key = final_comment_id or f"{author}|{time_label}|{comment_text}"
        if dedupe_key in seen_keys:
            continue
        seen_keys.add(dedupe_key)

        comments.append(
            {
                "comment_id": final_comment_id,
                "parent_comment_id": parent_comment_id,
                "is_reply": is_reply,
                "author": author,
                "comment": comment_text,
                "time": time_label,
                "likes": None,
            }
        )
        if len(comments) >= max_comments:
            break

    return comments


def scrape_facebook_comments(
    post_url: str,
    max_comments: int = 200,
    cookie: str | None = None,
    email: str | None = None,
    password: str | None = None,
) -> list[dict[str, Any]]:
    normalized_url = canonical_facebook_url(post_url)
    max_comments = max(1, int(max_comments))
    cookie_dict = _parse_cookie_header(cookie) if cookie else None
    credentials = None
    if email and password:
        credentials = (email, password)

    if cookie_dict and credentials:
        raise FacebookScrapeError("Provide either cookie or email/password, not both.")

    comments: list[dict[str, Any]] = []
    facebook_scraper_error: Exception | None = None

    if get_posts is not None:
        try:
            posts = get_posts(
                post_urls=[normalized_url],
                cookies=cookie_dict,
                credentials=credentials,
                options={
                    "comments": max_comments,
                    "allow_extra_requests": True,
                },
                timeout=20,
            )
            first_post = next(posts, None)
            if first_post:
                raw_comments = (
                    first_post.get("comments_full") or first_post.get("comments") or []
                )
                for item in raw_comments:
                    top = _coerce_comment(item)
                    comments.append(top)

                    top_id = top.get("comment_id")
                    replies = item.get("replies") or item.get("comment_replies") or []
                    for reply in replies:
                        comments.append(
                            _coerce_comment(
                                reply,
                                parent_id=top_id if isinstance(top_id, str) else None,
                            )
                        )

                    if len(comments) >= max_comments:
                        break
        except Exception as exc:
            facebook_scraper_error = exc
    else:
        facebook_scraper_error = RuntimeError(
            "facebook-scraper dependency is unavailable. "
            "Install with: pip install facebook-scraper lxml_html_clean. "
            f"Original error: {_FACEBOOK_IMPORT_ERROR}"
        )

    if comments:
        return comments[:max_comments]

    playwright_error: Exception | None = None
    try:
        comments = _scrape_facebook_comments_with_playwright(
            post_url=normalized_url,
            cookie_dict=cookie_dict,
            max_comments=max_comments,
        )
    except Exception as exc:
        playwright_error = exc

    if comments:
        return comments[:max_comments]

    if playwright_error:
        details = []
        if facebook_scraper_error:
            details.append(f"facebook-scraper: {facebook_scraper_error}")
        details.append(f"playwright: {playwright_error}")
        detail_message = "; ".join(details)
        raise FacebookScrapeError(
            "No comments were extracted from this Facebook URL. "
            "This usually means the post needs valid authentication cookies "
            "(must include at least c_user and xs). "
            f"Details: {detail_message}"
        )

    raise FacebookScrapeError(
        "No comments were extracted from this Facebook URL. "
        "Try providing Facebook cookies (must include c_user and xs) or email/password."
    )
