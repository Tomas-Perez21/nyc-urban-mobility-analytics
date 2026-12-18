import calendar
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import time

import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import pandas as pd
import requests


API_2024 = "https://data.ny.gov/resource/kv7t-n8in.json"
API_2025 = "https://data.ny.gov/resource/gxb3-akrn.json"
OUTPUT_CSV = Path("data/processed/mta_bus_hourly_2024_2025.csv")
OUTPUT_FIG = Path("outputs/figuras/v3_mta_bus_hourly.png")
REQUIRED_COLUMNS = {"transit_timestamp", "bus_route", "ridership"}


def verify_schema() -> None:
    """Consulta $limit=1 en ambos endpoints para verificar nombres exactos de columnas."""
    for label, url in [("2020-2024 (kv7t-n8in)", API_2024), ("2025+ (gxb3-akrn)", API_2025)]:
        print(f"Verificando esquema de {label}: {url} ($limit=1)...")
        resp = requests.get(url, params={"$limit": 1}, timeout=30)
        resp.raise_for_status()
        rows = resp.json()
        if not rows:
            raise ValueError(f"La consulta $limit=1 en {url} no devolvió registros.")
        cols = list(rows[0].keys())
        print(f"  Columnas detectadas: {cols}")
        missing = REQUIRED_COLUMNS - set(cols)
        if missing:
            raise ValueError(f"Faltan columnas esperadas en {url}: {sorted(missing)}")


def get_max_timestamp_2025() -> pd.Timestamp:
    """Consulta la fecha máxima real disponible en el dataset 2025+ (gxb3-akrn)."""
    print(f"Consultando fecha máxima real en {API_2025} ($select=max(transit_timestamp))...")
    resp = requests.get(
        API_2025,
        params={"$select": "max(transit_timestamp) AS max_ts"},
        timeout=60,
    )
    if not resp.ok:
        raise requests.HTTPError(f"{resp.status_code} {resp.reason}: {resp.text}", response=resp)
    rows = resp.json()
    if not rows or "max_ts" not in rows[0]:
        raise ValueError("No se pudo obtener max(transit_timestamp) de gxb3-akrn.")
    max_ts = pd.to_datetime(rows[0]["max_ts"])
    print(f"Fecha máxima real detectada en gxb3-akrn: {max_ts.strftime('%Y-%m-%d %H:%M:%S')}")
    return max_ts


def fetch_month_aggregates(
    api_url: str,
    year: int,
    month: int,
    start_dt: str,
    end_dt: str,
) -> pd.DataFrame:
    """Consulta agregados horarios de un mes en el servidor Socrata."""
    params = {
        "$select": (
            "date_extract_hh(transit_timestamp) AS hour, "
            "starts_with(bus_route, 'M') AS is_manhattan, "
            "sum(ridership) AS total_ridership"
        ),
        "$where": f"transit_timestamp >= '{start_dt}' AND transit_timestamp <= '{end_dt}'",
        "$group": "hour, is_manhattan",
        "$limit": 100,
    }

    last_err = None
    for attempt in range(1, 4):
        try:
            resp = requests.get(api_url, params=params, timeout=90)
            if not resp.ok:
                raise requests.HTTPError(
                    f"{resp.status_code} {resp.reason}: {resp.text}", response=resp
                )
            data = resp.json()
            if not data:
                return pd.DataFrame(columns=["year", "hour", "is_manhattan", "total_ridership"])
            df = pd.DataFrame(data)
            df["year"] = year
            df["hour"] = pd.to_numeric(df["hour"], errors="raise").astype("int64")
            df["is_manhattan"] = df["is_manhattan"].astype(bool)
            df["total_ridership"] = (
                pd.to_numeric(df["total_ridership"], errors="raise").round().astype("int64")
            )
            return df[["year", "hour", "is_manhattan", "total_ridership"]]
        except Exception as exc:
            last_err = exc
            if attempt < 3:
                time.sleep(2 * attempt)

    raise RuntimeError(f"Falló consulta {year}-{month:02d} en {api_url}: {last_err}")


def build_month_windows(year: int, cutoff_month: int, cutoff_day: int) -> list[tuple[int, str, str]]:
    """Genera ventanas mensuales desde 01-01 hasta cutoff_month-cutoff_day para un año."""
    windows = []
    for month in range(1, cutoff_month + 1):
        last_day = calendar.monthrange(year, month)[1]
        end_day = min(last_day, cutoff_day) if month == cutoff_month else last_day
        start_dt = f"{year}-{month:02d}-01T00:00:00"
        end_dt = f"{year}-{month:02d}-{end_day:02d}T23:59:59"
        windows.append((month, start_dt, end_dt))
    return windows


def fetch_all_hourly(max_ts_2025: pd.Timestamp) -> tuple[pd.DataFrame, str]:
    """Ejecuta consultas mensuales agregadas en paralelo para 2024 y 2025 (like-for-like)."""
    if max_ts_2025 >= pd.Timestamp("2025-12-31"):
        cutoff_month, cutoff_day = 12, 31
    else:
        cutoff_month, cutoff_day = max_ts_2025.month, max_ts_2025.day

    range_label = f"01-01 a {cutoff_month:02d}-{cutoff_day:02d}"
    print(f"Consultando agregados horarios 2024 vs. 2025 (rango like-for-like: {range_label})...")

    tasks = []
    for year, url in [(2024, API_2024), (2025, API_2025)]:
        for month, start_dt, end_dt in build_month_windows(year, cutoff_month, cutoff_day):
            tasks.append((url, year, month, start_dt, end_dt))

    frames = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        future_map = {
            pool.submit(fetch_month_aggregates, url, year, month, start_dt, end_dt): (year, month)
            for url, year, month, start_dt, end_dt in tasks
        }
        for future in as_completed(future_map):
            yr, mo = future_map[future]
            df_part = future.result()
            frames.append(df_part)
            print(f"  OK {yr}-{mo:02d} ({len(df_part)} filas)")

    df_all = pd.concat(frames, ignore_index=True)
    grouped = (
        df_all.groupby(["year", "hour", "is_manhattan"], as_index=False)["total_ridership"]
        .sum()
    )
    return grouped, range_label


