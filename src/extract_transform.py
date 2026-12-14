"""
Módulo de extracción y transformación para NYC Urban Mobility Analytics.

Provee funciones parametrizadas por año y mes para obtener métricas horarias
agregadas de viajes en Yellow Taxis (NYC TLC) y pasajeros en subte (MTA).
"""

from __future__ import annotations

import calendar
from pathlib import Path
import tempfile
import zipfile

import duckdb
import pandas as pd
import requests


TLC_BASE_URL = "https://d37ci6vzurychx.cloudfront.net/trip-data"
MTA_SOCRATA_URL = "https://data.ny.gov/resource/wujg-7c2s.json"
CITIBIKE_BASE_URL = "https://s3.amazonaws.com/tripdata"


def get_taxi_hourly(year: int, month: int) -> pd.DataFrame:
    """Extrae y agrega por hora del día los viajes de NYC TLC Yellow Taxis.

    Lee directamente el archivo Parquet remoto mediante DuckDB aplicando filtros
    de consistencia física (distancia positiva < 100 millas y duración positiva).

    Args:
        year: Año de análisis (ej. 2024).
        month: Mes de análisis (1-12).

    Returns:
        DataFrame ordenado por hora_del_dia (0-23) con total_viajes_taxi,
        distancia_promedio_km y duracion_promedio_min.
    """
    parquet_url = f"{TLC_BASE_URL}/yellow_tripdata_{year}-{month:02d}.parquet"

    query = f"""
    SELECT
        CAST(EXTRACT(HOUR FROM tpep_pickup_datetime) AS INTEGER) AS hora_del_dia,
        COUNT(*) AS total_viajes_taxi,
        ROUND(AVG(trip_distance * 1.60934), 2) AS distancia_promedio_km,
        ROUND(AVG(EPOCH(tpep_dropoff_datetime - tpep_pickup_datetime) / 60.0), 2) AS duracion_promedio_min
    FROM '{parquet_url}'
    WHERE trip_distance > 0
      AND trip_distance < 100
      AND tpep_dropoff_datetime > tpep_pickup_datetime
    GROUP BY hora_del_dia
    ORDER BY hora_del_dia;
    """

    con = duckdb.connect()
    try:
        df_taxi = con.execute(query).df()
    finally:
        con.close()

    return df_taxi


def get_mta_hourly(year: int, month: int) -> pd.DataFrame:
    """Extrae y agrega por hora del día el flujo de pasajeros del subte MTA.

    Consulta la API Socrata de NY Open Data agregando directamente en servidor
    por hora del día sobre el rango completo del mes solicitado.

    Args:
        year: Año de análisis (ej. 2024).
        month: Mes de análisis (1-12).

    Returns:
        DataFrame ordenado por hora_del_dia (0-23) con total_pasajeros_subte y
        estaciones_activas.
    """
    last_day = calendar.monthrange(year, month)[1]
    start_ts = f"{year}-{month:02d}-01T00:00:00"
    end_ts = f"{year}-{month:02d}-{last_day:02d}T23:59:59"

    params = {
        "$select": (
            "date_extract_hh(transit_timestamp) AS hora_del_dia, "
            "sum(ridership) AS total_pasajeros_subte, "
            "count(distinct station_complex) AS estaciones_activas"
        ),
        "$where": f"transit_timestamp >= '{start_ts}' AND transit_timestamp <= '{end_ts}'",
        "$group": "date_extract_hh(transit_timestamp)",
        "$order": "hora_del_dia",
    }

    response = requests.get(MTA_SOCRATA_URL, params=params, timeout=60)
    response.raise_for_status()

    records = response.json()
    if not records:
        raise ValueError(
            f"La API de MTA no devolvió registros para {year}-{month:02d}."
        )

    df_mta = pd.DataFrame(records)
    df_mta["hora_del_dia"] = df_mta["hora_del_dia"].astype(int)
    df_mta["total_pasajeros_subte"] = df_mta["total_pasajeros_subte"].astype(float).round().astype("int64")
    df_mta["estaciones_activas"] = df_mta["estaciones_activas"].astype(int)
    df_mta = df_mta.sort_values("hora_del_dia").reset_index(drop=True)

    return df_mta


def _resolve_citibike_url(year: int, month: int) -> str:
    """Resuelve la URL pública en S3 para Citi Bike (.csv.zip o .zip en 2024+)."""
    candidates = [
        f"{CITIBIKE_BASE_URL}/{year}{month:02d}-citibike-tripdata.csv.zip",
        f"{CITIBIKE_BASE_URL}/{year}{month:02d}-citibike-tripdata.zip",
    ]
    for url in candidates:
        resp = requests.head(url, timeout=30)
        if resp.status_code == 200:
            return url
    raise FileNotFoundError(
        f"No se encontró archivo Citi Bike en S3 para {year}-{month:02d} "
        f"(probadas: {', '.join(candidates)})."
    )


def get_citibike_hourly(year: int, month: int) -> pd.DataFrame:
    """Extrae y agrega por hora del día los viajes de Citi Bike NYC.

    Descarga el archivo ZIP mensual en un directorio temporal, extrae los CSV
    internos (ignorando metadatos __MACOSX) y procesa la agregación con DuckDB
    separando usuarios 'member' y 'casual'.

    Args:
        year: Año de análisis (ej. 2024).
        month: Mes de análisis (1-12).

    Returns:
        DataFrame ordenado por hora_del_dia (0-23) con viajes_bici_member,
        viajes_bici_casual, viajes_bici_total, duracion_bici_member_min y
        duracion_bici_casual_min.
    """
    zip_url = _resolve_citibike_url(year, month)

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        zip_file_path = tmp_path / f"{year}{month:02d}-citibike-tripdata.zip"

        with requests.get(zip_url, stream=True, timeout=120) as response:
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
            raise ValueError(
                f"El archivo ZIP {zip_url} no contiene archivos CSV válidos."
            )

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
            CAST(EXTRACT(HOUR FROM started_ts) AS INTEGER) AS hora_del_dia,
            COUNT(*) FILTER (WHERE member_casual = 'member') AS viajes_bici_member,
            COUNT(*) FILTER (WHERE member_casual = 'casual') AS viajes_bici_casual,
            COUNT(*) AS viajes_bici_total,
            ROUND(AVG(EPOCH(ended_ts - started_ts) / 60.0) FILTER (WHERE member_casual = 'member'), 2) AS duracion_bici_member_min,
            ROUND(AVG(EPOCH(ended_ts - started_ts) / 60.0) FILTER (WHERE member_casual = 'casual'), 2) AS duracion_bici_casual_min
        FROM viajes
        WHERE started_ts IS NOT NULL
          AND ended_ts IS NOT NULL
          AND ended_ts > started_ts
          AND EPOCH(ended_ts - started_ts) <= 86400
        GROUP BY hora_del_dia
        ORDER BY hora_del_dia;
        """

        con = duckdb.connect()
        try:
            df_citibike = con.execute(query).df()
        finally:
            con.close()

    return df_citibike
