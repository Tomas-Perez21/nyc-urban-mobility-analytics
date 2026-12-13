"""
Cierre comparativo Enero 2024 vs. Enero 2025: Apps de transporte (Uber/Lyft — FHVHV)
vs. Yellow Taxis en el CBD de Manhattan (Congestion Pricing).

Evalúa empíricamente la hipótesis de sustitución competitiva por el recargo diferencial
vigente desde el 5 de enero de 2025 ($0,75 para Yellow Taxis vs. $1,50 para apps FHVHV).

Fuentes:
    - Remotas vía DuckDB httpfs (sin descargar Parquet crudos a disco):
        * fhvhv_tripdata_2024-01.parquet y fhvhv_tripdata_2025-01.parquet
        * taxi_zone_lookup.csv (misma definición de CBD que v2.0)
    - Local:
        * data/processed/taxi_cbd_comparison_2024_vs_2025.csv

Salida:
    - data/processed/january_apps_vs_taxi_2024_vs_2025.csv
    - Tablas comparativas en consola (Apps FHVHV y Cuota de Mercado + Recaudación CBD).
"""

from __future__ import annotations

from pathlib import Path
import sys

import duckdb
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.congestion_pricing_taxi import (  # noqa: E402
    TLC_BASE_URL,
    get_cbd_location_ids,
)

TAXI_CSV_PATH = (
    PROJECT_ROOT / "data" / "processed" / "taxi_cbd_comparison_2024_vs_2025.csv"
)
OUTPUT_CSV_PATH = (
    PROJECT_ROOT / "data" / "processed" / "january_apps_vs_taxi_2024_vs_2025.csv"
)


def query_fhvhv_period(
    con: duckdb.DuckDBPyConnection,
    year: int,
    month: int,
    cbd_ids: list[int],
) -> pd.DataFrame:
    """Calcula métricas operativas, financieras y recaudación CBD para FHVHV en un mes."""
    period_label = f"{year}-{month:02d}"
    parquet_url = f"{TLC_BASE_URL}/fhvhv_tripdata_{period_label}.parquet"
    cbd_ids_sql = ", ".join(str(i) for i in cbd_ids)

    if year >= 2025:
        cbd_fee_expr = "COALESCE(cbd_congestion_fee, 0.0)"
        cbd_fee_post_jan5_expr = (
            "CASE WHEN pickup_datetime >= TIMESTAMP '2025-01-05 00:00:00' "
            "THEN COALESCE(cbd_congestion_fee, 0.0) END"
        )
    else:
        cbd_fee_expr = "0.0"
        cbd_fee_post_jan5_expr = "0.0"

    query = f"""
    WITH base AS (
        SELECT
            CASE
                WHEN PULocationID IN ({cbd_ids_sql})
                  OR DOLocationID IN ({cbd_ids_sql})
                THEN 'CBD_Tarifado'
                ELSE 'Resto_NYC'
            END AS segmento,
            CASE
                WHEN trip_miles < 1.5 THEN 'Cortos (< 1.5 mi)'
                ELSE 'Largos (>= 1.5 mi)'
            END AS corte_distancia,
            trip_miles * 1.60934 AS distancia_km,
            EPOCH(dropoff_datetime - pickup_datetime) / 60.0 AS duracion_min,
            COALESCE(base_passenger_fare, 0.0) AS base_fare,
            COALESCE(tips, 0.0) AS tips,
            COALESCE(congestion_surcharge, 0.0) AS congestion_surcharge,
            {cbd_fee_expr} AS cbd_congestion_fee,
            {cbd_fee_post_jan5_expr} AS cbd_fee_desde_5ene,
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
        FROM '{parquet_url}'
        WHERE trip_miles > 0
          AND trip_miles < 100
          AND dropoff_datetime > pickup_datetime
          AND EPOCH(dropoff_datetime - pickup_datetime) < 10800
    ),
    agregado AS (
        SELECT
            '{period_label}' AS periodo,
            segmento,
            corte_distancia,
            COUNT(*) AS total_viajes,
            ROUND(AVG(duracion_min), 2) AS duracion_prom_min,
            ROUND(AVG(distancia_km), 2) AS distancia_prom_km,
            ROUND(SUM(distancia_km) / NULLIF(SUM(duracion_min) / 60.0, 0), 2) AS velocidad_prom_kmh,
            ROUND(AVG(base_fare), 2) AS base_passenger_fare_prom_usd,
            ROUND(AVG(tips), 2) AS tips_prom_usd,
            ROUND(100.0 * SUM(tips) / NULLIF(SUM(base_fare), 0), 2) AS tip_pct_sobre_base,
            ROUND(AVG(congestion_surcharge), 2) AS congestion_surcharge_prom_usd,
            ROUND(AVG(cbd_congestion_fee), 2) AS cbd_congestion_fee_prom_usd,
            ROUND(AVG(cbd_fee_desde_5ene), 2) AS cbd_congestion_fee_desde_5ene_usd,
            ROUND(AVG(ticket_total), 2) AS ticket_total_prom_usd,
            ROUND(SUM(cbd_congestion_fee), 2) AS recaudacion_cbd_total_usd
        FROM base
        GROUP BY segmento, corte_distancia

        UNION ALL

        SELECT
            '{period_label}' AS periodo,
            segmento,
            'Todos' AS corte_distancia,
            COUNT(*) AS total_viajes,
            ROUND(AVG(duracion_min), 2) AS duracion_prom_min,
            ROUND(AVG(distancia_km), 2) AS distancia_prom_km,
            ROUND(SUM(distancia_km) / NULLIF(SUM(duracion_min) / 60.0, 0), 2) AS velocidad_prom_kmh,
            ROUND(AVG(base_fare), 2) AS base_passenger_fare_prom_usd,
            ROUND(AVG(tips), 2) AS tips_prom_usd,
            ROUND(100.0 * SUM(tips) / NULLIF(SUM(base_fare), 0), 2) AS tip_pct_sobre_base,
            ROUND(AVG(congestion_surcharge), 2) AS congestion_surcharge_prom_usd,
            ROUND(AVG(cbd_congestion_fee), 2) AS cbd_congestion_fee_prom_usd,
            ROUND(AVG(cbd_fee_desde_5ene), 2) AS cbd_congestion_fee_desde_5ene_usd,
            ROUND(AVG(ticket_total), 2) AS ticket_total_prom_usd,
            ROUND(SUM(cbd_congestion_fee), 2) AS recaudacion_cbd_total_usd
        FROM base
        GROUP BY segmento
    )
    SELECT * FROM agregado;
    """
    return con.execute(query).df()


