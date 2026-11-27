const $ = (s) => document.querySelector(s);
const $$ = (s) => [...document.querySelectorAll(s)];
const state = {};
const fmt = (v, d = 1) =>
  v === null || v === undefined || Number.isNaN(Number(v))
    ? "—"
    : Number(v).toFixed(d);

$$(".nav-item").forEach((btn) =>
  btn.addEventListener("click", () => {
    $$(".nav-item").forEach((x) => x.classList.remove("active"));
    btn.classList.add("active");
    $$(".section").forEach((x) => x.classList.remove("active-section"));
    $("#" + btn.dataset.section).classList.add("active-section");
    const titles = {
      overview: "Experiment Overview",
      telemetry: "Live Telemetry",
      experiments: "Controlled Experiments",
      models: "Forecast Models",
      faults: "Fault Campaign",
      architecture: "System Architecture",
      evidence: "Evidence Inventory",
    };
    $("#pageTitle").textContent = titles[btn.dataset.section];
    setTimeout(() => drawAll(), 60);
  }),
);

async function get(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(url);
  return r.json();
}
function provenanceLabel(src) {
  if (
    src === "measured_cluster_run" ||
    src === "measured_forecast_evaluation" ||
    src === "measured_fault_campaign"
  )
    return "MEASURED EVIDENCE";
  if (src === "paper_reference_simulated") return "PAPER REFERENCE · SIMULATED";
  return "NOT RUN";
}

