"""
Análisis multimodal Etapa 2 (v2.0): Demanda interanual de Subte (MTA) y Citi Bike
(Enero 2024 vs. Enero 2025) con variables climáticas de control (Open-Meteo).

Complementa el análisis de Yellow Taxis (Paso 1) incorporando:
1. Clima diario histórico de Manhattan (Open-Meteo Archive API).
2. Viajes diarios de Citi Bike (S3 oficial, DuckDB) segmentados por member/casual
   y cruzados con condiciones climáticas (días secos y templados vs. fríos/con precipitación).
3. Volumen total real de pasajeros del Subte MTA vía API Socrata ($select + $group
   por fecha, sin el tope de 100.000 filas de la v1.0), consultando el dataset
   2020-2024 (wujg-7c2s) para 2024-01 y Beginning 2025 (5wq4-mkjj) para 2025-01.

Salida:
    - data/processed/multimodal_weather_2024_vs_2025.csv
    - Resumen comparativo en consola (Enero 2024 vs. Enero 2025).
"""

from __future__ import annotations

import calendar
from pathlib import Path
import sys
import tempfile
import zipfile

import duckdb
import pandas as pd
import requests


OPEN_METEO_URL = "https://archive-api.open-meteo.com/v1/archive"
MANHATTAN_LAT = 40.7831
MANHATTAN_LON = -73.9712
NYC_TZ = "America/New_York"

CITIBIKE_BASE_URL = "https://s3.amazonaws.com/tripdata"

MTA_DATASETS = {
    "2024": "https://data.ny.gov/resource/wujg-7c2s.json",  # 2020-2024
    "2025": "https://data.ny.gov/resource/5wq4-mkjj.json",  # Beginning 2025
}

OUTPUT_CSV_PATH = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "processed"
    / "multimodal_weather_2024_vs_2025.csv"
)


def get_weather_daily(year: int, month: int) -> pd.DataFrame:
    """Descarga el clima diario histórico de Manhattan desde Open-Meteo Archive API."""
    last_day = calendar.monthrange(year, month)[1]
    start_date = f"{year}-{month:02d}-01"
    end_date = f"{year}-{month:02d}-{last_day:02d}"

    params = {
        "latitude": MANHATTAN_LAT,
        "longitude": MANHATTAN_LON,
        "start_date": start_date,
        "end_date": end_date,
        "daily": "temperature_2m_mean,temperature_2m_min,precipitation_sum,snowfall_sum",
        "timezone": NYC_TZ,
    }
    resp = requests.get(OPEN_METEO_URL, params=params, timeout=30)
    resp.raise_for_status()
    daily = resp.json()["daily"]

    df = pd.DataFrame(
        {
            "fecha": daily["time"],
            "temp_media_c": daily["temperature_2m_mean"],
            "temp_min_c": daily["temperature_2m_min"],
            "precipitacion_mm": daily["precipitation_sum"],
            "nieve_cm": daily["snowfall_sum"],
        }
    )
    df["periodo"] = f"{year}-{month:02d}"
    df["es_seco_templado"] = (
        (df["precipitacion_mm"] < 1.0)
        & (df["nieve_cm"] < 0.1)
        & (df["temp_media_c"] > 0.0)
    )
    return df


def _resolve_citibike_url(year: int, month: int) -> str:
    """Resuelve la URL pública en S3 para Citi Bike (.csv.zip o .zip)."""
    candidates = [
        f"{CITIBIKE_BASE_URL}/{year}{month:02d}-citibike-tripdata.csv.zip",
        f"{CITIBIKE_BASE_URL}/{year}{month:02d}-citibike-tripdata.zip",
    ]
    for url in candidates:
        resp = requests.head(url, timeout=30)
        if resp.status_code == 200:
            return url
    raise FileNotFoundError(
        f"No se encontró archivo Citi Bike en S3 para {year}-{month:02d}."
    )