def build_comparison_table(df: pd.DataFrame) -> pd.DataFrame:
    """Construye la tabla comparativa horaria (0-23) para Total Ciudad y Rutas Manhattan (M*)."""
    city = (
        df.groupby(["year", "hour"], as_index=False)["total_ridership"]
        .sum()
        .pivot(index="hour", columns="year", values="total_ridership")
        .fillna(0)
        .astype("int64")
        .rename(columns={2024: "ridership_2024", 2025: "ridership_2025"})
    )

    mht = (
        df[df["is_manhattan"]]
        .groupby(["year", "hour"], as_index=False)["total_ridership"]
        .sum()
        .pivot(index="hour", columns="year", values="total_ridership")
        .fillna(0)
        .astype("int64")
        .rename(columns={2024: "manhattan_ridership_2024", 2025: "manhattan_ridership_2025"})
    )

    merged = city.join(mht, how="outer").fillna(0).astype("int64").reset_index()
    merged["yoy_pct"] = (
        (merged["ridership_2025"] - merged["ridership_2024"])
        / merged["ridership_2024"].replace(0, pd.NA)
        * 100
    ).round(2)
    merged["manhattan_yoy_pct"] = (
        (merged["manhattan_ridership_2025"] - merged["manhattan_ridership_2024"])
        / merged["manhattan_ridership_2024"].replace(0, pd.NA)
        * 100
    ).round(2)

    cols = [
        "hour",
        "ridership_2024",
        "ridership_2025",
        "yoy_pct",
        "manhattan_ridership_2024",
        "manhattan_ridership_2025",
        "manhattan_yoy_pct",
    ]
    return merged[cols].sort_values("hour").reset_index(drop=True)


def plot_hourly_comparison(df_out: pd.DataFrame, range_label: str) -> None:
    """Genera gráfico comparativo 2024 vs. 2025 por hora para Total Ciudad y Manhattan (M*)."""
    OUTPUT_FIG.parent.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.5))

    panels = [
        ("ridership_2024", "ridership_2025", "Total Ciudad (NYC)"),
        ("manhattan_ridership_2024", "manhattan_ridership_2025", "Rutas Manhattan (M*)"),
    ]
    for ax, (col_2024, col_2025, title) in zip(axes, panels):
        ax.plot(
            df_out["hour"],
            df_out[col_2024],
            marker="o",
            markersize=4,
            linewidth=2,
            label="2024",
            color="#4C78A8",
        )
        ax.plot(
            df_out["hour"],
            df_out[col_2025],
            marker="o",
            markersize=4,
            linewidth=2,
            label="2025",
            color="#E45756",
        )
        ax.set_title(title, fontsize=12, fontweight="bold")
        ax.set_xlabel("Hora del día (0–23)")
        ax.set_xticks(range(0, 24, 2))
        ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x / 1e6:.1f}M"))
        ax.grid(True, linestyle="--", alpha=0.35)
        ax.legend()

    axes[0].set_ylabel("Pasajeros (ridership)")
    fig.suptitle(
        f"MTA Bus Hourly Ridership — 2024 vs. 2025 ({range_label})",
        fontsize=13,
        fontweight="bold",
    )
    fig.tight_layout()
    fig.savefig(OUTPUT_FIG, dpi=150)
    plt.close(fig)
    print(f"Gráfico guardado en: {OUTPUT_FIG}")


def print_summary(df_out: pd.DataFrame, range_label: str) -> None:
    """Imprime en consola los totales comparados y la tabla de las 24 horas."""
    c24 = int(df_out["ridership_2024"].sum())
    c25 = int(df_out["ridership_2025"].sum())
    cyoy = (c25 - c24) / c24 * 100 if c24 else 0.0

    m24 = int(df_out["manhattan_ridership_2024"].sum())
    m25 = int(df_out["manhattan_ridership_2025"].sum())
    myoy = (m25 - m24) / m24 * 100 if m24 else 0.0

    print("\n" + "=" * 78)
    print(f"RESUMEN ({range_label}) - MTA BUS HOURLY RIDERSHIP (2024 vs. 2025)")
    print("=" * 78)
    print(f"Total Ciudad NYC : 2024={c24:,} | 2025={c25:,} | Dif={c25 - c24:+,} ({cyoy:+.2f}% YoY)")
    print(f"Rutas Manhattan  : 2024={m24:,} | 2025={m25:,} | Dif={m25 - m24:+,} ({myoy:+.2f}% YoY)")

    print("\n" + "-" * 78)
    print("TABLA HORARIA (0-23)")
    print("-" * 78)
    print(df_out.to_string(index=False))


def main() -> None:
    verify_schema()
    max_ts_2025 = get_max_timestamp_2025()
    df_raw, range_label = fetch_all_hourly(max_ts_2025)
    df_out = build_comparison_table(df_raw)

    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df_out.to_csv(OUTPUT_CSV, index=False)
    print(f"\nArchivo guardado en: {OUTPUT_CSV} ({len(df_out)} filas)")

    plot_hourly_comparison(df_out, range_label)
    print_summary(df_out, range_label)


if __name__ == "__main__":
    main()
