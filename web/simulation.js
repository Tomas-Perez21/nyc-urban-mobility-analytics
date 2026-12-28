/**
 * NYC Congestion Pricing Simulator — Paso 2 (Red vial real OpenStreetMap)
 * Carga web/data/cbd_road_graph.json (extraído de Overpass API) y enruta
 * estrictamente el 100% de los vehículos por las aristas reales de las calles.
 */

const SUBWAY_STATIONS = [
  { id: "times_sq", name: "Times Sq–42 St", lines: "1 · 2 · 3 · 7 · N · Q · R · W · S", coords: [40.7559, -73.9870], weight: 1.0 },
  { id: "grand_central", name: "Grand Central–42 St", lines: "4 · 5 · 6 · 7 · S", coords: [40.7527, -73.9772], weight: 0.96 },
  { id: "penn_station", name: "34 St–Penn Station", lines: "1 · 2 · 3 · A · C · E", coords: [40.7506, -73.9910], weight: 0.92 },
  { id: "herald_sq", name: "34 St–Herald Sq", lines: "B · D · F · M · N · Q · R · W", coords: [40.7496, -73.9878], weight: 0.90 },
  { id: "union_sq", name: "14 St–Union Sq", lines: "4 · 5 · 6 · L · N · Q · R · W", coords: [40.7359, -73.9911], weight: 0.85 },
  { id: "fulton_st", name: "Fulton St", lines: "2 · 3 · 4 · 5 · A · C · J · Z", coords: [40.7102, -74.0068], weight: 0.78 },
  { id: "chambers_st", name: "Chambers St", lines: "1 · 2 · 3 · A · C", coords: [40.7155, -74.0092], weight: 0.62 },
  { id: "canal_st", name: "Canal St", lines: "6 · J · N · Q · R · W · Z", coords: [40.7188, -74.0001], weight: 0.68 },
  { id: "bryant_park", name: "42 St–Bryant Park / 5 Av", lines: "7 · B · D · F · M", coords: [40.7542, -73.9846], weight: 0.76 },
  { id: "columbus_circle", name: "59 St–Columbus Circle", lines: "1 · A · B · C · D", coords: [40.7681, -73.9819], weight: 0.80 },
  { id: "lex_59", name: "Lexington Av / 59 St", lines: "4 · 5 · 6 · N · R · W", coords: [40.7625, -73.9679], weight: 0.74 },
  { id: "w4_wash_sq", name: "W 4 St–Wash Sq", lines: "A · B · C · D · E · F · M", coords: [40.7323, -74.0005], weight: 0.72 },
  { id: "astor_pl", name: "Astor Pl", lines: "6", coords: [40.7301, -73.9910], weight: 0.52 },
  { id: "bowling_green", name: "Bowling Green", lines: "4 · 5", coords: [40.7048, -74.0140], weight: 0.56 },
];

// 4 Puentes con bicisenda (orígenes/destinos de Citi Bike junto a nodos de Subte)
const BIKE_BRIDGE_IDS = new Set([
  "brooklyn_bridge",
  "manhattan_bridge",
  "williamsburg_bridge",
  "queensboro_bridge",
]);

// Pares origen-destino reales para construir las rutas fijas de Colectivos MTA sobre el grafo OSM
const BUS_CORRIDOR_ANCHORS = [
  [[40.7048, -74.0140], [40.7681, -73.9819]], // Broadway / Bowling Green ↔ Columbus Circle
  [[40.7135, -73.9890], [40.7625, -73.9679]], // East Side / Lexington ↔ 59th St
  [[40.7155, -74.0092], [40.7691, -73.9885]], // West Side / Chambers ↔ 57th St
  [[40.7618, -74.0002], [40.7478, -73.9690]], // 42nd St crosstown
  [[40.7568, -74.0031], [40.7435, -73.9722]], // 34th St crosstown
  [[40.7478, -74.0074], [40.7365, -73.9780]], // 23rd St crosstown
  [[40.7418, -74.0085], [40.7285, -73.9735]], // 14th St crosstown
  [[40.7263, -74.0102], [40.7125, -73.9765]], // Canal St crosstown
];