def query_taxi_2025_cbd_revenue(
    con: duckdb.DuckDBPyConnection,
    cbd_ids: list[int],
) -> pd.DataFrame:
    """Obtiene la recaudación exacta del peaje CBD ($0,75) en Yellow Taxis para 2025-01."""
    parquet_url = f"{TLC_BASE_URL}/yellow_tripdata_2025-01.parquet"
    cbd_ids_sql = ", ".join(str(i) for i in cbd_ids)
    query = f"""
    WITH base AS (
        SELECT
            CASE
                WHEN PULocationID IN ({cbd_ids_sql})
                  OR DOLocationID IN ({cbd_ids_sql})
                THEN 'CBD_Tarifado'
                ELSE 'Resto_NYC'
            END AS segmento,
            CASE
                WHEN trip_distance < 1.5 THEN 'Cortos (< 1.5 mi)'
                ELSE 'Largos (>= 1.5 mi)'
            END AS corte_distancia,
            COALESCE(cbd_congestion_fee, 0.0) AS cbd_fee
        FROM '{parquet_url}'
        WHERE trip_distance > 0
          AND trip_distance < 100
          AND tpep_dropoff_datetime > tpep_pickup_datetime
    )
    SELECT segmento, corte_distancia, ROUND(SUM(cbd_fee), 2) AS recaudacion_cbd_total_usd
    FROM base
    GROUP BY segmento, corte_distancia
    UNION ALL
    SELECT segmento, 'Todos' AS corte_distancia, ROUND(SUM(cbd_fee), 2) AS recaudacion_cbd_total_usd
    FROM base
    GROUP BY segmento;
    """
    return con.execute(query).df()


