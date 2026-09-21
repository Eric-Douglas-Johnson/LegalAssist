/* LegalAssist UI. Vanilla JS, no build step. */

const $ = (id) => document.getElementById(id);

/** POST/GET JSON against the API, surfacing FastAPI's `detail` on errors. */
async function api(path, options = {}) {
  const res = await fetch(path, options);
  let body = null;
  try {
    body = await res.json();
  } catch {
    /* empty or non-JSON body */
  }
  if (!res.ok) {
    const detail = body && body.detail;
    throw new Error(
      typeof detail === "string" ? detail : `${res.status} ${res.statusText}`
    );
  }
  return body;
}

function postJSON(path, payload) {
  return api(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

function showError(el, message) {
  el.textContent = message;
  el.hidden = false;
}

/** Score pill: numeric value plus a proportional bar. */
function scoreEl(score) {
  const wrap = document.createElement("span");
  wrap.className = "score";

  const bar = document.createElement("span");
  bar.className = "bar";
  const fill = document.createElement("i");
  fill.style.width = `${Math.max(0, Math.min(1, score)) * 100}%`;
  bar.appendChild(fill);

  const num = document.createElement("span");
  num.textContent = score.toFixed(3);

  wrap.append(bar, num);
  wrap.title = `Cosine similarity ${score.toFixed(4)}`;
  return wrap;
}

/* ── Tabs ─────────────────────────────────────────────────── */

const tabs = [...document.querySelectorAll(".tab")];

function showView(name) {
  for (const tab of tabs) {
    tab.setAttribute("aria-selected", String(tab.dataset.view === name));
  }
  for (const view of document.querySelectorAll(".view")) {
    view.hidden = view.id !== `view-${name}`;
  }
  if (name === "library") loadDocuments();
}

for (const tab of tabs) {
  tab.addEventListener("click", () => showView(tab.dataset.view));
}

/* ── Health ───────────────────────────────────────────────── */

async function checkHealth() {
  try {
    const data = await api("/health");
    const ok = data.db === true;
    $("statusDot").className = `dot ${ok ? "ok" : "bad"}`;
    $("statusText").textContent = ok ? "connected" : "database unreachable";
  } catch {
    $("statusDot").className = "dot bad";
    $("statusText").textContent = "offline";
  }
}

/* ── Ask ──────────────────────────────────────────────────── */

/** Render the answer, turning [n] markers into buttons that reveal the source. */
function renderAnswer(text) {
  const out = $("answer");
  out.textContent = "";
  // Split on citation markers so we can keep the rest as plain text nodes.
  for (const part of text.split(/(\[\d+\])/)) {
    const match = part.match(/^\[(\d+)\]$/);
    if (!match) {
      out.appendChild(document.createTextNode(part));
      continue;
    }
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "marker";
    btn.textContent = match[1];
    btn.title = `Show source ${part}`;
    btn.addEventListener("click", () => revealCitation(Number(match[1])));
    out.appendChild(btn);
  }
}

function revealCitation(n) {
  const item = document.querySelector(`.citation[data-n="${n}"]`);
  if (!item) return;
  item.open = true;
  item.scrollIntoView({ behavior: "smooth", block: "center" });
  item.classList.remove("flash");
  void item.offsetWidth; // restart the animation
  item.classList.add("flash");
}

function renderCitations(citations) {
  const list = $("citations");
  list.textContent = "";
  $("citeCount").textContent = citations.length ? `(${citations.length})` : "";

  citations.forEach((c, i) => {
    const item = document.createElement("details");
    item.className = "citation";
    item.dataset.n = String(i + 1);

    const summary = document.createElement("summary");

    const n = document.createElement("span");
    n.className = "cite-n";
    n.textContent = String(i + 1);

    const title = document.createElement("span");
    title.className = "cite-title";
    title.textContent = c.title || c.source;
    title.title = c.source;

    summary.append(n, title, scoreEl(c.score));

    const passage = document.createElement("div");
    passage.className = "passage";
    passage.textContent = c.content;

    item.append(summary, passage);
    list.appendChild(item);
  });
}

$("askForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const question = $("question").value.trim();
  if (!question) return;

  const btn = $("askBtn");
  const err = $("askError");
  err.hidden = true;
  $("askEmpty").hidden = true;
  btn.disabled = true;
  btn.textContent = "Thinking…";

  try {
    const k = parseInt($("askK").value, 10);
    const data = await postJSON("/ask", {
      question,
      k: Number.isNaN(k) ? null : k,
    });
    renderAnswer(data.answer || "(no answer)");
    renderCitations(data.citations || []);
    $("askResult").hidden = false;
  } catch (e) {
    showError(err, e.message);
    $("askResult").hidden = true;
    $("askEmpty").hidden = false;
  } finally {
    btn.disabled = false;
    btn.textContent = "Ask";
  }
});

$("question").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
    $("askForm").requestSubmit();
  }
});

/* ── Search ───────────────────────────────────────────────── */

