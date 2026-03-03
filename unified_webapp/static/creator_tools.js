const COMMENT_BATCHES_KEY = "collector_comment_batches_v1";
const COMMENT_SELECTION_KEY = "collector_comment_selection_v1";

const STOP_WORDS = new Set([
  "a",
  "an",
  "and",
  "are",
  "as",
  "at",
  "be",
  "but",
  "by",
  "for",
  "from",
  "had",
  "has",
  "have",
  "he",
  "her",
  "his",
  "i",
  "if",
  "in",
  "is",
  "it",
  "its",
  "just",
  "me",
  "my",
  "not",
  "of",
  "on",
  "or",
  "our",
  "so",
  "that",
  "the",
  "their",
  "them",
  "there",
  "they",
  "this",
  "to",
  "too",
  "was",
  "we",
  "were",
  "what",
  "when",
  "where",
  "which",
  "who",
  "why",
  "will",
  "with",
  "you",
  "your",
]);

const state = {
  rows: [],
  visibleRows: [],
  selected: loadSelection(),
};

function loadBatches() {
  try {
    const raw = localStorage.getItem(COMMENT_BATCHES_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function loadSelection() {
  try {
    const raw = localStorage.getItem(COMMENT_SELECTION_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return new Set(Array.isArray(parsed) ? parsed : []);
  } catch {
    return new Set();
  }
}

function saveSelection() {
  localStorage.setItem(COMMENT_SELECTION_KEY, JSON.stringify(Array.from(state.selected)));
}

function escapeCsv(value) {
  const text = String(value ?? "");
  return `"${text.replace(/"/g, '""')}"`;
}

function formatSource(source) {
  const normalized = String(source || "").toLowerCase();
  if (!normalized) return "Unknown";
  return normalized.charAt(0).toUpperCase() + normalized.slice(1);
}

function flattenRows(batches) {
  const rows = [];
  for (const batch of batches) {
    const source = batch.source || "unknown";
    const collectedAt = batch.collected_at || "";
    const runId = batch.run_id || `${source}-${collectedAt}`;
    const comments = Array.isArray(batch.comments) ? batch.comments : [];
    comments.forEach((comment, index) => {
      const text = String(comment.text || "").trim();
      if (!text) return;
      const uid = `${runId}:${comment.id || index}`;
      rows.push({
        uid,
        source,
        author: String(comment.author || "").trim() || "unknown",
        text,
        createdAt: String(comment.created_at || collectedAt || ""),
      });
    });
  }
  return rows;
}

function getFilters() {
  return {
    query: document.getElementById("search-input").value.trim().toLowerCase(),
    source: document.getElementById("source-filter").value,
    onlySelected: document.getElementById("only-selected").checked,
  };
}

function rowMatches(row, filters) {
  if (filters.source !== "all" && row.source !== filters.source) return false;
  if (filters.onlySelected && !state.selected.has(row.uid)) return false;
  if (!filters.query) return true;

  const haystack = `${row.source} ${row.author} ${row.text}`.toLowerCase();
  return haystack.includes(filters.query);
}

function renderSourceFilter() {
  const select = document.getElementById("source-filter");
  const currentValue = select.value;
  const sources = Array.from(new Set(state.rows.map((row) => row.source))).sort();

  select.innerHTML = '<option value="all">All sources</option>';
  for (const source of sources) {
    const option = document.createElement("option");
    option.value = source;
    option.textContent = formatSource(source);
    select.appendChild(option);
  }

  if (sources.includes(currentValue)) {
    select.value = currentValue;
  }
}

function selectedRows() {
  return state.rows.filter((row) => state.selected.has(row.uid));
}

function keywordBreakdown(rows) {
  const map = new Map();
  for (const row of rows) {
    const tokens = row.text.toLowerCase().match(/[a-z0-9']{3,}/g) || [];
    for (const token of tokens) {
      if (STOP_WORDS.has(token)) continue;
      map.set(token, (map.get(token) || 0) + 1);
    }
  }
  return Array.from(map.entries())
    .sort((a, b) => b[1] - a[1])
    .slice(0, 14);
}

function updateInsights() {
  const rows = selectedRows();
  const keywords = keywordBreakdown(rows);

  const keywordList = document.getElementById("keyword-list");
  keywordList.textContent = keywords.length
    ? keywords.map(([word, count]) => `${word} (${count})`).join(", ")
    : "Select comments to generate keyword trends.";

  const questionBank = document.getElementById("question-bank");
  const questions = rows
    .filter((row) => row.text.includes("?"))
    .slice(0, 8)
    .map((row) => `- ${row.text}`);
  questionBank.textContent = questions.length
    ? questions.join("\n")
    : "No questions found in selected comments.";

  const hookDrafts = document.getElementById("hook-drafts");
  const baseComments = rows.slice(0, 5).map((row) => row.text);
  hookDrafts.textContent = baseComments.length
    ? baseComments
        .map(
          (text, index) =>
            `${index + 1}. Hook: "${text.slice(0, 140)}"\n   Angle: Break down this audience pain-point with a practical fix.`,
        )
        .join("\n\n")
    : "Select comments to generate hook drafts.";
}

function updateStats() {
  document.getElementById("total-count").textContent = String(state.rows.length);
  document.getElementById("visible-count").textContent = String(state.visibleRows.length);
  document.getElementById("selected-count").textContent = String(state.selected.size);
}

function renderTable() {
  const body = document.getElementById("comments-body");
  const empty = document.getElementById("table-empty");
  body.innerHTML = "";

  const filters = getFilters();
  state.visibleRows = state.rows.filter((row) => rowMatches(row, filters));

  for (const row of state.visibleRows) {
    const tr = document.createElement("tr");
    if (state.selected.has(row.uid)) {
      tr.classList.add("is-selected");
    }

    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.checked = state.selected.has(row.uid);
    checkbox.addEventListener("change", () => {
      if (checkbox.checked) {
        state.selected.add(row.uid);
      } else {
        state.selected.delete(row.uid);
      }
      saveSelection();
      renderTable();
      updateInsights();
    });

    const pickTd = document.createElement("td");
    pickTd.appendChild(checkbox);

    const sourceTd = document.createElement("td");
    const sourceBadge = document.createElement("span");
    sourceBadge.className = `chip mini source-${row.source}`;
    sourceBadge.textContent = formatSource(row.source);
    sourceTd.appendChild(sourceBadge);

    const authorTd = document.createElement("td");
    authorTd.textContent = row.author;

    const textTd = document.createElement("td");
    textTd.textContent = row.text;

    const createdTd = document.createElement("td");
    createdTd.textContent = row.createdAt || "-";

    tr.append(pickTd, sourceTd, authorTd, textTd, createdTd);
    body.appendChild(tr);
  }

  empty.style.display = state.visibleRows.length ? "none" : "block";
  updateStats();
}

function downloadSelectedCsv() {
  const rows = selectedRows();
  if (!rows.length) {
    alert("Select at least one comment before exporting.");
    return;
  }

  const header = ["uid", "source", "author", "created_at", "text"];
  const lines = [header.join(",")];
  for (const row of rows) {
    lines.push(
      [row.uid, row.source, row.author, row.createdAt, row.text].map(escapeCsv).join(","),
    );
  }

  const blob = new Blob([`${lines.join("\n")}\n`], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = `selected_comments_${new Date().toISOString().slice(0, 10)}.csv`;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}

async function copySelectedText() {
  const rows = selectedRows();
  if (!rows.length) {
    alert("Select at least one comment before copying.");
    return;
  }

  const text = rows.map((row) => `[${formatSource(row.source)}] ${row.author}: ${row.text}`).join("\n");
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    const area = document.createElement("textarea");
    area.value = text;
    document.body.appendChild(area);
    area.select();
    document.execCommand("copy");
    area.remove();
  }
}

function bindEvents() {
  ["search-input", "source-filter", "only-selected"].forEach((id) => {
    document.getElementById(id).addEventListener("input", renderTable);
    document.getElementById(id).addEventListener("change", renderTable);
  });

  document.getElementById("select-visible").addEventListener("click", () => {
    state.visibleRows.forEach((row) => state.selected.add(row.uid));
    saveSelection();
    renderTable();
    updateInsights();
  });

  document.getElementById("clear-selection").addEventListener("click", () => {
    state.selected.clear();
    saveSelection();
    renderTable();
    updateInsights();
  });

  document.getElementById("export-csv").addEventListener("click", downloadSelectedCsv);
  document.getElementById("copy-selected").addEventListener("click", copySelectedText);

  document.getElementById("refresh-data").addEventListener("click", () => {
    loadPageData();
  });
}

function loadPageData() {
  const batches = loadBatches();
  state.rows = flattenRows(batches);

  const validSelection = new Set(state.rows.map((row) => row.uid));
  for (const key of Array.from(state.selected)) {
    if (!validSelection.has(key)) {
      state.selected.delete(key);
    }
  }
  saveSelection();

  renderSourceFilter();
  renderTable();
  updateInsights();
}

bindEvents();
loadPageData();
