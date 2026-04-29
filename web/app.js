const state = { purchases: [], report: null };
const $ = (id) => document.getElementById(id);
const money = (value) => `$${Number(value || 0).toFixed(2)}`;

async function api(path, payload) {
  const response = await fetch(path, {
    method: payload ? "POST" : "GET",
    headers: payload ? { "Content-Type": "application/json" } : {},
    body: payload ? JSON.stringify(payload) : undefined,
  });
  const data = await response.json();
  if (!response.ok || data.error) throw new Error(data.error || `Request failed ${response.status}`);
  return data;
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;" }[char]));
}

function setStatus(text) { $("status").textContent = text; }

function renderPurchases() {
  $("purchaseRows").innerHTML = state.purchases.map((row) => `
    <tr>
      <td>${row.purchase_date}</td>
      <td>${escapeHtml(row.merchant)}</td>
      <td>${escapeHtml(row.item)}</td>
      <td>${money(row.amount)}</td>
      <td>${row.source}</td>
      <td>${row.needs_review ? "needs review" : "ok"}</td>
    </tr>
  `).join("") || `<tr><td colspan="6">No purchases imported yet.</td></tr>`;
}

function renderReport(report) {
  $("mCount").textContent = report.summary.purchase_count;
  $("mOpen").textContent = report.summary.open_return_windows;
  $("mSoon").textContent = report.summary.return_deadline_soon + report.summary.warranty_deadline_soon;
  $("mRisk").textContent = money(report.summary.estimated_value_at_risk);
  $("queue").innerHTML = report.action_queue.slice(0, 12).map((row) => {
    const level = row.priority_score >= 60 ? "high" : row.priority_score >= 35 ? "medium" : "";
    return `<div class="card ${level}">
      <strong>${escapeHtml(row.merchant)} - ${escapeHtml(row.item)}</strong>
      <span class="pill">${row.recommended_action}</span>
      <span class="pill">score ${row.priority_score}</span>
      <span class="pill">${money(row.amount)}</span>
      <p>Return: ${row.return_deadline} (${row.days_to_return_deadline} days) · Warranty: ${row.warranty_deadline}</p>
      <p>${row.risk_flags.join(", ") || "no urgent flags"}</p>
    </div>`;
  }).join("");
  $("evidence").innerHTML = report.action_queue.slice(0, 8).map((row) => `
    <div class="card">
      <strong>${escapeHtml(row.item)}</strong>
      <p>${row.evidence_checklist.map(escapeHtml).join(" · ")}</p>
      <p class="muted">${escapeHtml(row.policy.method)} — ${escapeHtml(row.policy.notes)}</p>
    </div>
  `).join("");
  $("preview").textContent = JSON.stringify({
    summary: report.summary,
    saved_outputs: report.saved_outputs,
    top_actions: report.action_queue.slice(0, 3),
  }, null, 2);
}

document.querySelectorAll(".tab").forEach((button) => {
  button.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((item) => item.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach((item) => item.classList.remove("active"));
    button.classList.add("active");
    $(`tab-${button.dataset.tab}`).classList.add("active");
  });
});

$("loadSample").addEventListener("click", async () => {
  try {
    const data = await api("/api/sample");
    state.purchases = data.purchases;
    renderPurchases();
    setStatus(`Loaded ${data.metadata.purchase_count} sample purchases.`);
  } catch (error) { setStatus(error.message); }
});

$("parseCsv").addEventListener("click", async () => {
  try {
    const data = await api("/api/parse-csv", { csv: $("csvInput").value });
    state.purchases = data.purchases;
    renderPurchases();
    setStatus(`Parsed ${data.metadata.purchase_count} purchases. Columns: ${JSON.stringify(data.metadata.detected_columns)}`);
  } catch (error) { setStatus(error.message); }
});

$("parseText").addEventListener("click", async () => {
  try {
    const data = await api("/api/parse-text", { text: $("textInput").value });
    state.purchases = [...state.purchases, ...data.purchases];
    renderPurchases();
    setStatus(`Extracted ${data.metadata.purchase_count} receipt blocks. Rejected: ${data.metadata.rejected_blocks.length}`);
  } catch (error) { setStatus(error.message); }
});

$("addManual").addEventListener("click", async () => {
  try {
    const data = await api("/api/manual", {
      merchant: $("manualMerchant").value,
      item: $("manualItem").value,
      purchase_date: $("manualDate").value,
      amount: $("manualAmount").value,
      status: $("manualStatus").value,
      order_id: $("manualOrder").value,
    });
    state.purchases.push(data.purchase);
    renderPurchases();
    setStatus(`Added manual purchase: ${data.purchase.item}`);
  } catch (error) { setStatus(error.message); }
});

$("runAnalysis").addEventListener("click", async () => {
  try {
    const report = await api("/api/analyze", {
      purchases: state.purchases,
      policy_json: $("policyJson").value.trim() || null,
      today: "2026-04-29",
    });
    state.report = report;
    renderReport(report);
    setStatus("Analysis complete. Reports saved locally in outputs/.");
  } catch (error) { setStatus(error.message); }
});

renderPurchases();

