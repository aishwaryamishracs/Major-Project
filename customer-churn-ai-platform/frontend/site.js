const API_BASE = window.location.origin;

function getToken() {
  return localStorage.getItem("churn_token");
}

function setToken(token) {
  localStorage.setItem("churn_token", token);
}

function clearToken() {
  localStorage.removeItem("churn_token");
}

function requireAuth() {
  const page = document.body.dataset.page;
  if (page === "signin") return;
  if (!getToken()) window.location.href = "/";
}

function setApiStatus(ok, text) {
  const dot = document.getElementById("status-dot");
  const statusText = document.getElementById("api-status-text");
  if (!dot || !statusText) return;
  dot.classList.remove("ok", "error");
  dot.classList.add(ok ? "ok" : "error");
  statusText.textContent = text;
}

async function checkApiHealth() {
  try {
    const res = await fetch(`${API_BASE}/health`);
    if (!res.ok) throw new Error("health failed");
    setApiStatus(true, "API Connected");
  } catch {
    setApiStatus(false, "API Offline");
  }
}

function wireLogout() {
  const btn = document.getElementById("logout-btn");
  if (!btn) return;
  btn.addEventListener("click", () => {
    clearToken();
    window.location.href = "/";
  });
}

function setLoading(button, loadingText, isLoading) {
  if (!button) return;
  if (!button.dataset.originalText) button.dataset.originalText = button.textContent;
  button.disabled = isLoading;
  button.textContent = isLoading ? loadingText : button.dataset.originalText;
}

