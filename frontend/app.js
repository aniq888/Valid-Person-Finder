/**
 * app.js — Valid Person Finder frontend logic
 */

const API_BASE = "http://localhost:8000";

const form         = document.getElementById("search-form");
const searchBtn    = document.getElementById("search-btn");
const btnText      = searchBtn.querySelector(".btn-text");
const btnLoader    = searchBtn.querySelector(".btn-loader");
const resultsSection = document.getElementById("results-section");
const resultCard   = document.getElementById("result-card");
const errorCard    = document.getElementById("error-card");

// ─── Example chips ──────────────────────────────────────────────
document.querySelectorAll(".example-chip").forEach(chip => {
  chip.addEventListener("click", () => {
    document.getElementById("company").value     = chip.dataset.company;
    document.getElementById("designation").value = chip.dataset.designation;
    document.getElementById("company").focus();
  });
});

// ─── Retry button ────────────────────────────────────────────────
document.getElementById("retry-btn").addEventListener("click", () => {
  resultsSection.hidden = true;
  resultCard.hidden     = true;
  errorCard.hidden      = true;
  document.getElementById("company").focus();
});

// ─── JSON toggle ─────────────────────────────────────────────────
document.getElementById("json-toggle-btn").addEventListener("click", () => {
  const out = document.getElementById("json-output");
  const btn = document.getElementById("json-toggle-btn");
  out.hidden = !out.hidden;
  btn.textContent = out.hidden ? "⟨⟩ View Raw JSON" : "⟨⟩ Hide JSON";
});

// ─── Form submit ─────────────────────────────────────────────────
form.addEventListener("submit", async (e) => {
  e.preventDefault();

  const company     = document.getElementById("company").value.trim();
  const designation = document.getElementById("designation").value.trim();
  const useCrew     = document.getElementById("use-crew").checked;

  if (!company || !designation) return;

  setLoading(true);
  hideResults();

  try {
    const response = await fetch(`${API_BASE}/search`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ company, designation, use_crew: useCrew }),
    });

    if (!response.ok) {
      const err = await response.json().catch(() => ({}));
      throw new Error(err.detail || `Server error ${response.status}`);
    }

    const data = await response.json();
    renderResult(data);

  } catch (err) {
    renderError(err.message || "Failed to connect to the API. Is the backend running?");
  } finally {
    setLoading(false);
  }
});

// ─── Render helpers ───────────────────────────────────────────────

function setLoading(active) {
  searchBtn.disabled = active;
  btnText.hidden     = active;
  btnLoader.hidden   = !active;
}

function hideResults() {
  resultsSection.hidden = true;
  resultCard.hidden     = true;
  errorCard.hidden      = true;
  document.getElementById("json-output").hidden = true;
  document.getElementById("json-toggle-btn").textContent = "⟨⟩ View Raw JSON";
}

function renderResult(data) {
  if (!data.first_name && !data.last_name) {
    renderError(data.error || "No person found for this company and designation.");
    return;
  }

  const fullName = data.full_name || `${data.first_name || ""} ${data.last_name || ""}`.trim();
  const initials = getInitials(fullName);
  const score    = data.confidence_score ?? 0;
  const pct      = Math.round(score * 100);

  // Avatar
  document.getElementById("result-initials").textContent = initials;

  // Name & meta
  document.getElementById("result-name").textContent    = fullName;
  document.getElementById("result-title").textContent   = data.current_title || "—";
  document.getElementById("result-company").textContent = `@ ${data.company || "—"}`;

  // Agent mode badge
  const badge = document.getElementById("result-mode-badge");
  if (data.agent_mode) {
    badge.textContent = "🤖 CrewAI";
    badge.className   = "result-mode-badge agent-mode";
  } else {
    badge.textContent = "⚡ Standard";
    badge.className   = "result-mode-badge std-mode";
  }

  // Confidence bar
  document.getElementById("confidence-fill").style.width = `${pct}%`;
  const confVal = document.getElementById("confidence-value");
  confVal.textContent = `${pct}%`;
  confVal.className   = "confidence-value " + (pct >= 70 ? "high" : pct >= 40 ? "med" : "low");

  // Source URL
  const sourceUrl  = data.source_url || "#";
  const sourceLink = document.getElementById("result-source-url");
  sourceLink.href  = sourceUrl;
  document.getElementById("result-source-text").textContent =
    sourceUrl.length > 60 ? sourceUrl.slice(0, 57) + "…" : sourceUrl;
  if (sourceUrl === "#") sourceLink.style.pointerEvents = "none";

  // Sources list
  const sourcesList = document.getElementById("sources-list");
  sourcesList.innerHTML = "";
  const sources = data.sources_checked || [];
  if (sources.length) {
    sources.slice(0, 6).forEach(url => {
      const item = document.createElement("div");
      item.className = "source-item";
      item.innerHTML = `<span class="source-dot"></span><span>${url.length > 70 ? url.slice(0, 67) + "…" : url}</span>`;
      sourcesList.appendChild(item);
    });
    document.getElementById("sources-section").hidden = false;
  } else {
    document.getElementById("sources-section").hidden = true;
  }

  // JSON
  document.getElementById("json-output").textContent = JSON.stringify(data, null, 2);

  resultCard.hidden     = false;
  errorCard.hidden      = true;
  resultsSection.hidden = false;

  // Smooth scroll to results
  setTimeout(() => resultCard.scrollIntoView({ behavior: "smooth", block: "start" }), 50);
}

function renderError(message) {
  document.getElementById("error-message").textContent = message;
  errorCard.hidden      = false;
  resultCard.hidden     = true;
  resultsSection.hidden = false;
  setTimeout(() => errorCard.scrollIntoView({ behavior: "smooth", block: "start" }), 50);
}

function getInitials(name) {
  if (!name) return "?";
  const parts = name.trim().split(/\s+/);
  if (parts.length === 1) return parts[0][0].toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}
