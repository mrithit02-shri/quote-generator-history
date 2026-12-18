const newQuoteBtn = document.getElementById("new-quote-btn");
const statusBanner = document.getElementById("status-banner");
const quoteTextEl = document.getElementById("quote-text");
const quoteAuthorEl = document.getElementById("quote-author");
const duplicateBadgeEl = document.getElementById("duplicate-badge");
const historyListEl = document.getElementById("history-list");
const historyEmptyEl = document.getElementById("history-empty");
const historyCountEl = document.getElementById("history-count");

function showStatus(message, type = "info") {
  if (!message) {
    statusBanner.textContent = "";
    statusBanner.className = "status-banner hidden";
    return;
  }
  statusBanner.textContent = message;
  statusBanner.className = `status-banner ${type}`;
}

function formatTimestamp(isoString) {
  if (!isoString) return "";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) {
    return isoString;
  }
  return `${date.toLocaleString()} (${isoString})`;
}

function renderCurrentQuote(quote, isDuplicate = false) {
  if (!quote) {
    return;
  }
  quoteTextEl.textContent = `"${quote.text}"`;
  quoteAuthorEl.textContent = `— ${quote.author}`;
  duplicateBadgeEl.classList.toggle("hidden", !isDuplicate);
}

function renderHistory(items) {
  historyListEl.textContent = "";
  const list = Array.isArray(items) ? items : [];
  historyCountEl.textContent = `${list.length} saved`;

  if (list.length === 0) {
    historyEmptyEl.classList.remove("hidden");
    return;
  }

  historyEmptyEl.classList.add("hidden");

  for (const item of list) {
    const li = document.createElement("li");
    li.className = "history-item";

    const textP = document.createElement("p");
    textP.className = "history-item-text";
    textP.textContent = `"${item.text}"`;

    const metaDiv = document.createElement("div");
    metaDiv.className = "history-item-meta";

    const authorSpan = document.createElement("span");
    authorSpan.textContent = `— ${item.author}`;

    const timeSpan = document.createElement("span");
    timeSpan.textContent = formatTimestamp(item.fetched_at);

    metaDiv.append(authorSpan, timeSpan);
    li.append(textP, metaDiv);
    historyListEl.appendChild(li);
  }
}

async function loadHistory() {
  try {
    const response = await fetch("/api/history");
    const data = await response.json();
    if (!response.ok) {
      showStatus(
        data.error || "Unable to load saved history right now.",
        "error"
      );
      return;
    }
    const items = data.history || [];
    renderHistory(items);
    if (items.length > 0) {
      renderCurrentQuote(items[0], false);
    }
  } catch {
    showStatus("Unable to connect to the server to load history.", "error");
  }
}

async function fetchNewQuote() {
  newQuoteBtn.disabled = true;
  newQuoteBtn.textContent = "Fetching...";
  showStatus("");

  try {
    const response = await fetch("/api/quote/new", { method: "POST" });
    const data = await response.json();

    if (Array.isArray(data.history)) {
      renderHistory(data.history);
    }

    if (!response.ok || data.ok === false) {
      duplicateBadgeEl.classList.add("hidden");
      showStatus(
        data.error ||
          data.message ||
          "Failed to fetch a new quote. Saved history is still available.",
        "error"
      );
      return;
    }

    renderCurrentQuote(data.quote, Boolean(data.duplicate));
    if (data.duplicate) {
      showStatus(
        data.message || "Quote was already in history (duplicate skipped).",
        "warning"
      );
    } else {
      showStatus(data.message || "New quote saved to history.", "info");
    }
  } catch {
    showStatus(
      "Network error while contacting the backend. Saved history is still intact.",
      "error"
    );
  } finally {
    newQuoteBtn.disabled = false;
    newQuoteBtn.textContent = "New Quote";
  }
}

newQuoteBtn.addEventListener("click", fetchNewQuote);
document.addEventListener("DOMContentLoaded", loadHistory);