async function initSignin() {
  const form = document.getElementById("signin-form");
  if (!form) return;
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const username = document.getElementById("username").value.trim();
    const password = document.getElementById("password").value.trim();
    const msg = document.getElementById("signin-msg");
    const btn = document.getElementById("signin-btn");
    msg.textContent = "";
    try {
      setLoading(btn, "Signing in...", true);
      const res = await fetch(`${API_BASE}/api/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password }),
      });
      if (!res.ok) throw new Error("Invalid username/password. Try admin/admin.");
      const data = await res.json();
      setToken(data.token);
      window.location.href = "/dashboard";
    } catch (err) {
      msg.textContent = err.message;
    } finally {
      setLoading(btn, "Signing in...", false);
    }
  });
}

async function initDashboard() {
  const churnEl = document.getElementById("kpi-churn-rate");
  const totalEl = document.getElementById("kpi-total");
  const fourEl = document.getElementById("kpi-4m");

  const [dashboardRes, benchmarkRes] = await Promise.all([
    fetch(`${API_BASE}/api/dashboard`),
    fetch(`${API_BASE}/api/model/benchmark`),
  ]);
  const d = await dashboardRes.json();
  const b = await benchmarkRes.json();

  if (totalEl) {
    const total = Object.values(d.churn_distribution || {}).reduce((a, v) => a + Number(v), 0);
    totalEl.textContent = total || "-";
  }
  if (churnEl) {
    const churnCount = (d.churn_distribution || {}).Yes || 0;
    const total = Object.values(d.churn_distribution || {}).reduce((a, v) => a + Number(v), 0);
    churnEl.textContent = total ? `${((churnCount / total) * 100).toFixed(2)}%` : "-";
  }
  if (fourEl) fourEl.textContent = "Upload CSV in Future Prediction";

  if (window.Plotly) {
    Plotly.newPlot("chart-churn", [
      {
        x: Object.keys(d.churn_distribution || {}),
        y: Object.values(d.churn_distribution || {}),
        type: "bar",
        marker: { color: ["#2563eb", "#ef4444"] },
      },
    ], { title: "Churn Distribution", margin: { t: 40, l: 40, r: 20, b: 40 } });

    const contract = d.contract_churn || [];
    Plotly.newPlot("chart-contract", [
      { x: contract.map((r) => r.Contract), y: contract.map((r) => r.No || 0), name: "No", type: "bar" },
      { x: contract.map((r) => r.Contract), y: contract.map((r) => r.Yes || 0), name: "Yes", type: "bar" },
    ], { barmode: "group", title: "Contract vs Churn", margin: { t: 40, l: 40, r: 20, b: 70 } });

    const bench = b.benchmark || {};
    const models = Object.keys(bench);
    const roc = models.map((m) => bench[m].roc_auc || 0);
    const f1 = models.map((m) => bench[m].f1 || 0);
    Plotly.newPlot("chart-benchmark", [
      { x: models, y: roc, name: "ROC-AUC", type: "bar" },
      { x: models, y: f1, name: "F1", type: "bar" },
    ], { barmode: "group", title: "Algorithm Comparison (quick)", margin: { t: 40, l: 40, r: 20, b: 70 } });
  }
}

const fields = [
  { key: "Latitude", label: "Latitude (optional)", control: "input", inputType: "number", valueType: "float", value: 0.0 },
  { key: "Longitude", label: "Longitude (optional)", control: "input", inputType: "number", valueType: "float", value: 0.0 },
  { key: "gender", label: "Gender", control: "select", valueType: "int", value: 1, options: [{ value: 0, label: "Female" }, { value: 1, label: "Male" }] },
  { key: "SeniorCitizen", label: "Senior Citizen", control: "select", valueType: "int", value: 0, options: [{ value: 0, label: "No" }, { value: 1, label: "Yes" }] },
  { key: "Partner", label: "Partner", control: "select", valueType: "int", value: 1, options: [{ value: 0, label: "No" }, { value: 1, label: "Yes" }] },
  { key: "Dependents", label: "Dependents", control: "select", valueType: "int", value: 0, options: [{ value: 0, label: "No" }, { value: 1, label: "Yes" }] },
  { key: "tenure", label: "Tenure (months)", control: "input", inputType: "number", valueType: "int", value: 12 },
  { key: "PhoneService", label: "Phone Service", control: "select", valueType: "int", value: 1, options: [{ value: 0, label: "No" }, { value: 1, label: "Yes" }] },
  { key: "MultipleLines", label: "Multiple Lines", control: "select", valueType: "string", value: "No", options: [{ value: "No", label: "No" }, { value: "Yes", label: "Yes" }, { value: "No phone service", label: "No phone service" }] },
  { key: "InternetService", label: "Internet Service", control: "select", valueType: "string", value: "Fiber optic", options: [{ value: "DSL", label: "DSL" }, { value: "Fiber optic", label: "Fiber optic" }, { value: "No", label: "No" }] },
  { key: "OnlineSecurity", label: "Online Security", control: "select", valueType: "string", value: "No", options: [{ value: "No", label: "No" }, { value: "Yes", label: "Yes" }, { value: "No internet service", label: "No internet service" }] },
  { key: "OnlineBackup", label: "Online Backup", control: "select", valueType: "string", value: "No", options: [{ value: "No", label: "No" }, { value: "Yes", label: "Yes" }, { value: "No internet service", label: "No internet service" }] },
  { key: "DeviceProtection", label: "Device Protection", control: "select", valueType: "string", value: "No", options: [{ value: "No", label: "No" }, { value: "Yes", label: "Yes" }, { value: "No internet service", label: "No internet service" }] },
  { key: "TechSupport", label: "Tech Support", control: "select", valueType: "string", value: "No", options: [{ value: "No", label: "No" }, { value: "Yes", label: "Yes" }, { value: "No internet service", label: "No internet service" }] },
  { key: "StreamingTV", label: "Streaming TV", control: "select", valueType: "string", value: "Yes", options: [{ value: "No", label: "No" }, { value: "Yes", label: "Yes" }, { value: "No internet service", label: "No internet service" }] },
  { key: "StreamingMovies", label: "Streaming Movies", control: "select", valueType: "string", value: "Yes", options: [{ value: "No", label: "No" }, { value: "Yes", label: "Yes" }, { value: "No internet service", label: "No internet service" }] },
  { key: "Contract", label: "Contract", control: "select", valueType: "string", value: "Month-to-month", options: [{ value: "Month-to-month", label: "Month-to-month" }, { value: "One year", label: "One year" }, { value: "Two year", label: "Two year" }] },
  { key: "PaperlessBilling", label: "Paperless Billing", control: "select", valueType: "int", value: 1, options: [{ value: 0, label: "No" }, { value: 1, label: "Yes" }] },
  { key: "PaymentMethod", label: "Payment Method", control: "select", valueType: "string", value: "Electronic check", options: [{ value: "Electronic check", label: "Electronic check" }, { value: "Mailed check", label: "Mailed check" }, { value: "Bank transfer (automatic)", label: "Bank transfer (automatic)" }, { value: "Credit card (automatic)", label: "Credit card (automatic)" }] },
  { key: "MonthlyCharges", label: "Monthly Charges", control: "input", inputType: "number", valueType: "float", value: 95.7 },
  { key: "TotalCharges", label: "Total Charges", control: "input", inputType: "number", valueType: "float", value: 1148.4 },
];

function createInput(field) {
  const fieldWrap = document.createElement("div");
  fieldWrap.className = "field";
  const label = document.createElement("label");
  label.className = "input-label";
  label.setAttribute("for", field.key);
  label.textContent = field.label;
  fieldWrap.appendChild(label);
  if (field.control === "select") {
    const select = document.createElement("select");
    select.id = field.key;
    field.options.forEach((opt) => {
      const option = document.createElement("option");
      option.value = String(opt.value);
      option.textContent = opt.label;
      if (opt.value === field.value) option.selected = true;
      select.appendChild(option);
    });
    fieldWrap.appendChild(select);
    return fieldWrap;
  }
  const input = document.createElement("input");
  input.id = field.key;
  input.type = field.inputType || "text";
  input.value = field.value;
  input.step = field.valueType === "float" ? "0.01" : "1";
  fieldWrap.appendChild(input);
  return fieldWrap;
}

function parseFieldValue(field, raw) {
  if (field.valueType === "int") return Number.parseInt(raw, 10);
  if (field.valueType === "float") return Number.parseFloat(raw);
  return raw;
}

function buildForm() {
  const form = document.getElementById("predict-form");
  if (!form) return;
  form.innerHTML = "";
  fields.forEach((field) => form.appendChild(createInput(field)));
}

function renderSingleForecastChart(forecast) {
  if (!window.Plotly) return;
  const months = forecast.map((f) => `+${f.month_ahead}m`);
  const probs = forecast.map((f) => (f.churn_probability || 0) * 100);
  Plotly.newPlot(
    "chart-forecast-single",
    [{ x: months, y: probs, type: "scatter", mode: "lines+markers", name: "Churn %" }],
    { title: "Future churn probability (next 4 months)", yaxis: { title: "%" }, margin: { t: 40, l: 40, r: 20, b: 40 } }
  );
}

async function initPrediction() {
  buildForm();
  const btn = document.getElementById("predict-btn");
  const result = document.getElementById("single-result");
  if (!btn || !result) return;

  btn.addEventListener("click", async () => {
    try {
      setLoading(btn, "Predicting...", true);
      const payload = {};
      fields.forEach((f) => {
        const raw = document.getElementById(f.key).value;
        payload[f.key] = parseFieldValue(f, raw);
      });
      const res = await fetch(`${API_BASE}/api/predict`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!res.ok) throw new Error("Prediction failed.");
      const data = await res.json();
      const riskCls = `risk-${data.risk_segment}`;
      result.innerHTML = `
        <strong>Prediction:</strong> ${data.prediction}<br/>
        <strong>Churn Probability:</strong> ${(data.churn_probability * 100).toFixed(2)}%<br/>
        <strong>Churn within 4 months:</strong> ${(data.churn_within_4_months_probability * 100).toFixed(2)}%<br/>
        <strong>Risk:</strong> <span class="pill ${riskCls}">${data.risk_segment}</span>
      `;
      renderSingleForecastChart(data.forecast_next_4_months || []);
    } catch (e) {
      result.innerHTML = `<strong>Error:</strong> ${e.message}`;
    } finally {
      setLoading(btn, "Predicting...", false);
    }
  });
}

async function initFuture() {
  const fileInput = document.getElementById("future-file");
  const btn = document.getElementById("future-btn");
  const reportBtn = document.getElementById("future-report-btn");
  const out = document.getElementById("future-result");

  async function score() {
    if (!fileInput.files.length) {
      out.innerHTML = "Please upload a CSV file.";
      return;
    }
    try {
      setLoading(btn, "Forecasting...", true);
      const formData = new FormData();
      formData.append("file", fileInput.files[0]);
      const res = await fetch(`${API_BASE}/api/predict/bulk`, { method: "POST", body: formData });
      if (!res.ok) throw new Error("Forecast failed.");
      const data = await res.json();
      const results = data.results || [];
      const expected4m = results.reduce((acc, r) => acc + (r.churn_within_4_months_probability || 0), 0);
      out.innerHTML = `<strong>Expected churn within next 4 months:</strong> ${expected4m.toFixed(2)} customers`;
      if (window.Plotly) {
        const monthAhead = [1, 2, 3, 4];
        const sums = monthAhead.map((m) =>
          results.reduce((acc, r) => {
            const f = (r.forecast_next_4_months || []).find((x) => x.month_ahead === m);
            return acc + (f ? f.churn_probability : 0);
          }, 0)
        );
        Plotly.newPlot(
          "chart-future",
          [{ x: monthAhead.map((m) => `+${m}m`), y: sums, type: "bar", name: "Expected churn customers" }],
          { title: "Future churn forecast (next 4 months)", margin: { t: 40, l: 40, r: 20, b: 40 } }
        );
      }
    } catch (e) {
      out.innerHTML = `<strong>Error:</strong> ${e.message}`;
    } finally {
      setLoading(btn, "Forecasting...", false);
    }
  }

  async function downloadReport() {
    if (!fileInput.files.length) {
      out.innerHTML = "Please upload a CSV file.";
      return;
    }
    try {
      setLoading(reportBtn, "Preparing...", true);
      const formData = new FormData();
      formData.append("file", fileInput.files[0]);
      const res = await fetch(`${API_BASE}/api/predict/bulk/report`, { method: "POST", body: formData });
      if (!res.ok) throw new Error("Report generation failed.");
      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "churn_scored_report.csv";
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch (e) {
      out.innerHTML = `<strong>Error:</strong> ${e.message}`;
    } finally {
      setLoading(reportBtn, "Preparing...", false);
    }
  }

  if (btn) btn.addEventListener("click", score);
  if (reportBtn) reportBtn.addEventListener("click", downloadReport);
}

async function initComparison() {
  const el = document.getElementById("comparison-chart");
  if (!el || !window.Plotly) return;
  const res = await fetch(`${API_BASE}/api/model/benchmark`);
  const payload = await res.json();
  const bench = payload.benchmark || {};
  const models = Object.keys(bench);
  const roc = models.map((m) => bench[m].roc_auc || 0);
  const pr = models.map((m) => bench[m].pr_auc || 0);
  const f1 = models.map((m) => bench[m].f1 || 0);
  Plotly.newPlot("comparison-chart", [
    { x: models, y: roc, name: "ROC-AUC", type: "bar" },
    { x: models, y: pr, name: "PR-AUC", type: "bar" },
    { x: models, y: f1, name: "F1", type: "bar" },
  ], { barmode: "group", title: "Algorithm comparison", margin: { t: 40, l: 40, r: 20, b: 80 } });
}

document.addEventListener("DOMContentLoaded", async () => {
  requireAuth();
  wireLogout();
  checkApiHealth();

  const page = document.body.dataset.page;
  if (page === "signin") await initSignin();
  if (page === "dashboard") await initDashboard();
  if (page === "prediction") await initPrediction();
  if (page === "future") await initFuture();
  if (page === "comparison") await initComparison();
});