def build_combined_table(
    df_apps_24: pd.DataFrame,
    df_apps_25: pd.DataFrame,
    df_taxi_csv: pd.DataFrame,
    df_taxi_rev_25: pd.DataFrame,
) -> pd.DataFrame:
    """Combina Apps_FHVHV y Yellow_Taxi, calculando % YoY y cuota de mercado (%)."""
    df_apps = pd.concat([df_apps_24, df_apps_25], ignore_index=True)
    df_apps["modo"] = "Apps_FHVHV"

    # Calcular % YoY para Apps_FHVHV
    ref_24 = df_apps_24.set_index(["segmento", "corte_distancia"])
    yoy_viajes = []
    yoy_ticket = []
    for _, r in df_apps.iterrows():
        if r["periodo"] == "2024-01":
            yoy_viajes.append(None)
            yoy_ticket.append(None)
        else:
            key = (r["segmento"], r["corte_distancia"])
            v24 = ref_24.loc[key, "total_viajes"]
            t24 = ref_24.loc[key, "ticket_total_prom_usd"]
            yoy_viajes.append(round(100.0 * (r["total_viajes"] - v24) / v24, 2))
            yoy_ticket.append(round(100.0 * (r["ticket_total_prom_usd"] - t24) / t24, 2))
    df_apps["yoy_viajes_pct"] = yoy_viajes
    df_apps["yoy_ticket_total_pct"] = yoy_ticket

    # Homologar filas de Yellow_Taxi desde taxi_cbd_comparison_2024_vs_2025.csv
    df_taxi = df_taxi_csv.copy()
    df_taxi["modo"] = "Yellow_Taxi"
    df_taxi = df_taxi.rename(
        columns={
            "fare_amount_prom_usd": "base_passenger_fare_prom_usd",
            "tip_amount_prom_usd": "tips_prom_usd",
            "tip_pct_sobre_fare": "tip_pct_sobre_base",
            "total_amount_prom_usd": "ticket_total_prom_usd",
            "yoy_total_amount_pct": "yoy_ticket_total_pct",
        }
    )
    df_taxi = df_taxi.merge(
        df_taxi_rev_25, on=["segmento", "corte_distancia"], how="left"
    )
    df_taxi.loc[df_taxi["periodo"] == "2024-01", "recaudacion_cbd_total_usd"] = 0.0

    common_cols = [
        "modo",
        "segmento",
        "corte_distancia",
        "periodo",
        "total_viajes",
        "yoy_viajes_pct",
        "duracion_prom_min",
        "distancia_prom_km",
        "velocidad_prom_kmh",
        "base_passenger_fare_prom_usd",
        "tips_prom_usd",
        "tip_pct_sobre_base",
        "congestion_surcharge_prom_usd",
        "cbd_congestion_fee_prom_usd",
        "cbd_congestion_fee_desde_5ene_usd",
        "ticket_total_prom_usd",
        "yoy_ticket_total_pct",
        "recaudacion_cbd_total_usd",
    ]
    df_all = pd.concat([df_apps[common_cols], df_taxi[common_cols]], ignore_index=True)

    # Calcular cuota de mercado (%) dentro de cada (periodo, segmento, corte_distancia)
    totals = df_all.groupby(["periodo", "segmento", "corte_distancia"])[
        "total_viajes"
    ].transform("sum")
    df_all["cuota_mercado_pct"] = (100.0 * df_all["total_viajes"] / totals).round(2)

    seg_order = {"CBD_Tarifado": 0, "Resto_NYC": 1}
    corte_order = {"Todos": 0, "Cortos (< 1.5 mi)": 1, "Largos (>= 1.5 mi)": 2}
    modo_order = {"Apps_FHVHV": 0, "Yellow_Taxi": 1}
    df_all["_m"] = df_all["modo"].map(modo_order)
    df_all["_s"] = df_all["segmento"].map(seg_order)
    df_all["_c"] = df_all["corte_distancia"].map(corte_order)
    df_all = (
        df_all.sort_values(["_m", "_s", "_c", "periodo"])
        .drop(columns=["_m", "_s", "_c"])
        .reset_index(drop=True)
    )
    return df_all