// Paleta de colores por modo
const MODE_COLORS = {
  car: "#e2e8f0",
  taxi: "#facc15",
  app: "#a855f7",
  bus: "#3b82f6",
  bike_member: "#10b981",
  bike_casual: "#5eead4",
  subway: "#22d3ee",
};

// Velocidades visuales pausadas (manteniendo proporción: autos/apps > taxis > colectivos > bicis)
const MODE_SPEEDS = {
  car: 0.0028,
  app: 0.0026,
  taxi: 0.0022,
  bus: 0.0014,
  bike_member: 0.0010,
  bike_casual: 0.0008,
};

function randItem(arr) {
  return arr[Math.floor(Math.random() * arr.length)];
}

function lerp(a, b, t) {
  return a + (b - a) * t;
}

function distLatLng(a, b) {
  const dy = b[0] - a[0];
  const dx = (b[1] - a[1]) * 0.758; // cos(40.73°)
  return Math.hypot(dy, dx);
}

function computePathLengths(path) {
  const segLens = [];
  let total = 0;
  for (let i = 0; i < path.length - 1; i++) {
    const d = distLatLng(path[i], path[i + 1]);
    segLens.push(d);
    total += d;
  }
  return { segLens, total: Math.max(total, 1e-6) };
}

function samplePath(path, segLens, distance) {
  let acc = 0;
  for (let i = 0; i < segLens.length; i++) {
    const len = segLens[i];
    if (acc + len >= distance || i === segLens.length - 1) {
      const t = len > 0 ? Math.min(1, Math.max(0, (distance - acc) / len)) : 0;
      const p0 = path[i];
      const p1 = path[i + 1];
      return {
        lat: lerp(p0[0], p1[0], t),
        lng: lerp(p0[1], p1[1], t),
        dLat: p1[0] - p0[0],
        dLng: p1[1] - p0[1],
      };
    }
    acc += len;
  }
  return { lat: path[0][0], lng: path[0][1], dLat: 0, dLng: 0 };
}

/**
 * Min-heap binario liviano para ejecutar Dijkstra en <1 ms sobre grafos OSM.
 */
class MinHeap {
  constructor() {
    this.data = [];
  }
  get size() {
    return this.data.length;
  }
  push(node, priority) {
    this.data.push({ node, priority });
    this._bubbleUp(this.data.length - 1);
  }
  pop() {
    const top = this.data[0];
    const last = this.data.pop();
    if (this.data.length > 0) {
      this.data[0] = last;
      this._sinkDown(0);
    }
    return top;
  }
  _bubbleUp(i) {
    while (i > 0) {
      const p = (i - 1) >> 1;
      if (this.data[p].priority <= this.data[i].priority) break;
      [this.data[p], this.data[i]] = [this.data[i], this.data[p]];
      i = p;
    }
  }
  _sinkDown(i) {
    const n = this.data.length;
    while (true) {
      let smallest = i;
      const l = (i << 1) + 1;
      const r = l + 1;
      if (l < n && this.data[l].priority < this.data[smallest].priority) smallest = l;
      if (r < n && this.data[r].priority < this.data[smallest].priority) smallest = r;
      if (smallest === i) break;
      [this.data[i], this.data[smallest]] = [this.data[smallest], this.data[i]];
      i = smallest;
    }
  }
}

/**
 * Simulador multimodal superpuesto en Canvas 2D sobre Leaflet.
 */
