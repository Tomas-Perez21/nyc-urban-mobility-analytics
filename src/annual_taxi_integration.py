import os
import sys
import tempfile
import time
import duckdb
import pandas as pd
import requests


HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "*/*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page",
    "Origin": "https://www.nyc.gov",
}

CBD_ZONE_IDS_FALLBACK = [
    4, 12, 13, 45, 48, 50, 68, 79, 87, 88, 90, 100, 107, 113, 114,
    125, 137, 144, 148, 158, 161, 162, 163, 164, 170, 186, 209, 211,
    224, 229, 230, 231, 232, 233, 234, 246, 249, 261
]


def log(msg: str, end: str = "\n") -> None:
    """Imprime en consola forzando vaciado inmediato de buffer."""
    print(msg, end=end, flush=True)


def download_with_progress(url: str, dest_path: str, label: str = "", retries: int = 3) -> None:
    """Descarga un archivo mostrando progreso en MB, porcentaje y velocidad en tiempo real."""
    session = requests.Session()
    session.headers.update(HEADERS)

    for attempt in range(1, retries + 1):
        try:
            with session.get(url, stream=True, timeout=90) as resp:
                resp.raise_for_status()
                total_bytes = int(resp.headers.get("content-length", 0))
                total_mb = total_bytes / (1024 * 1024)
                downloaded = 0
                start_t = time.time()

                with open(dest_path, "wb") as f:
                    for chunk in resp.iter_content(chunk_size=512 * 1024):
                        if not chunk:
                            continue
                        f.write(chunk)
                        downloaded += len(chunk)
                        elapsed = max(time.time() - start_t, 0.01)
                        dl_mb = downloaded / (1024 * 1024)
                        speed = dl_mb / elapsed

                        if total_mb > 0:
                            pct = min(downloaded / total_bytes * 100, 100.0)
                            eta = max((total_mb - dl_mb) / speed, 0) if speed > 0 else 0
                            sys.stdout.write(
                                f"\r   [{label}] Descargando: {dl_mb:5.1f}/{total_mb:5.1f} MB "
                                f"({pct:5.1f}%) | {speed:4.1f} MB/s | ETA: {eta:4.0f}s   "
                            )
                        else:
                            sys.stdout.write(
                                f"\r   [{label}] Descargando: {dl_mb:5.1f} MB | {speed:4.1f} MB/s   "
                            )
                        sys.stdout.flush()
            return
        except requests.RequestException as exc:
            sys.stdout.write("\n")
            if attempt == retries:
                raise RuntimeError(f"Fallo al descargar {url} tras {retries} intentos: {exc}") from exc
            log(f"   [Reintento {attempt}/{retries}] Error de red, esperando {2 * attempt}s...")
            time.sleep(2 * attempt)


def get_cbd_zone_ids(tmp_dir: str) -> list[int]:
    """Obtiene los LocationID del CBD (Manhattan al sur de la calle 60)."""
    local_candidates = [
        "data/raw/taxi_zone_lookup.csv",
        "data/taxi_zone_lookup.csv",
        "taxi_zone_lookup.csv",
    ]
    lookup_path = next((p for p in local_candidates if os.path.exists(p)), None)

    if not lookup_path:
        lookup_path = os.path.join(tmp_dir, "taxi_zone_lookup.csv")
        urls_to_try = [
            "https://data.cityofnewyork.us/api/views/755u-8jsi/rows.csv?accessType=DOWNLOAD",
            "https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv",
        ]
        downloaded = False
        for u in urls_to_try:
            try:
                download_with_progress(u, lookup_path, label="Zonas CBD", retries=2)
                sys.stdout.write("\n")
                downloaded = True
                break
            except Exception:
                continue
        if not downloaded:
            log("   -> Usando catálogo embebido oficial de zonas CBD (38 LocationIDs).")
            return CBD_ZONE_IDS_FALLBACK

    zonas_excluir_manhattan = (
        "Upper East Side North", "Upper East Side South",
        "Upper West Side North", "Upper West Side South",
        "Central Park", "East Harlem North", "East Harlem South",
        "Central Harlem", "Central Harlem North", "Morningside Heights",
        "Manhattanville", "Hamilton Heights", "Washington Heights North",
        "Washington Heights South", "Inwood", "Inwood Hill Park",
        "Marble Hill", "Randalls Island", "Roosevelt Island",
        "Governors Island/Ellis Island/Liberty Island",
    )
    excl_sql = ", ".join(f"'{z.replace(chr(39), chr(39)*2)}'" for z in zonas_excluir_manhattan)

    query = f"""
        SELECT DISTINCT LocationID
        FROM read_csv_auto('{lookup_path}')
        WHERE Borough = 'Manhattan'
          AND Zone NOT IN ({excl_sql})
        ORDER BY LocationID
    """
    df_zones = duckdb.query(query).df()
    return df_zones["LocationID"].astype(int).tolist()


