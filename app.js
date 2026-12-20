/**
 * DealMind SPA Controller — Dashboard, Customers, Deals, AI Assistant,
 * Customer Intelligence, Hindsight Memory Demo, Follow-ups, and Settings.
 */

const state = {
  user: null,
  customers: [],
  deals: [],
  followups: [],
  chatSessionId: "session-" + Math.random().toString(36).slice(2, 10),
  demoSessionId: "",
  charts: {
    pipeline: null,
    distribution: null,
  },
};

const VIEW_META = {
  dashboard: ["Dashboard", "Real-time pipeline metrics and Hindsight customer memory"],
  customers: ["Customers", "Manage customer profiles, requirements, and Hindsight memory banks"],
  deals: ["Deals", "Track sales opportunities across every pipeline stage"],
  assistant: ["AI Sales Assistant", "Ask questions grounded in Hindsight recall and SQLite CRM records"],
  intelligence: ["Customer Intelligence", "AI-synthesized interests, objections, buying signals, and next steps"],
  memory: ["Hindsight Memory", "Live retention, recall, and 5-step long-term memory demonstration"],
  followups: ["Follow-ups", "Generate personalized follow-up emails using recalled customer history"],
  settings: ["Settings", "Verify Groq & Hindsight connections and manage sample data"],
};

document.addEventListener("DOMContentLoaded", async () => {
  bindNavigation();
  bindModals();
  bindCustomerActions();
  bindDealActions();
  bindAssistantActions();
  bindIntelligenceActions();
  bindMemoryActions();
  bindFollowupActions();
  bindSettingsActions();

  document.getElementById("chat-session-id").textContent = state.chatSessionId;

  await loadInitialState();
});

async function loadInitialState() {
  try {
    const [statusData, customersData] = await Promise.all([
      API.get("/api/settings/status"),
      API.get("/api/customers"),
    ]);
    state.user = statusData.user;
    state.customers = customersData.customers || [];

    renderUserBadge();
    renderStatusPills(statusData);
    populateCustomerDropdowns();

    await Promise.all([loadDashboard(), loadDeals(), loadFollowups(), loadMemoryOverview()]);
  } catch (err) {
    showToast(err.message || "Failed to initialize workspace.", "error");
  }
}

function renderUserBadge() {
  if (!state.user) return;
  const initials = state.user.full_name
    .split(" ")
    .map((p) => p[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();
  document.getElementById("user-avatar").textContent = initials || "DM";
  document.getElementById("user-name").textContent = state.user.full_name;
  document.getElementById("user-role").textContent = state.user.role || "Sales Rep";

  document.getElementById("settings-profile").innerHTML = `
    <div class="kv-item"><span>Name</span><strong>${escapeHtml(state.user.full_name)}</strong></div>
    <div class="kv-item mt-16"><span>Email</span><strong>${escapeHtml(state.user.email)}</strong></div>
    <div class="kv-item mt-16"><span>Company / Role</span><strong>${escapeHtml(state.user.company || "—")} · ${escapeHtml(state.user.role)}</strong></div>
  `;
}

function renderStatusPills(statusData) {
  const hsPill = document.getElementById("pill-hindsight");
  const groqPill = document.getElementById("pill-groq");

  if (statusData.hindsight.configured) {
    hsPill.textContent = "Hindsight: Configured";
    hsPill.className = "status-pill ok";
  } else {
    hsPill.textContent = "Hindsight: Key Missing";
    hsPill.className = "status-pill warn";
  }

  if (statusData.groq.configured) {
    groqPill.textContent = `Groq: ${statusData.groq.model}`;
    groqPill.className = "status-pill ok";
  } else {
    groqPill.textContent = "Groq: Key Missing";
    groqPill.className = "status-pill warn";
  }

  document.getElementById("set-hs-details").textContent = statusData.hindsight.configured
    ? `Endpoint: ${statusData.hindsight.base_url}`
    : `Not configured. Set HINDSIGHT_API_KEY and HINDSIGHT_BASE_URL (${statusData.hindsight.base_url}) in .env.`;

  document.getElementById("set-groq-details").textContent = statusData.groq.configured
    ? `Model: ${statusData.groq.model}`
    : "Not configured. Set GROQ_API_KEY in .env.";
}

function bindNavigation() {
  const sidebar = document.getElementById("sidebar");
  document.querySelectorAll(".nav-item[data-view]").forEach((btn) => {
    btn.addEventListener("click", () => {
      switchView(btn.dataset.view);
      sidebar.classList.remove("open");
    });
  });

  document.querySelectorAll("[data-goto]").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.goto));
  });

  document.getElementById("mobile-menu-btn").addEventListener("click", () => {
    sidebar.classList.add("open");
  });
  document.getElementById("sidebar-close").addEventListener("click", () => {
    sidebar.classList.remove("open");
  });

  document.getElementById("logout-btn").addEventListener("click", async () => {
    try {
      await API.post("/api/auth/logout");
    } finally {
      window.location.href = "/login";
    }
  });
}

function switchView(viewName) {
  document.querySelectorAll(".nav-item[data-view]").forEach((b) => {
    b.classList.toggle("active", b.dataset.view === viewName);
  });
  document.querySelectorAll(".view").forEach((v) => {
    v.classList.toggle("active", v.id === `view-${viewName}`);
  });
  const [title, subtitle] = VIEW_META[viewName] || ["DealMind", ""];
  document.getElementById("page-title").textContent = title;
  document.getElementById("page-subtitle").textContent = subtitle;

  if (viewName === "dashboard") loadDashboard();
  if (viewName === "customers") loadCustomers();
  if (viewName === "deals") loadDeals();
  if (viewName === "memory") loadMemoryOverview();
  if (viewName === "followups") loadFollowups();
}

