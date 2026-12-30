/**
 * NYC Congestion Pricing Simulator — Paso 1
 * Base cartográfica, CBD_Tarifado, corredores exentos, 8 portales,
 * reloj 24h + año 2024/2025 y capa Canvas lista para Paso 2.
 */

const SIM_CONFIG = {
  // 1x = 4 segundos reales por hora simulada => 15 min simulados por seg real
  simMinutesPerRealSecondAt1x: 15,
  initialMinutes: 8 * 60, // 08:00
  initialSpeed: 1,
  initialYear: 2025,
  mapBounds: [
    [40.692, -74.032], // SW: Jersey City / Battery Park / Carey
    [40.780, -73.942], // NE: 60th St / LIC Queens / Greenpoint
  ],
  // Encuadre exacto para CBD_Tarifado + 8 portales (vista inicial y base de minZoom)
  fitBounds: [
    [40.697, -74.022], // SW: Battery Park / Hugh L. Carey / Hudson
    [40.774, -73.949], // NE: 60th St / Queensboro Bridge
  ],
  initialCenter: [40.735, -73.988],
  minZoom: 13,
  maxZoom: 17,
};

// Polígono del CBD_Tarifado (Manhattan al sur de la calle 60 hasta Battery Park)
const CBD_POLYGON_COORDS = [
  [40.7728, -73.9942], // 60th St & Hudson River
  [40.7712, -73.9896], // 60th St & West End Ave
  [40.7681, -73.9819], // Columbus Circle / Central Park South
  [40.7644, -73.9730], // 59th St & 5th Ave
  [40.7623, -73.9669], // 60th St & Lexington / 3rd Ave
  [40.7592, -73.9585], // 60th St & East River (Queensboro approach)
  [40.7540, -73.9614], // 53rd St / Sutton Place
  [40.7506, -73.9652], // 48th St / UN
  [40.7470, -73.9682], // 42nd St & East River
  [40.7432, -73.9718], // 34th St / Queens-Midtown Tunnel
  [40.7386, -73.9741], // 28th St / Bellevue
  [40.7347, -73.9744], // 23rd St & East River
  [40.7276, -73.9721], // 14th St / Stuyvesant Cove
  [40.7229, -73.9719], // East 10th St / East River Park
  [40.7129, -73.9774], // Williamsburg Bridge (Delancey St)
  [40.7107, -73.9776], // Corlears Hook
  [40.7101, -73.9818], // Gouverneur Slip
  [40.7089, -73.9905], // Manhattan Bridge (Pike Slip)
  [40.7076, -73.9993], // Brooklyn Bridge (South St)
  [40.7058, -74.0029], // South Street Seaport / Pier 17
  [40.7032, -74.0067], // Wall St / Pier 11
  [40.7011, -74.0124], // Whitehall / Staten Island Ferry
  [40.7007, -74.0145], // The Battery (punta sur)
  [40.7042, -74.0185], // Battery Park / Pier A
  [40.7129, -74.0169], // Battery Park City / North Cove
  [40.7189, -74.0138], // Chambers St / Pier 25
  [40.7263, -74.0114], // Canal St / Holland Tunnel
  [40.7294, -74.0111], // Houston St / Pier 40
  [40.7330, -74.0108], // Christopher St / Pier 45
  [40.7420, -74.0104], // 14th St / Little Island
  [40.7478, -74.0088], // 23rd St / Chelsea Piers
  [40.7570, -74.0044], // 34th St / Hudson Yards
  [40.7618, -74.0018], // 42nd St / Intrepid
  [40.7668, -73.9983], // 50th St / Pier 90
  [40.7728, -73.9942],
];

// Subzonas internas del CBD listas para colorear por congestión/intensidad en Paso 2
const CBD_TAXI_ZONES = [
  {
    id: "midtown_core",
    name: "Midtown Core",
    coords: [
      [40.7644, -73.9730],
      [40.7681, -73.9819],
      [40.7568, -73.9918],
      [40.7506, -73.9718],
    ],
  },
  {
    id: "chelsea_hudson",
    name: "Chelsea / Hudson Yards",
    coords: [
      [40.7681, -73.9819],
      [40.7712, -73.9896],
      [40.7728, -73.9942],
      [40.7668, -73.9983],
      [40.7618, -74.0018],
      [40.7570, -74.0044],
      [40.7478, -74.0088],
      [40.7420, -74.0104],
      [40.7405, -73.9940],
      [40.7568, -73.9918],
    ],
  },
  {
    id: "gramercy_murray",
    name: "Murray Hill / Gramercy",
    coords: [
      [40.7592, -73.9585],
      [40.7623, -73.9669],
      [40.7644, -73.9730],
      [40.7506, -73.9718],
      [40.7330, -73.9860],
      [40.7276, -73.9721],
      [40.7347, -73.9744],
      [40.7386, -73.9741],
      [40.7432, -73.9718],
      [40.7470, -73.9682],
      [40.7506, -73.9652],
      [40.7540, -73.9614],
    ],
  },
  {
    id: "soho_les",
    name: "SoHo / Lower East Side",
    coords: [
      [40.7405, -73.9940],
      [40.7330, -73.9860],
      [40.7276, -73.9721],
      [40.7229, -73.9719],
      [40.7129, -73.9774],
      [40.7145, -74.0065],
      [40.7189, -74.0138],
      [40.7263, -74.0114],
      [40.7294, -74.0111],
      [40.7330, -74.0108],
      [40.7420, -74.0104],
    ],
  },
  {
    id: "fidi_battery",
    name: "Financial District / Battery",
    coords: [
      [40.7145, -74.0065],
      [40.7129, -73.9774],
      [40.7107, -73.9776],
      [40.7101, -73.9818],
      [40.7089, -73.9905],
      [40.7076, -73.9993],
      [40.7058, -74.0029],
      [40.7032, -74.0067],
      [40.7011, -74.0124],
      [40.7007, -74.0145],
      [40.7042, -74.0185],
      [40.7129, -74.0169],
      [40.7189, -74.0138],
    ],
  },
];

