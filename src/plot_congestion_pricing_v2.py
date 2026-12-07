"""
Visualizaciones ejecutivas Etapa 2 (v2.0): Impacto del peaje de congestión de Manhattan
(Enero 2024 vs. Enero 2025) a partir de los CSV procesados en data/processed/.

Genera en outputs/figuras/ (300 dpi):
    1. v2_impacto_financiero_taxi_cbd.png
    2. v2_sustitucion_modal_clima.png
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
TAXI_CSV = PROJECT_ROOT / "data" / "processed" / "taxi_cbd_comparison_2024_vs_2025.csv"
MULTIMODAL_CSV = (
    PROJECT_ROOT / "data" / "processed" / "multimodal_weather_2024_vs_2025.csv"
)
FIGURES_DIR = PROJECT_ROOT / "outputs" / "figuras"


def _configure_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "axes.edgecolor": "#CCCCCC",
            "axes.linewidth": 0.8,
            "axes.grid": True,
            "grid.color": "#E5E7EB",
            "grid.linestyle": "--",
            "grid.linewidth": 0.6,
            "axes.axisbelow": True,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
        }
    )


def plot_taxi_cbd_impact(df_taxi: pd.DataFrame, output_path: Path) -> None:
    """Genera el Gráfico 1: Volumen de viajes y descomposición del ticket en CBD."""
    df_todos = df_taxi[df_taxi["corte_distancia"] == "Todos"].copy()

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 6.6), dpi=300)
    fig.subplots_adjust(wspace=0.28, top=0.82, bottom=0.14, left=0.07, right=0.97)

    # --- Panel Izquierdo: Volumen de viajes CBD vs Resto_NYC ---
    segmentos = ["CBD_Tarifado", "Resto_NYC"]
    etiquetas_seg = ["CBD Tarifado\n(Sur Calle 60)", "Resto de NYC\n(Grupo Control)"]

    v24 = [
        df_todos.loc[
            (df_todos["segmento"] == s) & (df_todos["periodo"] == "2024-01"),
            "total_viajes",
        ].iloc[0]
        / 1e6
        for s in segmentos
    ]
    v25 = [
        df_todos.loc[
            (df_todos["segmento"] == s) & (df_todos["periodo"] == "2025-01"),
            "total_viajes",
        ].iloc[0]
        / 1e6
        for s in segmentos
    ]
    yoy = [
        df_todos.loc[
            (df_todos["segmento"] == s) & (df_todos["periodo"] == "2025-01"),
            "yoy_viajes_pct",
        ].iloc[0]
        for s in segmentos
    ]

    vel_24 = df_todos.loc[
        (df_todos["segmento"] == "CBD_Tarifado") & (df_todos["periodo"] == "2024-01"),
        "velocidad_prom_kmh",
    ].iloc[0]
    vel_25 = df_todos.loc[
        (df_todos["segmento"] == "CBD_Tarifado") & (df_todos["periodo"] == "2025-01"),
        "velocidad_prom_kmh",
    ].iloc[0]

    x = np.arange(len(segmentos))
    width = 0.34

    bars24 = ax1.bar(
        x - width / 2, v24, width, label="Enero 2024", color="#94A3B8", edgecolor="none"
    )
    bars25 = ax1.bar(
        x + width / 2, v25, width, label="Enero 2025", color="#1D4ED8", edgecolor="none"
    )

    for b in bars24:
        h = b.get_height()
        ax1.text(
            b.get_x() + b.get_width() / 2,
            h + 0.04,
            f"{h:.2f}M",
            ha="center",
            va="bottom",
            fontsize=9.5,
            color="#475569",
            fontweight="bold",
        )
    for i, b in enumerate(bars25):
        h = b.get_height()
        ax1.text(
            b.get_x() + b.get_width() / 2,
            h + 0.04,
            f"{h:.2f}M\n(+{yoy[i]:.2f}%)",
            ha="center",
            va="bottom",
            fontsize=9.5,
            color="#1E3A8A",
            fontweight="bold",
        )

    ax1.annotate(
        f"Velocidad media en CBD:\n{vel_24:.2f} -> {vel_25:.2f} km/h (+1,85%)",
        xy=(0 + width / 2, v25[0] * 0.52),
        xytext=(0.56, 2.15),
        fontsize=9,
        fontweight="bold",
        color="#065F46",
        bbox=dict(boxstyle="round,pad=0.4", fc="#ECFDF5", ec="#10B981", lw=1),
        arrowprops=dict(arrowstyle="->", color="#10B981", lw=1.2),
    )

    ax1.set_xticks(x)
    ax1.set_xticklabels(etiquetas_seg, fontsize=10, fontweight="bold", color="#1F2937")
    ax1.set_ylabel("Millones de viajes válidos", fontsize=10, color="#374151")
    ax1.set_ylim(0, 2.95)
    ax1.set_title(
        "Demanda de Yellow Taxis (Ene 2024 vs. Ene 2025)",
        fontsize=11.5,
        fontweight="bold",
        color="#111827",
        pad=12,
    )
    ax1.legend(loc="upper right", frameon=True, facecolor="white", edgecolor="#E5E7EB")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # --- Panel Derecho: Descomposición del ticket promedio en CBD_Tarifado ---
    cbd = df_todos[df_todos["segmento"] == "CBD_Tarifado"].sort_values("periodo")
    periodos = ["Enero 2024", "Enero 2025"]

    fare = cbd["fare_amount_prom_usd"].to_numpy()
    tip = cbd["tip_amount_prom_usd"].to_numpy()
    cong = cbd["congestion_surcharge_prom_usd"].to_numpy()
    cbd_fee = cbd["cbd_congestion_fee_prom_usd"].to_numpy()
    total = cbd["total_amount_prom_usd"].to_numpy()
    otros = np.round(total - (fare + tip + cong + cbd_fee), 2)

    tip_pct_24, tip_pct_25 = cbd["tip_pct_sobre_fare"].to_numpy()
    yoy_total = cbd["yoy_total_amount_pct"].iloc[1]

    xp = np.arange(len(periodos))
    bw = 0.45

    componentes = [
        ("Tarifa base (fare_amount)", fare, "#2563EB"),
        ("Propina (tip_amount)", tip, "#10B981"),
        ("Recargo estatal (congestion_surcharge)", cong, "#F59E0B"),
        ("Nuevo peaje CBD (cbd_congestion_fee)", cbd_fee, "#DC2626"),
        ("Otros / Impuestos y peajes", otros, "#94A3B8"),
    ]

    bottom = np.zeros(len(periodos))
    for label, vals, color in componentes:
        bars = ax2.bar(xp, vals, bw, bottom=bottom, label=label, color=color, edgecolor="white", linewidth=0.7)
        for j, v in enumerate(vals):
            if v >= 1.2:
                ax2.text(
                    xp[j],
                    bottom[j] + v / 2,
                    f"${v:.2f}",
                    ha="center",
                    va="center",
                    color="white" if color != "#F59E0B" else "#111827",
                    fontsize=9,
                    fontweight="bold",
                )
        bottom += vals

    # Etiquetas de total arriba de cada barra
    ax2.text(
        xp[0],
        total[0] + 0.45,
        f"Total: ${total[0]:.2f}",
        ha="center",
        va="bottom",
        fontsize=10.5,
        fontweight="bold",
        color="#1F2937",
    )
    ax2.text(
        xp[1],
        total[1] + 0.45,
        f"Total: ${total[1]:.2f}\n({yoy_total:+.2f}% YoY)",
        ha="center",
        va="bottom",
        fontsize=10.5,
        fontweight="bold",
        color="#1E3A8A",
    )

    ax2.annotate(
        f"Propina s/ tarifa base:\n{tip_pct_24:.2f}% -> {tip_pct_25:.2f}%",
        xy=(xp[1] - bw / 2, fare[1] + tip[1] * 0.5),
        xytext=(0.18, 30.2),
        fontsize=8.8,
        fontweight="bold",
        color="#065F46",
        bbox=dict(boxstyle="round,pad=0.35", fc="#ECFDF5", ec="#10B981", lw=1),
        arrowprops=dict(arrowstyle="->", color="#10B981", lw=1.1),
    )

    ax2.set_xticks(xp)
    ax2.set_xticklabels(periodos, fontsize=10, fontweight="bold", color="#1F2937")
    ax2.set_ylabel("USD promedio por viaje", fontsize=10, color="#374151")
    ax2.set_ylim(0, 39.5)
    ax2.set_title(
        "Descomposición del Ticket Promedio en CBD Tarifado",
        fontsize=11.5,
        fontweight="bold",
        color="#111827",
        pad=12,
    )
    ax2.legend(
        loc="upper left",
        ncol=2,
        fontsize=8.0,
        frameon=True,
        facecolor="white",
        edgecolor="#E5E7EB",
    )
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    fig.suptitle(
        "Impacto del Peaje de Congestión (CBD) en Yellow Taxis — Enero 2024 vs. Enero 2025",
        fontsize=14,
        fontweight="bold",
        color="#0F172A",
        y=0.95,
    )
    fig.text(
        0.5,
        0.03,
        "Fuente: NYC TLC Yellow Taxi Trip Records (2024-01 y 2025-01). Viajes válidos: 0 < distancia < 100 mi. "
        "Recargo CBD de $0,75 vigente desde el 05/01/2025.",
        ha="center",
        fontsize=8.5,
        color="#6B7280",
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=300)
    plt.close(fig)


def plot_multimodal_weather(df_mm: pd.DataFrame, output_path: Path) -> None:
    """Genera el Gráfico 2: Variación YoY multimodal y serie diaria Citi Bike vs temperatura."""
    df_mm = df_mm.copy()
    df_mm["fecha_dt"] = pd.to_datetime(df_mm["fecha"])
    df_mm["dia"] = df_mm["fecha_dt"].dt.day

    d24 = df_mm[df_mm["periodo"] == "2024-01"].sort_values("dia")
    d25 = df_mm[df_mm["periodo"] == "2025-01"].sort_values("dia")

    # Calcular métricas YoY exactas desde el CSV
    mta_yoy = 100.0 * (d25["pasajeros_subte"].sum() - d24["pasajeros_subte"].sum()) / d24["pasajeros_subte"].sum()
    mem_yoy = 100.0 * (d25["viajes_bici_member"].sum() - d24["viajes_bici_member"].sum()) / d24["viajes_bici_member"].sum()
    mem_seco_24 = d24.loc[d24["es_seco_templado"], "viajes_bici_member"].mean()
    mem_seco_25 = d25.loc[d25["es_seco_templado"], "viajes_bici_member"].mean()
    mem_seco_yoy = 100.0 * (mem_seco_25 - mem_seco_24) / mem_seco_24
    cas_yoy = 100.0 * (d25["viajes_bici_casual"].sum() - d24["viajes_bici_casual"].sum()) / d24["viajes_bici_casual"].sum()

    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(14.0, 9.2), dpi=300, gridspec_kw={"height_ratios": [1, 1.35]}
    )
    fig.subplots_adjust(hspace=0.36, top=0.88, bottom=0.09, left=0.19, right=0.92)

    # --- Panel Superior: Variación % YoY ---
    categorias = [
        "Subte MTA\n(Pasajeros mes)",
        "Citi Bike Member\n(Total mes)",
        "Citi Bike Member\n(Días secos y templados)",
        "Citi Bike Casual\n(Total mes)",
    ]
    valores = [mta_yoy, mem_yoy, mem_seco_yoy, cas_yoy]
    colores = ["#1D4ED8", "#059669", "#10B981", "#EF4444"]

    y_pos = np.arange(len(categorias))
    bars = ax1.barh(y_pos, valores, height=0.55, color=colores, edgecolor="none")
    ax1.axvline(0, color="#374151", linewidth=1)

    for b, v in zip(bars, valores):
        offset = 0.35 if v >= 0 else -0.35
        ha = "left" if v >= 0 else "right"
        ax1.text(
            v + offset,
            b.get_y() + b.get_height() / 2,
            f"{v:+.2f}%",
            va="center",
            ha=ha,
            fontsize=10,
            fontweight="bold",
            color="#111827",
        )

    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(categorias, fontsize=9.8, fontweight="bold", color="#1F2937")
    ax1.invert_yaxis()
    ax1.set_xlim(-6.5, 18.5)
    ax1.set_xlabel("Variación interanual (% YoY, Ene 2025 vs. Ene 2024)", fontsize=9.8, color="#374151")
    ax1.set_title(
        "Cambio Interanual en Modos Alternativos (Subte MTA y Citi Bike)",
        fontsize=11.5,
        fontweight="bold",
        color="#111827",
        pad=10,
    )
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # --- Panel Inferior: Serie diaria Citi Bike Member + Temperatura Media ---
    l1 = ax2.plot(
        d24["dia"],
        d24["viajes_bici_member"] / 1000.0,
        color="#94A3B8",
        linewidth=2.0,
        linestyle="--",
        marker="o",
        markersize=3.5,
        label="Citi Bike Member 2024 (miles)",
    )
    l2 = ax2.plot(
        d25["dia"],
        d25["viajes_bici_member"] / 1000.0,
        color="#059669",
        linewidth=2.5,
        marker="o",
        markersize=4,
        label="Citi Bike Member 2025 (miles)",
    )

    ax2_t = ax2.twinx()
    l3 = ax2_t.plot(
        d24["dia"],
        d24["temp_media_c"],
        color="#CBD5E1",
        linewidth=1.4,
        linestyle=":",
        label="Temp. media 2024 (°C)",
    )
    l4 = ax2_t.plot(
        d25["dia"],
        d25["temp_media_c"],
        color="#DC2626",
        linewidth=1.8,
        alpha=0.85,
        label="Temp. media 2025 (°C)",
    )
    ax2_t.axhline(0, color="#DC2626", linestyle=":", linewidth=0.8, alpha=0.45)

    # Anotar ola polar de fines de enero 2025
    idx_min_temp = d25["temp_media_c"].idxmin()
    dia_polar = int(d25.loc[idx_min_temp, "dia"])
    temp_polar = float(d25.loc[idx_min_temp, "temp_media_c"])
    viajes_polar = float(d25.loc[idx_min_temp, "viajes_bici_member"]) / 1000.0

    ax2_t.annotate(
        f"Ola polar Ene 2025 ({temp_polar:.1f} °C)\nDemanda member: {viajes_polar:.1f}k viajes",
        xy=(dia_polar, temp_polar),
        xytext=(dia_polar - 10.5, temp_polar - 1.5),
        fontsize=8.8,
        fontweight="bold",
        color="#991B1B",
        bbox=dict(boxstyle="round,pad=0.35", fc="#FEF2F2", ec="#DC2626", lw=1),
        arrowprops=dict(arrowstyle="->", color="#DC2626", lw=1.2),
    )

    ax2.set_xticks(range(1, 32, 2))
    ax2.set_xlabel("Día de enero", fontsize=9.8, color="#374151")
    ax2.set_ylabel("Viajes diarios Citi Bike Member (miles)", fontsize=9.8, color="#065F46")
    ax2_t.set_ylabel("Temperatura media diaria (°C)", fontsize=9.8, color="#991B1B")
    ax2.set_ylim(0, 105)
    ax2_t.set_ylim(-16, 14)

    ax2.set_title(
        "Demanda Diaria de Ciclistas Suscriptores (Member) vs. Temperatura Media en Manhattan",
        fontsize=11.5,
        fontweight="bold",
        color="#111827",
        pad=10,
    )

    lines = l1 + l2 + l3 + l4
    labels = [ln.get_label() for ln in lines]
    ax2.legend(
        lines,
        labels,
        loc="upper left",
        ncol=2,
        fontsize=8.5,
        frameon=True,
        facecolor="white",
        edgecolor="#E5E7EB",
    )
    ax2.spines["top"].set_visible(False)
    ax2_t.spines["top"].set_visible(False)

    fig.suptitle(
        "Sustitución Modal hacia Subte y Citi Bike bajo Control Climático (Ene 2024 vs. Ene 2025)",
        fontsize=13.5,
        fontweight="bold",
        color="#0F172A",
        y=0.96,
    )
    fig.text(
        0.5,
        0.02,
        "Fuentes: MTA Subway Hourly Ridership (100% del mes), Citi Bike Trip Data (S3) y Open-Meteo Archive API (Manhattan).",
        ha="center",
        fontsize=8.5,
        color="#6B7280",
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=300)
    plt.close(fig)


def main() -> None:
    _configure_style()
    df_taxi = pd.read_csv(TAXI_CSV)
    df_mm = pd.read_csv(MULTIMODAL_CSV)

    fig1_path = FIGURES_DIR / "v2_impacto_financiero_taxi_cbd.png"
    fig2_path = FIGURES_DIR / "v2_sustitucion_modal_clima.png"

    plot_taxi_cbd_impact(df_taxi, fig1_path)
    plot_multimodal_weather(df_mm, fig2_path)

    print(f"Gráfico 1 guardado en: {fig1_path}")
    print(f"Gráfico 2 guardado en: {fig2_path}")


if __name__ == "__main__":
    main()
