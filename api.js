/**
 * DealMind REST API client & UI notification helpers.
 */

const API = {
  async request(url, options = {}) {
    const config = {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    };
    const response = await fetch(url, config);
    if (response.status === 401) {
      window.location.href = "/login";
      throw new Error("Session expired. Redirecting to login.");
    }
    let data = {};
    try {
      data = await response.json();
    } catch {
      data = {};
    }
    if (!response.ok) {
      const err = new Error(data.error || `Request failed (${response.status})`);
      err.payload = data;
      err.status = response.status;
      throw err;
    }
    return data;
  },

  get(url) {
    return this.request(url, { method: "GET" });
  },

  post(url, body = {}) {
    return this.request(url, { method: "POST", body: JSON.stringify(body) });
  },

  put(url, body = {}) {
    return this.request(url, { method: "PUT", body: JSON.stringify(body) });
  },

  del(url) {
    return this.request(url, { method: "DELETE" });
  },
};

function showToast(message, type = "info") {
  const container = document.getElementById("toast-container");
  if (!container) return;
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => {
    el.remove();
  }, 4200);
}

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function formatINR(value) {
  const num = Number(value || 0);
  return "₹" + num.toLocaleString("en-IN", { maximumFractionDigits: 0 });
}

function stageBadgeClass(stage) {
  if (stage === "Won") return "badge-green";
  if (stage === "Lost") return "badge-red";
  if (stage === "Negotiation" || stage === "Proposal") return "badge-amber";
  return "badge-blue";
}
