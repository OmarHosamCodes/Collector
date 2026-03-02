from __future__ import annotations

from pathlib import Path
import sys

from flask import Flask, jsonify, render_template, request

BASE_DIR = Path(__file__).resolve().parent
REPOS_DIR = BASE_DIR.parent / "repos"

# Let this app import the local facebook-scraper package without pip-installing it.
facebook_repo = REPOS_DIR / "facebook-scraper"
if facebook_repo.exists():
    sys.path.insert(0, str(facebook_repo))

from services.facebook_service import fetch_facebook_posts  # noqa: E402
from services.instagram_service import scrape_instagram_comments  # noqa: E402
from services.tiktok_service import scrape_tiktok_comments  # noqa: E402
from services.youtube_service import (  # noqa: E402
    analyze_hate_speech,
    analyze_sentiment,
)

app = Flask(__name__, template_folder="templates", static_folder="static")


def _json_error(message: str, status_code: int = 400):
    return jsonify({"ok": False, "error": message}), status_code


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/api/health")
def health():
    return jsonify({"ok": True, "service": "collector-unified-webapp"})


@app.post("/api/facebook/posts")
def facebook_posts():
    data = request.get_json(silent=True) or {}
    page_name = (data.get("page_name") or "").strip()
    if not page_name:
        return _json_error("page_name is required")

    pages = int(data.get("pages", 3))
    include_comments = bool(data.get("include_comments", False))
    comments_limit = data.get("comments_limit", 10)

    try:
        posts = fetch_facebook_posts(
            page_name=page_name,
            pages=pages,
            include_comments=include_comments,
            comments_limit=comments_limit,
        )
        return jsonify({"ok": True, "count": len(posts), "posts": posts})
    except Exception as exc:
        return _json_error(f"Facebook scraping failed: {exc}", 500)


@app.post("/api/instagram/comments")
def instagram_comments():
    data = request.get_json(silent=True) or {}

    reel_url = (data.get("reel_url") or "").strip()
    if not reel_url:
        return _json_error("reel_url is required")

    username = (data.get("username") or "").strip() or None
    password = (data.get("password") or "").strip() or None
    rps = float(data.get("rps", 4.0))
    max_pages = data.get("max_pages")
    if max_pages is not None:
        max_pages = int(max_pages)

    try:
        result = scrape_instagram_comments(
            reel_url=reel_url,
            username=username,
            password=password,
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

    try:
        comments = scrape_tiktok_comments(post_url=post_url, max_comments=max_comments)
        return jsonify({"ok": True, "count": len(comments), "comments": comments})
    except Exception as exc:
        return _json_error(f"TikTok scraping failed: {exc}", 500)


@app.post("/api/youtube/sentiment")
def youtube_sentiment():
    data = request.get_json(silent=True) or {}
    video_url = (data.get("video_url") or "").strip()
    if not video_url:
        return _json_error("video_url is required")

    max_comments = int(data.get("max_comments", 300))
    try:
        result = analyze_sentiment(video_url=video_url, max_comments=max_comments)
        return jsonify({"ok": True, **result})
    except Exception as exc:
        return _json_error(f"YouTube sentiment analysis failed: {exc}", 500)


@app.post("/api/youtube/hate-speech")
def youtube_hate_speech():
    data = request.get_json(silent=True) or {}
    video_url = (data.get("video_url") or "").strip()
    if not video_url:
        return _json_error("video_url is required")

    max_comments = int(data.get("max_comments", 300))
    try:
        result = analyze_hate_speech(video_url=video_url, max_comments=max_comments)
        return jsonify({"ok": True, **result})
    except Exception as exc:
        return _json_error(f"YouTube hate-speech analysis failed: {exc}", 500)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=True)