function populateCustomerDropdowns() {
  const optionsHtml = state.customers
    .map(
      (c) =>
        `<option value="${c.id}">${escapeHtml(c.name)}${c.company ? " — " + escapeHtml(c.company) : ""}</option>`
    )
    .join("");

  const emptyOpt = '<option value="">No customers yet</option>';

  const chatSel = document.getElementById("chat-customer-select");
  const prevChat = chatSel.value;
  chatSel.innerHTML = `<option value="">Auto-detect from question / Portfolio</option>${optionsHtml}`;
  if (prevChat) chatSel.value = prevChat;

  ["intel-customer-select", "demo-customer-select", "inspector-customer-select", "fu-customer-select", "deal-customer"].forEach(
    (id) => {
      const el = document.getElementById(id);
      if (!el) return;
      const prev = el.value;
      el.innerHTML = optionsHtml || emptyOpt;
      if (prev && [...el.options].some((o) => o.value === prev)) {
        el.value = prev;
      }
    }
  );

  // Default to Rahul if present for smooth demo flow
  const rahul = state.customers.find((c) => c.name.toLowerCase().includes("rahul"));
  if (rahul) {
    ["demo-customer-select", "inspector-customer-select", "intel-customer-select", "fu-customer-select"].forEach(
      (id) => {
        const el = document.getElementById(id);
        if (el && !el.dataset.userChanged) el.value = String(rahul.id);
      }
    );
  }
}

/* ---------------- DASHBOARD ---------------- */
async function loadDashboard() {
  try {
    const data = await API.get("/api/dashboard");
    const m = data.metrics;
    document.getElementById("kpi-customers").textContent = m.total_customers;
    document.getElementById("kpi-retained").textContent = `${m.retained_interactions} Hindsight retained`;
    document.getElementById("kpi-active-deals").textContent = m.active_deals;
    document.getElementById("kpi-won-deals").textContent = m.won_deals;
    document.getElementById("kpi-won-value").textContent = `${formatINR(m.won_value)} closed revenue`;
    document.getElementById("kpi-lost-deals").textContent = m.lost_deals;
    document.getElementById("kpi-win-rate").textContent = `${m.win_rate}% win rate`;
    document.getElementById("kpi-pipeline-value").textContent = formatINR(m.total_pipeline_value);
    document.getElementById("kpi-weighted-value").textContent = `Weighted: ${formatINR(m.weighted_pipeline_value)}`;

    renderDashboardCharts(data.stage_breakdown || []);
    renderRecentInteractions(data.recent_interactions || []);
    renderDashboardFollowups(data.upcoming_followups || []);
  } catch (err) {
    showToast("Failed to load dashboard: " + err.message, "error");
  }
}

