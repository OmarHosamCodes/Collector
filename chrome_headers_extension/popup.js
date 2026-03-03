const PLATFORMS = ["instagram", "tiktok", "youtube", "facebook"];

function titleCase(value) {
  return value.slice(0, 1).toUpperCase() + value.slice(1);
}

function fmtMeta(entry) {
  if (!entry) return "No capture yet";

  const time = entry.capturedAt
    ? new Date(entry.capturedAt).toLocaleString()
    : "unknown time";
  const url = entry.url || "unknown URL";
  const agent = entry.userAgent || "unknown agent";

  return `Captured: ${time}\nURL: ${url}\nUser-Agent: ${agent}`;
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

function wireCopyButton(button, textSupplier, fallbackLabel) {
  button.addEventListener("click", async () => {
    await copyText(textSupplier());
    const previous = button.textContent;
    button.textContent = "Copied";
    setTimeout(() => {
      button.textContent = previous || fallbackLabel;
    }, 850);
  });
}

function createCard(platform, entry) {
  const template = document.getElementById("card-template");
  const node = template.content.firstElementChild.cloneNode(true);

  node.querySelector("h2").textContent = titleCase(platform);
  node.querySelector(".meta").textContent = fmtMeta(entry);
  node.querySelector(".state").textContent = entry ? "Captured" : "Idle";

  const cookieField = node.querySelector(".cookie");
  const headersField = node.querySelector(".headers");
  const sourceLink = node.querySelector(".source-link");

  const cookie = entry?.cookie || "";
  const headers = entry?.headers || {};

  cookieField.value = cookie;
  headersField.value = JSON.stringify(headers, null, 2);

  const copyCookie = node.querySelector(".copy-cookie");
  const copyHeaders = node.querySelector(".copy-headers");

  copyCookie.disabled = !cookie;
  copyHeaders.disabled = Object.keys(headers).length === 0;

  wireCopyButton(copyCookie, () => cookie, "Copy cookie");
  wireCopyButton(copyHeaders, () => JSON.stringify(headers, null, 2), "Copy headers");

  if (entry?.url) {
    sourceLink.href = entry.url;
    sourceLink.hidden = false;
  }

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
