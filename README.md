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
