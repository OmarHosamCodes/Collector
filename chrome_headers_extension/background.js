const PLATFORM_BY_HOST_FRAGMENT = [
  { platform: "instagram", fragments: ["instagram.com", "instagr.am"] },
  { platform: "tiktok", fragments: ["tiktok.com"] },
  { platform: "youtube", fragments: ["youtube.com", "youtu.be"] },
  { platform: "facebook", fragments: ["facebook.com", "fbcdn.net"] },
];

const WATCH_URLS = [
  "*://*.instagram.com/*",
  "*://*.instagr.am/*",
  "*://*.tiktok.com/*",
  "*://*.facebook.com/*",
  "*://*.fbcdn.net/*",
  "*://*.youtube.com/*",
  "*://youtu.be/*",
];

function platformFromUrl(urlString) {
  let hostname = "";
  try {
    hostname = new URL(urlString).hostname.toLowerCase();
  } catch {
    return null;
  }

  const match = PLATFORM_BY_HOST_FRAGMENT.find((entry) =>
    entry.fragments.some((fragment) => hostname.includes(fragment)),
  );

  return match ? match.platform : null;
}

function normalizeHeaders(requestHeaders) {
  const out = {};
  for (const header of requestHeaders || []) {
    if (!header || !header.name) continue;
    out[String(header.name).toLowerCase()] = header.value || "";
  }
  return out;
}

function persistCapture(platform, url, requestHeaders) {
  const normalized = normalizeHeaders(requestHeaders);
  const payload = {
    platform,
    url,
    capturedAt: new Date().toISOString(),
    headers: normalized,
    cookie: normalized.cookie || "",
    userAgent: normalized["user-agent"] || "",
  };

  const key = `latest_${platform}`;
  chrome.storage.local.set({ [key]: payload });
}

chrome.webRequest.onBeforeSendHeaders.addListener(
  (details) => {
    const platform = platformFromUrl(details.url);
    if (!platform) return;
    persistCapture(platform, details.url, details.requestHeaders || []);
  },
  { urls: WATCH_URLS },
  ["requestHeaders", "extraHeaders"],
);

chrome.runtime.onInstalled.addListener(() => {
  chrome.storage.local.set({
    latest_instagram: null,
    latest_tiktok: null,
    latest_youtube: null,
    latest_facebook: null,
  });
});
