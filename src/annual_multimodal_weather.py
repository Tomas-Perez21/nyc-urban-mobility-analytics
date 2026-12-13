import calendar
import os
import tempfile
import zipfile
from pathlib import Path

import duckdb
import pandas as pd
import requests


OUTPUT_CSV = Path("data/processed/annual_multimodal_weather_2024_2025.csv")


def get_annual_weather(year: int) -> pd.DataFrame:
    """Descarga el clima histórico diario de Manhattan para todo el año desde Open-Meteo."""
    print(f"[{year}] Descargando clima diario desde Open-Meteo...")
    url = "https://archive-api.open-meteo.com/v1/archive"
    params = {
        "latitude": 40.7831,
        "longitude": -73.9712,
        "start_date": f"{year}-01-01",
        "end_date": f"{year}-12-31",
        "daily": "temperature_2m_mean,temperature_2m_min,precipitation_sum,snowfall_sum",
        "timezone": "America/New_York",
    }
    resp = requests.get(url, params=params, timeout=60)
    resp.raise_for_status()
    daily = resp.json()["daily"]

    df_weather = pd.DataFrame(
        {
            "anio": year,
            "fecha": pd.to_datetime(daily["time"]).strftime("%Y-%m-%d"),
            "temp_media_c": daily["temperature_2m_mean"],
            "temp_min_c": daily["temperature_2m_min"],
            "precipitacion_mm": daily["precipitation_sum"],
            "nieve_cm": daily["snowfall_sum"],
        }
    )
    df_weather["mes"] = pd.to_datetime(df_weather["fecha"]).dt.month
    df_weather["es_seco_templado"] = (df_weather["precipitacion_mm"] < 1.0) & (
        df_weather["temp_media_c"] > 0.0
    )
    return df_weather


def get_annual_mta_daily(year: int) -> pd.DataFrame:
    """Trae el 100% de pasajeros diarios del Subte MTA para todo el año usando Socrata $group."""
    print(f"[{year}] Consultando pasajeros diarios del Subte MTA (API Socrata agregada)...")
    # NY Open Data dividió MTA Subway Hourly Ridership en dos datasets:
    # - 2020-2024: wujg-7c2s
    # - 2025-presente: 5wq4-mkjj
    endpoints = [
        "https://data.ny.gov/resource/wujg-7c2s.json",
        "https://data.ny.gov/resource/5wq4-mkjj.json",
    ]
    params = {
        "$select": "date_trunc_ymd(transit_timestamp) AS fecha_dt, sum(ridership) AS pasajeros_subte",
        "$where": f"transit_timestamp >= '{year}-01-01T00:00:00' AND transit_timestamp <= '{year}-12-31T23:59:59'",
        "$group": "fecha_dt",
        "$order": "fecha_dt ASC",
        "$limit": 1000,
    }

    frames = []
    for url in endpoints:
        resp = requests.get(url, params=params, timeout=90)
        if resp.status_code != 200:
            continue
        data = resp.json()
        if not data or not isinstance(data, list):
            continue
        df_part = pd.DataFrame(data)
        date_col = next((c for c in df_part.columns if "fecha" in c or "transit" in c), None)
        val_col = next((c for c in df_part.columns if "pasajeros" in c or "ridership" in c), None)
        if date_col and val_col:
            df_part["fecha"] = pd.to_datetime(df_part[date_col]).dt.strftime("%Y-%m-%d")
            df_part["pasajeros_subte"] = pd.to_numeric(df_part[val_col], errors="coerce").fillna(0)
            frames.append(df_part[["fecha", "pasajeros_subte"]])

    if not frames:
        raise RuntimeError(f"No se pudieron obtener datos diarios de MTA Subway para el año {year}.")

    df_mta = (
        pd.concat(frames, ignore_index=True)
        .groupby("fecha", as_index=False)["pasajeros_subte"]
        .sum()
    )
    df_mta["pasajeros_subte"] = df_mta["pasajeros_subte"].astype("int64")
    return df_mta

