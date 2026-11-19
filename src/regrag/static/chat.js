// The chat page. Everything the server sends is put in with textContent (never innerHTML): the
// answers quote regulation text and the model's own words, which must not run as HTML.
"use strict";

const KEY = "regrag.conversation";
let conversationId = load();

function load() {
  try { return localStorage.getItem(KEY); } catch { return null; }
}
function store(id) {
  try { id ? localStorage.setItem(KEY, id) : localStorage.removeItem(KEY); } catch { /* private window */ }
}

// el("p", {class: "x"}, "text", child): strings become text nodes
function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attrs || {})) {
    if (value !== null && value !== undefined && value !== false) node.setAttribute(name, value);
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    node.append(typeof child === "string" ? document.createTextNode(child) : child);
  }
  return node;
}

// Only web links: a link is the official PDF at its page (…pdf#page=12).
function safeUrl(url) {
  try {
    const u = new URL(url);
    return u.protocol === "https:" || u.protocol === "http:" ? u.href : null;
  } catch { return null; }
}

function outLink(url, text) {
  const href = safeUrl(url);
  return href ? el("a", { href, target: "_blank", rel: "noopener noreferrer" }, text) : text;
}

const log = document.getElementById("log");
const form = document.getElementById("ask");
const input = document.getElementById("message");
const send = document.getElementById("send");

function clearEmpty() {
  document.getElementById("empty")?.remove();
}

function answerCard(answer, turnId, rating, comment) {
  const card = el("article", { class: "answer" });
  const links = Object.fromEntries(answer.sources.map((s) => [s.n, s.link]));
  if (answer.query) card.append(el("p", { class: "meta" }, `Searched as: ${answer.query}`));

  if (answer.status === "answered") {
    card.append(el("p", { class: "meta" }, "Confidence ",
      el("span", { class: `badge ${answer.confidence}`, title: answer.reasons.join("; ") }, answer.confidence)));
    for (const s of answer.sentences) {
      const marks = s.sources.map((n) => el("sup", {}, outLink(links[n], `[${n}]`)));
      card.append(el("p", {}, `${s.text} `, marks));
    }
    card.append(el("h3", {}, "Sources"));
  } else {
    card.append(el("p", { class: answer.status === "failed" ? "error" : null }, answer.text));
    if (answer.sources.length) card.append(el("h3", {}, "Closest passages"));
  }
  card.append(el("ol", {}, answer.sources.map((s) =>
    el("li", {}, el("span", { class: "src-n" }, `[${s.n}] `), outLink(s.link, s.cite),
      s.heading ? `: ${s.heading}` : null))));

  // Folded: an answer's amendment notes are often longer than the answer itself.
  if (answer.amendments && !answer.amendments.length) {
    card.append(el("p", { class: "meta" }, answer.no_amendments));
  } else if (answer.amendments) {
    card.append(el("details", {}, el("summary", {}, `Amendments (${answer.amendments.length})`),
      el("ul", {}, answer.amendments.map((a) =>
        el("li", {}, a.link ? outLink(a.link, a.line) : a.line,
          a.text ? el("span", { class: "newtext" }, `new text: “${a.text}”`) : null)))));
  }
  card.append(el("p", { class: `note ${answer.confidence || ""}` }, answer.note));
  if (turnId) card.append(rateRow(turnId, rating, comment));
  return card;
}

// Thumbs up or down, then an optional comment. A second click replaces the first.
function rateRow(turnId, rating, comment) {
  const up = el("button", { type: "button", "aria-pressed": String(rating === "up"), title: "Helpful" }, "👍");
  const down = el("button", { type: "button", "aria-pressed": String(rating === "down"), title: "Not helpful" }, "👎");
  const status = el("span", { class: "meta" }, rating ? "Thanks for the feedback." : "Was this helpful?");
  const box = el("textarea", { rows: "2", maxlength: "2000", placeholder: "What was wrong or missing? (optional)", hidden: !rating });
  box.value = comment || "";
  const save = el("button", { type: "button", class: "quiet", hidden: !rating }, "Send comment");
  let current = rating;

  async function submit(value) {
    current = value;
    up.setAttribute("aria-pressed", String(value === "up"));
    down.setAttribute("aria-pressed", String(value === "down"));
    box.hidden = save.hidden = false;
    try {
      await post("/api/feedback", {
        conversation_id: conversationId, turn_id: turnId, rating: value, comment: box.value.trim() || null,
      });
      status.textContent = "Thanks for the feedback.";
    } catch (e) {
      status.textContent = `Not saved: ${e.message}`;
    }
  }
  up.addEventListener("click", () => submit("up"));
  down.addEventListener("click", () => submit("down"));
  save.addEventListener("click", () => current && submit(current));
  return el("div", { class: "rate" }, up, down, status, box, save);
}

async function post(path, body) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof data.detail === "string" ? data.detail : `HTTP ${response.status}`;
    throw new Error(detail);
  }
  return data;
}

async function ask(message) {
  clearEmpty();
  log.append(el("p", { class: "question" }, message));
  const started = Date.now();
  const waiting = el("p", { class: "waiting" }, "Searching the regulations…");
  const card = el("article", { class: "answer" }, waiting);
  log.append(card);
  card.scrollIntoView({ behavior: "smooth", block: "end" });
  const timer = setInterval(() => {
    const s = Math.round((Date.now() - started) / 1000);
    waiting.textContent = `Searching the regulations and writing an answer… ${s} s`;
  }, 1000);
  try {
    const data = await post("/api/chat", { conversation_id: conversationId, message });
    conversationId = data.conversation_id;
    store(conversationId);
    card.replaceWith(answerCard(data.answer, data.turn_id, null, null));
  } catch (e) {
    card.replaceChildren(el("p", { class: "error" }, `Sorry, no answer: ${e.message}`));
    if (e.message === "no such conversation") { conversationId = null; store(null); }
    input.value = input.value || message;
  } finally {
    clearInterval(timer);
  }
}

async function restore() {
  if (!conversationId) return;
  try {
    const response = await fetch(`/api/conversations/${encodeURIComponent(conversationId)}`);
    if (response.status === 404) { conversationId = null; store(null); return; }
    if (!response.ok) return;
    const data = await response.json();
    if (data.turns.length) clearEmpty();
    for (const t of data.turns) {
      log.append(el("p", { class: "question" }, t.answer.question));
      log.append(answerCard(t.answer, t.turn_id, t.rating, t.comment));
    }
  } catch { /* offline: start empty */ }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = input.value.trim();
  if (!message || send.disabled) return;
  input.value = "";
  send.disabled = true;
  try { await ask(message); } finally { send.disabled = false; input.focus(); }
});
input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); form.requestSubmit(); }
});
for (const button of document.querySelectorAll(".example")) {
  button.addEventListener("click", () => { input.value = button.textContent; form.requestSubmit(); });
}
document.getElementById("new").addEventListener("click", () => {
  conversationId = null;
  store(null);
  location.reload();
});
restore();