// Corredores perimetrales exentos del peaje
const EXEMPT_CORRIDORS = [
  {
    name: "FDR Drive",
    detail: "Corredor perimetral este — Exento de peaje CBD si no ingresa a calles internas.",
    coords: [
      [40.7015, -74.0118], // Battery Park Underpass
      [40.7037, -74.0069], // Wall St
      [40.7070, -74.0005], // Brooklyn Bridge
      [40.7097, -73.9903], // Manhattan Bridge
      [40.7106, -73.9815], // Gouverneur / Corlears Hook
      [40.7125, -73.9765], // Williamsburg Bridge
      [40.7229, -73.9726], // E 10th St
      [40.7279, -73.9730], // E 14th St
      [40.7348, -73.9752], // E 23rd St
      [40.7433, -73.9725], // E 34th St
      [40.7473, -73.9688], // E 42nd St
      [40.7509, -73.9658], // E 48th St
      [40.7544, -73.9620], // E 53rd St
      [40.7590, -73.9592], // E 60th St
      [40.7634, -73.9553], // E 68th St
    ],
  },
  {
    name: "West Side Highway / Route 9A",
    detail: "Corredor perimetral oeste — Exento de peaje CBD a lo largo del río Hudson.",
    coords: [
      [40.7029, -74.0149], // Battery Park / Carey Tunnel
      [40.7078, -74.0145], // Rector St / Morris St
      [40.7135, -74.0135], // Liberty / Vesey / WTC
      [40.7186, -74.0124], // Chambers St
      [40.7263, -74.0102], // Canal St / Holland Tunnel
      [40.7294, -74.0098], // Houston St
      [40.7330, -74.0095], // Christopher St
      [40.7418, -74.0085], // 14th St
      [40.7477, -74.0074], // 23rd St
      [40.7568, -74.0031], // 34th St
      [40.7615, -74.0002], // 42nd St
      [40.7664, -73.9967], // 50th St
      [40.7724, -73.9927], // 59th St
      [40.7782, -73.9885], // 70th St
    ],
  },
  {
    name: "Rampas Túnel Hugh L. Carey ↔ West St",
    detail: "Conexión directa exenta entre el túnel Hugh L. Carey y West Side Hwy / Route 9A.",
    coords: [
      [40.7005, -74.0144],
      [40.7033, -74.0148],
      [40.7068, -74.0146],
    ],
  },
];

// 8 Portales principales de entrada/salida al CBD
const PORTALS = [
  {
    id: "brooklyn_bridge",
    name: "Brooklyn Bridge",
    type: "bridge",
    connects: "Brooklyn ↔ Lower Manhattan",
    coords: [40.7061, -73.9969],
    note: "Acceso libre (sin peaje de puente); sujeto a peaje CBD al ingresar a calles internas.",
  },
  {
    id: "manhattan_bridge",
    name: "Manhattan Bridge",
    type: "bridge",
    connects: "Brooklyn ↔ Chinatown / Canal St",
    coords: [40.7075, -73.9908],
    note: "Conecta DUMBO/Flatbush Ave con Canal St.",
  },
  {
    id: "williamsburg_bridge",
    name: "Williamsburg Bridge",
    type: "bridge",
    connects: "Brooklyn ↔ Lower East Side",
    coords: [40.7135, -73.9722],
    note: "Conecta Williamsburg con Delancey St.",
  },
  {
    id: "queensboro_bridge",
    name: "Queensboro Bridge (Ed Koch)",
    type: "bridge",
    connects: "Queens ↔ Midtown East (59th St)",
    coords: [40.7570, -73.9545],
    note: "Límite norte del CBD en el lado este.",
  },
  {
    id: "queens_midtown_tunnel",
    name: "Queens-Midtown Tunnel",
    type: "tunnel",
    connects: "Queens (I-495) ↔ Midtown (34th–40th St)",
    coords: [40.7445, -73.9685],
    note: "Túnel MTA con crédito parcial de cruce en horario pico.",
  },
  {
    id: "hugh_carey_tunnel",
    name: "Hugh L. Carey Tunnel",
    type: "tunnel",
    connects: "Brooklyn (I-278) ↔ Battery Park",
    coords: [40.7005, -74.0144],
    note: "Rampas hacia West St / Route 9A exentas si no ingresan al CBD.",
  },
  {
    id: "lincoln_tunnel",
    name: "Lincoln Tunnel",
    type: "tunnel",
    connects: "New Jersey (NJ-495) ↔ Midtown West (39th St)",
    coords: [40.7604, -74.0062],
    note: "Túnel Port Authority con crédito de cruce.",
  },
  {
    id: "holland_tunnel",
    name: "Holland Tunnel",
    type: "tunnel",
    connects: "New Jersey (I-78) ↔ SoHo / Canal St",
    coords: [40.7269, -74.0122],
    note: "Túnel Port Authority hacia Canal St y West St.",
  },
];

