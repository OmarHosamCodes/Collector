const pretty = (value) => JSON.stringify(value, null, 2);
const COMMENT_BATCHES_KEY = "collector_comment_batches_v1";

async function postJSON(url, payload) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  const data = await response.json().catch(() => ({}));
  if (!response.ok || data.ok === false) {
    const message = data.error || `Request failed with HTTP ${response.status}`;
    throw new Error(message);
  }

  return data;
}

function setOutput(el, value, isError = false) {
  el.classList.toggle("error", isError);
  el.textContent = typeof value === "string" ? value : pretty(value);
}

function setStatus(el, message) {
  if (!el) return;
  el.textContent = message;
}

function toNumber(value, fallback) {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : fallback;
}

function getCommentBatches() {
  try {
    const raw = localStorage.getItem(COMMENT_BATCHES_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function saveCommentBatches(batches) {
  localStorage.setItem(COMMENT_BATCHES_KEY, JSON.stringify(batches));
}

function createCommentId(comment, index) {
  return String(
    comment.comment_id ||
      comment.cid ||
      comment.id ||
      `${Date.now()}-${Math.random().toString(36).slice(2)}-${index}`,
  );
}

function normalizeComment(source, comment, index) {
  const text = String(comment.text || comment.comment || "").trim();
  if (!text) return null;

  return {
    id: createCommentId(comment, index),
    source,
    text,
    author: String(comment.username || comment.author || comment.author_nickname || "").trim(),
    created_at: String(comment.created_at_iso || comment.created_at || comment.create_time || comment.time || "").trim(),
    raw: comment,
  };
}

function persistRunComments(source, data) {
  const rawComments = Array.isArray(data.comments) ? data.comments : [];
  const comments = rawComments
    .map((comment, index) => normalizeComment(source, comment, index))
    .filter(Boolean);

  if (!comments.length) return;

  const run = {
    run_id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
    source,
    collected_at: new Date().toISOString(),
    count: comments.length,
    comments,
  };

  const batches = getCommentBatches();
  const updated = [run, ...batches].slice(0, 30);
  saveCommentBatches(updated);
}

const FORM_CONFIG = [
  {
    formId: "instagram-form",
    outputId: "instagram-output",
    statusId: "instagram-status",
    source: "instagram",
    endpoint: "/api/instagram/comments",
    startMessage: "Running Instagram scraper...",
    buildPayload: (formData) => ({
      reel_url: formData.get("reel_url"),
      rps: toNumber(formData.get("rps"), 4),
      username: formData.get("username") || null,
      password: formData.get("password") || null,
      cookie: formData.get("cookie") || null,
    }),
    buildSummary: (data) => ({
      shortcode: data.shortcode,
      fetched_comments: data.count,
      pages_fetched: data.pages_fetched,
      exports: data.exports,
      comments_preview: (data.comments || []).slice(0, 20),
    }),
  },
  {
    formId: "tiktok-form",
    outputId: "tiktok-output",
    statusId: "tiktok-status",
    source: "tiktok",
    endpoint: "/api/tiktok/comments",
    startMessage: "Running TikTok scraper...",
    buildPayload: (formData) => ({
      post_url: formData.get("post_url"),
      max_comments: toNumber(formData.get("max_comments"), 200),
      cookie: formData.get("cookie") || null,
    }),
    buildSummary: (data) => ({
      total_comments: data.count,
      comments_preview: (data.comments || []).slice(0, 30),
    }),
  },
  {
    formId: "youtube-form",
    outputId: "youtube-output",
    statusId: "youtube-status",
    source: "youtube",
    endpoint: "/api/youtube/comments",
    startMessage: "Running YouTube scraper...",
    buildPayload: (formData) => ({
      video_url: formData.get("video_url"),
      max_comments: toNumber(formData.get("max_comments"), 300),
      cookie: formData.get("cookie") || null,
    }),
    buildSummary: (data) => ({
      total_comments: data.count,
      comments_preview: (data.comments || []).slice(0, 30),
    }),
  },
  {
    formId: "facebook-form",
    outputId: "facebook-output",
    statusId: "facebook-status",
    source: "facebook",
    endpoint: "/api/facebook/comments",
    startMessage: "Running Facebook scraper...",
    buildPayload: (formData) => ({
      post_url: formData.get("post_url"),
      max_comments: toNumber(formData.get("max_comments"), 200),
      cookie: formData.get("cookie") || null,
      email: formData.get("email") || null,
      password: formData.get("password") || null,
    }),
    buildSummary: (data) => ({
      total_comments: data.count,
      comments_preview: (data.comments || []).slice(0, 30),
    }),
  },
];

function bindForm(config) {
  const form = document.getElementById(config.formId);
  const output = document.getElementById(config.outputId);
  const status = document.getElementById(config.statusId);
  if (!form || !output) return;

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = form.querySelector("button[type='submit']");
    const initialText = button?.textContent || "Run";

    if (button) {
      button.disabled = true;
      button.textContent = "Working...";
    }

    const startedAt = performance.now();
    try {
      const payload = config.buildPayload(new FormData(form));
      setStatus(status, "Request queued");
      setOutput(output, config.startMessage);
      const data = await postJSON(config.endpoint, payload);
      setOutput(output, config.buildSummary(data));
      persistRunComments(config.source, data);

      const elapsed = ((performance.now() - startedAt) / 1000).toFixed(2);
      setStatus(status, `Done in ${elapsed}s`);
    } catch (error) {
      setOutput(output, error.message, true);
      setStatus(status, `Failed at ${new Date().toLocaleTimeString()}`);
    } finally {
      if (button) {
        button.disabled = false;
        button.textContent = initialText;
      }
    }
  });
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

function bindCopyButtons() {
  const copyButtons = document.querySelectorAll(".copy-output");
  for (const button of copyButtons) {
    button.addEventListener("click", async () => {
      const targetId = button.dataset.target;
      if (!targetId) return;
      const output = document.getElementById(targetId);
      if (!output) return;

      await copyText(output.textContent || "");
      const original = button.textContent;
      button.textContent = "Copied";
      setTimeout(() => {
        button.textContent = original;
      }, 900);
    });
  }
}

for (const config of FORM_CONFIG) {
  bindForm(config);
}

bindCopyButtons();