def extract_monthly_taxi_daily(year: int, month: int, cbd_ids_sql: str, tmp_dir: str, step_label: str) -> pd.DataFrame:
    """Descarga el Parquet mensual con progreso, lo agrega en DuckDB y borra el temporal."""
    raw_local = os.path.join("data", "raw", f"yellow_tripdata_{year}-{month:02d}.parquet")
    if os.path.exists(raw_local):
        local_parquet = raw_local
        delete_after = False
        log(f"   [{step_label}] Leyendo archivo local {raw_local}...", end="")
    else:
        url = f"https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_{year}-{month:02d}.parquet"
        local_parquet = os.path.join(tmp_dir, f"yellow_{year}_{month:02d}.parquet")
        download_with_progress(url, local_parquet, label=step_label)
        delete_after = True

    sys.stdout.write(f"\r   [{step_label}] Ejecutando SQL en DuckDB...                                        ")
    sys.stdout.flush()

    try:
        cols_df = duckdb.query(f"DESCRIBE SELECT * FROM '{local_parquet}'").df()
        has_cbd_fee = "cbd_congestion_fee" in cols_df["column_name"].tolist()
        cbd_fee_expr = "COALESCE(cbd_congestion_fee, 0)" if has_cbd_fee else "0.0"

        query = f"""
        WITH base AS (
            SELECT
                CAST(tpep_pickup_datetime AS DATE) AS fecha,
                CASE
                    WHEN PULocationID IN ({cbd_ids_sql}) OR DOLocationID IN ({cbd_ids_sql})
                    THEN 'CBD_Tarifado'
                    ELSE 'Resto_NYC'
                END AS segmento,
                trip_distance,
                EPOCH(tpep_dropoff_datetime - tpep_pickup_datetime) / 60.0 AS duracion_min,
                fare_amount,
                tip_amount,
                COALESCE(congestion_surcharge, 0) AS cong_surcharge,
                {cbd_fee_expr} AS cbd_fee,
                total_amount
            FROM '{local_parquet}'
            WHERE trip_distance > 0 AND trip_distance < 100
              AND tpep_dropoff_datetime > tpep_pickup_datetime
              AND EXTRACT(YEAR FROM tpep_pickup_datetime) = {year}
              AND EXTRACT(MONTH FROM tpep_pickup_datetime) = {month}
        )
        SELECT
            fecha,
            COUNT(*) AS viajes_taxi_total,
            SUM(CASE WHEN segmento = 'CBD_Tarifado' THEN 1 ELSE 0 END) AS viajes_taxi_cbd,
            SUM(CASE WHEN segmento = 'Resto_NYC' THEN 1 ELSE 0 END) AS viajes_taxi_resto,
            SUM(CASE WHEN segmento = 'CBD_Tarifado' AND trip_distance < 1.5 THEN 1 ELSE 0 END) AS viajes_cortos_cbd,
            SUM(CASE WHEN segmento = 'CBD_Tarifado' AND trip_distance >= 1.5 THEN 1 ELSE 0 END) AS viajes_largos_cbd,

            ROUND(AVG(CASE WHEN segmento = 'CBD_Tarifado' THEN duracion_min END), 2) AS duracion_prom_cbd_min,
            ROUND(
                SUM(CASE WHEN segmento = 'CBD_Tarifado' THEN trip_distance * 1.60934 ELSE 0 END) /
                NULLIF(SUM(CASE WHEN segmento = 'CBD_Tarifado' THEN duracion_min / 60.0 ELSE 0 END), 0),
                2
            ) AS velocidad_prom_cbd_kmh,
            ROUND(
                SUM(CASE WHEN segmento = 'Resto_NYC' THEN trip_distance * 1.60934 ELSE 0 END) /
                NULLIF(SUM(CASE WHEN segmento = 'Resto_NYC' THEN duracion_min / 60.0 ELSE 0 END), 0),
                2
            ) AS velocidad_prom_resto_kmh,

            ROUND(AVG(fare_amount) FILTER (WHERE segmento = 'CBD_Tarifado' AND fare_amount > 0), 2) AS fare_prom_cbd_usd,
            ROUND(AVG(tip_amount) FILTER (WHERE segmento = 'CBD_Tarifado' AND fare_amount > 0), 2) AS tip_prom_cbd_usd,
            ROUND(
                SUM(tip_amount) FILTER (WHERE segmento = 'CBD_Tarifado' AND fare_amount > 0) /
                NULLIF(SUM(fare_amount) FILTER (WHERE segmento = 'CBD_Tarifado' AND fare_amount > 0), 0) * 100,
                2
            ) AS tip_pct_fare_cbd,
            ROUND(
                COUNT(*) FILTER (WHERE segmento = 'CBD_Tarifado' AND COALESCE(fare_amount, 0) <= 0) * 100.0 /
                NULLIF(COUNT(*) FILTER (WHERE segmento = 'CBD_Tarifado'), 0),
                2
            ) AS pct_viajes_cbd_sin_tarifa,
            ROUND(SUM(CASE WHEN segmento = 'CBD_Tarifado' THEN cbd_fee ELSE 0 END), 2) AS cbd_fee_recaudado_cbd_usd,
            ROUND(SUM(cbd_fee), 2) AS cbd_fee_recaudado_total_usd,
            ROUND(SUM(CASE WHEN segmento = 'CBD_Tarifado' THEN total_amount ELSE 0 END), 2) AS facturacion_bruta_cbd_usd,
            ROUND(AVG(total_amount) FILTER (WHERE segmento = 'CBD_Tarifado' AND fare_amount > 0), 2) AS ticket_prom_cbd_usd
        FROM base
        GROUP BY fecha
        ORDER BY fecha
        """
        return duckdb.query(query).df()
    finally:
        if delete_after and os.path.exists(local_parquet):
            os.remove(local_parquet)