// Fallback mínimo si se abre index.html sin servidor HTTP (file://)
const FALLBACK_SIM_DATA = {
  metadata: { version: "fallback", sources: ["embedded_fallback"] },
  hourly_profiles: {
    bridges_tunnels: {
      inbound: Array.from({ length: 24 }, (_, h) => ({
        hour: h,
        vehicles_2024: Math.round(1800000 + Math.sin((h - 6) / 4) * 900000),
        vehicles_2025: Math.round(1770000 + Math.sin((h - 6) / 4) * 880000),
        yoy_pct: -1.3,
      })),
      outbound: Array.from({ length: 24 }, (_, h) => ({
        hour: h,
        vehicles_2024: Math.round(1500000 + Math.sin((h - 10) / 4) * 800000),
        vehicles_2025: Math.round(1480000 + Math.sin((h - 10) / 4) * 785000),
        yoy_pct: -1.4,
      })),
    },
  },
};

const state = {
  simMinutes: SIM_CONFIG.initialMinutes,
  isPlaying: false,
  speed: SIM_CONFIG.initialSpeed,
  year: SIM_CONFIG.initialYear,
  month: "all", // "all" o 1..12
  simData: null,
  dataSourceMode: "loading",
  lastFrameTime: null,
};

const MONTH_NAMES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"];

let map;
let cbdPolygonLayer;
let cbdZoneLayers = [];
let portalMarkers = [];

/**
 * Inicializa el mapa Leaflet en dark mode con límites de cámara estrictos.
 */
function initMap() {
  const maxBounds = L.latLngBounds(SIM_CONFIG.mapBounds);
  const initialFitBounds = L.latLngBounds(SIM_CONFIG.fitBounds);

  map = L.map("map", {
    center: SIM_CONFIG.initialCenter,
    zoom: 13,
    minZoom: SIM_CONFIG.minZoom,
    maxZoom: SIM_CONFIG.maxZoom,
    zoomSnap: 0.25,
    zoomDelta: 0.5,
    maxBounds: maxBounds,
    maxBoundsViscosity: 1.0,
    zoomControl: true,
    attributionControl: true,
  });

  // Capa base OpenStreetMap gratuita (sin API key); el dark mode se aplica via CSS a .leaflet-tile-pane
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: "&copy; OpenStreetMap contributors",
    maxZoom: SIM_CONFIG.maxZoom,
  }).addTo(map);

  // Ajustar minZoom dinámicamente al tamaño de pantalla para que el CBD + 8 portales llenen el alto
  const updateCameraBounds = () => {
    const fittedZoom = map.getBoundsZoom(initialFitBounds, false, L.point(36, 36));
    map.setMinZoom(Math.max(12.5, Math.floor(fittedZoom * 4) / 4));
  };
  updateCameraBounds();
  map.fitBounds(initialFitBounds, {
    paddingTopLeft: [24, 18],
    paddingBottomRight: [24, 28],
  });
  window.addEventListener("resize", updateCameraBounds);

  renderCBDLayers();
  renderExemptCorridors();
  renderPortals();
  initCanvasOverlay();
}

/**
 * Dibuja el polígono del CBD_Tarifado y sus subzonas internas listas para Paso 2.
 */
function renderCBDLayers() {
  cbdPolygonLayer = L.polygon(CBD_POLYGON_COORDS, {
    color: "#f59e0b",
    weight: 2,
    opacity: 0.85,
    fillColor: "#f59e0b",
    fillOpacity: 0.08,
    interactive: false,
  }).addTo(map);

  cbdZoneLayers = CBD_TAXI_ZONES.map((zone) => {
    const poly = L.polygon(zone.coords, {
      color: "#f59e0b",
      weight: 0.75,
      opacity: 0.28,
      fillColor: "#f59e0b",
      fillOpacity: 0.03,
    }).addTo(map);

    poly.bindTooltip(
      `<div class="tt-title">${zone.name}</div><div class="tt-meta">Zona interna CBD_Tarifado</div>`,
      { className: "nyc-tooltip", sticky: true }
    );

    return { id: zone.id, name: zone.name, layer: poly };
  });
}

/**
 * Dibuja los corredores perimetrales exentos del peaje.
 */
function renderExemptCorridors() {
  EXEMPT_CORRIDORS.forEach((corridor) => {
    const line = L.polyline(corridor.coords, {
      color: "#38bdf8",
      weight: 3.5,
      opacity: 0.78,
      dashArray: "7 6",
      lineCap: "round",
    }).addTo(map);

    line.bindTooltip(
      `<div class="tt-title">${corridor.name}</div>
       <div class="tt-meta">${corridor.detail}</div>
       <span class="tt-tag">Corredor Exento</span>`,
      { className: "nyc-tooltip", sticky: true }
    );
  });
}

/**
 * Ubica los 8 puentes y túneles con marcadores discretos y tooltip dinámico.
 */
function renderPortals() {
  portalMarkers = PORTALS.map((portal) => {
    const icon = L.divIcon({
      className: "portal-marker",
      html: `<div class="portal-dot ${portal.type}"></div>`,
      iconSize: [16, 16],
      iconAnchor: [8, 8],
    });

    const marker = L.marker(portal.coords, { icon }).addTo(map);
    marker.bindTooltip(() => buildPortalTooltip(portal), {
      className: "nyc-tooltip",
      direction: "top",
      offset: [0, -8],
    });

    return { portal, marker };
  });
}

function buildPortalTooltip(portal) {
  const typeLabel = portal.type === "bridge" ? "Puente" : "Túnel";
  const hour = Math.floor(state.simMinutes / 60) % 24;
  const btSummary = getHourlyBridgeTunnelSummary(hour, state.year);

  const flowLine = btSummary
    ? `<div class="tt-meta" style="margin-top:4px;color:#cbd5e1;">Red 8 cruces (${formatHour(
        hour * 60
      )}, ${state.year}): ${btSummary.inboundLabel} in / ${btSummary.outboundLabel} out</div>`
    : "";

  return `
    <div class="tt-title">${portal.name}</div>
    <div class="tt-meta">${typeLabel} · ${portal.connects}</div>
    <div class="tt-meta">${portal.note}</div>
    ${flowLine}
  `;
}

