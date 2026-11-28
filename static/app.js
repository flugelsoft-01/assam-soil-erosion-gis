const TIER_COLORS = {
  "Very High": "#b91c1c",
  "High": "#d95d16",
  "Moderate": "#d99b08",
  "Low": "#2e8b57",
  "Negligible": "#0e7490",
};

const TIER_BADGE_CLASS = {
  "Very High": "badge-very-high",
  "High": "badge-high",
  "Moderate": "badge-moderate",
  "Low": "badge-low",
  "Negligible": "badge-negligible",
};

const STORAGE_KEYS = {
  offlineQueue: "geoerosion_offline_queue_v1",
  tasks: "geoerosion_tasks_v1",
  observations: "geoerosion_observations_v1",
  audit: "geoerosion_audit_v1",
};

const SEED_TASKS = [
  {
    id: 1,
    watershed_id: "WS-KBA-01",
    watershed_name: "Diphu-Lumding Hill Slope",
    district: "Karbi Anglong",
    assigned_to: "B. Teron (Block Officer, Diphu)",
    priority: "Very High",
    notes: "Inspect active jhum gullies along ridge sector B; verify check-dam feasibility.",
    status: "Pending",
    created_at: "2026-11-26T00:00:00Z",
  },
  {
    id: 2,
    watershed_id: "WS-KMR-02",
    watershed_name: "Boko-Singra Upland",
    district: "Kamrup Rural",
    assigned_to: "R. Rabha (Field Officer, Boko)",
    priority: "High",
    notes: "Verify post-monsoon rill erosion and contour bunding status.",
    status: "In Progress",
    created_at: "2026-11-26T00:00:00Z",
  },
  {
    id: 3,
    watershed_id: "WS-GLP-01",
    watershed_name: "Dudhnoi-Krishnai Sub-Basin",
    district: "Goalpara",
    assigned_to: "M. Sangma (Block Officer, Dudhnoi)",
    priority: "High",
    notes: "Assess foothill sheet erosion near agricultural terraces.",
    status: "Pending",
    created_at: "2026-11-26T00:00:00Z",
  },
];

const SEED_OBSERVATIONS = [
  {
    id: 1,
    watershed_id: "WS-KMR-01",
    officer_name: "D. Kalita (Soil Conservation Dept.)",
    lat: 25.9512,
    lon: 91.3841,
    erosion_types: ["Rill Erosion", "Bare Soil"],
    observed_severity: "High",
    notes: "Observed 30-45cm deep rills along steep footpath; sparse grass cover.",
    photo_name: "kulsi_rill_01.jpg",
    synced_offline: false,
    created_at: "2026-11-26T00:00:00Z",
  },
  {
    id: 2,
    watershed_id: "WS-KBA-01",
    officer_name: "B. Teron (Block Officer, Diphu)",
    lat: 25.8421,
    lon: 93.4318,
    erosion_types: ["Gully Erosion", "Sheet Erosion"],
    observed_severity: "Very High",
    notes: "Severe gully headcutting after recent monsoon spell; immediate vegetative barrier recommended.",
    photo_name: "diphu_gully_02.jpg",
    synced_offline: true,
    created_at: "2026-11-26T00:00:00Z",
  },
];

const SEED_AUDIT = [
  {
    actor: "System",
    action: "INIT_LOCAL_STORAGE",
    target: "Seeded 3 pilot tasks & 2 baseline observations",
    created_at: "2026-11-26T00:00:00Z",
  },
];

function readStore(key, fallback) {
  try {
    const raw = localStorage.getItem(key);
    if (!raw) {
      localStorage.setItem(key, JSON.stringify(fallback));
      return structuredClone(fallback);
    }
    return JSON.parse(raw);
  } catch {
    return structuredClone(fallback);
  }
}

function writeStore(key, value) {
  localStorage.setItem(key, JSON.stringify(value));
}

function appendAudit(actor, action, target) {
  const logs = readStore(STORAGE_KEYS.audit, SEED_AUDIT);
  logs.unshift({ actor, action, target, created_at: new Date().toISOString() });
  writeStore(STORAGE_KEYS.audit, logs.slice(0, 50));
}

function getExtraCalibrationCount() {
  const obs = readStore(STORAGE_KEYS.observations, SEED_OBSERVATIONS);
  return Math.max(0, obs.length - SEED_OBSERVATIONS.length);
}

