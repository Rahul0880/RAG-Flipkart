const scrapeForm = document.getElementById("scrapeForm");
const urlInput = document.getElementById("urlInput");
const limitInput = document.getElementById("limitInput");
const scrapeBtn = document.getElementById("scrapeBtn");
const scrapeMsg = document.getElementById("scrapeMsg");

const ingestBtn = document.getElementById("ingestBtn");
const ingestMsg = document.getElementById("ingestMsg");

const productList = document.getElementById("productList");
const productCount = document.getElementById("productCount");

const askForm = document.getElementById("askForm");
const questionInput = document.getElementById("questionInput");
const askBtn = document.getElementById("askBtn");
const chatLog = document.getElementById("chatLog");
const chatEmpty = document.getElementById("chatEmpty");

const dbStatusDot = document.querySelector("#dbStatus .dot");
const dbStatusText = document.getElementById("dbStatusText");

let knowledgeBaseStale = false;

function setBusy(button, busy) {
  button.disabled = busy;
  button.querySelector(".btn-label").style.visibility = busy ? "hidden" : "visible";
  button.querySelector(".btn-spinner").hidden = !busy;
}

function showMsg(el, text, kind) {
  el.textContent = text;
  el.hidden = false;
  el.className = "msg " + (kind === "ok" ? "msg-ok" : "msg-err");
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}

function formatPrice(price) {
  if (price === "" || price === null || price === undefined) return "";
  const num = Number(price);
  return Number.isFinite(num) ? "₹" + num.toLocaleString("en-IN") : String(price);
}

async function refreshProducts() {
  const res = await fetch("/api/products");
  const data = await res.json();
  const products = data.products || [];

  productCount.textContent = products.length;
  dbStatusText.textContent = `${products.length} product${products.length === 1 ? "" : "s"} scraped`;

  if (products.length === 0) {
    productList.innerHTML = '<li class="empty-row">Nothing scraped yet — paste a link above to get started.</li>';
    ingestBtn.disabled = true;
    return;
  }

  ingestBtn.disabled = false;
  productList.innerHTML = products
    .slice()
    .reverse()
    .map(
      (p) => `
      <li>
        <a href="${escapeHtml(p.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(p.title || p.url)}</a>
        <span class="product-price">${escapeHtml(formatPrice(p.price))}</span>
      </li>`
    )
    .join("");
}

function markKnowledgeBaseStale() {
  knowledgeBaseStale = true;
  dbStatusDot.className = "dot dot-busy";
  ingestMsg.textContent = "New products scraped — rebuild to include them in Q&A.";
}

scrapeForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  scrapeMsg.hidden = true;
  setBusy(scrapeBtn, true);

  try {
    const res = await fetch("/api/scrape", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        url: urlInput.value.trim(),
        limit: Number(limitInput.value) || 8,
      }),
    });
    const data = await res.json();

    if (!res.ok) {
      showMsg(scrapeMsg, data.error || "Scraping failed.", "err");
    } else {
      showMsg(scrapeMsg, `Scraped ${data.scraped} product${data.scraped === 1 ? "" : "s"}.`, "ok");
      urlInput.value = "";
      await refreshProducts();
      markKnowledgeBaseStale();
    }
  } catch (err) {
    showMsg(scrapeMsg, "Could not reach the server: " + err.message, "err");
  } finally {
    setBusy(scrapeBtn, false);
  }
});

ingestBtn.addEventListener("click", async () => {
  setBusy(ingestBtn, true);
  ingestMsg.textContent = "Embedding products… this can take a moment.";

  try {
    const res = await fetch("/api/ingest", { method: "POST" });
    const data = await res.json();

    if (!res.ok) {
      ingestMsg.textContent = data.error || "Ingestion failed.";
    } else {
      ingestMsg.textContent = `Knowledge base ready — ${data.embedded} product${data.embedded === 1 ? "" : "s"} indexed.`;
      knowledgeBaseStale = false;
      dbStatusDot.className = "dot dot-ok";
    }
  } catch (err) {
    ingestMsg.textContent = "Could not reach the server: " + err.message;
  } finally {
    setBusy(ingestBtn, false);
  }
});

function addBubble(role, html) {
  chatEmpty.remove();
  const bubble = document.createElement("div");
  bubble.className = "msg-bubble " + (role === "user" ? "msg-user" : "msg-bot");
  bubble.innerHTML = html;
  chatLog.appendChild(bubble);
  chatLog.scrollTop = chatLog.scrollHeight;
  return bubble;
}

askForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const question = questionInput.value.trim();
  if (!question) return;

  addBubble("user", escapeHtml(question));
  questionInput.value = "";
  setBusy(askBtn, true);

  const thinking = addBubble("bot", '<span style="opacity:.6">Thinking…</span>');

  try {
    const res = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });
    const data = await res.json();

    if (!res.ok) {
      thinking.innerHTML = escapeHtml(data.error || "Something went wrong.");
    } else {
      let html = escapeHtml(data.answer).replace(/\n/g, "<br>");
      if (data.retrieved && data.retrieved.length) {
        html +=
          '<div class="retrieved-list">' +
          data.retrieved
            .map(
              (r) =>
                `<div class="retrieved-item"><span class="rtitle">${escapeHtml(r.title)}</span><span class="sim">${r.similarity}</span></div>`
            )
            .join("") +
          "</div>";
      }
      thinking.innerHTML = html;
    }
  } catch (err) {
    thinking.textContent = "Could not reach the server: " + err.message;
  } finally {
    setBusy(askBtn, false);
  }
});

refreshProducts();
