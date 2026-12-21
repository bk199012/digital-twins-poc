const graphEl = document.getElementById("graph");
const statsEl = document.getElementById("stats");
const modelsEl = document.getElementById("models");
const selectedEl = document.getElementById("selected");
const queryResultEl = document.getElementById("queryResult");
const liveToggle = document.getElementById("liveToggle");

let selectedId = null;
let timer = null;

async function api(path, options) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || res.statusText);
  return data;
}

function badge(status) {
  if (!status) return "";
  return `<span class="badge ${status}">${status}</span>`;
}

function renderGraph(graph) {
  const byKind = { Building: [], Floor: [], Room: [], Thermostat: [] };
  for (const node of graph.nodes) {
    (byKind[node.kind] || (byKind[node.kind] = [])).push(node);
  }
  graphEl.innerHTML = ["Building", "Floor", "Room", "Thermostat"]
    .map((kind) => {
      const cards = (byKind[kind] || [])
        .map((node) => {
          const extra =
            node.kind === "Thermostat"
              ? `${node.twin.temperature}°C`
              : node.kind === "Floor"
                ? `Level ${node.twin.level}`
                : node.twin.name || node.id;
          return `<button class="node ${node.kind}${selectedId === node.id ? " active" : ""}" data-id="${node.id}">
            <div class="kind">${node.kind} ${badge(node.status)}</div>
            <strong>${node.id}</strong>
            <div>${extra}</div>
          </button>`;
        })
        .join("");
      return `<div class="col">${cards}</div>`;
    })
    .join("");

  graphEl.querySelectorAll(".node").forEach((btn) => {
    btn.addEventListener("click", () => selectTwin(btn.dataset.id));
  });
}

function renderStats(graph) {
  const thermostats = graph.nodes.filter((n) => n.kind === "Thermostat");
  const alerts = thermostats.filter((n) => n.status === "alert").length;
  const avg =
    thermostats.reduce((sum, n) => sum + Number(n.temperature || 0), 0) /
    (thermostats.length || 1);
  const cards = [
    ["Twins", graph.nodes.length],
    ["Relationships", graph.edges.length],
    ["Avg temperature", `${avg.toFixed(1)}°C`],
    ["Alerts (>25°C)", alerts],
  ];
  statsEl.innerHTML = cards
    .map(([label, value]) => `<div class="stat"><span>${label}</span><strong>${value}</strong></div>`)
    .join("");
}

async function selectTwin(id) {
  selectedId = id;
  const twin = await api(`/api/twins/${id}`);
  const isThermo = twin.$metadata.$model.includes("Thermostat");
  selectedEl.innerHTML = `
    <p><strong>${twin.$dtId}</strong> · ${twin.$metadata.$model}</p>
    ${isThermo ? `<button id="resetBtn" type="button">Invoke reset command</button>` : ""}
    <pre>${JSON.stringify(twin, null, 2)}</pre>
  `;
  const resetBtn = document.getElementById("resetBtn");
  if (resetBtn) {
    resetBtn.addEventListener("click", async () => {
      await api(`/api/twins/${id}/commands/reset`, { method: "POST" });
      await refresh();
      await selectTwin(id);
    });
  }
  await refresh(false);
}

async function refresh(keepSelection = true) {
  const graph = await api("/api/graph");
  renderStats(graph);
  renderGraph(graph);
  if (keepSelection && selectedId) {
    const still = graph.nodes.find((n) => n.id === selectedId);
    if (still) {
      /* selection highlight already applied */
    }
  }
}

async function loadModels() {
  const models = await api("/api/models");
  modelsEl.innerHTML = models
    .map((m) => `<span class="model-chip">${m.displayName}<br /><small>${m["@id"]}</small></span>`)
    .join("");
}

document.getElementById("queryForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const query = document.getElementById("queryInput").value;
  try {
    const result = await api("/api/query", {
      method: "POST",
      body: JSON.stringify({ query }),
    });
    queryResultEl.textContent = JSON.stringify(result.value, null, 2);
  } catch (err) {
    queryResultEl.textContent = String(err.message);
  }
});

document.getElementById("tickBtn").addEventListener("click", async () => {
  await api("/api/telemetry/tick", { method: "POST" });
  await refresh();
});

function setLive(on) {
  if (timer) clearInterval(timer);
  timer = null;
  if (on) {
    timer = setInterval(async () => {
      await api("/api/telemetry/tick", { method: "POST" });
      await refresh();
    }, 2000);
  }
}

liveToggle.addEventListener("change", () => setLive(liveToggle.checked));

loadModels();
refresh();
setLive(true);
document.getElementById("queryForm").dispatchEvent(new Event("submit"));