const TrafficSimulation = {
  map: null,
  canvas: null,
  ctx: null,
  width: 0,
  height: 0,
  dpr: 1,
  portals: [],
  subwayMarkers: [],
  particles: [],
  spawnAcc: { car: 0, taxi: 0, app: 0, bus: 0, bike: 0 },
  pulsePhase: 0,
  weatherBikeFactor: 1.0,
  // Grafo real OpenStreetMap
  graphReady: false,
  graphNodes: [],      // [[lat, lng], ...]
  graphAdj: [],        // Array<Array<{ to, weight, isHwy }>>
  portalNodeIds: [],   // índice de nodo OSM por portal
  subwayNodeIds: [],   // índice de nodo OSM por estación de Subte
  bikeBridgeNodeIds: [], // índice de nodo OSM por puente con bicisenda
  busRoutes: [],       // Array<Array<[lat, lng]>>
  enabledLayers: {
    subway: true,
    car: true,
    taxi: true,
    app: true,
    bus: true,
    bike: true,
  },
  maxParticles: {
    car: 58,
    taxi: 64,
    app: 72,
    bus: 22,
    bike: 48,
  },

  init(mapInstance, portalsList) {
    this.map = mapInstance;
    this.portals = portalsList;
    this.canvas = document.getElementById("sim-canvas");
    this.ctx = this.canvas.getContext("2d");

    this.resize();
    this.createSubwayHitTargets();
    this.bindLayerToggles();
    this.loadRoadGraph();

    window.addEventListener("resize", () => this.resize());
    this.map.on("move zoom viewreset resize", () => this.render());
  },

  async loadRoadGraph() {
    const candidates = [
      "./data/cbd_road_graph.json",
      "./web/data/cbd_road_graph.json",
    ];
    for (const url of candidates) {
      try {
        const res = await fetch(url, { cache: "no-cache" });
        if (!res.ok) continue;
        const json = await res.json();
        if (!json?.nodes?.length || !json?.edges?.length) continue;
        this.buildRoadGraph(json);
        return;
      } catch {
        // Probar siguiente ruta
      }
    }
    console.warn("No se pudo cargar cbd_road_graph.json; los vehículos no se generan fuera de la red.");
  },

  buildRoadGraph(json) {
    this.graphNodes = json.nodes;
    const n = this.graphNodes.length;
    this.graphAdj = Array.from({ length: n }, () => []);

    for (let i = 0; i < json.edges.length; i++) {
      const [u, v, w, isHwy] = json.edges[i];
      if (u >= n || v >= n) continue;
      // Arista dirigida estricta u -> v (respetando oneway de OpenStreetMap)
      this.graphAdj[u].push({ to: v, weight: w, isHwy: Boolean(isHwy) });
    }

    // Anclar los 8 portales, 14 estaciones de Subte y 4 puentes bici a su nodo OSM más cercano
    this.portalNodeIds = this.portals.map((p) => this.findNearestNode(p.coords));
    this.subwayNodeIds = SUBWAY_STATIONS.map((s) => this.findNearestNode(s.coords));
    this.bikeBridgeNodeIds = this.portals
      .filter((p) => BIKE_BRIDGE_IDS.has(p.id))
      .map((p) => this.findNearestNode(p.coords));

    // Precalcular rutas fijas de Colectivos MTA sobre aristas reales de OSM
    this.busRoutes = BUS_CORRIDOR_ANCHORS.map(([a, b]) => {
      const u = this.findNearestNode(a);
      const v = this.findNearestNode(b);
      return this.findStreetPath(u, v, false);
    }).filter((path) => path && path.length >= 2);

    this.graphReady = true;
    this.seedInitialParticles();
  },

  findNearestNode(coords) {
    let bestIdx = 0;
    let bestDist = Infinity;
    for (let i = 0; i < this.graphNodes.length; i++) {
      const d = distLatLng(this.graphNodes[i], coords);
      if (d < bestDist) {
        bestDist = d;
        bestIdx = i;
      }
    }
    return bestIdx;
  },

  /**
   * Dijkstra rápido con min-heap sobre las aristas reales de OpenStreetMap.
   */
  findStreetPath(startIdx, endIdx, preferHighways = false) {
    if (startIdx === endIdx || !this.graphAdj[startIdx] || !this.graphAdj[endIdx]) {
      return null;
    }
    const n = this.graphNodes.length;
    const dist = new Float64Array(n);
    dist.fill(Infinity);
    const prev = new Int32Array(n);
    prev.fill(-1);
    const visited = new Uint8Array(n);

    dist[startIdx] = 0;
    const heap = new MinHeap();
    heap.push(startIdx, 0);

    while (heap.size > 0) {
      const { node: u } = heap.pop();
      if (visited[u]) continue;
      if (u === endIdx) break;
      visited[u] = 1;

      const edges = this.graphAdj[u];
      for (let i = 0; i < edges.length; i++) {
        const e = edges[i];
        if (visited[e.to]) continue;
        let cost = e.weight;
        if (preferHighways) {
          cost *= e.isHwy ? 0.52 : 1.35;
        }
        const alt = dist[u] + cost;
        if (alt < dist[e.to]) {
          dist[e.to] = alt;
          prev[e.to] = u;
          heap.push(e.to, alt);
        }
      }
    }

    if (prev[endIdx] === -1) return null;
    const path = [];
    let cur = endIdx;
    while (cur !== -1) {
      path.push(this.graphNodes[cur]);
      cur = prev[cur];
    }
    return path.reverse();
  },

  resize() {
    if (!this.map || !this.canvas) return;
    const size = this.map.getSize();
    this.dpr = Math.min(window.devicePixelRatio || 1, 2);
    this.width = size.x;
    this.height = size.y;
    this.canvas.width = Math.floor(size.x * this.dpr);
    this.canvas.height = Math.floor(size.y * this.dpr);
    this.canvas.style.width = `${size.x}px`;
    this.canvas.style.height = `${size.y}px`;
    this.ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    this.render();
  },

  createSubwayHitTargets() {
    this.subwayMarkers = SUBWAY_STATIONS.map((station) => {
      const marker = L.circleMarker(station.coords, {
        radius: 10,
        opacity: 0,
        fillOpacity: 0,
        interactive: true,
      }).addTo(this.map);

      marker.bindTooltip(
        () => {
          const hour = Math.floor(state.simMinutes / 60) % 24;
          const idx = this.getSubwayHourlyRatio(hour, state.year);
          const pct = Math.round(idx * station.weight * 100);
          return `
            <div class="tt-title">${station.name}</div>
            <div class="tt-meta">Subte MTA · Líneas ${station.lines}</div>
            <div class="tt-meta" style="color:#67e8f9;margin-top:3px;">
              Demanda relativa (${formatHour(hour * 60)}, ${state.year}): ${pct}% del pico
            </div>
          `;
        },
        { className: "nyc-tooltip", direction: "top", offset: [0, -8] }
      );
      return { station, marker };
    });
  },

  bindLayerToggles() {
    const checkboxes = document.querySelectorAll("[data-layer-toggle]");
    checkboxes.forEach((cb) => {
      const key = cb.dataset.layerToggle;
      cb.addEventListener("change", () => {
        this.enabledLayers[key] = cb.checked;
        if (key === "subway") {
          this.subwayMarkers.forEach(({ marker }) => {
            marker.setStyle({ interactive: cb.checked });
            const el = marker.getElement?.();
            if (el) el.style.pointerEvents = cb.checked ? "auto" : "none";
          });
        }
        this.render();
      });
    });
  },

  // --- Lectura de perfiles horarios reales desde state.simData ---

  getBridgeTotalNormalized(hour, year) {
    const bt = state.simData?.hourly_profiles?.bridges_tunnels;
    const key = year === 2024 ? "vehicles_2024" : "vehicles_2025";
    if (!bt?.inbound || !bt?.outbound) return this.fallbackCurve(hour, 0.25, 1.0);
    const inRow = bt.inbound.find((r) => r.hour === hour);
    const outRow = bt.outbound.find((r) => r.hour === hour);
    if (!inRow || !outRow) return 0.5;
    const val = (inRow[key] || 0) + (outRow[key] || 0);
    return Math.min(1.1, Math.max(0.08, val / 5_850_000));
  },

  getTaxiNormalized(hour, year) {
    const mob = state.simData?.hourly_profiles?.mobility_base_2024_01?.hourly;
    const yoyPct =
      state.simData?.annual_kpis?.taxi_vs_apps?.by_segment?.Yellow_Taxi__CBD_Tarifado
        ?.yoy_viajes_pct ?? 13.37;
    const yearFactor = year === 2025 ? 1 + yoyPct / 100 : 1.0;
    if (!mob) return this.fallbackCurve(hour, 0.15, 0.9) * yearFactor;
    const row = mob.find((r) => r.hour === hour);
    const base = row ? row.yellow_taxi_trips / 210_000 : 0.5;
    return Math.min(1.25, Math.max(0.06, base * yearFactor));
  },

  getAppsNormalized(hour, year) {
    const mob = state.simData?.hourly_profiles?.mobility_base_2024_01?.hourly;
    const yoyPct =
      state.simData?.annual_kpis?.taxi_vs_apps?.by_segment?.Apps_FHVHV__CBD_Tarifado
        ?.yoy_viajes_pct ?? -3.77;
    const yearFactor = year === 2025 ? 1 + yoyPct / 100 : 1.0;
    if (!mob) return this.fallbackCurve(hour, 0.2, 0.95) * yearFactor;
    const row = mob.find((r) => r.hour === hour);
    const base = row ? row.yellow_taxi_trips / 205_000 : 0.55;
    return Math.min(1.15, Math.max(0.08, base * yearFactor));
  },

  getBusNormalized(hour, year) {
    const bus = state.simData?.hourly_profiles?.mta_bus?.hourly;
    const key = year === 2024 ? "manhattan_2024" : "manhattan_2025";
    if (!bus) return this.fallbackCurve(hour, 0.15, 1.0);
    const row = bus.find((r) => r.hour === hour);
    if (!row) return 0.5;
    return Math.min(1.15, Math.max(0.08, row[key] / 7_550_000));
  },

  getSubwayHourlyRatio(hour, year) {
    const mob = state.simData?.hourly_profiles?.mobility_base_2024_01?.hourly;
    const yoyPct =
      state.simData?.annual_kpis?.subway_and_bike?.yoy_pct?.pasajeros_subte ?? 7.6;
    const yearFactor = year === 2025 ? 1 + yoyPct / 100 : 1.0;
    if (!mob) return Math.min(1, this.fallbackCurve(hour, 0.12, 1.0) * yearFactor);
    const row = mob.find((r) => r.hour === hour);
    const base = row ? row.subway_ridership / 9_050_000 : 0.4;
    return Math.min(1.15, Math.max(0.08, base * yearFactor));
  },

  getBikeNormalized(hour, year) {
    const mob = state.simData?.hourly_profiles?.mobility_base_2024_01?.hourly;
    const memYoy =
      state.simData?.annual_kpis?.subway_and_bike?.yoy_pct?.viajes_bici_member ?? 5.7;
    const casYoy =
      state.simData?.annual_kpis?.subway_and_bike?.yoy_pct?.viajes_bici_casual ?? -6.63;
    if (!mob) {
      const f = this.fallbackCurve(hour, 0.08, 0.9);
      return { member: f * (year === 2025 ? 1.057 : 1), casual: f * 0.25 * (year === 2025 ? 0.934 : 1) };
    }
    const row = mob.find((r) => r.hour === hour);
    if (!row) return { member: 0.3, casual: 0.08 };
    const member = (row.bike_member_trips / 155_000) * (year === 2025 ? 1 + memYoy / 100 : 1);
    const casual = (row.bike_casual_trips / 155_000) * (year === 2025 ? 1 + casYoy / 100 : 1);
    return {
      member: Math.min(1.1, Math.max(0.03, member)),
      casual: Math.min(0.45, Math.max(0.01, casual)),
    };
  },

  fallbackCurve(hour, minV, maxV) {
    const am = Math.exp(-Math.pow((hour - 8) / 2.6, 2));
    const pm = Math.exp(-Math.pow((hour - 17.5) / 3.0, 2));
    return minV + Math.min(1, am * 0.85 + pm * 0.95) * (maxV - minV);
  },

  // --- Generación estricta de rutas sobre las aristas reales de OSM ---

  spawnCar() {
    if (!this.graphReady || this.portalNodeIds.length < 2) return;
    const s = randItem(this.portalNodeIds);
    let e = randItem(this.portalNodeIds);
    let guard = 0;
    while (s === e && guard < 6) {
      e = randItem(this.portalNodeIds);
      guard++;
    }
    const path = this.findStreetPath(s, e, Math.random() < 0.6);
    if (!path) return;
    this.addParticle("car", path, MODE_COLORS.car, MODE_SPEEDS.car * (0.88 + Math.random() * 0.26));
  },

  spawnTaxiOrApp(mode) {
    if (!this.graphReady) return;
    const n = this.graphNodes.length;
    if (n < 2) return;

    let s;
    let e;
    if (Math.random() < 0.16 && this.portalNodeIds.length > 0) {
      const pNode = randItem(this.portalNodeIds);
      const randNode = Math.floor(Math.random() * n);
      if (Math.random() < 0.5) {
        s = pNode;
        e = randNode;
      } else {
        s = randNode;
        e = pNode;
      }
    } else {
      s = Math.floor(Math.random() * n);
      e = Math.floor(Math.random() * n);
    }
    const path = this.findStreetPath(s, e, false);
    if (!path) return;
    const color = mode === "taxi" ? MODE_COLORS.taxi : MODE_COLORS.app;
    const baseSpeed = mode === "taxi" ? MODE_SPEEDS.taxi : MODE_SPEEDS.app;
    this.addParticle(mode, path, color, baseSpeed * (0.86 + Math.random() * 0.28));
  },

  spawnBus() {
    if (!this.graphReady || !this.busRoutes.length) return;
    const baseRoute = randItem(this.busRoutes);
    const path = Math.random() < 0.5 ? baseRoute : [...baseRoute].reverse();
    this.addParticle("bus", path, MODE_COLORS.bus, MODE_SPEEDS.bus * (0.9 + Math.random() * 0.2));
  },

  spawnBike(bikeSubtype) {
    if (!this.graphReady) return;
    const endpoints = [...this.subwayNodeIds, ...this.bikeBridgeNodeIds];
    if (endpoints.length < 2) return;

    const s = randItem(endpoints);
    let e = randItem(endpoints);
    let guard = 0;
    while (s === e && guard < 6) {
      e = randItem(endpoints);
      guard++;
    }
    const path = this.findStreetPath(s, e, false);
    if (!path) return;
    const isMember = bikeSubtype === "member";
    const color = isMember ? MODE_COLORS.bike_member : MODE_COLORS.bike_casual;
    const speed = isMember ? MODE_SPEEDS.bike_member : MODE_SPEEDS.bike_casual;
    this.addParticle("bike", path, color, speed * (0.88 + Math.random() * 0.24), bikeSubtype);
  },

  addParticle(mode, path, color, speed, subtype = null) {
    if (!path || path.length < 2) return;
    const { segLens, total } = computePathLengths(path);
    if (total < 0.002) return;
    this.particles.push({
      mode,
      subtype,
      color,
      path,
      segLens,
      totalLen: total,
      dist: 0,
      speed,
      alpha: 0,
    });
  },

  countByMode(mode) {
    let c = 0;
    for (let i = 0; i < this.particles.length; i++) {
      if (this.particles[i].mode === mode) c++;
    }
    return c;
  },

  seedInitialParticles() {
    if (!this.graphReady) return;
    // Evitar duplicar seeds si ya hay partículas
    if (this.particles.length > 0) return;

    const hour = Math.floor(state.simMinutes / 60) % 24;
    const year = state.year;

    const seeds = {
      car: Math.round(this.getBridgeTotalNormalized(hour, year) * 28),
      taxi: Math.round(this.getTaxiNormalized(hour, year) * 32),
      app: Math.round(this.getAppsNormalized(hour, year) * 36),
      bus: Math.round(this.getBusNormalized(hour, year) * 12),
      bike: Math.round(this.getBikeNormalized(hour, year).member * 22),
    };

    for (let i = 0; i < seeds.car; i++) this.spawnCar();
    for (let i = 0; i < seeds.taxi; i++) this.spawnTaxiOrApp("taxi");
    for (let i = 0; i < seeds.app; i++) this.spawnTaxiOrApp("app");
    for (let i = 0; i < seeds.bus; i++) this.spawnBus();
    for (let i = 0; i < seeds.bike; i++) {
      this.spawnBike(Math.random() < 0.78 ? "member" : "casual");
    }

    this.particles.forEach((p) => {
      p.dist = Math.random() * p.totalLen * 0.85;
      p.alpha = 0.85;
    });
    this.render();
  },

  update(dtSeconds, visualFactor = 1.0) {
    if (dtSeconds <= 0) return;
    this.pulsePhase += dtSeconds * 2.0;

    if (!this.graphReady) {
      this.render();
      return;
    }

    const hour = Math.floor(state.simMinutes / 60) % 24;
    const year = state.year;

    const carTarget = this.getBridgeTotalNormalized(hour, year) * this.maxParticles.car;
    const taxiTarget = this.getTaxiNormalized(hour, year) * this.maxParticles.taxi;
    const appTarget = this.getAppsNormalized(hour, year) * this.maxParticles.app;
    const busTarget = this.getBusNormalized(hour, year) * this.maxParticles.bus;
    const bikeNorm = this.getBikeNormalized(hour, year);
    const bikeTotalNorm = (bikeNorm.member + bikeNorm.casual) * this.weatherBikeFactor;
    const bikeTarget = Math.min(this.maxParticles.bike, bikeTotalNorm * 40);

    const trySpawn = (mode, target, rateFactor, spawnFn) => {
      if (!this.enabledLayers[mode]) return;
      const active = this.countByMode(mode);
      if (active >= this.maxParticles[mode]) return;
      const deficit = Math.max(0, target - active);
      const rate = Math.min(6, deficit * rateFactor);
      this.spawnAcc[mode] += rate * dtSeconds;
      while (this.spawnAcc[mode] >= 1) {
        this.spawnAcc[mode] -= 1;
        spawnFn();
      }
    };

    trySpawn("car", carTarget, 0.35, () => this.spawnCar());
    trySpawn("taxi", taxiTarget, 0.4, () => this.spawnTaxiOrApp("taxi"));
    trySpawn("app", appTarget, 0.4, () => this.spawnTaxiOrApp("app"));
    trySpawn("bus", busTarget, 0.25, () => this.spawnBus());
    trySpawn("bike", bikeTarget, 0.32, () => {
      const memProb = bikeNorm.member / Math.max(bikeTotalNorm, 0.01);
      this.spawnBike(Math.random() < memProb ? "member" : "casual");
    });

    const fadeEdge = 0.0038;
    const moveDt = dtSeconds * visualFactor;
    for (let i = this.particles.length - 1; i >= 0; i--) {
      const p = this.particles[i];
      p.dist += p.speed * moveDt;

      const remaining = p.totalLen - p.dist;
      if (p.dist < fadeEdge) {
        p.alpha = Math.min(1, p.dist / fadeEdge);
      } else if (remaining < fadeEdge) {
        p.alpha = Math.max(0, remaining / fadeEdge);
      } else {
        p.alpha = 1;
      }

      if (p.dist >= p.totalLen) {
        this.particles.splice(i, 1);
      }
    }

    this.render();
  },

  render() {
    if (!this.ctx || !this.map) return;
    const ctx = this.ctx;
    ctx.clearRect(0, 0, this.width, this.height);

    const zoom = this.map.getZoom();
    const isLowZoom = zoom <= 13.1;
    const zoomScale = Math.min(1.5, Math.max(0.75, (zoom - 12) * 0.44));

    // 1. Estaciones de Subte MTA
    if (this.enabledLayers.subway) {
      const hour = Math.floor(state.simMinutes / 60) % 24;
      const ratio = this.getSubwayHourlyRatio(hour, state.year);
      const pulse = 0.5 + 0.5 * Math.sin(this.pulsePhase);

      ctx.save();
      for (let i = 0; i < SUBWAY_STATIONS.length; i++) {
        const s = SUBWAY_STATIONS[i];
        const pt = this.map.latLngToContainerPoint(s.coords);
        if (pt.x < -30 || pt.x > this.width + 30 || pt.y < -30 || pt.y > this.height + 30) {
          continue;
        }

        const intensity = Math.min(1, ratio * s.weight);
        const coreR = (isLowZoom ? 2.4 : 3.2) * zoomScale + intensity * 2.2;
        const glowR = coreR * (2.6 + pulse * 0.55);

        const grad = ctx.createRadialGradient(pt.x, pt.y, coreR * 0.2, pt.x, pt.y, glowR);
        grad.addColorStop(0, `rgba(34, 211, 238, ${0.32 + intensity * 0.35})`);
        grad.addColorStop(1, "rgba(34, 211, 238, 0)");

        ctx.fillStyle = grad;
        ctx.beginPath();
        ctx.arc(pt.x, pt.y, glowR, 0, Math.PI * 2);
        ctx.fill();

        ctx.fillStyle = MODE_COLORS.subway;
        ctx.globalAlpha = isLowZoom ? 0.65 + intensity * 0.25 : 0.85 + intensity * 0.15;
        ctx.beginPath();
        ctx.arc(pt.x, pt.y, coreR * 0.68, 0, Math.PI * 2);
        ctx.fill();

        if (zoom >= 13.75) {
          ctx.strokeStyle = "rgba(165, 243, 252, 0.7)";
          ctx.lineWidth = 1;
          ctx.beginPath();
          ctx.arc(pt.x, pt.y, coreR, 0, Math.PI * 2);
          ctx.stroke();
        }

        if (zoom >= 14.75) {
          ctx.globalAlpha = 0.85;
          ctx.fillStyle = "#cffafe";
          ctx.font = "600 10px Inter, system-ui, sans-serif";
          ctx.fillText(s.name, pt.x + coreR + 4, pt.y + 3);
        }
      }
      ctx.restore();
    }

    // 2. Partículas multimodales estrictamente sobre el grafo real de OpenStreetMap
    ctx.save();
    for (let i = 0; i < this.particles.length; i++) {
      const p = this.particles[i];
      if (!this.enabledLayers[p.mode]) continue;
      if (p.alpha <= 0.02) continue;

      const pos = samplePath(p.path, p.segLens, p.dist);
      const pt = this.map.latLngToContainerPoint([pos.lat, pos.lng]);
      if (pt.x < -12 || pt.x > this.width + 12 || pt.y < -12 || pt.y > this.height + 12) {
        continue;
      }

      const lodAlpha = isLowZoom ? p.alpha * 0.66 : p.alpha * 0.90;
      ctx.globalAlpha = lodAlpha;
      ctx.fillStyle = p.color;

      if (p.mode === "bus") {
        const angle = Math.atan2(-pos.dLat, pos.dLng * 0.758);
        const w = (isLowZoom ? 5.0 : 7.8) * zoomScale;
        const h = (isLowZoom ? 2.4 : 3.2) * zoomScale;
        ctx.save();
        ctx.translate(pt.x, pt.y);
        ctx.rotate(angle);
        ctx.beginPath();
        ctx.roundRect(-w / 2, -h / 2, w, h, 1.5);
        ctx.fill();
        ctx.restore();
      } else {
        let r = 1.8 * zoomScale;
        if (p.mode === "car") r = (isLowZoom ? 1.4 : 1.9) * zoomScale;
        else if (p.mode === "taxi" || p.mode === "app") r = (isLowZoom ? 1.5 : 2.0) * zoomScale;
        else if (p.mode === "bike") r = (isLowZoom ? 1.25 : 1.65) * zoomScale;

        ctx.beginPath();
        ctx.arc(pt.x, pt.y, r, 0, Math.PI * 2);
        ctx.fill();
      }
    }
    ctx.restore();
  },
};