def get_citibike_daily(year: int, month: int) -> pd.DataFrame:
    """Extrae y agrega por fecha los viajes de Citi Bike (member vs casual) usando DuckDB."""
    zip_url = _resolve_citibike_url(year, month)

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        zip_file_path = tmp_path / f"{year}{month:02d}-citibike-tripdata.zip"

        with requests.get(zip_url, stream=True, timeout=180) as response:
            response.raise_for_status()
            with open(zip_file_path, "wb") as f:
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        f.write(chunk)

        csv_paths: list[str] = []
        with zipfile.ZipFile(zip_file_path, "r") as zf:
            for member in zf.namelist():
                name_lower = member.lower()
                if (
                    name_lower.endswith(".csv")
                    and not member.startswith("__MACOSX")
                    and not Path(member).name.startswith(".")
                ):
                    extracted = Path(zf.extract(member, path=tmp_path))
                    csv_paths.append(extracted.as_posix())

        if not csv_paths:
            raise ValueError(f"El ZIP {zip_url} no contiene CSVs válidos.")

        csv_list_sql = ", ".join(f"'{p}'" for p in csv_paths)
        query = f"""
        WITH viajes AS (
            SELECT
                TRY_CAST(started_at AS TIMESTAMP) AS started_ts,
                TRY_CAST(ended_at AS TIMESTAMP) AS ended_ts,
                LOWER(TRIM(CAST(member_casual AS VARCHAR))) AS member_casual
            FROM read_csv_auto([{csv_list_sql}], union_by_name=true)
        )
        SELECT
            STRFTIME(started_ts, '%Y-%m-%d') AS fecha,
            COUNT(*) FILTER (WHERE member_casual = 'member') AS viajes_bici_member,
            COUNT(*) FILTER (WHERE member_casual = 'casual') AS viajes_bici_casual,
            COUNT(*) AS viajes_bici_total
        FROM viajes
        WHERE started_ts IS NOT NULL
          AND ended_ts IS NOT NULL
          AND ended_ts > started_ts
          AND EPOCH(ended_ts - started_ts) <= 86400
          AND EXTRACT(YEAR FROM started_ts) = {year}
          AND EXTRACT(MONTH FROM started_ts) = {month}
        GROUP BY fecha
        ORDER BY fecha;
        """

        con = duckdb.connect()
        try:
            df = con.execute(query).df()
        finally:
            con.close()

    return df


def get_mta_daily(year: int, month: int) -> pd.DataFrame:
    """Consulta el 100% de pasajeros diarios del Subte MTA vía Socrata ($select + $group).

    Divide el mes en bloques de 5 días para evitar timeouts del servidor Socrata en
    tablas multi-anuales de gran volumen.
    """
    dataset_url = MTA_DATASETS.get(str(year))
    if not dataset_url:
        raise ValueError(f"No hay endpoint MTA configurado para el año {year}.")

    last_day = calendar.monthrange(year, month)[1]
    all_rows: list[dict] = []

    day_start = 1
    while day_start <= last_day:
        day_end = min(day_start + 4, last_day)
        ts_start = f"{year}-{month:02d}-{day_start:02d}T00:00:00"
        ts_end = f"{year}-{month:02d}-{day_end:02d}T23:59:59"

        params = {
            "$select": "date_trunc_ymd(transit_timestamp) as fecha, sum(ridership) as pasajeros_subte",
            "$where": f"transit_timestamp >= '{ts_start}' AND transit_timestamp <= '{ts_end}'",
            "$group": "date_trunc_ymd(transit_timestamp)",
            "$order": "fecha",
            "$limit": 100,
        }
        resp = requests.get(dataset_url, params=params, timeout=120)
        resp.raise_for_status()
        all_rows.extend(resp.json())
        day_start = day_end + 1

    if not all_rows:
        raise ValueError(f"La API de MTA no devolvió registros para {year}-{month:02d}.")

    df = pd.DataFrame(all_rows)
    df["fecha"] = df["fecha"].str.slice(0, 10)
    df["pasajeros_subte"] = df["pasajeros_subte"].astype(float).round().astype("int64")
    return df[["fecha", "pasajeros_subte"]].sort_values("fecha").reset_index(drop=True)


def build_monthly_dataset(year: int, month: int) -> pd.DataFrame:
    """Integra clima diario, Citi Bike y Subte MTA para un mes dado."""
    print(f"Descargando clima diario {year}-{month:02d} (Open-Meteo)...")
    df_weather = get_weather_daily(year, month)

    print(f"Descargando y procesando Citi Bike {year}-{month:02d} (DuckDB)...")
    df_bike = get_citibike_daily(year, month)

    print(f"Consultando Subte MTA {year}-{month:02d} (Socrata $group)...")
    df_mta = get_mta_daily(year, month)

    df = df_weather.merge(df_bike, on="fecha", how="left").merge(
        df_mta, on="fecha", how="left"
    )
    return df


def _yoy_pct(val_2024: float, val_2025: float) -> float:
    return round(100.0 * (val_2025 - val_2024) / val_2024, 2) if val_2024 else 0.0