function renderDashboardCharts(breakdown) {
  if (typeof Chart === "undefined") return;
  const labels = breakdown.map((b) => b.stage);
  const values = breakdown.map((b) => b.value);
  const counts = breakdown.map((b) => b.count);

  if (state.charts.pipeline) state.charts.pipeline.destroy();
  if (state.charts.distribution) state.charts.distribution.destroy();

  const ctx1 = document.getElementById("pipelineStageChart");
  state.charts.pipeline = new Chart(ctx1, {
    type: "bar",
    data: {
      labels,
      datasets: [
        {
          label: "Pipeline Value (₹)",
          data: values,
          backgroundColor: "#2563EB",
          borderRadius: 6,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: { y: { beginAtZero: true } },
    },
  });

  const ctx2 = document.getElementById("dealDistributionChart");
  state.charts.distribution = new Chart(ctx2, {
    type: "doughnut",
    data: {
      labels,
      datasets: [
        {
          data: counts,
          backgroundColor: [
            "#94A3B8",
            "#38BDF8",
            "#3B82F6",
            "#6366F1",
            "#F59E0B",
            "#10B981",
            "#EF4444",
          ],
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { position: "right" } },
    },
  });
}

function renderRecentInteractions(items) {
  const box = document.getElementById("dashboard-interactions");
  if (!items.length) {
    box.innerHTML = `<p class="muted-text">No interactions recorded yet.</p>`;
    return;
  }
  box.innerHTML = items
    .map(
      (i) => `
      <div class="activity-item">
        <div class="activity-top">
          <strong>${escapeHtml(i.customer_name)} <span class="muted-text">(${escapeHtml(i.customer_company || "Individual")})</span></strong>
          <span class="badge ${i.hindsight_retained ? "badge-green" : "badge-amber"}">
            ${i.hindsight_retained ? "Hindsight Retained" : escapeHtml(i.hindsight_status)}
          </span>
        </div>
        <div class="activity-body">${escapeHtml(i.summary)}</div>
        <div class="activity-meta">${escapeHtml(i.channel)} · ${escapeHtml(i.created_at)}</div>
      </div>`
    )
    .join("");
}

function renderDashboardFollowups(items) {
  const box = document.getElementById("dashboard-followups");
  if (!items.length) {
    box.innerHTML = `<p class="muted-text">No pending follow-ups.</p>`;
    return;
  }
  box.innerHTML = items
    .map(
      (f) => `
      <div class="activity-item">
        <div class="activity-top">
          <strong>${escapeHtml(f.customer_name)}</strong>
          <span class="badge badge-blue">Due ${escapeHtml(f.due_date)}</span>
        </div>
        <div class="activity-body">${escapeHtml(f.subject)}</div>
      </div>`
    )
    .join("");
}

/* ---------------- CUSTOMERS ---------------- */
function bindCustomerActions() {
  document.getElementById("btn-add-customer").addEventListener("click", () => openCustomerModal());
  document.getElementById("customer-search").addEventListener("input", loadCustomers);
  document.getElementById("customer-status-filter").addEventListener("change", loadCustomers);

  document.getElementById("customer-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const id = document.getElementById("cust-id").value;
    const payload = {
      name: document.getElementById("cust-name").value.trim(),
      company: document.getElementById("cust-company").value.trim(),
      email: document.getElementById("cust-email").value.trim(),
      phone: document.getElementById("cust-phone").value.trim(),
      budget: Number(document.getElementById("cust-budget").value || 0),
      deal_status: document.getElementById("cust-status").value,
      requirements: document.getElementById("cust-requirements").value.trim(),
    };
    const btn = document.getElementById("cust-save-btn");
    btn.disabled = true;
    try {
      if (id) {
        await API.put(`/api/customers/${id}`, payload);
        showToast("Customer updated.", "success");
      } else {
        await API.post("/api/customers", payload);
        showToast("Customer added & isolated bank provisioned.", "success");
      }
      closeModal("modal-customer");
      await loadCustomers();
      await loadDashboard();
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
    }
  });

  document.getElementById("profile-interaction-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const customerId = document.getElementById("profile-customer-id").value;
    const channel = document.getElementById("ix-channel").value;
    const summary = document.getElementById("ix-summary").value.trim();
    if (!summary) return;
    const btn = document.getElementById("ix-submit-btn");
    btn.disabled = true;
    btn.textContent = "Retaining...";
    try {
      const res = await API.post(`/api/customers/${customerId}/interactions`, { channel, summary });
      document.getElementById("ix-summary").value = "";
      showToast(res.message, res.interaction?.hindsight_retained ? "success" : "info");
      await openCustomerProfile(customerId);
      await loadCustomers();
      await loadDashboard();
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
      btn.textContent = "Save & Retain Memory";
    }
  });
}

async function loadCustomers() {
  const q = document.getElementById("customer-search").value.trim();
  const status = document.getElementById("customer-status-filter").value;
  const params = new URLSearchParams();
  if (q) params.set("q", q);
  if (status) params.set("status", status);

  const data = await API.get(`/api/customers?${params.toString()}`);
  state.customers = data.customers || [];
  if (!q && !status) populateCustomerDropdowns();
  renderCustomersTable(state.customers);
}

function renderCustomersTable(rows) {
  const tbody = document.getElementById("customers-tbody");
  if (!rows.length) {
    tbody.innerHTML = `<tr><td colspan="7" class="muted-text">No customers found. Click "+ Add Customer" to create one.</td></tr>`;
    return;
  }
  tbody.innerHTML = rows
    .map(
      (c) => `
      <tr>
        <td>
          <strong>${escapeHtml(c.name)}</strong><br/>
          <span class="muted-text">${escapeHtml(c.email || c.phone || "—")}</span>
        </td>
        <td>${escapeHtml(c.company || "—")}</td>
        <td>${formatINR(c.budget)}</td>
        <td><span class="badge ${stageBadgeClass(c.deal_status)}">${escapeHtml(c.deal_status)}</span></td>
        <td><code>${escapeHtml(c.hindsight_bank_id)}</code></td>
        <td>${c.interaction_count || 0} (${c.retained_count || 0} retained)</td>
        <td>
          <div class="action-group">
            <button type="button" class="btn btn-secondary btn-xs" onclick="openCustomerProfile(${c.id})">Profile</button>
            <button type="button" class="btn btn-ghost btn-xs" onclick="editCustomer(${c.id})">Edit</button>
            <button type="button" class="btn btn-danger-ghost btn-xs" onclick="deleteCustomer(${c.id})">Delete</button>
          </div>
        </td>
      </tr>`
    )
    .join("");
}

function openCustomerModal(customer = null) {
  document.getElementById("modal-customer-title").textContent = customer ? "Edit Customer" : "Add Customer";
  document.getElementById("cust-id").value = customer ? customer.id : "";
  document.getElementById("cust-name").value = customer ? customer.name : "";
  document.getElementById("cust-company").value = customer ? customer.company : "";
  document.getElementById("cust-email").value = customer ? customer.email : "";
  document.getElementById("cust-phone").value = customer ? customer.phone : "";
  document.getElementById("cust-budget").value = customer ? customer.budget : 0;
  document.getElementById("cust-status").value = customer ? customer.deal_status : "New Lead";
  document.getElementById("cust-requirements").value = customer ? customer.requirements : "";
  openModal("modal-customer");
}

window.editCustomer = (id) => {
  const cust = state.customers.find((c) => c.id === id);
  if (cust) openCustomerModal(cust);
};

window.deleteCustomer = async (id) => {
  if (!confirm("Delete this customer and all associated deals & interactions?")) return;
  try {
    await API.del(`/api/customers/${id}`);
    showToast("Customer deleted.", "success");
    await loadCustomers();
    await loadDashboard();
    await loadDeals();
  } catch (err) {
    showToast(err.message, "error");
  }
};

window.openCustomerProfile = async (id) => {
  try {
    const data = await API.get(`/api/customers/${id}`);
    const c = data.customer;
    document.getElementById("profile-customer-id").value = c.id;
    document.getElementById("profile-name").textContent = c.name;
    document.getElementById("profile-meta").textContent = `${c.company || "No Company"} · Bank: ${c.hindsight_bank_id}`;

    document.getElementById("profile-details-grid").innerHTML = `
      <div class="kv-item"><span>Email</span><strong>${escapeHtml(c.email || "—")}</strong></div>
      <div class="kv-item"><span>Phone</span><strong>${escapeHtml(c.phone || "—")}</strong></div>
      <div class="kv-item"><span>Budget</span><strong>${formatINR(c.budget)}</strong></div>
      <div class="kv-item"><span>Status</span><strong>${escapeHtml(c.deal_status)}</strong></div>
      <div class="kv-item" style="grid-column: span 2;"><span>Requirements</span><strong>${escapeHtml(c.requirements || "—")}</strong></div>
    `;

    const ixBox = document.getElementById("profile-interactions-list");
    if (!data.interactions.length) {
      ixBox.innerHTML = `<p class="muted-text">No interactions logged yet.</p>`;
    } else {
      ixBox.innerHTML = data.interactions
        .map(
          (i) => `
          <div class="activity-item">
            <div class="activity-top">
              <strong>${escapeHtml(i.channel)}</strong>
              <span class="badge ${i.hindsight_retained ? "badge-green" : "badge-amber"}">
                ${i.hindsight_retained ? "Retained in Hindsight" : escapeHtml(i.hindsight_status)}
              </span>
            </div>
            <div class="activity-body">${escapeHtml(i.summary)}</div>
            <div class="activity-meta">${escapeHtml(i.created_at)}</div>
          </div>`
        )
        .join("");
    }
    openModal("modal-customer-profile");
  } catch (err) {
    showToast(err.message, "error");
  }
};

/* ---------------- DEALS ---------------- */
function bindDealActions() {
  document.getElementById("btn-add-deal").addEventListener("click", () => openDealModal());
  document.getElementById("deal-stage-filter").addEventListener("change", loadDeals);

  document.getElementById("deal-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const id = document.getElementById("deal-id").value;
    const payload = {
      title: document.getElementById("deal-title").value.trim(),
      customer_id: Number(document.getElementById("deal-customer").value),
      value: Number(document.getElementById("deal-value").value || 0),
      stage: document.getElementById("deal-stage").value,
      probability: Number(document.getElementById("deal-probability").value || 0),
      expected_close_date: document.getElementById("deal-close-date").value,
      notes: document.getElementById("deal-notes").value.trim(),
    };
    const btn = document.getElementById("deal-save-btn");
    btn.disabled = true;
    try {
      if (id) {
        await API.put(`/api/deals/${id}`, payload);
        showToast("Deal updated.", "success");
      } else {
        await API.post("/api/deals", payload);
        showToast("Deal created.", "success");
      }
      closeModal("modal-deal");
      await loadDeals();
      await loadDashboard();
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
    }
  });
}

