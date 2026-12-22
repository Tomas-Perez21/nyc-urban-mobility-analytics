import argparse
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import pandas as pd
import requests


API_URL = "https://data.ny.gov/resource/qzve-kjga.json"
OUTPUT_CSV = Path("data/processed/bridges_tunnels_hourly_2024_2025.csv")
OUTPUT_FIG = Path("outputs/figuras/v3_bridges_tunnels_hourly.png")
REQUIRED_COLUMNS = {"date", "hour", "direction", "vehicles_e_zpass", "vehicles_vtoll"}


def verify_schema() -> list[str]:
    """Consulta $limit=1 para verificar los nombres exactos de las columnas en la API."""
    print(f"Verificando esquema de {API_URL} ($limit=1)...")
    resp = requests.get(API_URL, params={"$limit": 1}, timeout=30)
    resp.raise_for_status()
    rows = resp.json()
    if not rows:
        raise ValueError("La consulta $limit=1 no devolvió registros.")

    columns = list(rows[0].keys())
    print(f"Columnas detectadas: {columns}")
    missing = REQUIRED_COLUMNS - set(columns)
    if missing:
        raise ValueError(f"Faltan columnas esperadas en el dataset: {sorted(missing)}")
    return columns


def get_max_date() -> pd.Timestamp:
    """Consulta la fecha máxima real disponible en el dataset usando $select=max(date)."""
    print(f"Consultando fecha máxima real de {API_URL} ($select=max(date))...")
    resp = requests.get(API_URL, params={"$select": "max(date) AS max_date"}, timeout=30)
    if not resp.ok:
        raise requests.HTTPError(f"{resp.status_code} {resp.reason}: {resp.text}", response=resp)
    rows = resp.json()
    if not rows or "max_date" not in rows[0]:
        raise ValueError("No se pudo obtener max(date) del dataset.")
    max_dt = pd.to_datetime(rows[0]["max_date"])
    print(f"Fecha máxima real detectada: {max_dt.strftime('%Y-%m-%d')}")
    return max_dt


def fetch_hourly_aggregates(max_date: pd.Timestamp) -> tuple[pd.DataFrame, str]:
    """Consulta agregados horarios 2024-2025 like-for-like en el servidor Socrata."""
    cutoff = max_date.strftime("%m-%d") if max_date < pd.Timestamp("2025-12-31") else "12-31"
    range_label = f"01-01 a {cutoff}"
    print(f"Consultando agregados horarios 2024 vs. 2025 (rango like-for-like: {range_label})...")

    where_clause = (
        f"(date >= '2024-01-01T00:00:00' AND date <= '2024-{cutoff}T23:59:59') OR "
        f"(date >= '2025-01-01T00:00:00' AND date <= '2025-{cutoff}T23:59:59')"
    )
    params = {
        "$select": (
            "date_trunc_y(date) AS year, "
            "hour, "
            "direction, "
            "sum(vehicles_e_zpass) AS sum_ezpass, "
            "sum(vehicles_vtoll) AS sum_vtoll, "
            "sum(vehicles_e_zpass + vehicles_vtoll) AS total_vehicles"
        ),
        "$where": where_clause,
        "$group": "year, hour, direction",
        "$limit": 5000,
    }
    resp = requests.get(API_URL, params=params, timeout=60)
    if not resp.ok:
        raise requests.HTTPError(f"{resp.status_code} {resp.reason}: {resp.text}", response=resp)
    data = resp.json()
    if not data:
        raise ValueError("La consulta agregada no devolvió filas para 2024-2025.")

    df = pd.DataFrame(data)
    df = df.rename(
        columns={
            "sum_ezpass": "vehicles_e_zpass",
            "sum_vtoll": "vehicles_vtoll",
        }
    )
    df["year"] = pd.to_datetime(df["year"]).dt.year.astype("int64")
    numeric_cols = ["hour", "vehicles_e_zpass", "vehicles_vtoll", "total_vehicles"]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="raise").astype("int64")

    df["direction"] = df["direction"].astype(str).str.strip()
    return df, range_label


def build_comparison_table(df: pd.DataFrame) -> pd.DataFrame:
    """Construye la tabla comparativa 2024 vs. 2025 por hora y dirección."""
    df_2024 = df[df["year"] == 2024].copy()
    df_2025 = df[df["year"] == 2025].copy()

    merged = pd.merge(
        df_2024[["hour", "direction", "vehicles_e_zpass", "total_vehicles"]],
        df_2025[["hour", "direction", "vehicles_e_zpass", "total_vehicles"]],
        on=["hour", "direction"],
        how="outer",
        suffixes=("_2024", "_2025"),
    ).fillna(0)

    for col in [
        "vehicles_e_zpass_2024",
        "total_vehicles_2024",
        "vehicles_e_zpass_2025",
        "total_vehicles_2025",
    ]:
        merged[col] = merged[col].astype("int64")

    merged["yoy_pct"] = (
        (merged["total_vehicles_2025"] - merged["total_vehicles_2024"])
        / merged["total_vehicles_2024"].replace(0, pd.NA)
        * 100
    ).round(2)

    merged["ezpass_share_2024"] = (
        merged["vehicles_e_zpass_2024"]
        / merged["total_vehicles_2024"].replace(0, pd.NA)
        * 100
    ).round(2)

    merged["ezpass_share_2025"] = (
        merged["vehicles_e_zpass_2025"]
        / merged["total_vehicles_2025"].replace(0, pd.NA)
        * 100
    ).round(2)

    result = merged[
        [
            "hour",
            "direction",
            "total_vehicles_2024",
            "total_vehicles_2025",
            "yoy_pct",
            "ezpass_share_2024",
            "ezpass_share_2025",
        ]
    ].rename(
        columns={
            "total_vehicles_2024": "vehicles_2024",
            "total_vehicles_2025": "vehicles_2025",
        }
    )

    return result.sort_values(["direction", "hour"]).reset_index(drop=True)


