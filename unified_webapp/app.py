from __future__ import annotations

from pathlib import Path

from flask import Flask, jsonify, render_template, request

BASE_DIR = Path(__file__).resolve().parent
from services.facebook_service import scrape_facebook_comments  # noqa: E402
from services.instagram_service import scrape_instagram_comments  # noqa: E402
from services.tiktok_service import scrape_tiktok_comments  # noqa: E402
from services.url_utils import canonical_facebook_url  # noqa: E402
from services.youtube_service import scrape_youtube_comments  # noqa: E402

app = Flask(__name__, template_folder="templates", static_folder="static")


def _json_error(message: str, status_code: int = 400):
    return jsonify({"ok": False, "error": message}), status_code


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/creator-tools")
def creator_tools():
    return render_template("creator_tools.html")


@app.get("/api/health")
def health():
    return jsonify({"ok": True, "service": "collector-comment-scraper-webapp"})


@app.post("/api/instagram/comments")
def instagram_comments():
    data = request.get_json(silent=True) or {}

    reel_url = (data.get("reel_url") or "").strip()
    if not reel_url:
        return _json_error("reel_url is required")

    username = (data.get("username") or "").strip() or None
    password = (data.get("password") or "").strip() or None
    cookie = (data.get("cookie") or "").strip() or None
    rps = float(data.get("rps", 4.0))
    max_pages = data.get("max_pages")
    if max_pages is not None:
        max_pages = int(max_pages)

    try:
        result = scrape_instagram_comments(
            reel_url=reel_url,
            username=username,
            password=password,
            cookie=cookie,
            rps=rps,
            max_pages=max_pages,
            state_dir=BASE_DIR / "state",
            export_dir=BASE_DIR / "exports" / "instagram",
        )
        return jsonify({"ok": True, **result})
    except Exception as exc:
        return _json_error(f"Instagram scraping failed: {exc}", 500)


@app.post("/api/tiktok/comments")
def tiktok_comments():
    data = request.get_json(silent=True) or {}
    post_url = (data.get("post_url") or "").strip()
    if not post_url:
        return _json_error("post_url is required")

    max_comments = int(data.get("max_comments", 200))
    cookie = (data.get("cookie") or "").strip() or None

    try:
        comments = scrape_tiktok_comments(
            post_url=post_url,
            max_comments=max_comments,
            cookie=cookie,
        )
        return jsonify({"ok": True, "count": len(comments), "comments": comments})
    except Exception as exc:
        return _json_error(f"TikTok scraping failed: {exc}", 500)


@app.post("/api/youtube/comments")
def youtube_comments():
    data = request.get_json(silent=True) or {}
    video_url = (data.get("video_url") or "").strip()
    if not video_url:
        return _json_error("video_url is required")

    max_comments = int(data.get("max_comments", 300))
    cookie = (data.get("cookie") or "").strip() or None
    try:
        comments = scrape_youtube_comments(
            video_url=video_url, max_comments=max_comments, cookie=cookie
        )
        return jsonify({"ok": True, "count": len(comments), "comments": comments})
    except Exception as exc:
        return _json_error(f"YouTube scraping failed: {exc}", 500)


@app.post("/api/facebook/comments")
def facebook_comments():
    data = request.get_json(silent=True) or {}
    post_url = (data.get("post_url") or "").strip()
    if not post_url:
        return _json_error("post_url is required")

    try:
        post_url = canonical_facebook_url(post_url)
    except ValueError as exc:
        return _json_error(str(exc))

    try:
        max_comments = int(data.get("max_comments", 200))
    except (TypeError, ValueError):
        return _json_error("max_comments must be an integer")

    cookie = (data.get("cookie") or "").strip() or None
    email = (data.get("email") or "").strip() or None
    password = (data.get("password") or "").strip() or None
    try:
        comments = scrape_facebook_comments(
            post_url=post_url,
            max_comments=max_comments,
            cookie=cookie,
            email=email,
            password=password,
        )
        return jsonify({"ok": True, "count": len(comments), "comments": comments})
    except ValueError as exc:
        return _json_error(str(exc))
    except Exception as exc:
        return _json_error(f"Facebook scraping failed: {exc}", 500)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=True)