def print_annual_summary(df_master: pd.DataFrame) -> None:
    """Imprime en consola el resumen comparativo 2024 vs 2025."""
    df_master["anio"] = pd.to_datetime(df_master["fecha"]).dt.year
    df_2024 = df_master[df_master["anio"] == 2024]
    df_2025 = df_master[df_master["anio"] == 2025]
    df_2025_post = df_master[df_master["fecha"] >= "2025-01-05"]

    log("\n" + "=" * 84)
    log("RESUMEN ANUAL COMPARATIVO (2024 vs. 2025) — NYC URBAN MOBILITY v3.0")
    log("=" * 84)

    metrics = [
        ("Viajes Yellow Taxi (CBD Tarifado)", df_2024["viajes_taxi_cbd"].sum(), df_2025["viajes_taxi_cbd"].sum(), ",.0f"),
        ("Viajes Yellow Taxi (Resto NYC)", df_2024["viajes_taxi_resto"].sum(), df_2025["viajes_taxi_resto"].sum(), ",.0f"),
        ("Viajes Cortos CBD (< 1.5 mi)", df_2024["viajes_cortos_cbd"].sum(), df_2025["viajes_cortos_cbd"].sum(), ",.0f"),
        ("Velocidad Promedio CBD (km/h)", df_2024["velocidad_prom_cbd_kmh"].mean(), df_2025["velocidad_prom_cbd_kmh"].mean(), ".2f"),
        ("Velocidad Promedio Resto NYC (km/h)", df_2024["velocidad_prom_resto_kmh"].mean(), df_2025["velocidad_prom_resto_kmh"].mean(), ".2f"),
        ("Ticket Promedio CBD (USD)", df_2024["ticket_prom_cbd_usd"].mean(), df_2025["ticket_prom_cbd_usd"].mean(), ".2f"),
        ("Propina % sobre Tarifa Base (CBD)", df_2024["tip_pct_fare_cbd"].mean(), df_2025["tip_pct_fare_cbd"].mean(), ".2f"),
        ("Facturación Bruta CBD (USD)", df_2024["facturacion_bruta_cbd_usd"].sum(), df_2025["facturacion_bruta_cbd_usd"].sum(), ",.0f"),
    ]

    if "pasajeros_subte" in df_master.columns:
        metrics.append(("Pasajeros Subte MTA (Total Anual)", df_2024["pasajeros_subte"].sum(), df_2025["pasajeros_subte"].sum(), ",.0f"))
    if "viajes_bici_member" in df_master.columns:
        metrics.append(("Citi Bike Member (Total Anual)", df_2024["viajes_bici_member"].sum(), df_2025["viajes_bici_member"].sum(), ",.0f"))
        metrics.append(("Citi Bike Casual (Total Anual)", df_2024["viajes_bici_casual"].sum(), df_2025["viajes_bici_casual"].sum(), ",.0f"))

    log(f"{'Métrica':<40} | {'2024':>14} | {'2025':>14} | {'YoY %':>8}")
    log("-" * 84)
    for label, v24, v25, fmt in metrics:
        yoy = ((v25 - v24) / v24 * 100) if v24 != 0 else 0.0
        log(f"{label:<40} | {format(v24, fmt):>14} | {format(v25, fmt):>14} | {yoy:>+7.2f}%")

    log("-" * 84)
    recaudacion_cbd = df_2025_post["cbd_fee_recaudado_cbd_usd"].sum()
    recaudacion_tot = df_2025_post["cbd_fee_recaudado_total_usd"].sum()
    log(f"Recaudación anual peaje CBD ($0.75) desde 5-Ene-2025 (CBD):   USD {recaudacion_cbd:,.2f}")
    log(f"Recaudación anual peaje CBD ($0.75) desde 5-Ene-2025 (Total): USD {recaudacion_tot:,.2f}")
    log("=" * 84 + "\n")


