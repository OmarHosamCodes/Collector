# Collector Unified Web App

Single web app that merges:
- Facebook page post scraping
- Instagram reel comment scraping
- TikTok video comment scraping
- YouTube comment sentiment + hate-speech analysis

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

- First run of YouTube analysis downloads transformer models, which can take time.
- Instagram scraping stores a session cookie in `state/instagram_cookie.json`.
- Instagram and TikTok endpoints may fail intermittently because these platforms frequently change anti-bot protections.