def print_console_report(df_all: pd.DataFrame) -> None:
    """Imprime en consola las tablas comparativas de Apps FHVHV y Cuota de Mercado."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", 240)

    df_apps = df_all[df_all["modo"] == "Apps_FHVHV"]

    print("\n" + "=" * 125)
    print("APPS DE TRANSPORTE (UBER / LYFT - FHVHV) | ENERO 2024 vs. ENERO 2025")
    print("=" * 125)
    print("Filtros: 0 < trip_miles < 100, dropoff > pickup y duracion < 3 horas.")
    print("Velocidad promedio: media espacial (SUM(km) / SUM(horas)).")
    print("-" * 125)

    print("\n[A.1] DEMANDA Y OPERACION - APPS FHVHV")
    cols_ops = [
        "segmento",
        "corte_distancia",
        "periodo",
        "total_viajes",
        "yoy_viajes_pct",
        "duracion_prom_min",
        "distancia_prom_km",
        "velocidad_prom_kmh",
    ]
    print(df_apps[cols_ops].to_string(index=False))

    print("\n[A.2] DESCOMPOSICION FINANCIERA Y PEAJE CBD ($1,50) - APPS FHVHV")
    cols_fin = [
        "segmento",
        "corte_distancia",
        "periodo",
        "base_passenger_fare_prom_usd",
        "tips_prom_usd",
        "tip_pct_sobre_base",
        "congestion_surcharge_prom_usd",
        "cbd_congestion_fee_prom_usd",
        "cbd_congestion_fee_desde_5ene_usd",
        "ticket_total_prom_usd",
        "yoy_ticket_total_pct",
        "recaudacion_cbd_total_usd",
    ]
    print(df_apps[cols_fin].to_string(index=False))

    print("\n" + "=" * 125)
    print("[B] CUOTA DE MERCADO (YELLOW TAXI vs. APPS FHVHV) Y RECAUDACION TOTAL DEL PEAJE (ENERO 2025)")
    print("=" * 125)

    df_todos = df_all[df_all["corte_distancia"] == "Todos"].copy()
    cols_share = [
        "segmento",
        "periodo",
        "modo",
        "total_viajes",
        "yoy_viajes_pct",
        "cuota_mercado_pct",
        "ticket_total_prom_usd",
        "recaudacion_cbd_total_usd",
    ]
    print(
        df_todos[cols_share]
        .sort_values(["segmento", "periodo", "modo"])
        .to_string(index=False)
    )

    # Totales de recaudación Enero 2025
    rev_25 = df_todos[df_todos["periodo"] == "2025-01"].groupby("modo")[
        "recaudacion_cbd_total_usd"
    ].sum()
    rev_taxi = float(rev_25.get("Yellow_Taxi", 0.0))
    rev_apps = float(rev_25.get("Apps_FHVHV", 0.0))
    print("-" * 125)
    print(f"Recaudacion total CBD Enero 2025 | Yellow Taxi ($0,75): ${rev_taxi:,.2f}")
    print(f"Recaudacion total CBD Enero 2025 | Apps FHVHV ($1,50) : ${rev_apps:,.2f}")
    print(f"RECAUDACION CONJUNTA TOTAL ENERO 2025                  : ${rev_taxi + rev_apps:,.2f}")
    print("=" * 125)


def main() -> None:
    df_taxi_csv = pd.read_csv(TAXI_CSV_PATH)

    con = duckdb.connect()
    try:
        print("Identificando zonas CBD desde taxi_zone_lookup.csv...")
        cbd_ids = get_cbd_location_ids(con)
        print("Procesando Apps FHVHV Enero 2024 (remoto vía DuckDB)...")
        df_apps_24 = query_fhvhv_period(con, 2024, 1, cbd_ids)
        print("Procesando Apps FHVHV Enero 2025 (remoto vía DuckDB)...")
        df_apps_25 = query_fhvhv_period(con, 2025, 1, cbd_ids)
        print("Consultando recaudacion exacta CBD en Yellow Taxi 2025-01...")
        df_taxi_rev_25 = query_taxi_2025_cbd_revenue(con, cbd_ids)
    finally:
        con.close()

    df_all = build_combined_table(df_apps_24, df_apps_25, df_taxi_csv, df_taxi_rev_25)

    OUTPUT_CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    df_all.to_csv(OUTPUT_CSV_PATH, index=False)

    print_console_report(df_all)
    print(f"\nCSV guardado en: {OUTPUT_CSV_PATH}")


if __name__ == "__main__":
    main()