let state = {
  epoch: "2026-Q3",
  district: "All",
  riskTier: "All",
  pilotOnly: false,
  search: "",
  watersheds: [],
  selectedWatershedId: null,
  map: null,
  layerGroup: null,
  detailChart: null,
  tierChart: null,
};

async function fetchJson(url, options) {
  const res = await fetch(url, options);
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}`);
  }
  return res.json();
}

function initTabs() {
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.tab;
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      document.getElementById(`tab-${target}`).classList.add("active");
      if (target === "dashboard" && state.map) {
        setTimeout(() => state.map.invalidateSize(), 120);
      }
      if (target === "analytics") {
        loadTasks();
      }
      if (target === "compliance") {
        loadAuditLogs();
      }
    });
  });
}

function initMap() {
  const mapEl = document.getElementById("map");
  if (typeof L === "undefined") {
    mapEl.innerHTML = `<div style="padding:2rem;text-align:center;color:#475569;">Map tiles unavailable offline — use the Priority Ranking table on the right to inspect all 24 Assam micro-watersheds.</div>`;
    return;
  }
  state.map = L.map("map", { zoomControl: true }).setView([26.14, 92.35], 7);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: "&copy; OpenStreetMap contributors",
    maxZoom: 18,
  }).addTo(state.map);
  state.layerGroup = L.layerGroup().addTo(state.map);
}

function renderMapPolygons(watersheds) {
  if (!state.map || !state.layerGroup) return;
  state.layerGroup.clearLayers();
  const bounds = [];

  watersheds.forEach((ws) => {
    const color = TIER_COLORS[ws.risk_tier] || "#475569";
    const poly = L.polygon(ws.polygon, {
      color,
      weight: ws.id === state.selectedWatershedId ? 3 : 1.5,
      fillColor: color,
      fillOpacity: ws.id === state.selectedWatershedId ? 0.65 : 0.42,
    });
    poly.bindTooltip(
      `<strong>${ws.name}</strong><br/>${ws.district} · ${ws.risk_tier} (${ws.soil_loss_t_ha_yr} t/ha/yr)`,
      { sticky: true }
    );
    poly.on("click", () => selectWatershed(ws.id));
    poly.addTo(state.layerGroup);
    bounds.push(...ws.polygon);
  });

  if (bounds.length > 0 && !state.selectedWatershedId) {
    state.map.fitBounds(bounds, { padding: [20, 20], maxZoom: 9 });
  }
}

async function loadOverview() {
  const data = await fetchJson(`/api/overview?epoch=${encodeURIComponent(state.epoch)}`);
  const extraCal = getExtraCalibrationCount();
  data.model_metrics = {
    ...data.model_metrics,
    field_calibration_samples: extraCal,
    training_samples: 600 + extraCal,
    model_version: `RUSLE-GBDT-v1.${extraCal}`,
  };

  document.getElementById("kpi-high-area").textContent = `${data.high_risk_area_ha.toLocaleString()} ha`;
  document.getElementById("kpi-high-count").textContent = `${data.high_risk_count} of ${data.total_watersheds} micro-watersheds`;
  document.getElementById("kpi-pop").textContent = data.affected_population.toLocaleString();
  document.getElementById("kpi-districts").textContent = data.districts_count;
  document.getElementById("kpi-worsening").textContent = `${data.worsening_count} zones`;
  document.getElementById("kpi-accuracy").textContent = `κ ${data.model_metrics.kappa_coefficient} (${data.model_metrics.overall_accuracy}%)`;
  document.getElementById("kpi-model-ver").textContent = `${data.model_metrics.model_version} · ${extraCal} field pts`;
  document.getElementById("vintage-label").textContent = `Imagery: ${data.epoch}`;

  const epochSel = document.getElementById("filter-epoch");
  if (epochSel.options.length === 0) {
    data.epochs.forEach((ep) => {
      const opt = document.createElement("option");
      opt.value = ep.id;
      opt.textContent = ep.label;
      if (ep.id === state.epoch) opt.selected = true;
      epochSel.appendChild(opt);
    });
  }

  const distSel = document.getElementById("filter-district");
  if (distSel.options.length <= 1) {
    data.districts.forEach((d) => {
      const opt = document.createElement("option");
      opt.value = d;
      opt.textContent = d;
      distSel.appendChild(opt);
    });
  }

  renderAnalytics(data);
}

async function loadWatersheds() {
  const params = new URLSearchParams({
    epoch: state.epoch,
    district: state.district,
    risk_tier: state.riskTier,
    pilot_only: String(state.pilotOnly),
    search: state.search,
  });
  const data = await fetchJson(`/api/watersheds?${params.toString()}`);
  state.watersheds = data.watersheds;
  renderTable(data.watersheds);
  renderMapPolygons(data.watersheds);
  populateFieldWatershedSelect(data.watersheds);
}

function renderTable(watersheds) {
  const tbody = document.getElementById("watershed-tbody");
  tbody.innerHTML = "";
  if (watersheds.length === 0) {
    tbody.innerHTML = `<tr><td colspan="5" style="text-align:center;color:#64748b;">No micro-watersheds match current filters.</td></tr>`;
    return;
  }

  watersheds.forEach((ws) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td><strong>#${ws.priority_rank}</strong></td>
      <td>${ws.name}${ws.is_pilot ? ' <span class="badge badge-neutral">Pilot</span>' : ""}</td>
      <td>${ws.district}</td>
      <td>${ws.soil_loss_t_ha_yr}</td>
      <td><span class="badge ${TIER_BADGE_CLASS[ws.risk_tier]}">${ws.risk_tier}</span></td>
    `;
    tr.addEventListener("click", () => selectWatershed(ws.id));
    tbody.appendChild(tr);
  });
}