def main():
    global_start = time.time()
    os.makedirs("data/processed", exist_ok=True)
    cache_dir = os.path.join("data", "processed", "_cache_taxi_monthly")
    os.makedirs(cache_dir, exist_ok=True)

    log("=== INICIANDO PIPELINE ANUAL YELLOW TAXIS (2024–2025 | 24 MESES) ===")

    with tempfile.TemporaryDirectory() as tmp_dir:
        log("\n[ETAPA 1/3] Obteniendo zonas del CBD (Manhattan al sur de la calle 60)...")
        cbd_ids = get_cbd_zone_ids(tmp_dir)
        cbd_ids_sql = ", ".join(map(str, cbd_ids))
        log(f"   -> Listo: {len(cbd_ids)} zonas identificadas en el CBD.")

        log("\n[ETAPA 2/3] Descargando y agregando 24 meses de Yellow Taxis (aprox. 2–5 min total según conexión)...")
        monthly_dfs = []
        periods = [(y, m) for y in [2024, 2025] for m in range(1, 13)]

        for idx, (year, month) in enumerate(periods, start=1):
            step_label = f"{idx:02d}/24 | {year}-{month:02d}"
            cache_file = os.path.join(cache_dir, f"taxi_daily_{year}_{month:02d}.csv")

            if os.path.exists(cache_file):
                df_m = pd.read_csv(cache_file)
                log(f"   [{step_label}] Cargado desde caché ({df_m['viajes_taxi_total'].sum():,} viajes)")
            else:
                t0 = time.time()
                df_m = extract_monthly_taxi_daily(year, month, cbd_ids_sql, tmp_dir, step_label)
                df_m.to_csv(cache_file, index=False)
                dt = time.time() - t0
                sys.stdout.write(
                    f"\r   [{step_label}] Completado en {dt:4.1f}s -> {df_m['viajes_taxi_total'].sum():,} viajes válidos\n"
                )
                sys.stdout.flush()

            monthly_dfs.append(df_m)

    df_taxi_daily = pd.concat(monthly_dfs, ignore_index=True)
    df_taxi_daily["fecha"] = pd.to_datetime(df_taxi_daily["fecha"]).dt.strftime("%Y-%m-%d")

    taxi_out_path = "data/processed/taxi_daily_cbd_2024_2025.csv"
    df_taxi_daily.to_csv(taxi_out_path, index=False)
    log(f"\n[OK] Guardado dataset diario de taxis: {taxi_out_path} ({len(df_taxi_daily)} días)")

    log("\n[ETAPA 3/3] Integrando con base diaria de Clima + Citi Bike + Subte (MTA)...")
    candidate_paths = [
        "data/processed/multimodal_weather_2024_2025.csv",
        "data/processed/multimodal_daily_2024_2025.csv",
        "data/processed/daily_weather_citibike_mta_2024_2025.csv",
    ]
    base_path = next((p for p in candidate_paths if os.path.exists(p)), None)

    if base_path:
        log(f"   -> Cruzando con: {base_path}")
        df_base = pd.read_csv(base_path)
        df_base["fecha"] = pd.to_datetime(df_base["fecha"]).dt.strftime("%Y-%m-%d")

        cols_taxi = [c for c in df_taxi_daily.columns if c == "fecha" or c not in df_base.columns]
        df_master = pd.merge(df_base, df_taxi_daily[cols_taxi], on="fecha", how="left")

        master_out_path = "data/processed/multimodal_daily_2024_2025.csv"
        df_master.to_csv(master_out_path, index=False)
        log(f"[OK] Dataset maestro multimodal guardado en: {master_out_path} ({df_master.shape})")
        print_annual_summary(df_master)
    else:
        log("   [AVISO] No se encontró automáticamente el CSV previo de Clima + Citi Bike + MTA.")
        print_annual_summary(df_taxi_daily)

    total_elapsed = time.time() - global_start
    log(f"=== PROCESO FINALIZADO EN {total_elapsed / 60:.1f} MINUTOS ===")


if __name__ == "__main__":
    main()