async function loadDeals() {
  const stage = document.getElementById("deal-stage-filter").value;
  const url = stage ? `/api/deals?stage=${encodeURIComponent(stage)}` : "/api/deals";
  const data = await API.get(url);
  state.deals = data.deals || [];
  renderDealsTable(state.deals);
}

function renderDealsTable(rows) {
  const tbody = document.getElementById("deals-tbody");
  if (!rows.length) {
    tbody.innerHTML = `<tr><td colspan="7" class="muted-text">No deals found. Click "+ Add Deal" to create one.</td></tr>`;
    return;
  }
  tbody.innerHTML = rows
    .map(
      (d) => `
      <tr>
        <td><strong>${escapeHtml(d.title)}</strong><br/><span class="muted-text">${escapeHtml(d.notes || "")}</span></td>
        <td>${escapeHtml(d.customer_name)} <span class="muted-text">(${escapeHtml(d.customer_company || "—")})</span></td>
        <td><strong>${formatINR(d.value)}</strong></td>
        <td><span class="badge ${stageBadgeClass(d.stage)}">${escapeHtml(d.stage)}</span></td>
        <td>${d.probability}%</td>
        <td>${escapeHtml(d.expected_close_date || "TBD")}</td>
        <td>
          <div class="action-group">
            <button type="button" class="btn btn-ghost btn-xs" onclick="editDeal(${d.id})">Edit</button>
            <button type="button" class="btn btn-danger-ghost btn-xs" onclick="deleteDeal(${d.id})">Delete</button>
          </div>
        </td>
      </tr>`
    )
    .join("");
}

function openDealModal(deal = null) {
  populateCustomerDropdowns();
  document.getElementById("modal-deal-title").textContent = deal ? "Edit Deal" : "Add Deal";
  document.getElementById("deal-id").value = deal ? deal.id : "";
  document.getElementById("deal-title").value = deal ? deal.title : "";
  if (deal) document.getElementById("deal-customer").value = String(deal.customer_id);
  document.getElementById("deal-value").value = deal ? deal.value : 50000;
  document.getElementById("deal-stage").value = deal ? deal.stage : "New Lead";
  document.getElementById("deal-probability").value = deal ? deal.probability : 25;
  document.getElementById("deal-close-date").value = deal ? deal.expected_close_date : "";
  document.getElementById("deal-notes").value = deal ? deal.notes : "";
  openModal("modal-deal");
}

window.editDeal = (id) => {
  const deal = state.deals.find((d) => d.id === id);
  if (deal) openDealModal(deal);
};