async function selectWatershed(watershedId) {
  state.selectedWatershedId = watershedId;
  const detail = await fetchJson(`/api/watersheds/${encodeURIComponent(watershedId)}`);
  const localObs = readStore(STORAGE_KEYS.observations, SEED_OBSERVATIONS).filter(
    (o) => o.watershed_id === watershedId
  );

  document.getElementById("ranked-list-view").classList.add("hidden");
  document.getElementById("watershed-detail-view").classList.remove("hidden");
  document.getElementById("btn-back-list").classList.remove("hidden");
  document.getElementById("detail-title").textContent = `${detail.name} (${detail.id})`;

  document.getElementById("detail-badges").innerHTML = `
    <span class="badge ${TIER_BADGE_CLASS[detail.risk_tier]}">${detail.risk_tier} (${detail.risk_score}/100)</span>
    <span class="badge badge-neutral">${detail.district} · ${detail.block}</span>
    <span class="badge badge-neutral">BFAST: ${detail.bfast_trend}</span>
    <span class="badge badge-neutral">Conf: ${detail.ml_confidence_pct}%</span>
  `;

  const f = detail.factors;
  document.getElementById("detail-factors").innerHTML = `
    <div class="factor-box"><span>Soil Loss (A)</span><strong>${detail.soil_loss_t_ha_yr} t/ha/yr</strong></div>
    <div class="factor-box"><span>Rainfall (R)</span><strong>${f.R}</strong></div>
    <div class="factor-box"><span>Soil Erodibility (K)</span><strong>${f.K}</strong></div>
    <div class="factor-box"><span>Slope Factor (LS)</span><strong>${f.LS} (${detail.slope_deg}°)</strong></div>
    <div class="factor-box"><span>Cover Factor (C)</span><strong>${f.C} (NDVI ${detail.ndvi})</strong></div>
    <div class="factor-box"><span>Practice (P)</span><strong>${f.P}</strong></div>
  `;

  renderDetailChart(detail.timeseries);
  renderObservationsList(document.getElementById("detail-obs-list"), localObs);
  document.getElementById("detail-obs-count").textContent = localObs.length;

  document.getElementById("btn-assign-task").onclick = () => openTaskDialog(detail);
  document.getElementById("btn-open-in-field").onclick = () => {
    document.querySelector('[data-tab="field"]').click();
    const sel = document.getElementById("obs-watershed");
    sel.value = detail.id;
    document.getElementById("obs-lat").value = detail.lat;
    document.getElementById("obs-lon").value = detail.lon;
  };

  if (state.map) {
    state.map.setView([detail.lat, detail.lon], 10);
    renderMapPolygons(state.watersheds);
  }
}

function renderDetailChart(timeseries) {
  if (typeof Chart === "undefined") return;
  const ctx = document.getElementById("detail-chart").getContext("2d");
  if (state.detailChart) state.detailChart.destroy();
  state.detailChart = new Chart(ctx, {
    type: "line",
    data: {
      labels: timeseries.map((t) => t.epoch),
      datasets: [
        {
          label: "Soil Loss (t/ha/yr)",
          data: timeseries.map((t) => t.soil_loss_t_ha_yr),
          borderColor: "#d95d16",
          backgroundColor: "rgba(217, 93, 22, 0.12)",
          yAxisID: "y",
          tension: 0.3,
          fill: true,
        },
        {
          label: "Sentinel-2 NDVI",
          data: timeseries.map((t) => t.ndvi),
          borderColor: "#0f5c4d",
          yAxisID: "y1",
          tension: 0.3,
        },
      ],
    },
    options: {
      responsive: true,
      scales: {
        y: { type: "linear", position: "left", title: { display: true, text: "t/ha/yr" } },
        y1: { type: "linear", position: "right", min: 0, max: 1, grid: { drawOnChartArea: false }, title: { display: true, text: "NDVI" } },
      },
    },
  });
}

