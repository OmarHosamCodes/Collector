# Collector

Collector contains two coordinated tools:

- `unified_webapp`: Flask web interface to scrape comments from Instagram, TikTok, YouTube, and Facebook.
- `chrome_headers_extension`: Chrome extension to capture platform request headers/cookies and reuse them in the web app.

## Repository Structure

- `unified_webapp/app.py`: Flask app and API routes.
- `unified_webapp/templates/index.html`: Main web UI.
- `unified_webapp/static/`: Frontend assets.
- `chrome_headers_extension/`: Chrome extension popup + background worker.

## Quick Start

### 1. Run the web app

```bash
cd unified_webapp
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Then open `http://127.0.0.1:8000`.

### 2. Load the extension

1. Open `chrome://extensions`.
2. Enable Developer mode.
3. Click Load unpacked.
4. Select `chrome_headers_extension`.

## GitHub Readiness Notes

- Generated files (`__pycache__`, `.pyc`, virtualenv, runtime exports/state) are ignored.
- Extension and web app docs are split by directory and can be developed independently.

## Security

Captured cookies and headers are sensitive secrets. Do not commit real session values.

## Railway Deployment

This repository is configured for Railway using Docker (`Dockerfile` + `railway.toml`).

### 1. Push to GitHub

Push this repo to a GitHub branch connected to Railway.

### 2. Create Railway service

1. In Railway, click `New Project` -> `Deploy from GitHub repo`.
2. Select this repository.
3. Railway will auto-detect `railway.toml` and build with `Dockerfile`.

### 3. Set runtime variables (optional)

- `PORT` is injected by Railway automatically.
- Optional tuning:
  - `GUNICORN_WORKERS` (default `2`)
  - `GUNICORN_THREADS` (default `4`)
  - `GUNICORN_TIMEOUT` (default `120`)

### 4. Persistent storage (recommended)

The app writes runtime files to:

- `/app/unified_webapp/state`
- `/app/unified_webapp/exports`

If you want those files to survive restarts/redeploys, attach a Railway Volume and mount it to `/app/unified_webapp`.

### 5. Verify deployment

- Health endpoint: `https://<your-domain>/api/health`
- UI: `https://<your-domain>/`
