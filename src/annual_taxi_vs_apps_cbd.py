"""
Análisis anual consolidado (24 meses: 2024 vs. 2025): Yellow Taxis vs. Apps de Transporte
(Uber / Lyft — FHVHV) en el CBD de Manhattan frente al Resto de NYC.

Procesa en streaming vía DuckDB httpfs los 12 meses de 2024 y los 12 meses de 2025
para yellow_tripdata y fhvhv_tripdata sin descargar los Parquet crudos a disco.

Salida:
    - data/processed/annual_taxi_vs_apps_2024_2025.csv (96 filas: 2 años x 12 meses x 2 modos x 2 segmentos)
    - Resumen Anual Consolidado en consola.
"""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import time

import duckdb
import pandas as pd
import requests


PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.congestion_pricing_taxi import (  # noqa: E402
    TLC_BASE_URL,
    get_cbd_location_ids,
)

OUTPUT_CSV_PATH = (
    PROJECT_ROOT / "data" / "processed" / "annual_taxi_vs_apps_2024_2025.csv"
)


def _download_temp_parquet(url: str, dest_path: Path, retries: int = 5) -> None:
    """Descarga un Parquet en una única petición HTTP GET (evita ráfagas de Range Requests)."""
    for attempt in range(1, retries + 1):
        try:
            with requests.get(url, stream=True, timeout=180) as resp:
                if resp.status_code in (403, 429, 500, 502, 503, 504):
                    raise requests.HTTPError(
                        f"HTTP {resp.status_code} en {url}", response=resp
                    )
                resp.raise_for_status()
                with open(dest_path, "wb") as f:
                    for chunk in resp.iter_content(chunk_size=4 * 1024 * 1024):
                        if chunk:
                            f.write(chunk)
            return
        except (requests.RequestException, OSError) as exc:
            if attempt == retries:
                raise
            wait_s = 60 * attempt if "403" in str(exc) or "429" in str(exc) else attempt * 5
            print(
                f"  [Reintento {attempt}/{retries}] {exc}; esperando {wait_s}s...",
                flush=True,
            )
            time.sleep(wait_s)


def query_yellow_month(
    con: duckdb.DuckDBPyConnection,
    year: int,
    month: int,
    cbd_ids_sql: str,
) -> pd.DataFrame:
    """Agrega un mes de Yellow Taxis (CBD_Tarifado vs. Resto_NYC) usando archivo temporal."""
    url = f"{TLC_BASE_URL}/yellow_tripdata_{year}-{month:02d}.parquet"
    cbd_fee_expr = "COALESCE(cbd_congestion_fee, 0.0)" if year >= 2025 else "0.0"

    with tempfile.TemporaryDirectory() as tmp_dir:
        local_pq = Path(tmp_dir) / f"yellow_{year}_{month:02d}.parquet"
        _download_temp_parquet(url, local_pq)
        pq_sql = local_pq.as_posix()

        query = f"""
        WITH base AS (
            SELECT
                CASE
                    WHEN PULocationID IN ({cbd_ids_sql})
                      OR DOLocationID IN ({cbd_ids_sql})
                    THEN 'CBD_Tarifado'
                    ELSE 'Resto_NYC'
                END AS segmento,
                trip_distance * 1.60934 AS distancia_km,
                EPOCH(tpep_dropoff_datetime - tpep_pickup_datetime) / 60.0 AS duracion_min,
                COALESCE(fare_amount, 0.0) AS tarifa_base,
                COALESCE(tip_amount, 0.0) AS propina,
                {cbd_fee_expr} AS peaje_cbd,
                COALESCE(total_amount, 0.0) AS ticket_total
            FROM '{pq_sql}'
            WHERE trip_distance > 0
              AND trip_distance < 100
              AND tpep_dropoff_datetime > tpep_pickup_datetime
              AND EPOCH(tpep_dropoff_datetime - tpep_pickup_datetime) < 10800
        )
        SELECT
            {year} AS anio,
            {month} AS mes,
            'Yellow_Taxi' AS modo,
            segmento,
            COUNT(*) AS total_viajes,
            SUM(distancia_km) AS _sum_km,
            SUM(duracion_min) AS _sum_min,
            SUM(tarifa_base) AS _sum_base,
            SUM(propina) AS _sum_tip,
            SUM(peaje_cbd) AS _sum_cbd,
            SUM(ticket_total) AS _sum_total,
            ROUND(AVG(duracion_min), 2) AS duracion_prom_min,
            ROUND(SUM(distancia_km) / NULLIF(SUM(duracion_min) / 60.0, 0), 2) AS velocidad_prom_kmh,
            ROUND(AVG(tarifa_base), 2) AS tarifa_base_prom_usd,
            ROUND(AVG(propina), 2) AS propina_prom_usd,
            ROUND(100.0 * SUM(propina) / NULLIF(SUM(tarifa_base), 0), 2) AS tip_pct_sobre_base,
            ROUND(AVG(peaje_cbd), 2) AS peaje_cbd_prom_usd,
            ROUND(SUM(peaje_cbd), 2) AS recaudacion_cbd_total_usd,
            ROUND(AVG(ticket_total), 2) AS ticket_total_prom_usd
        FROM base
        GROUP BY segmento;
        """
        return con.execute(query).df()