$("searchForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const query = $("query").value.trim();
  if (!query) return;

  const btn = $("searchBtn");
  const err = $("searchError");
  const hits = $("hits");
  err.hidden = true;
  btn.disabled = true;
  btn.textContent = "Searching…";

  try {
    const k = parseInt($("searchK").value, 10);
    const data = await postJSON("/search", {
      query,
      k: Number.isNaN(k) ? null : k,
    });
    hits.textContent = "";

    if (!data.hits.length) {
      $("searchEmpty").textContent = "No matching passages. Ingest documents first.";
      $("searchEmpty").hidden = false;
      return;
    }
    $("searchEmpty").hidden = true;

    for (const h of data.hits) {
      const row = document.createElement("article");
      row.className = "hit";

      const head = document.createElement("div");
      head.className = "hit-head";

      const title = document.createElement("span");
      title.className = "hit-title";
      title.textContent = h.title || h.source;
      title.title = h.source;

      head.append(title, scoreEl(h.score));

      const body = document.createElement("div");
      body.className = "hit-body";
      body.textContent = h.content;

      row.append(head, body);
      hits.appendChild(row);
    }
  } catch (e) {
    hits.textContent = "";
    showError(err, e.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "Search";
  }
});

/* ── Library ──────────────────────────────────────────────── */

function notify(message, isError = false) {
  const el = $("uploadStatus");
  el.textContent = message;
  el.className = isError ? "error" : "notice";
  el.hidden = false;
}

async function uploadFile(file) {
  const drop = $("drop");
  drop.classList.add("busy");
  notify(`Ingesting ${file.name}…`);
  try {
    const form = new FormData();
    form.append("file", file);
    const data = await api("/ingest/file", { method: "POST", body: form });
    notify(`Ingested ${file.name} — ${data.chunks_ingested} chunks.`);
    await loadDocuments();
  } catch (e) {
    notify(e.message, true);
  } finally {
    drop.classList.remove("busy");
  }
}

const drop = $("drop");
const fileInput = $("fileInput");

drop.addEventListener("click", () => fileInput.click());
drop.addEventListener("keydown", (e) => {
  if (e.key === "Enter" || e.key === " ") {
    e.preventDefault();
    fileInput.click();
  }
});
fileInput.addEventListener("change", () => {
  if (fileInput.files[0]) uploadFile(fileInput.files[0]);
  fileInput.value = ""; // allow re-selecting the same file
});

for (const type of ["dragenter", "dragover"]) {
  drop.addEventListener(type, (e) => {
    e.preventDefault();
    drop.classList.add("over");
  });
}
for (const type of ["dragleave", "drop"]) {
  drop.addEventListener(type, (e) => {
    e.preventDefault();
    drop.classList.remove("over");
  });
}
drop.addEventListener("drop", (e) => {
  const file = e.dataTransfer.files[0];
  if (file) uploadFile(file);
});

$("pasteForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = {
    source: $("pasteSource").value.trim(),
    title: $("pasteTitle").value.trim() || null,
    content: $("pasteContent").value,
  };
  try {
    const data = await postJSON("/ingest", payload);
    notify(`Ingested ${payload.source} — ${data.chunks_ingested} chunks.`);
    $("pasteContent").value = "";
    await loadDocuments();
  } catch (e) {
    notify(e.message, true);
  }
});

async function deleteDocument(doc) {
  if (!confirm(`Delete "${doc.title || doc.source}" and all of its chunks?`)) return;
  try {
    await api(`/documents/${doc.id}`, { method: "DELETE" });
    await loadDocuments();
  } catch (e) {
    showError($("docsError"), e.message);
  }
}

async function loadDocuments() {
  const list = $("docs");
  const err = $("docsError");
  err.hidden = true;
  try {
    const data = await api("/documents");
    list.textContent = "";
    $("docCount").textContent = data.documents.length
      ? `(${data.documents.length})`
      : "";

    if (!data.documents.length) {
      const empty = document.createElement("div");
      empty.className = "empty";
      empty.textContent = "No documents yet. Upload one above to get started.";
      list.appendChild(empty);
      return;
    }

    for (const doc of data.documents) {
      const row = document.createElement("div");
      row.className = "doc";

      const main = document.createElement("div");
      main.className = "doc-main";

      const title = document.createElement("div");
      title.className = "doc-title";
      title.textContent = doc.title || doc.source;

      const meta = document.createElement("div");
      meta.className = "doc-meta";
      const when = new Date(doc.created_at).toLocaleString();
      meta.textContent = `${doc.source} · ${doc.chunk_count} chunks · ${when}`;

      main.append(title, meta);

      const del = document.createElement("button");
      del.type = "button";
      del.className = "link";
      del.textContent = "Delete";
      del.addEventListener("click", () => deleteDocument(doc));

      row.append(main, del);
      list.appendChild(row);
    }
  } catch (e) {
    list.textContent = "";
    showError(err, e.message);
  }
}

/* ── Boot ─────────────────────────────────────────────────── */

checkHealth();
setInterval(checkHealth, 30000);
