const PLATFORMS = ["instagram", "tiktok", "youtube", "facebook"];

function titleCase(value) {
  return value.slice(0, 1).toUpperCase() + value.slice(1);
}

function fmtMeta(entry) {
  if (!entry) return "No capture yet";

  const time = entry.capturedAt ? new Date(entry.capturedAt).toLocaleString() : "unknown time";
  const url = entry.url || "unknown URL";
  return `Captured: ${time}\nURL: ${url}`;
}

async function getCaptures() {
  const keys = PLATFORMS.map((platform) => `latest_${platform}`);
  const raw = await chrome.storage.local.get(keys);

  const out = {};
  for (const platform of PLATFORMS) {
    out[platform] = raw[`latest_${platform}`] || null;
  }
  return out;
}

async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text || "");
  } catch {
    const area = document.createElement("textarea");
    area.value = text || "";
    document.body.appendChild(area);
    area.select();
    document.execCommand("copy");
    area.remove();
  }
}

function createCard(platform, entry) {
  const template = document.getElementById("card-template");
  const node = template.content.firstElementChild.cloneNode(true);

  node.querySelector("h2").textContent = titleCase(platform);
  node.querySelector(".meta").textContent = fmtMeta(entry);

  const cookieField = node.querySelector(".cookie");
  const headersField = node.querySelector(".headers");

  const cookie = entry?.cookie || "";
  const headers = entry?.headers || {};

  cookieField.value = cookie;
  headersField.value = JSON.stringify(headers, null, 2);

  node.querySelector(".copy-cookie").addEventListener("click", () => copyText(cookie));
  node.querySelector(".copy-headers").addEventListener("click", () =>
    copyText(JSON.stringify(headers, null, 2)),
  );

  return node;
}

async function render() {
  const captures = await getCaptures();
  const cards = document.getElementById("cards");
  cards.innerHTML = "";

  for (const platform of PLATFORMS) {
    cards.appendChild(createCard(platform, captures[platform]));
  }
}

document.getElementById("refresh").addEventListener("click", render);

document.getElementById("clear-all").addEventListener("click", async () => {
  const patch = {};
  for (const platform of PLATFORMS) {
    patch[`latest_${platform}`] = null;
  }
  await chrome.storage.local.set(patch);
  await render();
});

document.getElementById("copy-all").addEventListener("click", async () => {
  const captures = await getCaptures();
  await copyText(JSON.stringify(captures, null, 2));
});

render();