def print_console_summary(df: pd.DataFrame) -> None:
    """Imprime en consola el resumen comparativo Enero 2024 vs. Enero 2025."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    d24 = df[df["periodo"] == "2024-01"]
    d25 = df[df["periodo"] == "2025-01"]

    print("\n" + "=" * 100)
    print("NYC MULTIMODAL + CLIMA | COMPARATIVA ENERO 2024 vs. ENERO 2025")
    print("=" * 100)

    # 1. Clima
    print("\n[1] CLIMA HISTORICO EN MANHATTAN (Open-Meteo)")
    weather_rows = []
    for label, sub in [("2024-01", d24), ("2025-01", d25)]:
        weather_rows.append(
            {
                "periodo": label,
                "temp_media_mes_c": round(sub["temp_media_c"].mean(), 2),
                "temp_min_abs_c": round(sub["temp_min_c"].min(), 2),
                "dias_temp_media_bajo_0c": int((sub["temp_media_c"] <= 0).sum()),
                "dias_lluvia_>=1mm": int((sub["precipitacion_mm"] >= 1.0).sum()),
                "dias_nieve_>=0.1cm": int((sub["nieve_cm"] >= 0.1).sum()),
                "precip_total_mm": round(sub["precipitacion_mm"].sum(), 1),
                "nieve_total_cm": round(sub["nieve_cm"].sum(), 1),
                "dias_secos_templados": int(sub["es_seco_templado"].sum()),
            }
        )
    print(pd.DataFrame(weather_rows).to_string(index=False))

    # 2. Citi Bike total + segmentado por clima
    print("\n[2] CITI BIKE - TOTAL MENSUAL Y CONTROL POR CLIMA")
    print("    (Criterio 'Seco y templado': precip < 1.0 mm, nieve < 0.1 cm y temp_media > 0.0 C)")

    bike_metrics = []
    for col, nombre in [
        ("viajes_bici_member", "Member"),
        ("viajes_bici_casual", "Casual"),
        ("viajes_bici_total", "Total"),
    ]:
        t24 = int(d24[col].sum())
        t25 = int(d25[col].sum())
        seco24 = round(d24.loc[d24["es_seco_templado"], col].mean(), 0)
        seco25 = round(d25.loc[d25["es_seco_templado"], col].mean(), 0)
        frio24 = round(d24.loc[~d24["es_seco_templado"], col].mean(), 0)
        frio25 = round(d25.loc[~d25["es_seco_templado"], col].mean(), 0)
        bike_metrics.append(
            {
                "usuario": nombre,
                "total_2024_01": t24,
                "total_2025_01": t25,
                "yoy_total_pct": _yoy_pct(t24, t25),
                "prom_dia_seco_templ_2024": int(seco24),
                "prom_dia_seco_templ_2025": int(seco25),
                "yoy_seco_templ_pct": _yoy_pct(seco24, seco25),
                "prom_dia_frio_precip_2024": int(frio24),
                "prom_dia_frio_precip_2025": int(frio25),
                "yoy_frio_precip_pct": _yoy_pct(frio24, frio25),
            }
        )
    print(pd.DataFrame(bike_metrics).to_string(index=False))

    # 3. Subte MTA
    print("\n[3] SUBTE MTA - VOLUMEN TOTAL REAL DEL MES COMPLETO")
    mta24 = int(d24["pasajeros_subte"].sum())
    mta25 = int(d25["pasajeros_subte"].sum())
    mta_df = pd.DataFrame(
        [
            {
                "modo": "Subte MTA (100% mes)",
                "pasajeros_2024_01": mta24,
                "pasajeros_2025_01": mta25,
                "yoy_pct": _yoy_pct(mta24, mta25),
                "prom_diario_2024": int(round(d24["pasajeros_subte"].mean())),
                "prom_diario_2025": int(round(d25["pasajeros_subte"].mean())),
            }
        ]
    )
    print(mta_df.to_string(index=False))
    print("=" * 100)


def main() -> None:
    df_2024 = build_monthly_dataset(2024, 1)
    df_2025 = build_monthly_dataset(2025, 1)

    df_all = pd.concat([df_2024, df_2025], ignore_index=True)
    cols = [
        "periodo",
        "fecha",
        "temp_media_c",
        "temp_min_c",
        "precipitacion_mm",
        "nieve_cm",
        "es_seco_templado",
        "viajes_bici_member",
        "viajes_bici_casual",
        "viajes_bici_total",
        "pasajeros_subte",
    ]
    df_all = df_all[cols].sort_values(["periodo", "fecha"]).reset_index(drop=True)

    OUTPUT_CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    df_all.to_csv(OUTPUT_CSV_PATH, index=False)

    print_console_summary(df_all)
    print(f"\nCSV guardado en: {OUTPUT_CSV_PATH}")


if __name__ == "__main__":
    main()
