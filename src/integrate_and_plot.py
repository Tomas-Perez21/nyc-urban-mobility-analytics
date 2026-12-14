"""
Pipeline principal de integración y visualización para NYC Urban Mobility Analytics.

Cruza las métricas horarias de NYC TLC Yellow Taxis y MTA Subway por hora_del_dia,
persiste el dataset integrado en data/processed/ y genera un gráfico comparativo
de doble eje Y en outputs/figuras/.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import pandas as pd
import seaborn as sns

# Permitir ejecución directa (`python src/integrate_and_plot.py`) o como módulo
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.extract_transform import (  # noqa: E402
    get_citibike_hourly,
    get_mta_hourly,
    get_taxi_hourly,
)

DEFAULT_YEAR = 2024
DEFAULT_MONTH = 1

MESES_ES = {
    1: "Enero",
    2: "Febrero",
    3: "Marzo",
    4: "Abril",
    5: "Mayo",
    6: "Junio",
    7: "Julio",
    8: "Agosto",
    9: "Septiembre",
    10: "Octubre",
    11: "Noviembre",
    12: "Diciembre",
}


def build_integrated_dataset(year: int, month: int, mta_only: bool = False) -> pd.DataFrame:
    """Extrae los tres orígenes (TLC, MTA, Citi Bike) y los integra por hora_del_dia (0 a 23)."""
    cached_csv = PROJECT_ROOT / "data" / "processed" / f"mobility_hourly_{year}_{month:02d}.csv"

    if mta_only and cached_csv.exists():
        print(f"[1/4] Reutilizando métricas locales de TLC y Citi Bike desde {cached_csv.name}...")
        df_cached = pd.read_csv(cached_csv)
        cols_keep = [
            c for c in df_cached.columns
            if c not in ("total_pasajeros_subte", "estaciones_activas")
        ]
        df_base = df_cached[cols_keep]

        print(f"[2/4] Actualizando métricas horarias de MTA Subway ({year}-{month:02d})...")
        df_mta = get_mta_hourly(year, month)
        df_merged = (
            df_base.merge(df_mta, on="hora_del_dia", how="left")
            .sort_values("hora_del_dia")
            .reset_index(drop=True)
        )
        # Mantener orden original de columnas si estaban todas presentes
        orig_cols = [c for c in df_cached.columns if c in df_merged.columns]
        return df_merged[orig_cols]

    print(f"[1/4] Extrayendo métricas horarias de NYC TLC Yellow Taxis ({year}-{month:02d})...")
    df_taxi = get_taxi_hourly(year, month)

    print(f"[2/4] Extrayendo métricas horarias de MTA Subway ({year}-{month:02d})...")
    df_mta = get_mta_hourly(year, month)

    print(f"[3/4] Extrayendo métricas horarias de Citi Bike ({year}-{month:02d})...")
    df_citibike = get_citibike_hourly(year, month)

    df_base = pd.DataFrame({"hora_del_dia": range(24)})
    df_merged = (
        df_base.merge(df_taxi, on="hora_del_dia", how="left")
        .merge(df_mta, on="hora_del_dia", how="left")
        .merge(df_citibike, on="hora_del_dia", how="left")
        .sort_values("hora_del_dia")
        .reset_index(drop=True)
    )

    return df_merged


def save_processed_csv(df: pd.DataFrame, year: int, month: int) -> Path:
    """Guarda el dataset horario integrado en data/processed/."""
    out_dir = PROJECT_ROOT / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / f"mobility_hourly_{year}_{month:02d}.csv"
    df.to_csv(csv_path, index=False)
    return csv_path


def plot_taxi_vs_mta(df: pd.DataFrame, year: int, month: int) -> Path:
    """Genera y exporta un gráfico comparativo de doble eje Y de calidad portfolio."""
    out_dir = PROJECT_ROOT / "outputs" / "figuras"
    out_dir.mkdir(parents=True, exist_ok=True)
    fig_path = out_dir / f"cruce_taxi_vs_mta_{year}_{month:02d}.png"

    mes_nombre = MESES_ES.get(month, f"Mes {month:02d}")
    sns.set_theme(style="whitegrid", context="notebook")

    fig, ax1 = plt.subplots(figsize=(13, 6.5), dpi=300)
    fig.patch.set_facecolor("white")
    ax1.set_facecolor("#FAFAFA")

    horas = df["hora_del_dia"]

    # Franja horaria de mayor congestión vehicular (15:00 - 17:00)
    ax1.axvspan(
        14.6,
        17.4,
        color="#FED7D7",
        alpha=0.45,
        zorder=0,
        label="Ventana de mayor congestión Taxi (15:00–17:00)",
    )

    # Eje Y izquierdo: Pasajeros en Subte (MTA)
    color_mta = "#1E4E8C"
    bars = ax1.bar(
        horas,
        df["total_pasajeros_subte"],
        width=0.68,
        color="#3182CE",
        alpha=0.55,
        edgecolor="#2B6CB0",
        linewidth=0.8,
        zorder=2,
        label="Pasajeros en Subte (MTA)",
    )
    ax1.set_xlabel("Hora del día (00:00 – 23:00)", fontsize=11, fontweight="bold", labelpad=10)
    ax1.set_ylabel(
        "Pasajeros en Subte (MTA)",
        color=color_mta,
        fontsize=11,
        fontweight="bold",
        labelpad=10,
    )
    ax1.tick_params(axis="y", labelcolor=color_mta)
    ax1.set_xticks(range(0, 24))
    ax1.set_xticklabels([f"{h:02d}:00" for h in range(0, 24)], rotation=45, ha="right", fontsize=9)
    ax1.set_xlim(-0.7, 23.7)
    ax1.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{int(x/1000):,}k" if x >= 1000 else f"{int(x)}"))
    ax1.set_ylim(0, df["total_pasajeros_subte"].max() * 1.22)
    ax1.grid(axis="x", visible=False)
    ax1.grid(axis="y", linestyle="--", alpha=0.45)

    # Eje Y derecho: Viajes en Yellow Taxi (NYC TLC)
    ax2 = ax1.twinx()
    color_taxi = "#C05621"
    line = ax2.plot(
        horas,
        df["total_viajes_taxi"],
        color=color_taxi,
        marker="o",
        markersize=6.5,
        markerfacecolor="#F6AD55",
        markeredgecolor=color_taxi,
        markeredgewidth=1.5,
        linewidth=2.6,
        zorder=4,
        label="Viajes en Yellow Taxi (NYC TLC)",
    )
    ax2.set_ylabel(
        "Viajes en Yellow Taxi (NYC TLC)",
        color=color_taxi,
        fontsize=11,
        fontweight="bold",
        labelpad=10,
    )
    ax2.tick_params(axis="y", labelcolor=color_taxi)
    ax2.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{int(x/1000):,}k" if x >= 1000 else f"{int(x)}"))
    ax2.set_ylim(0, df["total_viajes_taxi"].max() * 1.25)
    ax2.grid(False)

    # Limpieza de bordes superiores
    ax1.spines["top"].set_visible(False)
    ax2.spines["top"].set_visible(False)

    # Anotaciones dinámicas de picos
    idx_mta_peak = df["total_pasajeros_subte"].idxmax()
    mta_peak_h = int(df.loc[idx_mta_peak, "hora_del_dia"])
    mta_peak_val = int(df.loc[idx_mta_peak, "total_pasajeros_subte"])
    ax1.annotate(
        f"Pico matutino Subte\n{mta_peak_h:02d}:00 ({mta_peak_val:,} pas.)",
        xy=(mta_peak_h, mta_peak_val),
        xytext=(mta_peak_h + 1.4, mta_peak_val * 1.07),
        fontsize=9.5,
        fontweight="bold",
        color=color_mta,
        bbox=dict(boxstyle="round,pad=0.35", fc="#EBF8FF", ec="#90CDF4", lw=1),
        arrowprops=dict(arrowstyle="->", color=color_mta, lw=1.3, connectionstyle="arc3,rad=-0.15"),
        zorder=5,
    )

    idx_taxi_peak = df["total_viajes_taxi"].idxmax()
    taxi_peak_h = int(df.loc[idx_taxi_peak, "hora_del_dia"])
    taxi_peak_val = int(df.loc[idx_taxi_peak, "total_viajes_taxi"])
    ax2.annotate(
        f"Pico vespertino Taxi\n{taxi_peak_h:02d}:00 ({taxi_peak_val:,} viajes)",
        xy=(taxi_peak_h, taxi_peak_val),
        xytext=(min(taxi_peak_h + 1.1, 19.2), taxi_peak_val * 1.03),
        fontsize=9.5,
        fontweight="bold",
        color=color_taxi,
        bbox=dict(boxstyle="round,pad=0.35", fc="#FFFAF0", ec="#FBD38D", lw=1),
        arrowprops=dict(arrowstyle="->", color=color_taxi, lw=1.3, connectionstyle="arc3,rad=-0.15"),
        zorder=5,
    )

    # Anotación de duración promedio en la ventana 15:00-17:00
    cong_slice = df[df["hora_del_dia"].between(15, 17)]
    if not cong_slice.empty:
        max_dur = cong_slice["duracion_promedio_min"].max()
        ax1.text(
            16.0,
            df["total_pasajeros_subte"].max() * 1.13,
            f"Congestión pico\n(~{max_dur:.1f} min/viaje)",
            ha="center",
            va="top",
            fontsize=8.5,
            fontweight="bold",
            color="#9B2C2C",
            bbox=dict(boxstyle="round,pad=0.25", fc="#FFF5F5", ec="#FEB2B2", lw=0.8),
        )

    # Título, subtítulo y leyenda unificada
    fig.suptitle(
        f"Movilidad Urbana en NYC: Subte (MTA) vs. Yellow Taxis ({mes_nombre} {year})",
        fontsize=14.5,
        fontweight="bold",
        color="#1A202C",
        y=0.97,
    )
    ax1.set_title(
        "Asimetría horaria entre el pico matutino del transporte masivo (08:00) y la demanda/congestión vespertina de taxis (15:00–18:00)",
        fontsize=10.2,
        color="#4A5568",
        pad=14,
    )

    handles1, labels1 = ax1.get_legend_handles_labels()
    handles2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(
        handles1 + handles2,
        labels1 + labels2,
        loc="upper left",
        frameon=True,
        facecolor="white",
        edgecolor="#E2E8F0",
        fontsize=9,
    )

    fig.text(
        0.01,
        0.01,
        "Fuentes: NYC TLC Trip Record Data (Parquet) & NY Open Data MTA Subway Hourly Ridership (Socrata API) | Procesado con DuckDB & Python",
        fontsize=8,
        color="#718096",
    )

    fig.subplots_adjust(left=0.07, right=0.93, top=0.90, bottom=0.08, hspace=0.38)
    fig.savefig(fig_path, dpi=300)
    plt.close(fig)
    return fig_path


def plot_multimodal(df: pd.DataFrame, year: int, month: int) -> Path:
    """Genera un panel comparativo de 2 subplots: pulso multimodal y perfiles Citi Bike."""
    out_dir = PROJECT_ROOT / "outputs" / "figuras"
    out_dir.mkdir(parents=True, exist_ok=True)
    fig_path = out_dir / f"cruce_multimodal_{year}_{month:02d}.png"

    mes_nombre = MESES_ES.get(month, f"Mes {month:02d}")
    sns.set_theme(style="whitegrid", context="notebook")

    fig, (ax_top, ax_bot) = plt.subplots(
        2,
        1,
        figsize=(13.5, 10),
        dpi=300,
        gridspec_kw={"height_ratios": [1.1, 1.0], "hspace": 0.36},
    )
    fig.patch.set_facecolor("white")

    horas = df["hora_del_dia"]
    x_labels = [f"{h:02d}:00" for h in range(0, 24)]

    # --- SUBPLOT A: Pulso horario normalizado (% del volumen diario por modo) ---
    ax_top.set_facecolor("#FAFAFA")
    share_mta = (df["total_pasajeros_subte"] / df["total_pasajeros_subte"].sum()) * 100
    share_taxi = (df["total_viajes_taxi"] / df["total_viajes_taxi"].sum()) * 100
    share_bici = (df["viajes_bici_total"] / df["viajes_bici_total"].sum()) * 100

    ax_top.plot(
        horas,
        share_mta,
        color="#2B6CB0",
        marker="s",
        markersize=5.5,
        linewidth=2.4,
        label="Subte (MTA) — % diario",
    )
    ax_top.plot(
        horas,
        share_taxi,
        color="#C05621",
        marker="o",
        markersize=5.5,
        linewidth=2.4,
        label="Yellow Taxis (NYC TLC) — % diario",
    )
    ax_top.plot(
        horas,
        share_bici,
        color="#0F766E",
        marker="^",
        markersize=6.0,
        linewidth=2.4,
        label="Citi Bike — % diario",
    )

    ax_top.set_title(
        "A) Pulso horario comparado de los 3 modos (% del volumen diario por hora)",
        fontsize=11.5,
        fontweight="bold",
        color="#1A202C",
        loc="left",
        pad=10,
    )
    ax_top.set_ylabel("Participación horaria (%)", fontsize=10.5, fontweight="bold", color="#2D3748")
    ax_top.set_xticks(range(0, 24))
    ax_top.set_xticklabels(x_labels, rotation=45, ha="right", fontsize=8.5)
    ax_top.set_xlim(-0.5, 23.5)
    ax_top.set_ylim(0, max(share_mta.max(), share_taxi.max(), share_bici.max()) * 1.22)
    ax_top.yaxis.set_major_formatter(mticker.PercentFormatter(decimals=1))
    ax_top.grid(axis="x", visible=False)
    ax_top.grid(axis="y", linestyle="--", alpha=0.45)
    ax_top.spines["top"].set_visible(False)
    ax_top.spines["right"].set_visible(False)
    ax_top.legend(loc="upper left", frameon=True, facecolor="white", edgecolor="#E2E8F0", fontsize=9)

    # Anotaciones de picos en Panel A
    h_mta = int(df.loc[share_mta.idxmax(), "hora_del_dia"])
    ax_top.annotate(
        f"Pico Subte {h_mta:02d}:00\n({share_mta.max():.1f}%)",
        xy=(h_mta, share_mta.max()),
        xytext=(h_mta + 1.2, share_mta.max() * 1.05),
        fontsize=8.5,
        fontweight="bold",
        color="#2B6CB0",
        arrowprops=dict(arrowstyle="->", color="#2B6CB0", lw=1.1),
    )
    h_bici = int(df.loc[share_bici.idxmax(), "hora_del_dia"])
    ax_top.annotate(
        f"Pico Citi Bike {h_bici:02d}:00\n({int(df.loc[share_bici.idxmax(), 'viajes_bici_total']):,} viajes)",
        xy=(h_bici, share_bici.max()),
        xytext=(max(h_bici - 4.2, 10.5), share_bici.max() * 1.12),
        fontsize=8.5,
        fontweight="bold",
        color="#0F766E",
        arrowprops=dict(arrowstyle="->", color="#0F766E", lw=1.1),
    )

    # --- SUBPLOT B: Citi Bike Member vs Casual (doble eje Y) ---
    ax_bot.set_facecolor("#FAFAFA")
    color_member = "#0F766E"
    color_casual = "#D97706"

    ax_bot.bar(
        horas,
        df["viajes_bici_member"],
        width=0.66,
        color="#14B8A6",
        alpha=0.5,
        edgecolor=color_member,
        linewidth=0.8,
        label="Member (Commuters / Residentes)",
        zorder=2,
    )
    ax_bot.set_ylabel(
        "Viajes Member (Citi Bike)",
        color=color_member,
        fontsize=10.5,
        fontweight="bold",
    )
    ax_bot.tick_params(axis="y", labelcolor=color_member)
    ax_bot.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{int(x/1000):,}k" if x >= 1000 else f"{int(x)}"))
    ax_bot.set_ylim(0, df["viajes_bici_member"].max() * 1.22)
    ax_bot.set_xticks(range(0, 24))
    ax_bot.set_xticklabels(x_labels, rotation=45, ha="right", fontsize=8.5)
    ax_bot.set_xlim(-0.7, 23.7)
    ax_bot.set_xlabel("Hora del día (00:00 – 23:00)", fontsize=10.5, fontweight="bold", labelpad=8)
    ax_bot.grid(axis="x", visible=False)
    ax_bot.grid(axis="y", linestyle="--", alpha=0.45)
    ax_bot.spines["top"].set_visible(False)

    ax_bot2 = ax_bot.twinx()
    ax_bot2.plot(
        horas,
        df["viajes_bici_casual"],
        color=color_casual,
        marker="o",
        markersize=5.5,
        markerfacecolor="#FBBF24",
        markeredgecolor=color_casual,
        markeredgewidth=1.4,
        linewidth=2.5,
        label="Casual (Turistas / Ocasionales)",
        zorder=4,
    )
    ax_bot2.set_ylabel(
        "Viajes Casual (Citi Bike)",
        color=color_casual,
        fontsize=10.5,
        fontweight="bold",
    )
    ax_bot2.tick_params(axis="y", labelcolor=color_casual)
    ax_bot2.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{int(x/1000):,}k" if x >= 1000 else f"{int(x)}"))
    ax_bot2.set_ylim(0, df["viajes_bici_casual"].max() * 1.25)
    ax_bot2.grid(False)
    ax_bot2.spines["top"].set_visible(False)

    ax_bot.set_title(
        "B) Citi Bike por perfil de usuario: patrón bimodal laboral (Member) vs. meseta recreativa (Casual)",
        fontsize=11.5,
        fontweight="bold",
        color="#1A202C",
        loc="left",
        pad=10,
    )

    h1, l1 = ax_bot.get_legend_handles_labels()
    h2, l2 = ax_bot2.get_legend_handles_labels()
    ax_bot.legend(h1 + h2, l1 + l2, loc="upper left", frameon=True, facecolor="white", edgecolor="#E2E8F0", fontsize=9)

    fig.suptitle(
        f"Movilidad Multimodal en NYC: Subte, Yellow Taxis y Citi Bike ({mes_nombre} {year})",
        fontsize=14.5,
        fontweight="bold",
        color="#1A202C",
        y=0.97,
    )
    fig.text(
        0.01,
        0.01,
        "Fuentes: NYC TLC (Parquet) · MTA Subway (Socrata API) · Citi Bike Trip Data (AWS S3) | Procesado con DuckDB & Python",
        fontsize=8,
        color="#718096",
    )

    fig.subplots_adjust(left=0.07, right=0.93, top=0.90, bottom=0.08, hspace=0.38)
    fig.savefig(fig_path, dpi=300)
    plt.close(fig)
    return fig_path


def run_pipeline(year: int = DEFAULT_YEAR, month: int = DEFAULT_MONTH, mta_only: bool = False) -> None:
    """Ejecuta el pipeline completo de extracción, integración, exportación y gráficos."""
    df_integrated = build_integrated_dataset(year, month, mta_only=mta_only)

    print("[4/4] Guardando dataset integrado y generando gráficos comparativos...")
    csv_path = save_processed_csv(df_integrated, year, month)
    fig_taxi_mta_path = plot_taxi_vs_mta(df_integrated, year, month)
    fig_multimodal_path = plot_multimodal(df_integrated, year, month)

    total_mta = int(df_integrated["total_pasajeros_subte"].sum())
    print("\n=== PIPELINE COMPLETADO ===")
    print(f"Filas integradas : {len(df_integrated)} (horas {df_integrated['hora_del_dia'].min()} a {df_integrated['hora_del_dia'].max()})")
    print(f"Total Subte MTA (24h): {total_mta:,} pasajeros ({total_mta / 1e6:.2f} millones)")
    print(f"CSV exportado    : {csv_path}")
    print(f"Gráfico Taxi/MTA : {fig_taxi_mta_path}")
    print(f"Gráfico Multimodal: {fig_multimodal_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Pipeline NYC Urban Mobility Analytics")
    parser.add_argument("--year", type=int, default=DEFAULT_YEAR, help="Año de análisis (default: 2024)")
    parser.add_argument("--month", type=int, default=DEFAULT_MONTH, help="Mes de análisis 1-12 (default: 1)")
    parser.add_argument(
        "--mta-only",
        action="store_true",
        help="Reutiliza TLC y Citi Bike del CSV procesado existente y actualiza solo MTA desde Socrata.",
    )
    args = parser.parse_args()

    run_pipeline(year=args.year, month=args.month, mta_only=args.mta_only)
