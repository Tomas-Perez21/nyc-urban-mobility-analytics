"""
Análisis comparativo Etapa 2 (v2.0): Impacto del peaje de congestión de Manhattan
(CBD Congestion Pricing, vigente desde el 5 de enero de 2025) en Yellow Taxis (NYC TLC).

Compara Enero 2024 vs. Enero 2025 usando DuckDB directamente sobre los archivos
Parquet oficiales de NYC TLC y el catálogo oficial de zonas (taxi_zone_lookup.csv).

Salida:
    - data/processed/taxi_cbd_comparison_2024_vs_2025.csv
    - Tabla comparativa detallada en consola (por segmento CBD vs Resto_NYC y por
      corte de distancia: Todos, Cortos < 1.5 mi, Largos >= 1.5 mi).
"""

from __future__ import annotations

from pathlib import Path
import sys

import duckdb
import pandas as pd


TLC_BASE_URL = "https://d37ci6vzurychx.cloudfront.net/trip-data"
TAXI_ZONE_LOOKUP_URL = "https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv"

# Zonas de Manhattan ubicadas al norte de la calle 60 o islas externas
# (fuera del Congestion Relief Zone / CBD). Se contrastan empíricamente
# contra los registros de 2025 con cbd_congestion_fee > 0.
NON_CBD_MANHATTAN_ZONES = (
    "Bloomingdale",
    "Central Harlem",
    "Central Harlem North",
    "Central Park",
    "East Harlem North",
    "East Harlem South",
    "Governor's Island/Ellis Island/Liberty Island",
    "Hamilton Heights",
    "Highbridge Park",
    "Inwood",
    "Inwood Hill Park",
    "Lenox Hill East",
    "Lenox Hill West",
    "Lincoln Square East",
    "Lincoln Square West",
    "Manhattan Valley",
    "Manhattanville",
    "Marble Hill",
    "Morningside Heights",
    "Randalls Island",
    "Roosevelt Island",
    "Upper East Side North",
    "Upper East Side South",
    "Upper West Side North",
    "Upper West Side South",
    "Washington Heights North",
    "Washington Heights South",
    "Yorkville East",
    "Yorkville West",
)

OUTPUT_CSV_PATH = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "processed"
    / "taxi_cbd_comparison_2024_vs_2025.csv"
)


def get_cbd_location_ids(con: duckdb.DuckDBPyConnection) -> list[int]:
    """Obtiene los LocationID de Manhattan al sur de la calle 60 desde taxi_zone_lookup.csv."""
    excluded_sql = ", ".join(f"'{z.replace(chr(39), chr(39)*2)}'" for z in NON_CBD_MANHATTAN_ZONES)
    query = f"""
    SELECT LocationID
    FROM '{TAXI_ZONE_LOOKUP_URL}'
    WHERE Borough = 'Manhattan'
      AND Zone NOT IN ({excluded_sql})
    ORDER BY LocationID;
    """
    df_ids = con.execute(query).df()
    return [int(x) for x in df_ids["LocationID"].tolist()]


