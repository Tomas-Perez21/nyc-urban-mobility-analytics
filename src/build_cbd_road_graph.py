"""
Descarga las vías vehiculares principales del CBD de Manhattan desde OpenStreetMap
(Overpass API) y construye un grafo compacto y conexo en web/data/cbd_road_graph.json.
"""

import json
import math
import urllib.parse
import urllib.request
from collections import defaultdict, deque
from pathlib import Path

BBOX = "40.698,-74.025,40.772,-73.968"
HIGHWAY_TYPES = "motorway|trunk|primary|secondary"
OUTPUT_PATH = Path("web/data/cbd_road_graph.json")

OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
]

QUERY = f"""
[out:json][timeout:60];
(
  way["highway"~"^({HIGHWAY_TYPES})$"]({BBOX});
);
out body;
>;
out skel qt;
"""


def fetch_overpass_data() -> dict:
    encoded = urllib.parse.urlencode({"data": QUERY}).encode("utf-8")
    last_err = None
    for endpoint in OVERPASS_ENDPOINTS:
        try:
            print(f"Consultando Overpass API: {endpoint} ...")
            req = urllib.request.Request(
                endpoint,
                data=encoded,
                headers={"User-Agent": "UrbanTrafficAnalytics/1.0"},
            )
            with urllib.request.urlopen(req, timeout=75) as resp:
                raw = resp.read().decode("utf-8")
            data = json.loads(raw)
            print(f"Recibidos {len(data.get('elements', []))} elementos OSM.")
            return data
        except Exception as exc:
            print(f"Fallo en {endpoint}: {exc}")
            last_err = exc
    raise RuntimeError(f"No se pudo descargar de Overpass API: {last_err}")


def approx_dist_deg(a: tuple[float, float], b: tuple[float, float]) -> float:
    dy = b[0] - a[0]
    dx = (b[1] - a[1]) * 0.758  # cos(40.73°)
    return math.hypot(dy, dx)


def build_graph(osm_data: dict) -> dict:
    raw_nodes: dict[int, tuple[float, float]] = {}
    ways: list[dict] = []

    for el in osm_data.get("elements", []):
        t = el.get("type")
        if t == "node":
            raw_nodes[el["id"]] = (round(float(el["lat"]), 5), round(float(el["lon"]), 5))
        elif t == "way":
            tags = el.get("tags", {})
            hw = tags.get("highway", "")
            if hw in {"motorway", "trunk", "primary", "secondary"} and el.get("nodes"):
                ways.append({
                    "id": el["id"],
                    "highway": hw,
                    "oneway": tags.get("oneway", "no"),
                    "nodes": el["nodes"],
                })

    # Construir aristas dirigidas respetando la etiqueta oneway de OpenStreetMap
    adj_undirected: dict[int, list[int]] = defaultdict(list)
    edge_meta: dict[tuple[int, int], int] = {}

    for way in ways:
        is_hwy = 1 if way["highway"] in {"motorway", "trunk"} else 0
        oneway = str(way.get("oneway", "no")).strip().lower()
        nds = way["nodes"]
        for i in range(len(nds) - 1):
            u, v = nds[i], nds[i + 1]
            if u == v or u not in raw_nodes or v not in raw_nodes:
                continue

            if oneway in {"yes", "1", "true"}:
                directed_pairs = [(u, v)]
            elif oneway == "-1":
                directed_pairs = [(v, u)]
            else:
                directed_pairs = [(u, v), (v, u)]

            for a, b in directed_pairs:
                key = (a, b)
                if key not in edge_meta:
                    edge_meta[key] = is_hwy
                elif is_hwy:
                    edge_meta[key] = 1

            adj_undirected[u].append(v)
            adj_undirected[v].append(u)

    if not adj_undirected:
        raise RuntimeError("No se encontraron aristas viales en la respuesta de Overpass.")

    # Conservar la componente conexa principal (débilmente conexa para no perder avenidas oneway)
    visited: set[int] = set()
    largest_comp: set[int] = set()

    for start in adj_undirected:
        if start in visited:
            continue
        comp: set[int] = set()
        q = deque([start])
        visited.add(start)
        while q:
            u = q.popleft()
            comp.add(u)
            for v in adj_undirected[u]:
                if v not in visited:
                    visited.add(v)
                    q.append(v)
        if len(comp) > len(largest_comp):
            largest_comp = comp

    print(
        f"Nodos totales con aristas: {len(adj_undirected)} | "
        f"Componente conexa principal: {len(largest_comp)} nodos"
    )

    # Reindexar nodos de 0..N-1 para JSON liviano
    sorted_ids = sorted(largest_comp)
    id_to_idx = {nid: idx for idx, nid in enumerate(sorted_ids)}
    nodes_out = [[raw_nodes[nid][0], raw_nodes[nid][1]] for nid in sorted_ids]

    edges_out = []
    for (u, v), is_hwy in edge_meta.items():
        if u in id_to_idx and v in id_to_idx:
            d = approx_dist_deg(raw_nodes[u], raw_nodes[v])
            if d > 1e-6:
                edges_out.append([id_to_idx[u], id_to_idx[v], round(d, 6), is_hwy])

    return {
        "meta": {
            "source": "OpenStreetMap Overpass API",
            "bbox": BBOX,
            "highways": HIGHWAY_TYPES.split("|"),
            "node_count": len(nodes_out),
            "edge_count": len(edges_out),
        },
        "nodes": nodes_out,
        "edges": edges_out,
    }


def main() -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    osm_data = fetch_overpass_data()
    graph = build_graph(osm_data)
    OUTPUT_PATH.write_text(
        json.dumps(graph, separators=(",", ":")),
        encoding="utf-8",
    )
    size_kb = OUTPUT_PATH.stat().st_size / 1024
    print(
        f"Guardado {OUTPUT_PATH} — "
        f"{graph['meta']['node_count']} nodos, "
        f"{graph['meta']['edge_count']} aristas ({size_kb:.1f} KB)."
    )


if __name__ == "__main__":
    main()