def query_fhvhv_month(
    con: duckdb.DuckDBPyConnection,
    year: int,
    month: int,
    cbd_ids_sql: str,
) -> pd.DataFrame:
    """Agrega un mes de Apps FHVHV (CBD_Tarifado vs. Resto_NYC) usando archivo temporal."""
    url = f"{TLC_BASE_URL}/fhvhv_tripdata_{year}-{month:02d}.parquet"
    cbd_fee_expr = "COALESCE(cbd_congestion_fee, 0.0)" if year >= 2025 else "0.0"

    with tempfile.TemporaryDirectory() as tmp_dir:
        local_pq = Path(tmp_dir) / f"fhvhv_{year}_{month:02d}.parquet"
        _download_temp_parquet(url, local_pq)
        pq_sql = local_pq.as_posix()

        query = f"""
        WITH base AS (
            SELECT
                CASE
                    WHEN PULocationID IN ({cbd_ids_sql})
                      OR DOLocationID IN ({cbd_ids_sql})
                    THEN 'CBD_Tarifado'
                    ELSE 'Resto_NYC'
                END AS segmento,
                trip_miles * 1.60934 AS distancia_km,
                EPOCH(dropoff_datetime - pickup_datetime) / 60.0 AS duracion_min,
                COALESCE(base_passenger_fare, 0.0) AS tarifa_base,
                COALESCE(tips, 0.0) AS propina,
                {cbd_fee_expr} AS peaje_cbd,
                (
                    COALESCE(base_passenger_fare, 0.0)
                    + COALESCE(tolls, 0.0)
                    + COALESCE(bcf, 0.0)
                    + COALESCE(sales_tax, 0.0)
                    + COALESCE(congestion_surcharge, 0.0)
                    + COALESCE(airport_fee, 0.0)
                    + COALESCE(tips, 0.0)
                    + {cbd_fee_expr}
                ) AS ticket_total
            FROM '{pq_sql}'
            WHERE trip_miles > 0
              AND trip_miles < 100
              AND dropoff_datetime > pickup_datetime
              AND EPOCH(dropoff_datetime - pickup_datetime) < 10800
        )
        SELECT
            {year} AS anio,
            {month} AS mes,
            'Apps_FHVHV' AS modo,
            segmento,
            COUNT(*) AS total_viajes,
            SUM(distancia_km) AS _sum_km,
            SUM(duracion_min) AS _sum_min,
            SUM(tarifa_base) AS _sum_base,
            SUM(propina) AS _sum_tip,
            SUM(peaje_cbd) AS _sum_cbd,
            SUM(ticket_total) AS _sum_total,
            ROUND(AVG(duracion_min), 2) AS duracion_prom_min,
            ROUND(SUM(distancia_km) / NULLIF(SUM(duracion_min) / 60.0, 0), 2) AS velocidad_prom_kmh,
            ROUND(AVG(tarifa_base), 2) AS tarifa_base_prom_usd,
            ROUND(AVG(propina), 2) AS propina_prom_usd,
            ROUND(100.0 * SUM(propina) / NULLIF(SUM(tarifa_base), 0), 2) AS tip_pct_sobre_base,
            ROUND(AVG(peaje_cbd), 2) AS peaje_cbd_prom_usd,
            ROUND(SUM(peaje_cbd), 2) AS recaudacion_cbd_total_usd,
            ROUND(AVG(ticket_total), 2) AS ticket_total_prom_usd
        FROM base
        GROUP BY segmento;
        """
        return con.execute(query).df()


