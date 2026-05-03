const API_BASE = window.location.origin;
const predictionHistory = [];
let lastBulkFile = null;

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
  form.innerHTML = "";
  fields.forEach((field) => form.appendChild(createInput(field)));
}

function setLoading(buttonId, loadingText, isLoading) {
  const button = document.getElementById(buttonId);
  if (!button.dataset.originalText) button.dataset.originalText = button.textContent;
  button.disabled = isLoading;
  button.textContent = isLoading ? loadingText : button.dataset.originalText;
}

function setApiStatus(ok, text) {
  const dot = document.getElementById("status-dot");
  const statusText = document.getElementById("api-status-text");
  dot.classList.remove("ok", "error");
  dot.classList.add(ok ? "ok" : "error");
  statusText.textContent = text;
}

async function checkApiHealth() {
  try {
    const res = await fetch(`${API_BASE}/health`);
    if (!res.ok) throw new Error("health failed");
    setApiStatus(true, "API Connected");
  } catch (error) {
    setApiStatus(false, "API Offline");
  }
}

async function predictSingle() {
  try {
    setLoading("predict-btn", "Predicting...", true);
    const payload = {};
    fields.forEach((f) => {
      const raw = document.getElementById(f.key).value;
      payload[f.key] = parseFieldValue(f, raw);
    });
    const res = await fetch(`${API_BASE}/predict`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error("Prediction request failed.");
    const data = await res.json();
    const riskCls = `risk-${data.risk_segment}`;
    const factors = data.key_factors
      .map((f) => `<li>${f.feature}: ${f.impact.toFixed(4)}</li>`)
      .join("");
    const recs = data.retention_recommendations.map((r) => `<li>${r}</li>`).join("");
    document.getElementById("single-result").innerHTML = `
      <strong>Prediction:</strong> ${data.prediction}<br/>
      <strong>Churn Probability:</strong> ${(data.churn_probability * 100).toFixed(2)}%<br/>
      <strong>Risk Segment:</strong> <span class="pill ${riskCls}">${data.risk_segment}</span>
      <h4>Why this customer may churn</h4>
      <ul>${factors}</ul>
      <h4>Retention recommendations</h4>
      <ul>${recs}</ul>
    `;
    renderSingleForecastChart(data.forecast_next_4_months || []);
    predictionHistory.unshift({
      prediction: data.prediction,
      probability: data.churn_probability,
      risk: data.risk_segment,
      recommendations: data.retention_recommendations.slice(0, 2),
    });
    renderInsights();
  } catch (error) {
    document.getElementById("single-result").innerHTML = `<strong>Error:</strong> ${error.message}`;
  } finally {
    setLoading("predict-btn", "Predicting...", false);
  }
}

async function predictBulk() {
  const fileInput = document.getElementById("bulk-file");
  if (!fileInput.files.length) {
    document.getElementById("bulk-result").innerHTML = "Please select a CSV file first.";
    return;
  }
  lastBulkFile = fileInput.files[0];
  try {
    setLoading("bulk-btn", "Processing...", true);
    const formData = new FormData();
    formData.append("file", fileInput.files[0]);
    const res = await fetch(`${API_BASE}/predict/bulk`, { method: "POST", body: formData });
    if (!res.ok) throw new Error("Bulk prediction failed.");
    const data = await res.json();
    const summary = data.results.reduce(
      (acc, cur) => {
        acc.total += 1;
        if (cur.prediction === "Churn") acc.churn += 1;
        return acc;
      },
      { total: 0, churn: 0 }
    );
    const rate = summary.total ? ((summary.churn / summary.total) * 100).toFixed(2) : "0.00";
    const expected4m = (data.results || []).reduce(
      (acc, r) => acc + (r.churn_within_4_months_probability || 0),
      0
    );
    document.getElementById("bulk-result").innerHTML = `
      <strong>Processed Records:</strong> ${summary.total}<br/>
      <strong>Predicted Churn:</strong> ${summary.churn}<br/>
      <strong>Churn Rate:</strong> ${rate}%<br/>
      <strong>Expected churn within next 4 months:</strong> ${expected4m.toFixed(2)} customers
    `;
    renderBulkTable(data.results || []);
    renderBulkForecastChart(data.results || []);
  } catch (error) {
    document.getElementById("bulk-result").innerHTML = `<strong>Error:</strong> ${error.message}`;
  } finally {
    setLoading("bulk-btn", "Processing...", false);
  }
}

function renderSingleForecastChart(forecast) {
  const months = forecast.map((f) => `+${f.month_ahead}m`);
  const probs = forecast.map((f) => (f.churn_probability || 0) * 100);
  Plotly.newPlot(
    "chart-forecast-single",
    [{ x: months, y: probs, type: "scatter", mode: "lines+markers", name: "Churn %" }],
    { title: "Future churn probability (next 4 months)", yaxis: { title: "%" }, margin: { t: 40, l: 40, r: 20, b: 40 } }
  );
}

function renderBulkForecastChart(results) {
  if (!results.length) return;
  const monthAhead = [1, 2, 3, 4];
  const sums = monthAhead.map((m) =>
    results.reduce((acc, r) => {
      const f = (r.forecast_next_4_months || []).find((x) => x.month_ahead === m);
      return acc + (f ? f.churn_probability : 0);
    }, 0)
  );
  Plotly.newPlot(
    "chart-forecast-bulk",
    [{ x: monthAhead.map((m) => `+${m}m`), y: sums, type: "bar", name: "Expected churn customers" }],
    { title: "Expected churn customers (next 4 months)", margin: { t: 40, l: 40, r: 20, b: 40 } }
  );
}

async function downloadBulkReport() {
  const fileInput = document.getElementById("bulk-file");
  const file = fileInput.files[0] || lastBulkFile;
  if (!file) {
    document.getElementById("bulk-result").innerHTML = "Please select a CSV file first.";
    return;
  }
  try {
    setLoading("bulk-report-btn", "Preparing...", true);
    const formData = new FormData();
    formData.append("file", file);
    const res = await fetch(`${API_BASE}/predict/bulk/report`, { method: "POST", body: formData });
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
  } catch (error) {
    document.getElementById("bulk-result").innerHTML = `<strong>Error:</strong> ${error.message}`;
  } finally {
    setLoading("bulk-report-btn", "Preparing...", false);
  }
}

function renderBulkTable(results) {
  const tableBody = document.getElementById("bulk-table-body");
  tableBody.innerHTML = "";
  results.slice(0, 50).forEach((item, idx) => {
    const row = document.createElement("tr");
    row.innerHTML = `
      <td>${idx + 1}</td>
      <td>${item.prediction}</td>
      <td>${(item.churn_probability * 100).toFixed(2)}%</td>
      <td><span class="pill risk-${item.risk_segment}">${item.risk_segment}</span></td>
    `;
    tableBody.appendChild(row);
  });
}

function renderInsights() {
  const insights = document.getElementById("recent-insights");
  const highRisk = predictionHistory.filter((p) => p.risk === "High").slice(0, 5);
  if (!highRisk.length) {
    insights.innerHTML = "<div class='insight-item'>No high-risk predictions yet. Run a prediction to populate insights.</div>";
    return;
  }
  insights.innerHTML = highRisk
    .map(
      (item, idx) => `
      <div class="insight-item">
        <strong>Case ${idx + 1}: ${item.prediction}</strong><br/>
        Probability: ${(item.probability * 100).toFixed(2)}%<br/>
        Recommended action: ${item.recommendations.join(" ")}
      </div>
    `
    )
    .join("");
}

function updateBenchmarkStats(benchmarkPayload) {
  const benchmark = benchmarkPayload.benchmark || {};
  const entries = Object.entries(benchmark);
  if (!entries.length) return;

  const byRoc = [...entries].sort((a, b) => (b[1].roc_auc || 0) - (a[1].roc_auc || 0))[0];
  const byF1 = [...entries].sort((a, b) => (b[1].f1 || 0) - (a[1].f1 || 0))[0];
  document.getElementById("model-name").textContent = benchmarkPayload.primary_model || "XGBoost";
  document.getElementById("top-roc").textContent = `${byRoc[0]} (${(byRoc[1].roc_auc || 0).toFixed(3)})`;
  document.getElementById("top-f1").textContent = `${byF1[0]} (${(byF1[1].f1 || 0).toFixed(3)})`;
}

async function loadDashboard() {
  try {
    const [dashboardRes, benchmarkRes] = await Promise.all([
      fetch(`${API_BASE}/dashboard`),
      fetch(`${API_BASE}/model/benchmark`),
    ]);
    if (!dashboardRes.ok || !benchmarkRes.ok) throw new Error("Unable to load dashboard data.");

    const d = await dashboardRes.json();
    const benchmarkPayload = await benchmarkRes.json();
    updateBenchmarkStats(benchmarkPayload);

    Plotly.newPlot("chart-churn", [
      {
        x: Object.keys(d.churn_distribution),
        y: Object.values(d.churn_distribution),
        type: "bar",
        marker: { color: ["#2563eb", "#ef4444"] },
      },
    ], { title: "Churn Distribution", margin: { t: 40, l: 40, r: 20, b: 40 } });

    const contract = d.contract_churn;
    Plotly.newPlot("chart-contract", [
      {
        x: contract.map((r) => r.Contract),
        y: contract.map((r) => r.No || 0),
        name: "No Churn",
        type: "bar",
      },
      {
        x: contract.map((r) => r.Contract),
        y: contract.map((r) => r.Yes || 0),
        name: "Churn",
        type: "bar",
      },
    ], { barmode: "group", title: "Contract Type vs Churn", margin: { t: 40, l: 40, r: 20, b: 40 } });

    Plotly.newPlot("chart-tenure", [
      {
        y: d.tenure_stats.map((s) => s["50%"]),
        x: d.tenure_stats.map((s) => s.Churn),
        type: "bar",
        marker: { color: ["#10b981", "#f97316"] },
      },
    ], { title: "Median Tenure by Churn Segment", margin: { t: 40, l: 40, r: 20, b: 40 } });

    const models = Object.keys(benchmarkPayload.benchmark || {});
    const roc = models.map((m) => benchmarkPayload.benchmark[m].roc_auc || 0);
    const pr = models.map((m) => benchmarkPayload.benchmark[m].pr_auc || 0);
    const f1 = models.map((m) => benchmarkPayload.benchmark[m].f1 || 0);
    Plotly.newPlot("chart-benchmark", [
      { x: models, y: roc, name: "ROC-AUC", type: "bar" },
      { x: models, y: pr, name: "PR-AUC", type: "bar" },
      { x: models, y: f1, name: "F1", type: "bar" },
    ], { barmode: "group", title: "Model Benchmark Comparison", margin: { t: 40, l: 40, r: 20, b: 70 } });
  } catch (error) {
    document.getElementById("single-result").innerHTML = `<strong>Dashboard error:</strong> ${error.message}`;
  }
}

document.getElementById("predict-btn").addEventListener("click", predictSingle);
document.getElementById("bulk-btn").addEventListener("click", predictBulk);
document.getElementById("bulk-report-btn").addEventListener("click", downloadBulkReport);

buildForm();
checkApiHealth();
loadDashboard();
renderInsights();
