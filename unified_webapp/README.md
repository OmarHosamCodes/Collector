# Collector Unified Web App

Single web app that merges:

- Instagram reel comment scraping
- TikTok video comment scraping
- YouTube video comment scraping
- Facebook post comment scraping

## Run

```bash
cd unified_webapp
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:8000`.

## Notes

- Instagram scraping stores a session cookie in `state/instagram_cookie.json`.
- All platform endpoints support optional direct `cookie` header auth input.
- Instagram and TikTok endpoints may fail intermittently because these platforms frequently change anti-bot protections.
- A Chrome extension is available at `../chrome_headers_extension` to capture platform headers/cookies for Instagram, TikTok, YouTube, and Facebook.