function setupCanvas(canvas) {
  const rect = canvas.getBoundingClientRect(),
    dpr = window.devicePixelRatio || 1;
  canvas.width = Math.max(300, rect.width * dpr);
  canvas.height = (parseInt(canvas.getAttribute("height")) || 250) * dpr;
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return {
    ctx,
    w: rect.width,
    h: parseInt(canvas.getAttribute("height")) || 250,
  };
}
function drawGrid(ctx, w, h, pad, yTicks = 4) {
  ctx.strokeStyle = "rgba(145,178,210,.10)";
  ctx.lineWidth = 1;
  ctx.font = "10px system-ui";
  ctx.fillStyle = "#698198";
  for (let i = 0; i <= yTicks; i++) {
    let y = pad.t + ((h - pad.t - pad.b) * i) / yTicks;
    ctx.beginPath();
    ctx.moveTo(pad.l, y);
    ctx.lineTo(w - pad.r, y);
    ctx.stroke();
  }
}
function lineChart(id, series, opts = {}) {
  const c = $("#" + id);
  if (!c) return;
  const { ctx, w, h } = setupCanvas(c);
  ctx.clearRect(0, 0, w, h);
  const pad = { l: 42, r: 18, t: 18, b: 30 };
  drawGrid(ctx, w, h, pad);
  const all = series.flatMap((s) => s.data.filter((v) => Number.isFinite(v)));
  if (!all.length) return;
  let min = opts.min ?? Math.min(...all),
    max = opts.max ?? Math.max(...all);
  if (max === min) max = min + 1;
  const span = max - min;
  const n = Math.max(...series.map((s) => s.data.length));
  const x = (i) => pad.l + (w - pad.l - pad.r) * (n <= 1 ? 0 : i / (n - 1));
  const y = (v) => pad.t + (h - pad.t - pad.b) * (1 - (v - min) / span);
  ctx.fillStyle = "#6f879e";
  ctx.font = "9px system-ui";
  ctx.textAlign = "right";
  for (let i = 0; i <= 4; i++) {
    let val = max - (span * i) / 4;
    ctx.fillText(
      opts.formatY ? opts.formatY(val) : val.toFixed(1),
      pad.l - 7,
      pad.t + ((h - pad.t - pad.b) * i) / 4 + 3,
    );
  }
  series.forEach((s, si) => {
    ctx.strokeStyle = s.color;
    ctx.lineWidth = s.width || 2;
    ctx.beginPath();
    s.data.forEach((v, i) => {
      if (!Number.isFinite(v)) return;
      const xx = x(i),
        yy = y(v);
      if (i === 0) ctx.moveTo(xx, yy);
      else ctx.lineTo(xx, yy);
    });
    ctx.stroke();
    if (s.fill) {
      ctx.lineTo(x(s.data.length - 1), h - pad.b);
      ctx.lineTo(x(0), h - pad.b);
      ctx.closePath();
      ctx.fillStyle = s.fill;
      ctx.fill();
    }
  });
  if (opts.threshold !== undefined) {
    const yy = y(opts.threshold);
    ctx.setLineDash([5, 5]);
    ctx.strokeStyle = "#ffcc66";
    ctx.beginPath();
    ctx.moveTo(pad.l, yy);
    ctx.lineTo(w - pad.r, yy);
    ctx.stroke();
    ctx.setLineDash([]);
  }
  if (opts.labels) {
    ctx.fillStyle = "#607991";
    ctx.textAlign = "center";
    const step = Math.max(1, Math.ceil(opts.labels.length / 6));
    opts.labels.forEach((lab, i) => {
      if (i % step === 0) ctx.fillText(lab, x(i), h - 8);
    });
  }
}
function groupedBars(id, rows) {
  const c = $("#" + id);
  if (!c) return;
  const { ctx, w, h } = setupCanvas(c);
  ctx.clearRect(0, 0, w, h);
  const pad = { l: 42, r: 16, t: 20, b: 52 };
  drawGrid(ctx, w, h, pad);
  const max = 100,
    min = 70;
  const y = (v) => pad.t + (h - pad.t - pad.b) * (1 - (v - min) / (max - min));
  const groupW = (w - pad.l - pad.r) / Math.max(rows.length, 1);
  const bw = Math.min(28, groupW * 0.28);
  ctx.font = "9px system-ui";
  rows.forEach((r, i) => {
    let cx = pad.l + groupW * i + groupW / 2;
    [
      [r.hpa, "#ff7085", -bw * 0.65],
      [r.predictive, "#45d7ff", bw * 0.65],
    ].forEach(([v, col, off]) => {
      const yy = y(v);
      ctx.fillStyle = col;
      ctx.fillRect(cx + off - bw / 2, yy, bw, h - pad.b - yy);
      ctx.fillStyle = "#bdd0df";
      ctx.textAlign = "center";
      ctx.fillText(fmt(v, 1), cx + off, yy - 6);
    });
    ctx.fillStyle = "#6f879e";
    ctx.save();
    ctx.translate(cx, h - 21);
    ctx.rotate(-0.25);
    ctx.textAlign = "center";
    ctx.fillText(r.profile, 0, 0);
    ctx.restore();
  });
  ctx.fillStyle = "#698198";
  ctx.textAlign = "right";
  for (let v = 70; v <= 100; v += 10)
    ctx.fillText(v + "%", pad.l - 7, y(v) + 3);
}
function scatter(id, rows) {
  const c = $("#" + id);
  if (!c) return;
  const { ctx, w, h } = setupCanvas(c);
  ctx.clearRect(0, 0, w, h);
  const pad = { l: 48, r: 30, t: 20, b: 35 };
  drawGrid(ctx, w, h, pad);
  const maxX = Math.max(
      20,
      ...rows.map((r) => Number(r.cost_reduction_percent || 0)),
    ),
    maxY = Math.max(
      25,
      ...rows.map((r) => Number(r.overprovision_reduction_percent || 0)),
    );
  const x = (v) => pad.l + ((w - pad.l - pad.r) * v) / maxX,
    y = (v) => pad.t + (h - pad.t - pad.b) * (1 - v / maxY);
  rows.forEach((r, i) => {
    const xx = x(Number(r.cost_reduction_percent || 0)),
      yy = y(Number(r.overprovision_reduction_percent || 0)),
      acc = Number(r.forecast_accuracy_percent || 70);
    ctx.fillStyle = ["#8ba2b7", "#ffcc66", "#45d7ff", "#9f7aea"][i % 4];
    ctx.beginPath();
    ctx.arc(xx, yy, Math.max(5, (acc - 70) / 4), 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "#b9cddd";
    ctx.font = "9px system-ui";
    ctx.textAlign = "left";
    ctx.fillText(r.model.replace("-based predictive", ""), xx + 10, yy - 3);
    if (r.forecast_accuracy_percent)
      ctx.fillText(fmt(r.forecast_accuracy_percent, 1) + "%", xx + 10, yy + 9);
  });
  ctx.fillStyle = "#6f879e";
  ctx.fillText("Cost reduction →", w - 105, h - 8);
  ctx.save();
  ctx.translate(11, 95);
  ctx.rotate(-Math.PI / 2);
  ctx.fillText("Over-provision reduction →", 0, 0);
  ctx.restore();
}

async function load() {
  const [overview, slo, models, ts, experiments, faults, evidence, cluster] =
    await Promise.all(
      [
        "/api/overview",
        "/api/slo",
        "/api/models",
        "/api/timeseries",
        "/api/experiments",
        "/api/faults",
        "/api/evidence",
        "/api/cluster",
      ].map(get),
    );
  Object.assign(state, {
    overview,
    slo,
    models,
    ts,
    experiments,
    faults,
    evidence,
    cluster,
  });
  const src = overview.source;
  $("#sourceBadge").textContent = provenanceLabel(src);
  $("#heroSource").textContent = provenanceLabel(src).toLowerCase();
  if (src === "paper_reference_simulated") {
    $("#heroMetric").textContent = fmt(
      overview.headline.sudden_burst_slo_uplift_pp,
      1,
    );
    $("#metricSlo").textContent =
      fmt(overview.headline.sudden_burst_slo_uplift_pp, 1) + " pp";
    $("#metricOver").textContent =
      fmt(overview.headline.max_overprovision_reduction_percent, 1) + "%";
    $("#metricCost").textContent =
      fmt(overview.headline.max_cost_reduction_percent, 1) + "%";
    $("#metricForecast").textContent =
      fmt(overview.headline.max_forecast_accuracy_percent, 1) + "%";
    $("#provenanceBox").innerHTML =
      "<strong>Paper-reference preview</strong><br>The visible headline numbers reproduce the paper’s explicitly simulated/literature-calibrated values. They are not presented as measured cluster evidence.";
  } else {
    $("#heroMetric").textContent = fmt(
      overview.headline.slo_adherence_percent,
      1,
    );
    $("#metricSlo").textContent =
      fmt(overview.headline.slo_adherence_percent, 1) + "%";
    $("#metricSloSub").textContent = "latest measured SLO adherence";
    $("#metricOver").textContent = "measured";
    $("#metricCost").textContent = fmt(
      overview.headline.cost_per_transaction,
      6,
    );
    $("#metricForecast").textContent = "see models";
    $("#provenanceBox").innerHTML =
      "<strong>Measured cluster evidence</strong><br>Dashboard values are being read from raw/processed artifacts produced by the experiment runner.";
  }
  $("#runCount").textContent = overview.measured_run_count || 0;
  const done = (faults.scenarios || []).filter(
    (x) => x.status === "PASS" || x.status === "HOLD" || x.status === "FAIL",
  ).length;
  $("#faultCount").textContent = `${done} / 5`;
  $("#recoveryRate").textContent =
    faults.successful_recovery_rate_percent == null
      ? "—"
      : fmt(faults.successful_recovery_rate_percent, 1) + "%";
  const chip = $("#clusterChip");
  if (cluster.available) {
    chip.querySelector(".pulse").classList.add("online");
    chip.querySelector("span:last-child").textContent =
      `${cluster.context} · ${cluster.pod_count} pods`;
  } else
    chip.querySelector("span:last-child").textContent =
      "Cluster Online /  Detected";
  $("#telemetrySource").textContent = provenanceLabel(ts.source);
  renderTables();
  renderFaults();
  renderModels();
  drawAll();
}
function renderTables() {
  const rows = state.experiments.rows || [],
    tb = $("#experimentRows");
  tb.innerHTML = "";
  $("#experimentEmpty").style.display = rows.length ? "none" : "block";
  rows
    .slice()
    .reverse()
    .forEach((r) => {
      tb.insertAdjacentHTML(
        "beforeend",
        `<tr><td>${r.trial_id || "—"}</td><td>${r.profile || "—"}</td><td><span class="tag">${r.mode || "—"}</span></td><td>${fmt(r.slo_adherence_percent, 1)}%</td><td>${fmt(r.latency_p95_seconds, 3)}s</td><td>${fmt(r.service_error_rate_percent, 2)}%</td><td>${fmt(r.replica_hours, 4)}</td><td>${fmt(r.cost_per_successful_transaction, 7)}</td><td>${fmt(r.forecast_mape_percent, 1)}%</td></tr>`,
      );
    });
  const e = $("#evidenceRows");
  e.innerHTML = "";
  (state.evidence.files || [])
    .slice()
    .reverse()
    .forEach((f) =>
      e.insertAdjacentHTML(
        "beforeend",
        `<tr><td><code>${f.path}</code></td><td><span class="tag">${f.kind}</span></td><td>${(f.bytes / 1024).toFixed(1)} KB</td></tr>`,
      ),
    );
}
function renderFaults() {
  const g = $("#faultGrid");
  g.innerHTML = "";
  (state.faults.scenarios || []).forEach((f) => {
    const cls = String(f.status || "NOT RUN").replace(" ", "-");
    let obs =
      typeof f.observation === "string"
        ? f.observation
        : JSON.stringify(f.observation || {});
    g.insertAdjacentHTML(
      "beforeend",
      `<article class="fault-card"><div class="fault-top"><span class="fault-id">${f.id}</span><span class="status ${cls}">${f.status}</span></div><h3>${f.title}</h3><p>${obs.slice(0, 180)}</p><div class="fault-meta">Recovery: ${f.recovery_seconds == null ? "—" : fmt(f.recovery_seconds, 1) + " s"}</div></article>`,
    );
  });
}
function renderModels() {
  const rows = state.models.rows || [],
    cards = $("#modelCards"),
    tb = $("#modelRows");
  cards.innerHTML = "";
  tb.innerHTML = "";
  rows
    .filter((r) => /Prophet|LSTM|ARIMA/i.test(r.model || ""))
    .slice(-3)
    .forEach((r, i) => {
      let val =
        r.forecast_accuracy_percent != null
          ? fmt(r.forecast_accuracy_percent, 1) + "%"
          : r.MAPE_percent != null
            ? fmt(r.MAPE_percent, 1) + "% MAPE"
            : "—";
      cards.insertAdjacentHTML(
        "beforeend",
        `<article class="metric-card"><div class="metric-icon ${["amber", "cyan", "violet"][i % 3]}">ML</div><p class="model-card-title">${r.model}</p><strong>${val}</strong><small>${provenanceLabel(state.models.source)}</small></article>`,
      );
    });
  rows.forEach((r) =>
    tb.insertAdjacentHTML(
      "beforeend",
      `<tr><td>${r.model || "—"}</td><td>${r.cost_reduction_percent == null ? "—" : fmt(r.cost_reduction_percent, 1) + "%"}</td><td>${r.overprovision_reduction_percent == null ? "—" : fmt(r.overprovision_reduction_percent, 1) + "%"}</td><td>${r.forecast_accuracy_percent != null ? fmt(r.forecast_accuracy_percent, 1) + "%" : r.MAPE_percent != null ? fmt(r.MAPE_percent, 2) + "% MAPE" : "—"}</td><td>${provenanceLabel(state.models.source)}</td></tr>`,
    ),
  );
}
function drawAll() {
  if (!state.slo) return;
  groupedBars("sloChart", state.slo.rows || []);
  scatter("tradeoffChart", state.models.rows || []);
  const rows = state.ts.rows || [];
  if (!rows.length) return;
  if (state.ts.source === "paper_reference_simulated") {
    const labels = rows.map((r) => r.minute + "m");
    lineChart(
      "requestChart",
      [
        { data: rows.map((r) => +r.request_rate), color: "#b9cddd" },
        { data: rows.map((r) => +r.forecast_rate), color: "#45d7ff" },
      ],
      { labels },
    );
    lineChart(
      "replicaChart",
      [
        { data: rows.map((r) => +r.hpa_replicas), color: "#ff7085" },
        { data: rows.map((r) => +r.predictive_replicas), color: "#45d7ff" },
      ],
      { labels, min: 0, max: 11 },
    );
    lineChart(
      "latencyChart",
      [
        { data: rows.map((r) => +r.hpa_p95_seconds), color: "#ff7085" },
        { data: rows.map((r) => +r.predictive_p95_seconds), color: "#45d7ff" },
      ],
      { labels, threshold: 0.5, formatY: (v) => v.toFixed(2) + "s" },
    );
  } else {
    const labels = rows.map((r, i) => {
      if (r.timestamp) {
        const d = new Date(r.timestamp);
        return d.toLocaleTimeString([], {
          hour: "2-digit",
          minute: "2-digit",
          second: "2-digit",
        });
      }
      return String(i);
    });
    lineChart(
      "requestChart",
      [
        { data: rows.map((r) => +r.request_rate || 0), color: "#b9cddd" },
        { data: rows.map((r) => +r.forecast_rate || 0), color: "#45d7ff" },
      ],
      { labels },
    );
    lineChart(
      "replicaChart",
      [{ data: rows.map((r) => +r.replicas || 0), color: "#45d7ff" }],
      { labels, min: 0, max: 11 },
    );
    lineChart(
      "latencyChart",
      [{ data: rows.map((r) => +r.latency_p95 || 0), color: "#45d7ff" }],
      { labels, threshold: 0.5, formatY: (v) => v.toFixed(2) + "s" },
    );
  }
}
window.addEventListener("resize", () => {
  clearTimeout(window.__rt);
  window.__rt = setTimeout(drawAll, 100);
});
load().catch((err) => {
  console.error(err);
  $("#sourceBadge").textContent = "Dashboard API unavailable";
});
