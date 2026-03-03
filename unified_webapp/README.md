# Unified Web App

Flask-based UI and API for scraping comments from:

- Instagram Reels
- TikTok videos
- YouTube videos
- Facebook posts

## Run Locally

```bash
cd unified_webapp
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:8000`.

## Production Run (Gunicorn)

```bash
cd unified_webapp
gunicorn --bind 0.0.0.0:8080 app:app
```

## Railway

Railway deployment is configured at repo root:

- `Dockerfile` (Playwright-compatible Python runtime + Gunicorn)
- `railway.toml` (Docker build + `/api/health` healthcheck)

## UI Routes

- `/` scraper command deck
- `/creator-tools` comment selection, search, creator insights, CSV export

## API Endpoints

- `GET /api/health`
- `POST /api/instagram/comments`
- `POST /api/tiktok/comments`
- `POST /api/youtube/comments`
- `POST /api/facebook/comments`

## Auth Inputs

Each scraper accepts optional authentication input:

- `cookie` header string
- Platform-specific credentials where supported (Instagram/Facebook)

The recommended workflow is to capture browser cookies/headers with the extension in `../chrome_headers_extension`.

## Runtime Data

The app may create local runtime folders:

- `state/` (cookie/session state)
- `exports/` (saved output)

The browser stores recent comment runs in local storage for Creator Tools:

- `collector_comment_batches_v1` (up to 30 recent runs)
- `collector_comment_selection_v1` (selected comment IDs)

These paths are git-ignored.
