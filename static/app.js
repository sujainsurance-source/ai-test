const $ = (selector) => document.querySelector(selector);
const promptBox = $("#prompt");
const sendBtn = $("#sendBtn");
const messagesEl = $("#messages");
const welcome = $("#welcome");

let history = [];
let busy = false;
let toastTimer;

function toast(message) {
  const el = $("#toast");
  el.textContent = message;
  el.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove("show"), 2800);
}

function escapeHTML(value) {
  return String(value).replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;",
    '"': "&quot;", "'": "&#39;"
  })[char]);
}

function formatText(value) {
  let safe = escapeHTML(value);
  safe = safe.replace(/\x60\x60\x60([\w+-]*)\n?([\s\S]*?)\x60\x60\x60/g,
    (_, language, code) => "<pre><code>" + code.trim() + "</code></pre>");
  safe = safe.replace(/\x60([^\x60]+)\x60/g, "<code>$1</code>");
  return safe.split(/\n{2,}/).map((paragraph) =>
    paragraph.startsWith("<pre>")
      ? paragraph
      : "<p>" + paragraph.replace(/\n/g, "<br>") + "</p>"
  ).join("");
}

function addMessage(role, text) {
  welcome.style.display = "none";
  const row = document.createElement("div");
  row.className = "message " + role;

  const avatar = document.createElement("div");
  avatar.className = "msg-avatar";
  avatar.textContent = role === "user" ? "S" : "✦";

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.innerHTML = role === "assistant"
    ? formatText(text)
    : escapeHTML(text).replace(/\n/g, "<br>");

  row.append(avatar, bubble);
  messagesEl.append(row);
  $("#chatArea").scrollTop = $("#chatArea").scrollHeight;
  return bubble;
}

function reset() {
  if (busy) return;
  history = [];
  messagesEl.innerHTML = "";
  welcome.style.display = "flex";
  promptBox.focus();
}

async function send(value) {
  const text = (value ?? promptBox.value).trim();
  if (!text || busy) return;

  busy = true;
  sendBtn.disabled = true;
  promptBox.value = "";
  promptBox.style.height = "auto";

  addMessage("user", text);
  history.push({ role: "user", content: text });

  const bubble = addMessage("assistant", "");
  bubble.innerHTML = '<span class="typing">•••</span>';

  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ messages: history })
    });

    let data;
    try {
      data = await response.json();
    } catch {
      throw new Error("Server returned an invalid response.");
    }

    if (!response.ok) {
      const detail = typeof data.detail === "string"
        ? data.detail
        : "Chat request failed (" + response.status + ").";
      throw new Error(detail);
    }

    if (typeof data.reply !== "string" || !data.reply.trim()) {
      throw new Error("The AI returned an empty reply.");
    }

    history.push({ role: "assistant", content: data.reply });
    bubble.innerHTML = formatText(data.reply);
  } catch (error) {
    history.pop();
    bubble.textContent = "I couldn't complete that request. " + error.message;
    toast(error.message);
  } finally {
    busy = false;
    sendBtn.disabled = false;
    promptBox.focus();
    $("#chatArea").scrollTop = $("#chatArea").scrollHeight;
  }
}

sendBtn.addEventListener("click", () => send());
promptBox.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    send();
  }
});
promptBox.addEventListener("input", () => {
  promptBox.style.height = "auto";
  promptBox.style.height = Math.min(promptBox.scrollHeight, 180) + "px";
});

$("#newChat").addEventListener("click", reset);
$("#clearBtn").addEventListener("click", reset);
$("#menuBtn").addEventListener("click", () => $("#sidebar").classList.toggle("open"));
document.querySelectorAll(".suggestion").forEach((button) => {
  button.addEventListener("click", () => send(button.dataset.prompt));
});
$("#historyNav").addEventListener("click", () =>
  toast("Chat history is kept in this browser session only.")
);

async function health() {
  const status = $("#engineStatus");
  try {
    const response = await fetch("/api/health", { cache: "no-store" });
    if (!response.ok) throw new Error("Health check failed");
    const data = await response.json();
    status.textContent = data.configured
      ? "Key configured · " + data.model
      : "API key required";
    status.style.color = "#e6ad6b";
  } catch {
    status.textContent = "Server offline";
    status.style.color = "#e6ad6b";
  }
}

health();
