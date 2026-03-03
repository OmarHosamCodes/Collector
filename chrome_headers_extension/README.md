# Collector Header Grabber (Chrome Extension)

Captures outgoing request headers for supported platforms:

- Instagram
- TikTok
- YouTube
- Facebook

## Install (Developer Mode)

1. Open `chrome://extensions`.
2. Enable **Developer mode**.
3. Click **Load unpacked**.
4. Select this folder: `chrome_headers_extension`.

## Usage

1. Open platform pages in Chrome and browse normally (feed/video/post pages).
2. Click the extension icon.
3. For each platform card:
   - **Copy Cookie** for `cookie` form fields in the scraper app.
   - **Copy Headers** if you need full request headers JSON.
4. Use **Refresh** to reload values, **Clear** to reset stored captures.

## Notes

- The extension stores only the latest captured request per platform in `chrome.storage.local`.
- Cookies are sensitive secrets; keep them private.