/**
 * Inicializa la capa Canvas 2D multimodal (Paso 2).
 */
const ParticleOverlay = {
  init() {
    if (typeof TrafficSimulation !== "undefined") {
      TrafficSimulation.init(map, PORTALS);
    }
  },

  renderFrame() {
    if (typeof TrafficSimulation !== "undefined") {
      TrafficSimulation.render();
    }
  },

  update(dtSeconds, visualFactor = 1.0) {
    if (typeof TrafficSimulation !== "undefined") {
      TrafficSimulation.update(dtSeconds, visualFactor);
    }
  },

  seed() {
    if (typeof TrafficSimulation !== "undefined") {
      TrafficSimulation.seedInitialParticles();
    }
  },
};

function initCanvasOverlay() {
  ParticleOverlay.init();
}

/**
 * Carga sim_data_2024_2025.json con fallback limpio si se abre sin servidor.
 */
async function loadSimulationData() {
  const statusDot = document.getElementById("data-status-dot");
  const statusText = document.getElementById("data-status-text");

  const candidatePaths = [
    "./data/sim_data_2024_2025.json",
    "./web/data/sim_data_2024_2025.json",
  ];

  for (const url of candidatePaths) {
    try {
      const response = await fetch(url, { cache: "no-cache" });
      if (!response.ok) continue;
      const json = await response.json();
      state.simData = json;
      state.dataSourceMode = "live";
      statusDot.classList.add("online");
      statusText.textContent = "Datos reales 2024–2025 cargados";
      updateTimeUI();
      ParticleOverlay.seed();
      return;
    } catch {
      // Probamos siguiente ruta o caemos al fallback
    }
  }

  state.simData = FALLBACK_SIM_DATA;
  state.dataSourceMode = "fallback";
  statusText.textContent = "Modo local offline (fallback activo)";
  updateTimeUI();
  ParticleOverlay.seed();
}

function getHourlyBridgeTunnelSummary(hour, year) {
  const bt = state.simData?.hourly_profiles?.bridges_tunnels;
  if (!bt) return null;
  const inboundRow = bt.inbound?.find((r) => r.hour === hour);
  const outboundRow = bt.outbound?.find((r) => r.hour === hour);
  if (!inboundRow || !outboundRow) return null;

  const key = year === 2024 ? "vehicles_2024" : "vehicles_2025";
  const formatCompact = (n) =>
    n >= 1_000_000 ? `${(n / 1_000_000).toFixed(2)}M` : `${Math.round(n / 1_000)}k`;

  return {
    inbound: inboundRow[key],
    outbound: outboundRow[key],
    inboundLabel: formatCompact(inboundRow[key]),
    outboundLabel: formatCompact(outboundRow[key]),
    yoyPct: inboundRow.yoy_pct,
  };
}

/**
 * Formatea minutos [0..1439] a HH:MM.
 */