def plot_hourly_comparison(df_out: pd.DataFrame, range_label: str) -> None:
    """Genera gráfico del cociente 2025/2024 normalizado por día (102 vs. 103 días) para I y O."""
    OUTPUT_FIG.parent.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.5), sharey=True)

    days_2024 = 103.0
    days_2025 = 102.0
    panels = [
        ("I", "Entrada (I)", "#4C78A8"),
        ("O", "Salida (O)", "#E45756"),
    ]
    for ax, (direction, title, color) in zip(axes, panels):
        sub = df_out[df_out["direction"] == direction].sort_values("hour").copy()
        daily_2024 = sub["vehicles_2024"] / days_2024
        daily_2025 = sub["vehicles_2025"] / days_2025
        ratio = daily_2025 / daily_2024

        ax.axhline(1.0, color="#333333", linestyle="--", linewidth=1.2, label="Paridad 2024 (1.00)")
        ax.plot(
            sub["hour"],
            ratio,
            marker="o",
            markersize=4.5,
            linewidth=2.2,
            color=color,
            label="Cociente diario 2025 / 2024",
        )
        ax.set_title(title, fontsize=12, fontweight="bold")
        ax.set_xlabel("Hora del día (0–23)")
        ax.set_xticks(range(0, 24, 2))
        ax.grid(True, linestyle="--", alpha=0.35)
        ax.legend(loc="lower right")

    axes[0].set_ylabel("Cociente diario 2025 / 2024")
    axes[0].yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:.3f}"))

    fig.suptitle(
        f"MTA Bridges & Tunnels — Cociente 2025/2024 Normalizado por Día ({range_label}: 102 vs. 103 días)",
        fontsize=12.5,
        fontweight="bold",
    )
    fig.tight_layout()
    fig.savefig(OUTPUT_FIG, dpi=150)
    plt.close(fig)
    print(f"Gráfico guardado en: {OUTPUT_FIG}")


def print_summary(df_out: pd.DataFrame, range_label: str) -> None:
    """Imprime en consola los totales comparados y las tablas horarias por dirección (I / O)."""
    total_2024 = int(df_out["vehicles_2024"].sum())
    total_2025 = int(df_out["vehicles_2025"].sum())
    total_yoy = (total_2025 - total_2024) / total_2024 * 100 if total_2024 else 0.0

    print("\n" + "=" * 72)
    print(f"RESUMEN LIKE-FOR-LIKE ({range_label}) - MTA BRIDGES AND TUNNELS")
    print("=" * 72)
    print(f"Total 2024: {total_2024:,}")
    print(f"Total 2025: {total_2025:,}")
    print(f"Diferencia: {total_2025 - total_2024:+,} ({total_yoy:+.2f}% YoY)")

    for direction, label in [("I", "Entrada (I)"), ("O", "Salida (O)")]:
        sub = df_out[df_out["direction"] == direction].copy()
        if sub.empty:
            continue
        dir_2024 = int(sub["vehicles_2024"].sum())
        dir_2025 = int(sub["vehicles_2025"].sum())
        dir_yoy = (dir_2025 - dir_2024) / dir_2024 * 100 if dir_2024 else 0.0
        print(
            f"  - {label}: 2024={dir_2024:,} | 2025={dir_2025:,} | YoY={dir_yoy:+.2f}%"
        )

    for direction, label in [("I", "ENTRADA (I)"), ("O", "SALIDA (O)")]:
        sub = df_out[df_out["direction"] == direction].copy()
        print("\n" + "-" * 72)
        print(f"TABLA HORARIA (0-23) - {label}")
        print("-" * 72)
        if sub.empty:
            print("Sin registros.")
            continue
        print(sub.to_string(index=False))


def main() -> None:
    parser = argparse.ArgumentParser(description="MTA Bridges & Tunnels Hourly 2024 vs. 2025")
    parser.add_argument(
        "--plot-only",
        action="store_true",
        help="Regenera el gráfico leyendo el CSV local sin consultar la API.",
    )
    args = parser.parse_args()

    if args.plot_only:
        df_out = pd.read_csv(OUTPUT_CSV)
        plot_hourly_comparison(df_out, "01-01 a 04-12")
        return

    verify_schema()
    max_date = get_max_date()
    df_raw, range_label = fetch_hourly_aggregates(max_date)
    df_out = build_comparison_table(df_raw)

    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df_out.to_csv(OUTPUT_CSV, index=False)
    print(f"\nArchivo guardado en: {OUTPUT_CSV} ({len(df_out)} filas)")

    plot_hourly_comparison(df_out, range_label)
    print_summary(df_out, range_label)


if __name__ == "__main__":
    main()
