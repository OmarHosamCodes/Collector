# Collector Header Grabber (Chrome Extension)

Captures outgoing request headers and cookie values for:

- Instagram
- TikTok
- YouTube
- Facebook

Use the captured values in the `unified_webapp` scraper forms.

## Install (Developer Mode)

1. Open `chrome://extensions`.
2. Enable Developer mode.
3. Click Load unpacked.
4. Select `chrome_headers_extension`.

## Usage

1. Browse target platform pages while logged in.
2. Open the extension popup.
3. For each platform card:
   - Use `Copy cookie` for scraper `cookie` fields.
   - Use `Copy headers` when full header payload is needed.
4. Use `Refresh` to reload capture state and `Clear all` to wipe stored values.

## Storage Behavior

- Stores only the latest capture per platform in `chrome.storage.local`.
- Keys are `latest_instagram`, `latest_tiktok`, `latest_youtube`, `latest_facebook`.

## Security

Cookies and request headers are sensitive credentials. Treat them as secrets and avoid sharing them.