function formatHour(totalMinutes) {
  const clamped = ((Math.floor(totalMinutes) % 1440) + 1440) % 1440;
  const h = Math.floor(clamped / 60);
  const m = clamped % 60;
  return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}`;
}

/**
 * Parsea texto HH:MM a minutos [0..1439], o null si es inválido.
 */
function parseTimeInput(raw) {
  const match = raw.trim().match(/^(\d{1,2}):(\d{2})$/);
  if (!match) return null;
  const h = Number(match[1]);
  const m = Number(match[2]);
  if (h < 0 || h > 23 || m < 0 || m > 59) return null;
  return h * 60 + m;
}

/**
 * Actualiza slider, input, badge de escenario y sombreado sutil de zonas CBD.
 */
function updateTimeUI() {
  const slider = document.getElementById("time-slider");
  const timeInput = document.getElementById("time-input");
  const badgeYear = document.getElementById("badge-year-label");
  const badgeSummary = document.getElementById("badge-hour-summary");
  const tabTimeLabel = document.getElementById("tab-time-label");

  const mins = Math.floor(state.simMinutes) % 1440;
  const hour = Math.floor(mins / 60);
  const hhmm = formatHour(mins);

  if (tabTimeLabel) {
    tabTimeLabel.textContent = `${hhmm} · ${state.year}`;
  }

  slider.value = String(mins);
  if (document.activeElement !== timeInput) {
    timeInput.value = hhmm;
    timeInput.classList.remove("invalid");
  }

  badgeYear.textContent =
    state.year === 2025 ? "2025 · Con Peaje CBD" : "2024 · Sin Peaje (Base)";

  const bt = getHourlyBridgeTunnelSummary(hour, state.year);
  const regime =
    hour >= 7 && hour <= 10
      ? "Pico mañana"
      : hour >= 16 && hour <= 19
      ? "Pico tarde"
      : hour >= 22 || hour <= 4
      ? "Madrugada"
      : "Valle diurno";

  badgeSummary.textContent = bt
    ? `${hhmm} · ${regime} · In ${bt.inboundLabel}`
    : `${hhmm} · ${regime}`;

  // Sombreado sutil preparatorio de subzonas según hora y año
  const peakFactor = Math.max(0.02, Math.sin(((hour - 5) / 14) * Math.PI) * 0.14);
  const yearFactor = state.year === 2025 ? 0.85 : 1.05;
  cbdZoneLayers.forEach((z, idx) => {
    const jitter = 0.85 + (idx % 3) * 0.12;
    z.layer.setStyle({
      fillOpacity: Math.min(0.24, peakFactor * yearFactor * jitter),
    });
  });

  // KPIs en vivo y recaudación (Paso 3)
  updateKpiPanel();
}

function formatShortNum(n) {
  if (n >= 1_000_000_000) return `${(n / 1_000_000_000).toFixed(2)}B`;
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
  if (n >= 1_000) return `${Math.round(n / 1_000)}k`;
  return String(Math.round(n));
}

function setYoyEl(id, pct, showYoY) {
  const el = document.getElementById(id);
  if (!el) return;
  if (!showYoY || pct === null || pct === undefined) {
    el.textContent = "Base";
    el.className = "kpi-yoy flat";
    return;
  }
  const sign = pct > 0 ? "+" : "";
  el.textContent = `${sign}${Number(pct).toFixed(1)}%`;
  el.className = `kpi-yoy ${pct > 0 ? "pos" : pct < 0 ? "neg" : "flat"}`;
}

function updateKpiPanel() {
  const data = state.simData;
  if (!data?.annual_kpis) return;
  const is2025 = state.year === 2025;
  const isAllYear = state.month === "all";
  const yrKey = is2025 ? "2025" : "2024";

  const seg = data.annual_kpis.taxi_vs_apps?.by_segment || {};
  const taxiSeg = seg.Yellow_Taxi__CBD_Tarifado;
  const appSeg = seg.Apps_FHVHV__CBD_Tarifado;
  const taxiRest = seg.Yellow_Taxi__Resto_NYC;
  const appRest = seg.Apps_FHVHV__Resto_NYC;
  const subBike = data.annual_kpis.subway_and_bike;
  const busMht = data.hourly_profiles?.mta_bus?.totals?.manhattan;
  const btTotals = data.hourly_profiles?.bridges_tunnels?.totals?.combined;
  const monthlyTaxiApps = data.annual_kpis.taxi_vs_apps?.monthly || [];
  const monthlySubBike = subBike?.monthly || [];

  const getPctYoY = (v25, v24) => (v24 > 0 ? ((v25 - v24) / v24) * 100 : null);

  let taxiVal = 0;
  let appVal = 0;
  let bikeVal = 0;
  let subVal = 0;
  let busVal = 0;
  let carVal = 0;
  let taxiYoy = taxiSeg?.yoy_viajes_pct;
  let appYoy = appSeg?.yoy_viajes_pct;
  let bikeYoy = subBike?.yoy_pct?.viajes_bici_total;
  let transitYoy = subBike?.yoy_pct?.pasajeros_subte;
  let carYoy = btTotals?.yoy_pct;
  let carYoyTextOverride = null;
  let carBadgeText = "Ref. 2024 (datos reales hasta 12/04/2025)";
  let showCarBadge = is2025;
  let bikeEstSuffix = "";

  if (isAllYear) {
    taxiVal = taxiSeg?.[yrKey]?.total_viajes ?? 0;
    appVal = appSeg?.[yrKey]?.total_viajes ?? 0;
    bikeVal = subBike?.annual?.[yrKey]?.viajes_bici_total ?? 0;
    subVal = subBike?.annual?.[yrKey]?.pasajeros_subte ?? 0;
    busVal = is2025 ? (busMht?.ridership_2025 ?? 0) : (busMht?.ridership_2024 ?? 0);
    carVal = is2025 ? (btTotals?.vehicles_2025 ?? 0) : (btTotals?.vehicles_2024 ?? 0);
  } else {
    const m = Number(state.month);
    const findTaxiApp = (anio, modo) =>
      monthlyTaxiApps.find(
        (r) => r.anio === anio && r.mes === m && r.modo === modo && r.segmento === "CBD_Tarifado"
      )?.total_viajes ?? 0;

    const taxi24 = findTaxiApp(2024, "Yellow_Taxi");
    const taxi25 = findTaxiApp(2025, "Yellow_Taxi");
    const app24 = findTaxiApp(2024, "Apps_FHVHV");
    const app25 = findTaxiApp(2025, "Apps_FHVHV");
    taxiVal = is2025 ? taxi25 : taxi24;
    appVal = is2025 ? app25 : app24;
    taxiYoy = getPctYoY(taxi25, taxi24);
    appYoy = getPctYoY(app25, app24);

    const sb24 = monthlySubBike.find((r) => r.anio === 2024 && r.mes === m);
    const sb25 = monthlySubBike.find((r) => r.anio === 2025 && r.mes === m);
    const bike24 = sb24?.viajes_bici_total ?? 0;
    const bike25 = sb25?.viajes_bici_total ?? 0;
    const sub24 = sb24?.pasajeros_subte ?? 0;
    const sub25 = sb25?.pasajeros_subte ?? 0;

    bikeVal = is2025 ? bike25 : bike24;
    // Override climático activo sobre Citi Bike
    if (activeWeather !== "real") {
      const factor = (typeof TrafficSimulation !== "undefined" ? TrafficSimulation.weatherBikeFactor : 1.0);
      bikeVal = Math.round(bikeVal * factor);
      bikeEstSuffix = " ~Est. diario";
    }
    bikeYoy = getPctYoY(bike25, bike24);

    // Bus Manhattan prorrateado mensualmente sobre el total anual
    const bus24M = (busMht?.ridership_2024 ?? 0) / 12;
    const bus25M = (busMht?.ridership_2025 ?? 0) / 12;
    subVal = is2025 ? sub25 : sub24;
    busVal = is2025 ? bus25M : bus24M;
    transitYoy = getPctYoY(sub25 + bus25M, sub24 + bus24M);

    // 5.ª tarjeta: Autos particulares (8 portales / B&T qzve-kjga)
    const btQ1Days = [31, 28, 31, 12]; // 102 días en 2025
    const bt24Base = btTotals?.vehicles_2024 ?? 0;
    const bt25Base = btTotals?.vehicles_2025 ?? 0;
    if (m <= 4) {
      const share = btQ1Days[m - 1] / 102;
      carVal = (is2025 ? bt25Base : bt24Base) * share;
      carYoy = btTotals?.yoy_pct;
      showCarBadge = m === 4;
      carBadgeText = "Parcial 01–12 Abr";
    } else {
      // Mayo–Diciembre: solo referencia 2024 sin inventar proyecciones
      carVal = (bt24Base / 102) * 30.4;
      showCarBadge = true;
      carBadgeText = "Ref. 2024 (sin datos B&T 2025)";
      carYoyTextOverride = is2025 ? "N/D" : null;
    }
  }

  const elTaxi = document.getElementById("kpi-taxi-val");
  const elApp = document.getElementById("kpi-app-val");
  const elBike = document.getElementById("kpi-bike-val");
  const elTransit = document.getElementById("kpi-transit-val");
  const elCar = document.getElementById("kpi-car-val");
  const estBadge = document.getElementById("kpi-car-est");
  const carYoyEl = document.getElementById("kpi-car-yoy");

  if (elTaxi) elTaxi.textContent = formatShortNum(taxiVal);
  if (elApp) elApp.textContent = formatShortNum(appVal);
  if (elBike) elBike.textContent = `${formatShortNum(bikeVal)}${bikeEstSuffix}`;
  if (elTransit) elTransit.textContent = formatShortNum(subVal + busVal);
  if (elCar) elCar.textContent = formatShortNum(carVal);
  if (estBadge) {
    estBadge.hidden = !showCarBadge;
    estBadge.textContent = carBadgeText;
  }

  const sheetLbl = document.getElementById("sheet-period-label");
  if (sheetLbl) {
    sheetLbl.textContent = isAllYear
      ? `Todo ${state.year}`
      : `${MONTH_NAMES[Number(state.month) - 1]} ${state.year}`;
  }

  setYoyEl("kpi-taxi-yoy", taxiYoy, is2025);
  setYoyEl("kpi-app-yoy", appYoy, is2025);
  setYoyEl("kpi-bike-yoy", bikeYoy, is2025);
  setYoyEl("kpi-transit-yoy", transitYoy, is2025);
  if (carYoyTextOverride && carYoyEl) {
    carYoyEl.textContent = carYoyTextOverride;
    carYoyEl.className = "kpi-yoy flat";
  } else {
    setYoyEl("kpi-car-yoy", carYoy, is2025);
  }

  // Cuota comercial CBD (Taxi vs Apps)
  const totalComm = Math.max(1, taxiVal + appVal);
  const taxiShare = (taxiVal / totalComm) * 100;
  const appShare = 100 - taxiShare;
  const shareText = document.getElementById("share-text");
  const shareTaxiBar = document.getElementById("share-taxi-bar");
  const shareAppBar = document.getElementById("share-app-bar");
  if (shareText) shareText.textContent = `Taxi ${taxiShare.toFixed(1)}% · Apps ${appShare.toFixed(1)}%`;
  if (shareTaxiBar) shareTaxiBar.style.width = `${taxiShare.toFixed(1)}%`;
  if (shareAppBar) shareAppBar.style.width = `${appShare.toFixed(1)}%`;

  // Recaudación Congestion Pricing (solo flota comercial TLC)
  const revTotalEl = document.getElementById("rev-total");
  const revSubEl = document.getElementById("rev-sub");
  const revTaxiBar = document.getElementById("rev-taxi-bar");
  const revAppBar = document.getElementById("rev-app-bar");
  const revTaxiLbl = document.getElementById("rev-taxi-label");
  const revAppLbl = document.getElementById("rev-app-label");

  if (!is2025) {
    if (revTotalEl) revTotalEl.textContent = "$0";
    if (revSubEl) revSubEl.textContent = "Sin peaje vigente en 2024";
    if (revTaxiBar) revTaxiBar.style.width = "0%";
    if (revAppBar) revAppBar.style.width = "0%";
    if (revTaxiLbl) revTaxiLbl.textContent = "Taxis: $0";
    if (revAppLbl) revAppLbl.textContent = "Apps: $0";
  } else {
    const revTaxi =
      (taxiSeg?.["2025"]?.recaudacion_cbd_total_usd ?? 0) +
      (taxiRest?.["2025"]?.recaudacion_cbd_total_usd ?? 0);
    const revApp =
      (appSeg?.["2025"]?.recaudacion_cbd_total_usd ?? 0) +
      (appRest?.["2025"]?.recaudacion_cbd_total_usd ?? 0);
    const revTotal = revTaxi + revApp;
    // Recaudación acumulada hasta el mes seleccionado (o total anual si month === "all")
    const monthly = data.annual_kpis.taxi_vs_apps?.monthly || [];
    const maxMonth = isAllYear ? 12 : Number(state.month);
    let cumTaxi = 0;
    let cumApp = 0;
    for (let i = 0; i < monthly.length; i++) {
      const r = monthly[i];
      if (r.anio === 2025 && r.mes <= maxMonth) {
        if (r.modo === "Yellow_Taxi") cumTaxi += r.recaudacion_cbd_total_usd || 0;
        else if (r.modo === "Apps_FHVHV") cumApp += r.recaudacion_cbd_total_usd || 0;
      }
    }
    const shownTotal = cumTaxi + cumApp;
    const revAnnual = revTaxi + revApp;
    const taxiPct = shownTotal > 0 ? (cumTaxi / shownTotal) * 100 : (revAnnual > 0 ? (revTaxi / revAnnual) * 100 : 0);

    if (revTotalEl) revTotalEl.textContent = `$${(shownTotal / 1_000_000).toFixed(2)}M`;
    if (revSubEl) {
      revSubEl.textContent = isAllYear
        ? `Total anual 2025 · Taxis ($0.75) + Apps ($1.50)`
        : `Acum. Ene–${MONTH_NAMES[maxMonth - 1]} 2025 (anual $${(revAnnual / 1_000_000).toFixed(2)}M)`;
    }
    if (revTaxiBar) revTaxiBar.style.width = `${taxiPct.toFixed(1)}%`;
    if (revAppBar) revAppBar.style.width = `${(100 - taxiPct).toFixed(1)}%`;
    if (revTaxiLbl) revTaxiLbl.textContent = `Taxis: $${(cumTaxi / 1_000_000).toFixed(2)}M`;
    if (revAppLbl) revAppLbl.textContent = `Apps: $${(cumApp / 1_000_000).toFixed(2)}M`;
  }

  // Actualizar widget de clima según el mes/año y escenario activo (relativo al mes)
  updateWeatherWidget();
}

let weatherMonthlyData = null;
let activeWeather = "real";

async function loadWeatherMonthlyScenarios() {
  try {
    const res = await fetch("./data/weather_monthly_scenarios.json", { cache: "no-cache" });
    if (res.ok) {
      weatherMonthlyData = await res.json();
      updateWeatherWidget();
    }
  } catch {
    // Si falla el fetch, se mantiene el fallback mensual desde simData
  }
}

function updateWeatherWidget() {
  const iconEl = document.getElementById("weather-icon");
  const lblEl = document.getElementById("weather-label");
  const metaEl = document.getElementById("weather-meta");
  const weatherMonth = state.month === "all" ? 1 : Number(state.month);
  const key = `${state.year}-${String(weatherMonth).padStart(2, "0")}`;
  const mScenarios = weatherMonthlyData?.[key];

  let icon = "🌤️";
  let title = state.month === "all"
    ? `Real (Prom. ${state.year})`
    : `Real (${MONTH_NAMES[weatherMonth - 1]} ${state.year})`;
  let temp = null;
  let precip = null;
  let snow = 0;
  let bikeFactor = 1.0;

  if (mScenarios && mScenarios[activeWeather]) {
    const sc = mScenarios[activeWeather];
    temp = sc.temp;
    precip = sc.precip;
    snow = sc.snow || 0;
    bikeFactor = sc.bike_ratio ?? 1.0;

    if (activeWeather === "real") {
      icon = snow >= 0.5 ? "❄️" : precip >= 4 ? "🌧️" : temp < 3 ? "🥶" : "🌤️";
      title = state.month === "all"
        ? `Real (Ref. ${state.year})`
        : `Real (${MONTH_NAMES[weatherMonth - 1]} ${state.year})`;
    } else if (activeWeather === "dry") {
      icon = "☀️";
      title = `Seco / Templado (${sc.days}d)`;
    } else if (activeWeather === "cold") {
      icon = temp <= 0 ? "❄️" : "🥶";
      title = `Día más fresco (P10)`;
    } else if (activeWeather === "rain") {
      icon = snow >= 0.5 ? "🌨️" : "🌧️";
      title = `Días con lluvia (${sc.days}d)`;
    }
  } else {
    const wMonth = state.simData?.annual_kpis?.subway_and_bike?.monthly?.find(
      (m) => m.anio === state.year && m.mes === state.month
    );
    if (wMonth) {
      temp = wMonth.temp_media_c;
      precip = wMonth.precipitacion_mm;
      snow = wMonth.nieve_cm;
      icon = snow >= 5 ? "❄️" : temp < 2 ? "🥶" : precip >= 120 ? "🌧️" : "🌤️";
    }
  }

  if (iconEl) iconEl.textContent = icon;
  if (lblEl) lblEl.textContent = title;
  if (metaEl && temp !== null) {
    metaEl.textContent = `${temp.toFixed(1)}°C · ${precip.toFixed(1)}mm · Bici ${Math.round(bikeFactor * 100)}%`;
  }

  document.querySelectorAll("[data-weather]").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.weather === activeWeather);
  });

  if (typeof TrafficSimulation !== "undefined") {
    TrafficSimulation.weatherBikeFactor = bikeFactor;
  }
}

function applyWeatherScenario(key) {
  activeWeather = key;
  updateWeatherWidget();
  updateKpiPanel();
}

function setPlaying(nextState) {
  state.isPlaying = nextState;
  const btn = document.getElementById("btn-play-pause");
  const iconPlay = document.getElementById("icon-play");
  const iconPause = document.getElementById("icon-pause");

  btn.classList.toggle("playing", state.isPlaying);
  iconPlay.hidden = state.isPlaying;
  iconPause.hidden = !state.isPlaying;

  if (state.isPlaying) {
    state.lastFrameTime = performance.now();
    requestAnimationFrame(tickSimulation);
  } else {
    state.lastFrameTime = null;
  }
}

/**
 * Factor visual suavizado acoplado al selector de velocidad (simSpeed).
 */
function getVisualSpeedFactor(simSpeed) {
  if (simSpeed >= 8) return 3.0;
  if (simSpeed >= 4) return 2.2;
  if (simSpeed >= 2) return 1.6;
  if (simSpeed >= 1) return 1.0;
  return 0.7;
}

function tickSimulation(now) {
  if (!state.isPlaying) return;
  if (state.lastFrameTime !== null) {
    const dtSeconds = Math.min((now - state.lastFrameTime) / 1000, 0.1);
    const deltaMinutes =
      dtSeconds * SIM_CONFIG.simMinutesPerRealSecondAt1x * state.speed;
    state.simMinutes = (state.simMinutes + deltaMinutes) % 1440;
    updateTimeUI();
    ParticleOverlay.update(dtSeconds, getVisualSpeedFactor(state.speed));
  }
  state.lastFrameTime = now;
  requestAnimationFrame(tickSimulation);
}

function bindControls() {
  const btnPlayPause = document.getElementById("btn-play-pause");
  const slider = document.getElementById("time-slider");
  const timeInput = document.getElementById("time-input");
  const speedButtons = document.querySelectorAll("[data-speed]");
  const yearButtons = document.querySelectorAll("[data-year]");

  btnPlayPause.addEventListener("click", () => {
    setPlaying(!state.isPlaying);
  });

  slider.addEventListener("input", (e) => {
    state.simMinutes = Number(e.target.value);
    updateTimeUI();
    ParticleOverlay.renderFrame();
  });

  const commitTimeInput = () => {
    const parsed = parseTimeInput(timeInput.value);
    if (parsed === null) {
      timeInput.classList.add("invalid");
      return;
    }
    timeInput.classList.remove("invalid");
    state.simMinutes = parsed;
    updateTimeUI();
    ParticleOverlay.renderFrame();
  };

  timeInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      commitTimeInput();
      timeInput.blur();
    }
  });
  timeInput.addEventListener("blur", commitTimeInput);

  speedButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      state.speed = Number(btn.dataset.speed);
      speedButtons.forEach((b) => b.classList.toggle("active", b === btn));
    });
  });

  yearButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      state.year = Number(btn.dataset.year);
      activeWeather = "real";
      yearButtons.forEach((b) => b.classList.toggle("active", b === btn));
      updateTimeUI();
      ParticleOverlay.renderFrame();
    });
  });

  // Colapsar / expandir barra inferior
  const controlBar = document.querySelector(".control-bar");
  const btnCollapse = document.getElementById("btn-collapse-bar");
  const btnExpand = document.getElementById("btn-expand-bar");

  if (btnCollapse && btnExpand && controlBar) {
    btnCollapse.addEventListener("click", () => {
      controlBar.hidden = true;
      btnExpand.hidden = false;
    });
    btnExpand.addEventListener("click", () => {
      btnExpand.hidden = true;
      controlBar.hidden = false;
    });
  }

  // Atajo Espacio para Play/Pausa (excepto cuando se escribe en el casillero de hora)
  window.addEventListener("keydown", (e) => {
    if (e.code === "Space" && document.activeElement !== timeInput) {
      e.preventDefault();
      setPlaying(!state.isPlaying);
    }
  });

  // Panel móvil colapsable de Capas / Leyenda
  const mobileLayersBtn = document.getElementById("btn-mobile-layers");
  const mobileCloseBtn = document.getElementById("btn-close-mobile-layers");
  const legendPanel = document.getElementById("hud-legend-panel");
  if (mobileLayersBtn && legendPanel) {
    mobileLayersBtn.addEventListener("click", () => {
      const open = legendPanel.classList.toggle("mobile-open");
      mobileLayersBtn.setAttribute("aria-expanded", String(open));
    });
  }
  if (mobileCloseBtn && legendPanel && mobileLayersBtn) {
    mobileCloseBtn.addEventListener("click", () => {
      legendPanel.classList.remove("mobile-open");
      mobileLayersBtn.setAttribute("aria-expanded", "false");
    });
  }

  // Toggle panel KPIs
  const btnToggleKpi = document.getElementById("btn-toggle-kpi");
  const kpiPanel = document.getElementById("kpi-panel");
  if (btnToggleKpi && kpiPanel) {
    btnToggleKpi.addEventListener("click", () => {
      const isMobile = window.matchMedia("(max-width: 768px)").matches;
      if (isMobile) {
        const open = kpiPanel.classList.toggle("mobile-open");
        btnToggleKpi.setAttribute("aria-expanded", String(open));
      } else {
        const nextHidden = !kpiPanel.hidden;
        kpiPanel.hidden = nextHidden;
        btnToggleKpi.setAttribute("aria-expanded", String(!nextHidden));
      }
    });
  }

  // Selector de Mes ("all" = Todo el año, o 1..12)
  const monthSelect = document.getElementById("month-select");
  if (monthSelect) {
    monthSelect.addEventListener("change", (e) => {
      state.month = e.target.value === "all" ? "all" : Number(e.target.value);
      activeWeather = "real";
      updateTimeUI();
      ParticleOverlay.renderFrame();
    });
  }

  // Escenarios climáticos relativos al mes seleccionado
  document.querySelectorAll("[data-weather]").forEach((btn) => {
    btn.addEventListener("click", () => applyWeatherScenario(btn.dataset.weather));
  });
  loadWeatherMonthlyScenarios();
  applyWeatherScenario("real");

  // Botón móvil KPIs (bottom sheet)
  const mobileKpisBtn = document.getElementById("btn-mobile-kpis");
  const mobileCloseKpisBtn = document.getElementById("btn-close-mobile-kpis");
  if (mobileKpisBtn && kpiPanel) {
    mobileKpisBtn.addEventListener("click", () => {
      const open = kpiPanel.classList.toggle("mobile-open");
      mobileKpisBtn.setAttribute("aria-expanded", String(open));
    });
  }
  if (mobileCloseKpisBtn && kpiPanel && mobileKpisBtn) {
    mobileCloseKpisBtn.addEventListener("click", () => {
      kpiPanel.classList.remove("mobile-open");
      mobileKpisBtn.setAttribute("aria-expanded", "false");
    });
  }
}

document.addEventListener("DOMContentLoaded", () => {
  initMap();
  bindControls();
  updateTimeUI();
  loadSimulationData();
});