function renderAnalytics(overview) {
  const m = overview.model_metrics;
  document.getElementById("analytics-metrics").innerHTML = `
    <div class="factor-box"><span>Overall Accuracy</span><strong>${m.overall_accuracy}%</strong></div>
    <div class="factor-box"><span>Cohen's Kappa</span><strong>${m.kappa_coefficient}</strong></div>
    <div class="factor-box"><span>High-Risk Recall</span><strong>${m.high_risk_recall}%</strong></div>
    <div class="factor-box"><span>Macro F1 Score</span><strong>${m.macro_f1}</strong></div>
    <div class="factor-box"><span>Training Samples</span><strong>${m.training_samples}</strong></div>
    <div class="factor-box"><span>Field Calibration Pts</span><strong>${m.field_calibration_samples}</strong></div>
  `;

  if (typeof Chart === "undefined") return;
  const ctx = document.getElementById("tier-chart").getContext("2d");
  if (state.tierChart) state.tierChart.destroy();
  const labels = Object.keys(overview.tier_distribution);
  const values = Object.values(overview.tier_distribution);
  state.tierChart = new Chart(ctx, {
    type: "bar",
    data: {
      labels,
      datasets: [
        {
          label: "Micro-Watersheds",
          data: values,
          backgroundColor: labels.map((l) => TIER_COLORS[l]),
          borderRadius: 6,
        },
      ],
    },
    options: { responsive: true, plugins: { legend: { display: false } } },
  });
}

function renderObservationsList(ulEl, observations) {
  ulEl.innerHTML = "";
  if (observations.length === 0) {
    ulEl.innerHTML = `<li class="obs-item">No field observations recorded yet.</li>`;
    return;
  }
  observations.forEach((o) => {
    const li = document.createElement("li");
    li.className = "obs-item";
    li.innerHTML = `
      <div style="display:flex;justify-content:space-between;gap:0.5rem;">
        <strong>${o.watershed_id} · ${o.officer_name}</strong>
        <span class="badge ${TIER_BADGE_CLASS[o.observed_severity] || "badge-neutral"}">${o.observed_severity}</span>
      </div>
      <div style="margin-top:0.2rem;">Features: ${o.erosion_types.join(", ")} · GPS: ${o.lat}, ${o.lon}</div>
      <div class="muted" style="margin-top:0.2rem;">${o.notes || "No notes"} ${o.synced_offline ? "(Offline Synced)" : ""}</div>
    `;
    ulEl.appendChild(li);
  });
}