window.deleteDeal = async (id) => {
  if (!confirm("Delete this deal?")) return;
  try {
    await API.del(`/api/deals/${id}`);
    showToast("Deal deleted.", "success");
    await loadDeals();
    await loadDashboard();
  } catch (err) {
    showToast(err.message, "error");
  }
};

/* ---------------- AI SALES ASSISTANT ---------------- */
function bindAssistantActions() {
  document.getElementById("btn-new-chat").addEventListener("click", () => {
    state.chatSessionId = "session-" + Math.random().toString(36).slice(2, 10);
    document.getElementById("chat-session-id").textContent = state.chatSessionId;
    document.getElementById("chat-messages").innerHTML = `
      <div class="chat-empty">
        <h4>Started a fresh chat session</h4>
        <p>Chat history is cleared. Any remembered facts come directly from Hindsight long-term memory.</p>
      </div>`;
    showToast("Started a fresh chat session.", "info");
  });

  document.querySelectorAll(".prompt-chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById("chat-input").value = btn.dataset.prompt;
      document.getElementById("chat-input").focus();
    });
  });

  document.getElementById("chat-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const input = document.getElementById("chat-input");
    const question = input.value.trim();
    if (!question) return;

    const customerId = document.getElementById("chat-customer-select").value || null;
    const retainUpdate = document.getElementById("chat-retain-toggle").checked;
    const box = document.getElementById("chat-messages");
    const empty = box.querySelector(".chat-empty");
    if (empty) empty.remove();

    appendChatBubble("user", question);
    input.value = "";

    const loadingBubble = appendChatBubble("assistant", "Recalling Hindsight memories and generating response with Groq...");
    const sendBtn = document.getElementById("chat-send-btn");
    sendBtn.disabled = true;

    try {
      const res = await API.post("/api/assistant/chat", {
        question,
        customer_id: customerId,
        session_id: state.chatSessionId,
        retain_update: retainUpdate,
      });
      loadingBubble.remove();
      appendChatBubble("assistant", res.answer, res);
    } catch (err) {
      loadingBubble.remove();
      appendChatBubble("assistant", `Error: ${err.message}`, err.payload || null);
      showToast(err.message, "error");
    } finally {
      sendBtn.disabled = false;
    }
  });
}

function appendChatBubble(role, text, meta = null) {
  const box = document.getElementById("chat-messages");
  const bubble = document.createElement("div");
  bubble.className = `chat-bubble ${role}`;
  bubble.textContent = text;

  if (role === "assistant" && meta) {
    const trace = document.createElement("div");
    trace.className = "memory-trace";
    const memories = meta.recalled_memories || [];
    const memBadge = meta.memory_used
      ? `<span class="badge badge-green">Hindsight Memory Used (${memories.length})</span>`
      : `<span class="badge badge-amber">No Hindsight Memories Recalled</span>`;

    const bankTag = meta.bank_id ? ` · Bank: <code>${escapeHtml(meta.bank_id)}</code>` : "";
    const statusNote = meta.hindsight_status
      ? `<div class="muted-text">${escapeHtml(meta.hindsight_status)}</div>`
      : "";

    let itemsHtml = "";
    if (memories.length) {
      itemsHtml = `<div class="memory-trace-items">${memories
        .map(
          (m) =>
            `<div class="memory-fact-pill"><strong>[${escapeHtml(m.type || "memory")}]</strong> ${escapeHtml(m.text)}${
              m.timestamp ? ` <span class="muted-text">(${escapeHtml(m.timestamp)})</span>` : ""
            }</div>`
        )
        .join("")}</div>`;
    }
    trace.innerHTML = `<div>${memBadge}${bankTag}</div>${statusNote}${itemsHtml}`;
    bubble.appendChild(trace);
  }

  box.appendChild(bubble);
  box.scrollTop = box.scrollHeight;
  return bubble;
}

/* ---------------- CUSTOMER INTELLIGENCE ---------------- */
function bindIntelligenceActions() {
  document.getElementById("btn-generate-intel").addEventListener("click", async () => {
    const customerId = document.getElementById("intel-customer-select").value;
    if (!customerId) {
      showToast("Please select a customer first.", "error");
      return;
    }
    const btn = document.getElementById("btn-generate-intel");
    const container = document.getElementById("intel-container");
    btn.disabled = true;
    btn.textContent = "Analyzing Memories...";
    container.innerHTML = `<div class="card empty-state-card"><h3>Recalling Hindsight memories &amp; synthesizing intelligence with Groq...</h3></div>`;

    try {
      const res = await API.post(`/api/assistant/intelligence/${customerId}`);
      renderIntelligenceReport(res);
    } catch (err) {
      container.innerHTML = `<div class="card"><div class="alert alert-error">${escapeHtml(err.message)}</div></div>`;
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
      btn.textContent = "Generate AI Intelligence";
    }
  });
}