def build_annual_summary(df_raw: pd.DataFrame) -> pd.DataFrame:
    """Calcula el Resumen Anual Consolidado (2024 vs. 2025) por modo y segmento."""
    ann = (
        df_raw.groupby(["anio", "modo", "segmento"], as_index=False)
        .agg(
            total_viajes=("total_viajes", "sum"),
            _sum_km=("_sum_km", "sum"),
            _sum_min=("_sum_min", "sum"),
            _sum_total=("_sum_total", "sum"),
            recaudacion_cbd=("_sum_cbd", "sum"),
        )
    )
    ann["velocidad_prom"] = (ann["_sum_km"] / (ann["_sum_min"] / 60.0)).round(2)
    ann["ticket_total_prom"] = (ann["_sum_total"] / ann["total_viajes"]).round(2)

    # Cuota de mercado dentro de cada (anio, segmento)
    seg_totals = ann.groupby(["anio", "segmento"])["total_viajes"].transform("sum")
    ann["cuota_mercado_pct"] = (100.0 * ann["total_viajes"] / seg_totals).round(2)

    a24 = ann[ann["anio"] == 2024].set_index(["modo", "segmento"])
    a25 = ann[ann["anio"] == 2025].set_index(["modo", "segmento"])

    rows = []
    for modo in ["Apps_FHVHV", "Yellow_Taxi"]:
        for segmento in ["CBD_Tarifado", "Resto_NYC"]:
            r24 = a24.loc[(modo, segmento)]
            r25 = a25.loc[(modo, segmento)]
            v24 = int(r24["total_viajes"])
            v25 = int(r25["total_viajes"])
            t24 = float(r24["ticket_total_prom"])
            t25 = float(r25["ticket_total_prom"])
            rows.append(
                {
                    "segmento": segmento,
                    "modo": modo,
                    "total_viajes_2024": v24,
                    "total_viajes_2025": v25,
                    "yoy_viajes_pct": round(100.0 * (v25 - v24) / v24, 2),
                    "cuota_mercado_2024_pct": float(r24["cuota_mercado_pct"]),
                    "cuota_mercado_2025_pct": float(r25["cuota_mercado_pct"]),
                    "velocidad_prom_2024": float(r24["velocidad_prom"]),
                    "velocidad_prom_2025": float(r25["velocidad_prom"]),
                    "ticket_total_prom_2024": t24,
                    "ticket_total_prom_2025": t25,
                    "yoy_ticket_pct": round(100.0 * (t25 - t24) / t24, 2),
                    "recaudacion_cbd_anual_2025_usd": round(float(r25["recaudacion_cbd"]), 2),
                }
            )

    return pd.DataFrame(rows).sort_values(["segmento", "modo"]).reset_index(drop=True)


def print_console_summary(df_summary: pd.DataFrame) -> None:
    """Imprime en consola el Resumen Anual Consolidado 2024 vs. 2025."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", 260)

    print("\n" + "=" * 135)
    print("RESUMEN ANUAL CONSOLIDADO (12 MESES 2024 vs. 12 MESES 2025) | YELLOW TAXI vs. APPS FHVHV")
    print("=" * 135)
    print(df_summary.to_string(index=False))
    print("-" * 135)

    rev_taxi = float(
        df_summary.loc[df_summary["modo"] == "Yellow_Taxi", "recaudacion_cbd_anual_2025_usd"].sum()
    )
    rev_apps = float(
        df_summary.loc[df_summary["modo"] == "Apps_FHVHV", "recaudacion_cbd_anual_2025_usd"].sum()
    )
    print(f"Recaudacion anual CBD 2025 | Yellow Taxi ($0,75): ${rev_taxi:,.2f}")
    print(f"Recaudacion anual CBD 2025 | Apps FHVHV ($1,50) : ${rev_apps:,.2f}")
    print(f"RECAUDACION ANUAL CONJUNTA 2025                 : ${rev_taxi + rev_apps:,.2f}")
    print("=" * 135)


def main() -> None:
    con = duckdb.connect()
    try:
        print("Identificando zonas CBD desde taxi_zone_lookup.csv...", flush=True)
        cbd_ids = get_cbd_location_ids(con)
        cbd_ids_sql = ", ".join(str(i) for i in cbd_ids)

        monthly_frames: list[pd.DataFrame] = []
        for year in [2024, 2025]:
            for month in range(1, 13):
                print(f"Procesando {year}-{month:02d} (Yellow Taxi + Apps FHVHV)...", flush=True)
                df_y = query_yellow_month(con, year, month, cbd_ids_sql)
                df_f = query_fhvhv_month(con, year, month, cbd_ids_sql)
                monthly_frames.extend([df_y, df_f])
    finally:
        con.close()

    df_raw = pd.concat(monthly_frames, ignore_index=True)

    output_cols = [
        "anio",
        "mes",
        "modo",
        "segmento",
        "total_viajes",
        "duracion_prom_min",
        "velocidad_prom_kmh",
        "tarifa_base_prom_usd",
        "propina_prom_usd",
        "tip_pct_sobre_base",
        "peaje_cbd_prom_usd",
        "recaudacion_cbd_total_usd",
        "ticket_total_prom_usd",
    ]
    df_out = (
        df_raw[output_cols]
        .sort_values(["anio", "mes", "modo", "segmento"])
        .reset_index(drop=True)
    )

    OUTPUT_CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    df_out.to_csv(OUTPUT_CSV_PATH, index=False)

    df_summary = build_annual_summary(df_raw)
    print_console_summary(df_summary)
    print(f"\nCSV mensual guardado en: {OUTPUT_CSV_PATH} ({len(df_out)} filas)")


if __name__ == "__main__":
    main()