def query_period_metrics(
    con: duckdb.DuckDBPyConnection,
    year: int,
    month: int,
    cbd_ids: list[int],
) -> pd.DataFrame:
    """Calcula métricas de demanda, operación y descomposición financiera para un período."""
    period_label = f"{year}-{month:02d}"
    parquet_url = f"{TLC_BASE_URL}/yellow_tripdata_{period_label}.parquet"
    cbd_ids_sql = ", ".join(str(i) for i in cbd_ids)

    # En 2024 la columna cbd_congestion_fee no existe en el esquema Parquet.
    if year >= 2025:
        cbd_fee_expr = "COALESCE(cbd_congestion_fee, 0.0)"
        cbd_fee_null_expr = "CASE WHEN cbd_congestion_fee IS NULL THEN 1 ELSE 0 END"
        cbd_fee_post_jan5_expr = (
            "CASE WHEN tpep_pickup_datetime >= TIMESTAMP '2025-01-05 00:00:00' "
            "THEN COALESCE(cbd_congestion_fee, 0.0) END"
        )
    else:
        cbd_fee_expr = "0.0"
        cbd_fee_null_expr = "0"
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
                WHEN trip_distance < 1.5 THEN 'Cortos (< 1.5 mi)'
                ELSE 'Largos (>= 1.5 mi)'
            END AS corte_distancia,
            trip_distance * 1.60934 AS distancia_km,
            EPOCH(tpep_dropoff_datetime - tpep_pickup_datetime) / 60.0 AS duracion_min,
            COALESCE(fare_amount, 0.0) AS fare_amount,
            COALESCE(tip_amount, 0.0) AS tip_amount,
            COALESCE(congestion_surcharge, 0.0) AS congestion_surcharge,
            CASE WHEN congestion_surcharge IS NULL THEN 1 ELSE 0 END AS cong_surcharge_is_null,
            {cbd_fee_expr} AS cbd_congestion_fee,
            {cbd_fee_null_expr} AS cbd_fee_is_null,
            {cbd_fee_post_jan5_expr} AS cbd_fee_desde_5ene,
            COALESCE(total_amount, 0.0) AS total_amount
        FROM '{parquet_url}'
        WHERE trip_distance > 0
          AND trip_distance < 100
          AND tpep_dropoff_datetime > tpep_pickup_datetime
    ),
    agregado AS (
        SELECT
            '{period_label}' AS periodo,
            segmento,
            corte_distancia,
            COUNT(*) AS total_viajes,
            ROUND(AVG(duracion_min), 2) AS duracion_prom_min,
            ROUND(AVG(distancia_km), 2) AS distancia_prom_km,
            -- Velocidad media espacial (distancia total / tiempo total) para evitar sesgo por viajes de pocos segundos
            ROUND(SUM(distancia_km) / NULLIF(SUM(duracion_min) / 60.0, 0), 2) AS velocidad_prom_kmh,
            ROUND(AVG(fare_amount), 2) AS fare_amount_prom_usd,
            ROUND(AVG(tip_amount), 2) AS tip_amount_prom_usd,
            ROUND(100.0 * SUM(tip_amount) / NULLIF(SUM(fare_amount), 0), 2) AS tip_pct_sobre_fare,
            ROUND(AVG(congestion_surcharge), 2) AS congestion_surcharge_prom_usd,
            ROUND(AVG(cbd_congestion_fee), 2) AS cbd_congestion_fee_prom_usd,
            ROUND(AVG(cbd_fee_desde_5ene), 2) AS cbd_congestion_fee_desde_5ene_usd,
            ROUND(AVG(total_amount), 2) AS total_amount_prom_usd,
            ROUND(100.0 * SUM(cong_surcharge_is_null) / COUNT(*), 2) AS pct_nulos_cong_surcharge,
            ROUND(100.0 * SUM(cbd_fee_is_null) / COUNT(*), 2) AS pct_nulos_cbd_fee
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
            ROUND(AVG(fare_amount), 2) AS fare_amount_prom_usd,
            ROUND(AVG(tip_amount), 2) AS tip_amount_prom_usd,
            ROUND(100.0 * SUM(tip_amount) / NULLIF(SUM(fare_amount), 0), 2) AS tip_pct_sobre_fare,
            ROUND(AVG(congestion_surcharge), 2) AS congestion_surcharge_prom_usd,
            ROUND(AVG(cbd_congestion_fee), 2) AS cbd_congestion_fee_prom_usd,
            ROUND(AVG(cbd_fee_desde_5ene), 2) AS cbd_congestion_fee_desde_5ene_usd,
            ROUND(AVG(total_amount), 2) AS total_amount_prom_usd,
            ROUND(100.0 * SUM(cong_surcharge_is_null) / COUNT(*), 2) AS pct_nulos_cong_surcharge,
            ROUND(100.0 * SUM(cbd_fee_is_null) / COUNT(*), 2) AS pct_nulos_cbd_fee
        FROM base
        GROUP BY segmento
    )
    SELECT *
    FROM agregado;
    """
    return con.execute(query).df()


def build_comparison_table(df_2024: pd.DataFrame, df_2025: pd.DataFrame) -> pd.DataFrame:
    """Combina 2024-01 y 2025-01 y calcula la variación porcentual interanual (% YoY)."""
    df_all = pd.concat([df_2024, df_2025], ignore_index=True)

    # Calcular % YoY de viajes y ticket total comparando 2025 vs 2024 por (segmento, corte_distancia)
    df_24_ref = df_2024.set_index(["segmento", "corte_distancia"])
    yoy_viajes = []
    yoy_total_usd = []
    for _, row in df_all.iterrows():
        if row["periodo"] == "2024-01":
            yoy_viajes.append(None)
            yoy_total_usd.append(None)
        else:
            key = (row["segmento"], row["corte_distancia"])
            v24 = df_24_ref.loc[key, "total_viajes"]
            t24 = df_24_ref.loc[key, "total_amount_prom_usd"]
            yoy_viajes.append(round(100.0 * (row["total_viajes"] - v24) / v24, 2))
            yoy_total_usd.append(round(100.0 * (row["total_amount_prom_usd"] - t24) / t24, 2))

    df_all["yoy_viajes_pct"] = yoy_viajes
    df_all["yoy_total_amount_pct"] = yoy_total_usd

    seg_order = {"CBD_Tarifado": 0, "Resto_NYC": 1}
    corte_order = {"Todos": 0, "Cortos (< 1.5 mi)": 1, "Largos (>= 1.5 mi)": 2}
    df_all["_s"] = df_all["segmento"].map(seg_order)
    df_all["_c"] = df_all["corte_distancia"].map(corte_order)
    df_all = df_all.sort_values(["_s", "_c", "periodo"]).drop(columns=["_s", "_c"]).reset_index(drop=True)

    ordered_cols = [
        "segmento",
        "corte_distancia",
        "periodo",
        "total_viajes",
        "yoy_viajes_pct",
        "duracion_prom_min",
        "distancia_prom_km",
        "velocidad_prom_kmh",
        "fare_amount_prom_usd",
        "tip_amount_prom_usd",
        "tip_pct_sobre_fare",
        "congestion_surcharge_prom_usd",
        "cbd_congestion_fee_prom_usd",
        "cbd_congestion_fee_desde_5ene_usd",
        "total_amount_prom_usd",
        "yoy_total_amount_pct",
        "pct_nulos_cong_surcharge",
        "pct_nulos_cbd_fee",
    ]
    return df_all[ordered_cols]


def print_console_report(df: pd.DataFrame, cbd_ids: list[int]) -> None:
    """Imprime un reporte legible en consola con los resultados comparativos."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    print("=" * 115)
    print("NYC YELLOW TAXIS - IMPACTO DEL PEAJE DE CONGESTION (CBD) | ENERO 2024 vs. ENERO 2025")
    print("=" * 115)
    print(f"Zonas CBD (Manhattan al sur de la calle 60): {len(cbd_ids)} LocationIDs identificados.")
    print("Filtros v1.0: trip_distance > 0 AND trip_distance < 100 AND dropoff > pickup.")
    print("Nulos en recargos: tratados con COALESCE(..., 0) para conservar 100% de viajes validos.")
    print("Velocidad promedio: media espacial (SUM(km) / SUM(horas)).")
    print("-" * 115)

    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", 220)

    print("\n[1] DEMANDA Y OPERACION (Viajes, Duracion, Distancia, Velocidad)")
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
    print(df[cols_ops].to_string(index=False))

    print("\n[2] DESCOMPOSICION FINANCIERA PROMEDIO POR VIAJE (USD) Y CALIDAD DE DATOS (% NULOS)")
    cols_fin = [
        "segmento",
        "corte_distancia",
        "periodo",
        "fare_amount_prom_usd",
        "tip_amount_prom_usd",
        "tip_pct_sobre_fare",
        "congestion_surcharge_prom_usd",
        "cbd_congestion_fee_prom_usd",
        "cbd_congestion_fee_desde_5ene_usd",
        "total_amount_prom_usd",
        "yoy_total_amount_pct",
        "pct_nulos_cong_surcharge",
    ]
    print(df[cols_fin].to_string(index=False))
    print("=" * 115)


def main() -> None:
    con = duckdb.connect()
    try:
        print("Identificando zonas CBD desde taxi_zone_lookup.csv...")
        cbd_ids = get_cbd_location_ids(con)
        print(f"Procesando Enero 2024 ({len(cbd_ids)} zonas CBD)...")
        df_2024 = query_period_metrics(con, 2024, 1, cbd_ids)
        print("Procesando Enero 2025...")
        df_2025 = query_period_metrics(con, 2025, 1, cbd_ids)
    finally:
        con.close()

    df_result = build_comparison_table(df_2024, df_2025)

    OUTPUT_CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    df_result.to_csv(OUTPUT_CSV_PATH, index=False)

    print_console_report(df_result, cbd_ids)
    print(f"\nCSV guardado en: {OUTPUT_CSV_PATH}")


if __name__ == "__main__":
    main()