function renderIntelligenceReport(res) {
  const intel = res.intelligence || {};
  const listHtml = (arr) =>
    (arr && arr.length ? arr : ["No recorded evidence yet."])
      .map((item) => `<li>${escapeHtml(item)}</li>`)
      .join("");

  const recalledHtml = (res.recalled_memories || []).length
    ? res.recalled_memories
        .map(
          (m) =>
            `<div class="memory-fact-pill"><strong>[${escapeHtml(m.type || "memory")}]</strong> ${escapeHtml(m.text)}</div>`
        )
        .join("")
    : `<p class="muted-text">No Hindsight memories recalled (${escapeHtml(res.hindsight_error || "bank empty or not configured")}).</p>`;

  document.getElementById("intel-container").innerHTML = `
    <div class="card">
      <div class="card-header">
        <div>
          <h3>${escapeHtml(res.customer.name)} — ${escapeHtml(res.customer.company || "Account Intelligence")}</h3>
          <p class="muted-text">Executive Summary: ${escapeHtml(intel.executive_summary || "—")}</p>
        </div>
        <span class="badge ${res.memory_used ? "badge-green" : "badge-amber"}">
          ${res.memory_used ? `Backed by ${res.recalled_memories.length} Hindsight Memories` : "CRM Only (No Hindsight Recall)"}
        </span>
      </div>
      <div class="memory-trace-items">${recalledHtml}</div>
    </div>

    <div class="intel-grid">
      <div class="card intel-card"><h4>Customer Interests</h4><ul>${listHtml(intel.customer_interests)}</ul></div>
      <div class="card intel-card"><h4>Pricing Objections</h4><ul>${listHtml(intel.pricing_objections)}</ul></div>
      <div class="card intel-card"><h4>Important Requirements</h4><ul>${listHtml(intel.important_requirements)}</ul></div>
      <div class="card intel-card"><h4>Previous Discussions</h4><ul>${listHtml(intel.previous_discussions)}</ul></div>
      <div class="card intel-card"><h4>Buying Signals</h4><ul>${listHtml(intel.buying_signals)}</ul></div>
      <div class="card intel-card"><h4>Recommended Next Steps</h4><ul>${listHtml(intel.recommended_next_steps)}</ul></div>
    </div>
  `;
}