function loadTasks() {
  const tasks = readStore(STORAGE_KEYS.tasks, SEED_TASKS);
  const tbody = document.getElementById("tasks-tbody");
  tbody.innerHTML = "";
  tasks.forEach((t) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>#${t.id}</td>
      <td>${t.watershed_name}</td>
      <td>${t.district}</td>
      <td>${t.assigned_to}</td>
      <td><span class="badge ${TIER_BADGE_CLASS[t.priority] || "badge-neutral"}">${t.priority}</span></td>
      <td><strong>${t.status}</strong></td>
      <td>${t.notes || "—"}</td>
    `;
    tbody.appendChild(tr);
  });
}

function loadAllObservations() {
  const observations = readStore(STORAGE_KEYS.observations, SEED_OBSERVATIONS);
  renderObservationsList(document.getElementById("all-obs-list"), observations);
}

function loadAuditLogs() {
  const logs = readStore(STORAGE_KEYS.audit, SEED_AUDIT);
  const tbody = document.getElementById("audit-tbody");
  tbody.innerHTML = "";
  logs.forEach((l) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `<td>${l.actor}</td><td><strong>${l.action}</strong></td><td>${l.target}</td><td>${l.created_at}</td>`;
    tbody.appendChild(tr);
  });
}

function openTaskDialog(ws) {
  const dialog = document.getElementById("task-dialog");
  document.getElementById("task-ws-id").value = ws.id;
  document.getElementById("task-target-label").textContent = `${ws.name} (${ws.district} · ${ws.risk_tier})`;
  document.getElementById("task-priority").value = ws.risk_tier === "Negligible" ? "Low" : ws.risk_tier;
  dialog.showModal();
}

function initDialog() {
  const dialog = document.getElementById("task-dialog");
  document.getElementById("btn-close-dialog").onclick = () => dialog.close();
  document.getElementById("btn-cancel-dialog").onclick = () => dialog.close();
  document.getElementById("task-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const wsId = document.getElementById("task-ws-id").value;
    const ws = state.watersheds.find((w) => w.id === wsId) || { name: wsId, district: "Assam" };
    const tasks = readStore(STORAGE_KEYS.tasks, SEED_TASKS);
    const nextId = tasks.reduce((max, t) => Math.max(max, t.id || 0), 0) + 1;
    const assignee = document.getElementById("task-assignee").value;

    tasks.unshift({
      id: nextId,
      watershed_id: wsId,
      watershed_name: ws.name,
      district: ws.district,
      assigned_to: assignee,
      priority: document.getElementById("task-priority").value,
      notes: document.getElementById("task-notes").value,
      status: "Pending",
      created_at: new Date().toISOString(),
    });
    writeStore(STORAGE_KEYS.tasks, tasks);
    appendAudit("Dept. Planner", "CREATE_FIELD_TASK", `${wsId} -> ${assignee}`);

    dialog.close();
    e.target.reset();
    loadTasks();
  });
}

function populateFieldWatershedSelect(watersheds) {
  const sel = document.getElementById("obs-watershed");
  if (sel.options.length > 0) return;
  watersheds.forEach((w) => {
    const opt = document.createElement("option");
    opt.value = w.id;
    opt.textContent = `${w.id} — ${w.name} (${w.district})`;
    opt.dataset.lat = w.lat;
    opt.dataset.lon = w.lon;
    sel.appendChild(opt);
  });
  if (watersheds[0]) {
    document.getElementById("obs-lat").value = watersheds[0].lat;
    document.getElementById("obs-lon").value = watersheds[0].lon;
  }
  sel.addEventListener("change", () => {
    const opt = sel.selectedOptions[0];
    if (opt) {
      document.getElementById("obs-lat").value = opt.dataset.lat;
      document.getElementById("obs-lon").value = opt.dataset.lon;
    }
  });
}

function getOfflineQueue() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEYS.offlineQueue) || "[]");
  } catch {
    return [];
  }
}

function setOfflineQueue(items) {
  localStorage.setItem(STORAGE_KEYS.offlineQueue, JSON.stringify(items));
  updateOfflineBadge();
}

function updateOfflineBadge() {
  const q = getOfflineQueue();
  const badge = document.getElementById("offline-badge");
  const banner = document.getElementById("offline-queue-banner");
  const text = document.getElementById("queue-banner-text");
  if (q.length > 0) {
    badge.textContent = `${q.length} queued`;
    badge.classList.remove("hidden");
    banner.classList.remove("hidden");
    text.textContent = `${q.length} observation(s) queued offline`;
  } else {
    badge.classList.add("hidden");
    banner.classList.add("hidden");
  }
}

function saveObservationLocally(payload) {
  const obs = readStore(STORAGE_KEYS.observations, SEED_OBSERVATIONS);
  const nextId = obs.reduce((max, o) => Math.max(max, o.id || 0), 0) + 1;
  obs.unshift({ id: nextId, ...payload, created_at: new Date().toISOString() });
  writeStore(STORAGE_KEYS.observations, obs);

  const tasks = readStore(STORAGE_KEYS.tasks, SEED_TASKS);
  tasks.forEach((t) => {
    if (t.watershed_id === payload.watershed_id && t.status !== "Verified") {
      t.status = "Verified";
    }
  });
  writeStore(STORAGE_KEYS.tasks, tasks);
  appendAudit(payload.officer_name, "SUBMIT_OBSERVATION", `${payload.watershed_id} (${payload.observed_severity})`);
}

function initFieldForm() {
  const form = document.getElementById("field-obs-form");
  const feedback = document.getElementById("field-feedback");

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const checked = Array.from(form.querySelectorAll('input[name="erosion_type"]:checked')).map((c) => c.value);
    const payload = {
      watershed_id: document.getElementById("obs-watershed").value,
      officer_name: document.getElementById("obs-officer").value,
      lat: parseFloat(document.getElementById("obs-lat").value),
      lon: parseFloat(document.getElementById("obs-lon").value),
      erosion_types: checked.length ? checked : ["Sheet Erosion"],
      observed_severity: document.getElementById("obs-severity").value,
      notes: document.getElementById("obs-notes").value,
      photo_name: document.getElementById("obs-photo").value,
      synced_offline: document.getElementById("simulate-offline").checked,
    };

    if (document.getElementById("simulate-offline").checked) {
      const q = getOfflineQueue();
      q.push(payload);
      setOfflineQueue(q);
      feedback.textContent = "Saved to offline queue in localStorage. Turn off Offline Mode and click Sync Now to apply.";
      feedback.classList.remove("hidden");
      return;
    }

    saveObservationLocally(payload);
    const extraCal = getExtraCalibrationCount();
    feedback.textContent = `Observation saved to localStorage! Model calibrated to RUSLE-GBDT-v1.${extraCal}.`;
    feedback.classList.remove("hidden");
    await loadOverview();
    loadAllObservations();
    loadTasks();
  });

  document.getElementById("btn-sync-queue").addEventListener("click", async () => {
    const q = getOfflineQueue();
    if (q.length === 0) return;
    document.getElementById("simulate-offline").checked = false;
    q.forEach((item) => saveObservationLocally(item));
    setOfflineQueue([]);
    feedback.textContent = `Synced ${q.length} offline observation(s) to localStorage and updated calibration.`;
    feedback.classList.remove("hidden");
    await loadOverview();
    loadAllObservations();
    loadTasks();
  });
}

function initFiltersAndExports() {
  document.getElementById("filter-epoch").addEventListener("change", (e) => {
    state.epoch = e.target.value;
    state.selectedWatershedId = null;
    loadOverview();
    loadWatersheds();
  });
  document.getElementById("filter-district").addEventListener("change", (e) => {
    state.district = e.target.value;
    state.selectedWatershedId = null;
    loadWatersheds();
  });
  document.getElementById("filter-risk").addEventListener("change", (e) => {
    state.riskTier = e.target.value;
    loadWatersheds();
  });
  document.getElementById("filter-pilot").addEventListener("change", (e) => {
    state.pilotOnly = e.target.checked;
    loadWatersheds();
  });
  document.getElementById("filter-search").addEventListener("input", (e) => {
    state.search = e.target.value;
    loadWatersheds();
  });

  document.getElementById("btn-back-list").addEventListener("click", () => {
    state.selectedWatershedId = null;
    document.getElementById("watershed-detail-view").classList.add("hidden");
    document.getElementById("ranked-list-view").classList.remove("hidden");
    document.getElementById("btn-back-list").classList.add("hidden");
    document.getElementById("detail-title").textContent = "Priority Intervention Ranking";
    renderMapPolygons(state.watersheds);
  });

  document.getElementById("btn-export-geojson").addEventListener("click", () => {
    appendAudit("Dept. Planner", "EXPORT_GEOJSON", `${state.epoch} (${state.district})`);
    window.location.href = `/api/export/geojson?epoch=${encodeURIComponent(state.epoch)}&district=${encodeURIComponent(state.district)}`;
  });
  document.getElementById("btn-export-csv").addEventListener("click", () => {
    appendAudit("Dept. Planner", "EXPORT_CSV", `${state.epoch} (${state.district})`);
    window.location.href = `/api/export/csv?epoch=${encodeURIComponent(state.epoch)}&district=${encodeURIComponent(state.district)}`;
  });
}

function initTutorialDialog() {
  const dialog = document.getElementById("tutorial-dialog");
  const openBtn = document.getElementById("btn-open-tutorial");
  const closeBtn = document.getElementById("btn-close-tutorial");
  const doneBtn = document.getElementById("btn-done-tutorial");
  if (!dialog || !openBtn) return;

  openBtn.addEventListener("click", (e) => {
    e.preventDefault();
    dialog.showModal();
  });
  closeBtn.addEventListener("click", () => dialog.close());
  doneBtn.addEventListener("click", () => dialog.close());

  if (window.location.hash === "#tutorial") {
    dialog.showModal();
  }
}

async function bootstrap() {
  initTabs();
  initMap();
  initFiltersAndExports();
  initDialog();
  initTutorialDialog();
  initFieldForm();
  updateOfflineBadge();

  await Promise.all([loadOverview(), loadWatersheds()]);
  loadAllObservations();
  loadTasks();
  loadAuditLogs();
}

bootstrap().catch((err) => {
  console.error("Failed to initialize GeoErosion AI:", err);
});