def get_citibike_month_daily(year: int, month: int, con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Descarga un ZIP mensual de Citi Bike en carpeta temporal y agrega viajes diarios por member/casual."""
    urls = [
        f"https://s3.amazonaws.com/tripdata/{year}{month:02d}-citibike-tripdata.csv.zip",
        f"https://s3.amazonaws.com/tripdata/{year}{month:02d}-citibike-tripdata.zip",
    ]

    last_day = calendar.monthrange(year, month)[1]
    start_str = f"{year}-{month:02d}-01"
    end_str = f"{year}-{month:02d}-{last_day:02d}"

    with tempfile.TemporaryDirectory() as tmpdir:
        zip_path = os.path.join(tmpdir, "citibike.zip")
        downloaded = False
        for u in urls:
            r = requests.get(u, stream=True, timeout=180)
            if r.status_code == 200:
                with open(zip_path, "wb") as f:
                    for chunk in r.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            f.write(chunk)
                downloaded = True
                break

        if not downloaded:
            raise RuntimeError(f"No se pudo descargar Citi Bike para {year}-{month:02d}")

        csv_files = []
        with zipfile.ZipFile(zip_path, "r") as zf:
            for member in zf.namelist():
                if member.endswith(".csv") and not member.startswith("__MACOSX"):
                    extracted = zf.extract(member, tmpdir)
                    csv_files.append(extracted.replace("\\", "/"))

        if not csv_files:
            raise RuntimeError(f"El ZIP de Citi Bike {year}-{month:02d} no contiene archivos CSV válidos.")

        files_sql = "[" + ", ".join(f"'{p}'" for p in csv_files) + "]"
        query = f"""
        SELECT
            STRFTIME(CAST(started_at AS DATE), '%Y-%m-%d') AS fecha,
            SUM(CASE WHEN member_casual = 'member' THEN 1 ELSE 0 END) AS viajes_bici_member,
            SUM(CASE WHEN member_casual = 'casual' THEN 1 ELSE 0 END) AS viajes_bici_casual,
            COUNT(*) AS viajes_bici_total,
            ROUND(AVG(CASE WHEN member_casual = 'member' THEN EPOCH(CAST(ended_at AS TIMESTAMP) - CAST(started_at AS TIMESTAMP)) / 60.0 END), 2) AS duracion_bici_member_min,
            ROUND(AVG(CASE WHEN member_casual = 'casual' THEN EPOCH(CAST(ended_at AS TIMESTAMP) - CAST(started_at AS TIMESTAMP)) / 60.0 END), 2) AS duracion_bici_casual_min
        FROM read_csv_auto({files_sql}, union_by_name=True, ignore_errors=True)
        WHERE started_at IS NOT NULL
          AND ended_at IS NOT NULL
          AND CAST(ended_at AS TIMESTAMP) > CAST(started_at AS TIMESTAMP)
          AND EPOCH(CAST(ended_at AS TIMESTAMP) - CAST(started_at AS TIMESTAMP)) <= 86400
          AND CAST(started_at AS DATE) BETWEEN DATE '{start_str}' AND DATE '{end_str}'
        GROUP BY fecha
        ORDER BY fecha;
        """
        return con.execute(query).df()


def get_annual_citibike_daily(year: int) -> pd.DataFrame:
    """Itera los 12 meses del año para Citi Bike."""
    con = duckdb.connect()
    monthly_dfs = []
    for month in range(1, 13):
        print(f"  -> Procesando Citi Bike {year}-{month:02d}...")
        df_m = get_citibike_month_daily(year, month, con)
        monthly_dfs.append(df_m)
    con.close()
    return pd.concat(monthly_dfs, ignore_index=True)


def build_annual_dataset(years=(2024, 2025)) -> pd.DataFrame:
    all_years = []
    for year in years:
        df_w = get_annual_weather(year)
        df_mta = get_annual_mta_daily(year)
        df_cb = get_annual_citibike_daily(year)

        df_year = df_w.merge(df_cb, on="fecha", how="left").merge(df_mta, on="fecha", how="left")
        all_years.append(df_year)

    df_full = pd.concat(all_years, ignore_index=True)
    cols_order = [
        "anio",
        "mes",
        "fecha",
        "temp_media_c",
        "temp_min_c",
        "precipitacion_mm",
        "nieve_cm",
        "es_seco_templado",
        "viajes_bici_member",
        "viajes_bici_casual",
        "viajes_bici_total",
        "duracion_bici_member_min",
        "duracion_bici_casual_min",
        "pasajeros_subte",
    ]
    return df_full[cols_order]


def print_annual_summary(df: pd.DataFrame) -> None:
    print("\n" + "=" * 80)
    print("RESUMEN ANUAL MULTIMODAL Y CLIMA (2024 vs. 2025)")
    print("=" * 80)

    agg = df.groupby("anio").agg(
        dias=("fecha", "count"),
        temp_media_c=("temp_media_c", "mean"),
        precip_total_mm=("precipitacion_mm", "sum"),
        nieve_total_cm=("nieve_cm", "sum"),
        dias_seco_templado=("es_seco_templado", "sum"),
        bici_member=("viajes_bici_member", "sum"),
        bici_casual=("viajes_bici_casual", "sum"),
        bici_total=("viajes_bici_total", "sum"),
        subte_total=("pasajeros_subte", "sum"),
    )
    print(agg.to_string())

    if 2024 in agg.index and 2025 in agg.index:
        print("\n--- VARIACIÓN INTERANUAL (% YoY 2025 vs 2024) ---")
        for col in ["bici_member", "bici_casual", "bici_total", "subte_total"]:
            v24 = agg.loc[2024, col]
            v25 = agg.loc[2025, col]
            pct = (v25 / v24 - 1) * 100
            print(f"{col:15s}: {v24:>13,.0f} -> {v25:>13,.0f} ({pct:+.2f}%)")

        st = df[df["es_seco_templado"]].groupby("anio")[
            ["viajes_bici_member", "viajes_bici_casual", "viajes_bici_total"]
        ].mean()
        print("\n--- PROMEDIO DIARIO EN DÍAS SECOS Y TEMPLADOS (precip < 1mm y temp > 0°C) ---")
        print(st.round(1).to_string())
        for col in ["viajes_bici_member", "viajes_bici_casual", "viajes_bici_total"]:
            pct_st = (st.loc[2025, col] / st.loc[2024, col] - 1) * 100
            print(f"  {col}: {pct_st:+.2f}% YoY")

    print("\n--- COMPARATIVA TRIMESTRAL (% YoY 2025 vs 2024) ---")
    df["trimestre"] = "Q" + (((df["mes"] - 1) // 3) + 1).astype(str)
    q_agg = df.groupby(["trimestre", "anio"])[
        ["viajes_bici_member", "viajes_bici_casual", "viajes_bici_total", "pasajeros_subte"]
    ].sum().unstack("anio")
    for col in ["viajes_bici_member", "viajes_bici_casual", "pasajeros_subte"]:
        yoy_q = (q_agg[(col, 2025)] / q_agg[(col, 2024)] - 1) * 100
        print(f"\n{col}:")
        for q in ["Q1", "Q2", "Q3", "Q4"]:
            print(f"  {q}: {q_agg.loc[q, (col, 2024)]:>12,.0f} -> {q_agg.loc[q, (col, 2025)]:>12,.0f} ({yoy_q.loc[q]:+.2f}%)")


if __name__ == "__main__":
    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df_annual = build_annual_dataset(years=(2024, 2025))
    df_annual.to_csv(OUTPUT_CSV, index=False)
    print(f"\nArchivo guardado exitosamente en: {OUTPUT_CSV} ({len(df_annual)} filas)")
    print_annual_summary(df_annual)