/* ---------------- HINDSIGHT MEMORY DEMO PAGE ---------------- */
function bindMemoryActions() {
  document.querySelectorAll(".demo-preset").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById("demo-retain-input").value = btn.dataset.text;
    });
  });

  document.getElementById("btn-demo-retain").addEventListener("click", async () => {
    const customerId = document.getElementById("demo-customer-select").value;
    const content = document.getElementById("demo-retain-input").value.trim();
    if (!customerId || !content) {
      showToast("Select a customer and enter an interaction first.", "error");
      return;
    }
    const btn = document.getElementById("btn-demo-retain");
    const box = document.getElementById("demo-retain-result");
    btn.disabled = true;
    btn.textContent = "Retaining...";
    try {
      const res = await API.post("/api/memory/retain", {
        customer_id: Number(customerId),
        content,
        channel: "Memory Demo",
      });
      box.classList.remove("hidden");
      if (res.success) {
        box.innerHTML = `<span class="badge badge-green">Retained in Hindsight</span> Bank: <code>${escapeHtml(
          res.bank_id
        )}</code> · Latency: ${res.hindsight.latency_ms || 0}ms`;
        showToast("Memory retained in Hindsight!", "success");
      } else {
        box.innerHTML = `<span class="badge badge-amber">Not Retained</span> ${escapeHtml(
          res.hindsight?.error || "Check Hindsight configuration in Settings."
        )}`;
      }
      await loadMemoryOverview();
      await inspectSelectedBank();
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
      btn.textContent = "Save via Hindsight Retain";
    }
  });

  document.getElementById("btn-demo-fresh-session").addEventListener("click", () => {
    state.demoSessionId = "demo-" + Math.random().toString(36).slice(2, 10);
    document.getElementById("demo-fresh-session-label").textContent = state.demoSessionId;
    document.getElementById("demo-ask-result").classList.add("hidden");
    showToast("Fresh chat session created (0 prior messages).", "info");
  });

  document.getElementById("btn-demo-ask").addEventListener("click", async () => {
    const customerId = document.getElementById("demo-customer-select").value;
    const question = document.getElementById("demo-ask-input").value.trim();
    if (!question) return;
    if (!state.demoSessionId) {
      state.demoSessionId = "demo-" + Math.random().toString(36).slice(2, 10);
      document.getElementById("demo-fresh-session-label").textContent = state.demoSessionId;
    }
    const btn = document.getElementById("btn-demo-ask");
    const box = document.getElementById("demo-ask-result");
    btn.disabled = true;
    btn.textContent = "Recalling & Answering...";
    try {
      const res = await API.post("/api/assistant/chat", {
        question,
        customer_id: Number(customerId),
        session_id: state.demoSessionId,
      });
      box.classList.remove("hidden");
      const memItems = (res.recalled_memories || [])
        .map(
          (m) =>
            `<div class="memory-fact-pill"><strong>[${escapeHtml(m.type || "memory")}]</strong> ${escapeHtml(m.text)}</div>`
        )
        .join("");
      box.innerHTML = `
        <div class="mb-12">
          <span class="badge ${res.memory_used ? "badge-green" : "badge-amber"}">
            ${res.memory_used ? `Recalled ${res.recalled_memories.length} Hindsight Memories` : "0 Memories Recalled"}
          </span>
          <span class="muted-text">Bank: <code>${escapeHtml(res.bank_id || "")}</code></span>
        </div>
        ${memItems ? `<div class="memory-trace-items mb-12">${memItems}</div>` : ""}
        <div><strong>Groq Contextual Response:</strong><div style="white-space:pre-wrap;margin-top:6px;">${escapeHtml(res.answer)}</div></div>
      `;
      await loadMemoryOverview();
    } catch (err) {
      box.classList.remove("hidden");
      box.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`;
    } finally {
      btn.disabled = false;
      btn.textContent = "Step 5: Recall & Generate Response";
    }
  });

  document.getElementById("btn-inspect-bank").addEventListener("click", inspectSelectedBank);
  document.getElementById("inspector-customer-select").addEventListener("change", inspectSelectedBank);
  document.getElementById("btn-refresh-memory-log").addEventListener("click", loadMemoryOverview);

  document.getElementById("btn-sync-bank").addEventListener("click", async () => {
    const customerId = document.getElementById("inspector-customer-select").value;
    if (!customerId) return;
    try {
      const res = await API.post(`/api/memory/sync/${customerId}`);
      showToast(res.message, res.synced > 0 ? "success" : "info");
      await inspectSelectedBank();
      await loadMemoryOverview();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("btn-direct-recall").addEventListener("click", async () => {
    const customerId = document.getElementById("inspector-customer-select").value;
    const query = document.getElementById("direct-recall-query").value.trim();
    if (!customerId || !query) return;
    try {
      const res = await API.post("/api/memory/recall", { customer_id: Number(customerId), query });
      const items = res.recall.memories || [];
      const list = document.getElementById("inspector-memories-list");
      list.innerHTML = items.length
        ? items
            .map(
              (m) => `
              <div class="activity-item">
                <div class="activity-top"><strong>Recall Hit [${escapeHtml(m.type)}]</strong><span>${escapeHtml(m.timestamp || "")}</span></div>
                <div class="activity-body">${escapeHtml(m.text)}</div>
              </div>`
            )
            .join("")
        : `<p class="muted-text">No memories recalled for query "${escapeHtml(query)}".</p>`;
      await loadMemoryOverview();
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}

async function loadMemoryOverview() {
  try {
    const data = await API.get("/api/memory/overview");
    document.getElementById("mem-endpoint").textContent = data.hindsight_base_url || "—";
    document.getElementById("mem-config-state").textContent = data.hindsight_configured
      ? "Credentials Configured"
      : "HINDSIGHT_API_KEY Missing";
    document.getElementById("mem-banks-count").textContent = data.stats.isolated_banks;
    document.getElementById("mem-retain-count").textContent = data.stats.total_retains;
    document.getElementById("mem-recall-count").textContent = data.stats.total_recalls;

    const logBox = document.getElementById("memory-activity-list");
    const logs = data.activity_log || [];
    if (!logs.length) {
      logBox.innerHTML = `<p class="muted-text">No Hindsight API calls recorded yet. Retain or recall a memory above to inspect real telemetry.</p>`;
    } else {
      logBox.innerHTML = logs
        .map(
          (l) => `
          <div class="activity-item">
            <div class="activity-top">
              <strong>${escapeHtml(l.operation.toUpperCase())} · <code>${escapeHtml(l.bank_id)}</code></strong>
              <span class="badge ${l.success ? "badge-green" : "badge-red"}">${l.success ? "OK" : "Error"} (${l.latency_ms}ms)</span>
            </div>
            <div class="activity-body">${escapeHtml(l.input_summary || "")}</div>
            <div class="activity-meta">Results: ${l.result_count} · ${escapeHtml(l.created_at)} ${
            l.error_message ? "· " + escapeHtml(l.error_message) : ""
          }</div>
          </div>`
        )
        .join("");
    }

    if (document.getElementById("inspector-customer-select").value) {
      await inspectSelectedBank();
    }
  } catch (err) {
    // non-fatal during initial background load
  }
}

async function inspectSelectedBank() {
  const customerId = document.getElementById("inspector-customer-select").value;
  if (!customerId) return;
  try {
    const data = await API.get(`/api/memory/customer/${customerId}`);
    const info = document.getElementById("inspector-bank-info");
    info.innerHTML = `Bank ID: <code>${escapeHtml(data.bank_id)}</code> · Pending SQLite interactions not retained: <strong>${data.unretained_count}</strong>`;

    const memRes = data.memories_response || {};
    const list = document.getElementById("inspector-memories-list");
    if (!memRes.success) {
      list.innerHTML = `<p class="muted-text">${escapeHtml(memRes.error || "Unable to list memories.")}</p>`;
      return;
    }
    const items = memRes.items || [];
    if (!items.length) {
      list.innerHTML = `<p class="muted-text">No memory units stored in this Hindsight bank yet.</p>`;
      return;
    }
    list.innerHTML = items
      .map(
        (m) => `
        <div class="activity-item">
          <div class="activity-top">
            <span class="badge badge-blue">${escapeHtml(m.type || "memory")}</span>
            <span class="muted-text">${escapeHtml(m.timestamp || "")}</span>
          </div>
          <div class="activity-body">${escapeHtml(m.text)}</div>
        </div>`
      )
      .join("");
  } catch (err) {
    showToast(err.message, "error");
  }
}

/* ---------------- FOLLOW-UPS ---------------- */
function bindFollowupActions() {
  const dueInput = document.getElementById("fu-due-date");
  if (!dueInput.value) {
    const d = new Date(Date.now() + 2 * 86400000);
    dueInput.value = d.toISOString().slice(0, 10);
  }

  document.getElementById("btn-generate-followup").addEventListener("click", async () => {
    const customerId = document.getElementById("fu-customer-select").value;
    if (!customerId) {
      showToast("Please select a customer.", "error");
      return;
    }
    const btn = document.getElementById("btn-generate-followup");
    btn.disabled = true;
    btn.textContent = "Generating with Groq + Hindsight...";
    try {
      const res = await API.post("/api/followups/generate", {
        customer_id: Number(customerId),
        tone: document.getElementById("fu-tone").value,
        goal: document.getElementById("fu-goal").value.trim(),
        extra_instructions: document.getElementById("fu-extra").value.trim(),
      });
      document.getElementById("fu-subject").value = res.subject || "";
      document.getElementById("fu-body").value = res.body || "";
      showToast(
        res.memory_used
          ? `Follow-up personalized using ${res.recalled_memories.length} Hindsight memories.`
          : "Follow-up generated from CRM profile.",
        "success"
      );
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
      btn.textContent = "Generate Personalized Follow-up";
    }
  });

  document.getElementById("btn-copy-followup").addEventListener("click", async () => {
    const subject = document.getElementById("fu-subject").value;
    const body = document.getElementById("fu-body").value;
    if (!subject && !body) return;
    await navigator.clipboard.writeText(`Subject: ${subject}\n\n${body}`);
    showToast("Follow-up email copied to clipboard!", "success");
  });

  document.getElementById("btn-save-followup").addEventListener("click", async () => {
    const customerId = document.getElementById("fu-customer-select").value;
    const subject = document.getElementById("fu-subject").value.trim();
    const message = document.getElementById("fu-body").value.trim();
    const dueDate = document.getElementById("fu-due-date").value;
    if (!customerId || !subject || !message) {
      showToast("Customer, subject, and message are required.", "error");
      return;
    }
    try {
      await API.post("/api/followups", {
        customer_id: Number(customerId),
        subject,
        message,
        due_date: dueDate,
        status: "Pending",
      });
      showToast("Follow-up scheduled.", "success");
      await loadFollowups();
      await loadDashboard();
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}

async function loadFollowups() {
  const data = await API.get("/api/followups");
  state.followups = data.followups || [];
  const box = document.getElementById("followups-list");
  if (!state.followups.length) {
    box.innerHTML = `<p class="muted-text">No follow-ups scheduled yet.</p>`;
    return;
  }
  box.innerHTML = state.followups
    .map(
      (f) => `
      <div class="activity-item">
        <div class="activity-top">
          <strong>${escapeHtml(f.customer_name)} · ${escapeHtml(f.subject)}</strong>
          <span class="badge ${f.status === "Pending" ? "badge-amber" : "badge-green"}">${escapeHtml(f.status)}</span>
        </div>
        <div class="activity-body" style="white-space:pre-wrap;">${escapeHtml(f.message)}</div>
        <div class="activity-meta">Due: ${escapeHtml(f.due_date)}</div>
        <div class="action-group mt-16">
          ${
            f.status === "Pending"
              ? `<button type="button" class="btn btn-secondary btn-xs" onclick="markFollowupStatus(${f.id}, 'Sent')">Mark Sent</button>`
              : ""
          }
          <button type="button" class="btn btn-danger-ghost btn-xs" onclick="deleteFollowup(${f.id})">Delete</button>
        </div>
      </div>`
    )
    .join("");
}

window.markFollowupStatus = async (id, status) => {
  try {
    await API.put(`/api/followups/${id}`, { status });
    showToast(`Follow-up marked ${status}.`, "success");
    await loadFollowups();
    await loadDashboard();
  } catch (err) {
    showToast(err.message, "error");
  }
};

window.deleteFollowup = async (id) => {
  try {
    await API.del(`/api/followups/${id}`);
    showToast("Follow-up deleted.", "success");
    await loadFollowups();
    await loadDashboard();
  } catch (err) {
    showToast(err.message, "error");
  }
};

/* ---------------- SETTINGS ---------------- */
function bindSettingsActions() {
  document.getElementById("btn-test-hindsight").addEventListener("click", async () => {
    const box = document.getElementById("set-hs-result");
    box.classList.remove("hidden");
    box.textContent = "Testing Hindsight connectivity...";
    try {
      const res = await API.post("/api/settings/test-hindsight");
      box.innerHTML = res.connected
        ? `<span class="badge badge-green">Connected</span> Latency: ${res.latency_ms}ms`
        : `<span class="badge badge-red">Disconnected</span> ${escapeHtml(res.error)}`;
    } catch (err) {
      box.textContent = err.message;
    }
  });

  document.getElementById("btn-test-groq").addEventListener("click", async () => {
    const box = document.getElementById("set-groq-result");
    box.classList.remove("hidden");
    box.textContent = "Testing Groq API...";
    try {
      const res = await API.post("/api/settings/test-groq");
      box.innerHTML = res.connected
        ? `<span class="badge badge-green">Connected</span> Model: ${escapeHtml(res.model)} · ${res.latency_ms}ms`
        : `<span class="badge badge-red">Error</span> ${escapeHtml(res.error)}`;
    } catch (err) {
      box.textContent = err.message;
    }
  });

  document.getElementById("btn-seed-demo").addEventListener("click", async () => {
    try {
      const res = await API.post("/api/settings/seed-demo");
      showToast(res.message, res.seeded ? "success" : "info");
      await loadInitialState();
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}

/* ---------------- MODALS ---------------- */
function bindModals() {
  document.querySelectorAll("[data-close-modal]").forEach((btn) => {
    btn.addEventListener("click", () => closeModal(btn.dataset.closeModal));
  });
  document.querySelectorAll(".modal").forEach((m) => {
    m.addEventListener("click", (e) => {
      if (e.target === m) m.classList.add("hidden");
    });
  });
}

function openModal(id) {
  document.getElementById(id).classList.remove("hidden");
}

function closeModal(id) {
  document.getElementById(id).classList.add("hidden");
}
