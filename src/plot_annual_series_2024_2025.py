"""
Visualizaciones ejecutivas de la serie anual completa (2024 vs. 2025 — 731 días).

Lee exclusivamente los datasets procesados en data/processed/:
  - annual_taxi_vs_apps_2024_2025.csv
  - annual_multimodal_weather_2024_2025.csv
  - did_model_results_2024_2025.csv

Exporta en outputs/figuras/ (300 dpi):
  1. v25_competencia_y_recaudacion_tlc_2024_2025.png
  2. v25_estacionalidad_multimodal_clima_2024_2025.png
"""

from __future__ import annotations

from pathlib import Path
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
import seaborn as sns


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data" / "processed"
FIG_DIR = PROJECT_ROOT / "outputs" / "figuras"

MESES_CORTOS = [
    "Ene", "Feb", "Mar", "Abr", "May", "Jun",
    "Jul", "Ago", "Sep", "Oct", "Nov", "Dic",
]


def plot_competencia_y_recaudacion_tlc(df_tlc: pd.DataFrame) -> Path:
    """Genera v25_competencia_y_recaudacion_tlc_2024_2025.png (2 paneles)."""
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    out_path = FIG_DIR / "v25_competencia_y_recaudacion_tlc_2024_2025.png"

    df_cbd = df_tlc[df_tlc["segmento"] == "CBD_Tarifado"].copy()
    df_cbd["es_apps"] = df_cbd["modo"] == "Apps_FHVHV"

    # Totales mensuales CBD para cuota de mercado
    tot_mes = (
        df_cbd.groupby(["anio", "mes"], as_index=False)["total_viajes"]
        .sum()
        .rename(columns={"total_viajes": "total_cbd_mes"})
    )
    df_cbd = df_cbd.merge(tot_mes, on=["anio", "mes"], how="left")
    df_cbd["share_pct"] = df_cbd["total_viajes"] / df_cbd["total_cbd_mes"] * 100.0

    # Recaudación mensual total del peaje CBD en toda la red TLC (2025)
    rec_2025 = (
        df_tlc[df_tlc["anio"] == 2025]
        .groupby(["mes", "modo"], as_index=False)["recaudacion_cbd_total_usd"]
        .sum()
    )
    rec_apps_m = rec_2025[rec_2025["modo"] == "Apps_FHVHV"].set_index("mes")["recaudacion_cbd_total_usd"].reindex(range(1, 13), fill_value=0) / 1e6
    rec_taxi_m = rec_2025[rec_2025["modo"] != "Apps_FHVHV"].set_index("mes")["recaudacion_cbd_total_usd"].reindex(range(1, 13), fill_value=0) / 1e6
    rec_acum_m = (rec_apps_m + rec_taxi_m).cumsum()

    sns.set_theme(style="whitegrid", context="notebook")
    fig = plt.figure(figsize=(15, 10.5), dpi=300)
    fig.patch.set_facecolor("white")
    gs = fig.add_gridspec(2, 2, height_ratios=[1, 1], hspace=0.38, wspace=0.24)

    # --- PANEL SUPERIOR IZQ: Viajes mensuales en CBD (2024 vs 2025) ---
    ax1 = fig.add_subplot(gs[0, 0])
    ax1.set_facecolor("#FAFAFA")
    meses = np.arange(1, 13)

    apps_24 = df_cbd[(df_cbd["anio"] == 2024) & (df_cbd["es_apps"])].set_index("mes")["total_viajes"].reindex(meses) / 1e6
    apps_25 = df_cbd[(df_cbd["anio"] == 2025) & (df_cbd["es_apps"])].set_index("mes")["total_viajes"].reindex(meses) / 1e6
    taxi_24 = df_cbd[(df_cbd["anio"] == 2024) & (~df_cbd["es_apps"])].set_index("mes")["total_viajes"].reindex(meses) / 1e6
    taxi_25 = df_cbd[(df_cbd["anio"] == 2025) & (~df_cbd["es_apps"])].set_index("mes")["total_viajes"].reindex(meses) / 1e6

    ax1.plot(meses, apps_24, "--", color="#64748B", linewidth=1.8, marker="o", markersize=4, label="Apps FHVHV 2024")
    ax1.plot(meses, apps_25, "-", color="#1E293B", linewidth=2.4, marker="o", markersize=5, label="Apps FHVHV 2025 (-3,77% YoY)")
    ax1.plot(meses, taxi_24, "--", color="#F59E0B", linewidth=1.8, marker="s", markersize=4, label="Yellow Taxis 2024")
    ax1.plot(meses, taxi_25, "-", color="#B45309", linewidth=2.4, marker="s", markersize=5, label="Yellow Taxis 2025 (+12,52% YoY)")

    ax1.set_title("A1) Viajes mensuales en CBD_Tarifado (2024 vs. 2025)", fontsize=11, fontweight="bold", loc="left", pad=8)
    ax1.set_xticks(meses)
    ax1.set_xticklabels(MESES_CORTOS, fontsize=9)
    ax1.set_ylabel("Millones de viajes / mes", fontsize=10, fontweight="bold")
    ax1.set_ylim(0, max(apps_24.max(), apps_25.max()) * 1.18)
    ax1.legend(loc="center right", fontsize=8.2, frameon=True, facecolor="white")
    ax1.grid(axis="x", visible=False)

    # --- PANEL SUPERIOR DER: Cuota de mercado Yellow Taxis en CBD (%) ---
    ax2 = fig.add_subplot(gs[0, 1])
    ax2.set_facecolor("#FAFAFA")
    sh_taxi_24 = df_cbd[(df_cbd["anio"] == 2024) & (~df_cbd["es_apps"])].set_index("mes")["share_pct"].reindex(meses)
    sh_taxi_25 = df_cbd[(df_cbd["anio"] == 2025) & (~df_cbd["es_apps"])].set_index("mes")["share_pct"].reindex(meses)

    ax2.plot(meses, sh_taxi_24, "--", color="#64748B", linewidth=2.0, marker="o", markersize=4.5, label="Cuota Yellow Taxi 2024 (prom: 26,32%)")
    ax2.plot(meses, sh_taxi_25, "-", color="#B45309", linewidth=2.6, marker="s", markersize=5.5, label="Cuota Yellow Taxi 2025 (prom: 29,61%)")
    ax2.fill_between(meses, sh_taxi_24, sh_taxi_25, where=(sh_taxi_25 >= sh_taxi_24), color="#FDE68A", alpha=0.45, label="Ganancia de cuota (+3,30 pp)")

    ax2.set_title("A2) Cuota de mercado Yellow Taxis en CBD_Tarifado (%)", fontsize=11, fontweight="bold", loc="left", pad=8)
    ax2.set_xticks(meses)
    ax2.set_xticklabels(MESES_CORTOS, fontsize=9)
    ax2.set_ylabel("Participación sobre viajes TLC en CBD (%)", fontsize=10, fontweight="bold")
    ax2.set_ylim(20, 35)
    ax2.legend(loc="upper left", fontsize=8.2, frameon=True, facecolor="white")
    ax2.grid(axis="x", visible=False)

    # --- PANEL INFERIOR IZQ: Tarifa base y ticket total promedio en CBD ---
    ax3 = fig.add_subplot(gs[1, 0])
    ax3.set_facecolor("#FAFAFA")

    t_24 = df_cbd[(df_cbd["anio"] == 2024) & (~df_cbd["es_apps"])].set_index("mes")
    t_25 = df_cbd[(df_cbd["anio"] == 2025) & (~df_cbd["es_apps"])].set_index("mes")
    a_24 = df_cbd[(df_cbd["anio"] == 2024) & (df_cbd["es_apps"])].set_index("mes")
    a_25 = df_cbd[(df_cbd["anio"] == 2025) & (df_cbd["es_apps"])].set_index("mes")

    ax3.plot(meses, a_24["ticket_total_prom_usd"].reindex(meses), "--", color="#64748B", linewidth=1.6, label="Ticket Apps FHVHV 2024")
    ax3.plot(meses, a_25["ticket_total_prom_usd"].reindex(meses), "-", color="#1E293B", linewidth=2.2, marker="o", markersize=4, label="Ticket Apps FHVHV 2025")
    ax3.plot(meses, t_24["ticket_total_prom_usd"].reindex(meses), "--", color="#F59E0B", linewidth=1.6, label="Ticket Yellow Taxi 2024")
    ax3.plot(meses, t_25["ticket_total_prom_usd"].reindex(meses), "-", color="#B45309", linewidth=2.2, marker="s", markersize=4, label="Ticket Yellow Taxi 2025")
    ax3.plot(meses, t_25["tarifa_base_prom_usd"].reindex(meses), ":", color="#DC2626", linewidth=2.0, label="Tarifa base Yellow Taxi 2025")

    ax3.set_title("B1) Tarifa base y ticket total promedio en CBD_Tarifado (USD)", fontsize=11, fontweight="bold", loc="left", pad=8)
    ax3.set_xticks(meses)
    ax3.set_xticklabels(MESES_CORTOS, fontsize=9)
    ax3.set_ylabel("USD por viaje", fontsize=10, fontweight="bold")
    ax3.set_ylim(14, 46)
    ax3.legend(loc="upper left", ncol=2, fontsize=7.8, frameon=True, facecolor="white")
    ax3.grid(axis="x", visible=False)

    # --- PANEL INFERIOR DER: Recaudación mensual y acumulada CBD fee TLC (2025) ---
    ax4 = fig.add_subplot(gs[1, 1])
    ax4.set_facecolor("#FAFAFA")

    ax4.bar(meses, rec_apps_m, width=0.62, color="#334155", alpha=0.85, label="Apps FHVHV ($1,50/viaje) — $124,14M anual")
    ax4.bar(meses, rec_taxi_m, width=0.62, bottom=rec_apps_m, color="#D97706", alpha=0.85, label="Yellow Taxis ($0,75/viaje) — $24,86M anual")
    ax4.set_ylabel("Recaudación mensual (USD Millones)", fontsize=10, fontweight="bold")
    ax4.set_xticks(meses)
    ax4.set_xticklabels(MESES_CORTOS, fontsize=9)
    ax4.set_ylim(0, 18)
    ax4.grid(axis="x", visible=False)

    ax4_r = ax4.twinx()
    ax4_r.plot(meses, rec_acum_m, color="#0F766E", linewidth=2.5, marker="D", markersize=4.5, label="Acumulado TLC 2025 ($148,99M)")
    ax4_r.set_ylabel("Acumulado anual (USD Millones)", fontsize=10, fontweight="bold", color="#0F766E")
    ax4_r.tick_params(axis="y", labelcolor="#0F766E")
    ax4_r.set_ylim(0, 175)
    ax4_r.grid(False)

    h1, l1 = ax4.get_legend_handles_labels()
    h2, l2 = ax4_r.get_legend_handles_labels()
    ax4.legend(h1 + h2, l1 + l2, loc="upper left", fontsize=7.8, frameon=True, facecolor="white")
    ax4.set_title("B2) Recaudación recargo CBD en flotas TLC (2025)", fontsize=11, fontweight="bold", loc="left", pad=8)

    fig.suptitle(
        "Competencia Modal en el CBD y Recaudación del Recargo TLC (2024 vs. 2025)",
        fontsize=14.5,
        fontweight="bold",
        color="#0F172A",
        y=0.97,
    )
    fig.text(
        0.01,
        0.01,
        "Fuente: NYC TLC Trip Record Data (Yellow Taxis & FHVHV, 24 meses) | Recargo CBD comercial TLC ($148,99M = ~27% del total oficial MTA ~$550M-$560M).",
        fontsize=8,
        color="#64748B",
    )

    fig.subplots_adjust(left=0.06, right=0.94, top=0.90, bottom=0.07)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
    return out_path


def plot_estacionalidad_multimodal_clima(df_mm: pd.DataFrame, df_did: pd.DataFrame) -> Path:
    """Genera v25_estacionalidad_multimodal_clima_2024_2025.png (2 paneles)."""
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    out_path = FIG_DIR / "v25_estacionalidad_multimodal_clima_2024_2025.png"

    df_mm = df_mm.copy()
    df_mm["fecha"] = pd.to_datetime(df_mm["fecha"])

    monthly_mm = df_mm.groupby(["anio", "mes"], as_index=False).agg(
        pasajeros_subte=("pasajeros_subte", "sum"),
        viajes_bici_member=("viajes_bici_member", "sum"),
        viajes_bici_casual=("viajes_bici_casual", "sum"),
    )

    sns.set_theme(style="whitegrid", context="notebook")
    fig = plt.figure(figsize=(15, 10.5), dpi=300)
    fig.patch.set_facecolor("white")
    gs = fig.add_gridspec(2, 2, height_ratios=[1, 1], hspace=0.38, wspace=0.25)
    meses = np.arange(1, 13)

    # --- PANEL SUPERIOR IZQ: Subte MTA mensual 2024 vs 2025 ---
    ax1 = fig.add_subplot(gs[0, 0])
    ax1.set_facecolor("#FAFAFA")
    mta_24 = monthly_mm[monthly_mm["anio"] == 2024].set_index("mes")["pasajeros_subte"].reindex(meses) / 1e6
    mta_25 = monthly_mm[monthly_mm["anio"] == 2025].set_index("mes")["pasajeros_subte"].reindex(meses) / 1e6

    w = 0.36
    ax1.bar(meses - w / 2, mta_24, width=w, color="#93C5FD", edgecolor="#3B82F6", label="Subte MTA 2024")
    ax1.bar(meses + w / 2, mta_25, width=w, color="#1D4ED8", edgecolor="#1E3A8A", label="Subte MTA 2025")
    ax1.set_title("A1) Pasajeros mensuales en Subte MTA (2024 vs. 2025)", fontsize=11, fontweight="bold", loc="left", pad=8)
    ax1.set_xticks(meses)
    ax1.set_xticklabels(MESES_CORTOS, fontsize=9)
    ax1.set_ylabel("Millones de pasajeros / mes", fontsize=10, fontweight="bold")
    ax1.set_ylim(0, max(mta_24.max(), mta_25.max()) * 1.18)
    ax1.legend(loc="upper left", fontsize=8.5, frameon=True, facecolor="white")
    ax1.grid(axis="x", visible=False)

    # --- PANEL SUPERIOR DER: Citi Bike Member vs Casual mensual 2024 vs 2025 ---
    ax2 = fig.add_subplot(gs[0, 1])
    ax2.set_facecolor("#FAFAFA")
    mem_24 = monthly_mm[monthly_mm["anio"] == 2024].set_index("mes")["viajes_bici_member"].reindex(meses) / 1e6
    mem_25 = monthly_mm[monthly_mm["anio"] == 2025].set_index("mes")["viajes_bici_member"].reindex(meses) / 1e6
    cas_24 = monthly_mm[monthly_mm["anio"] == 2024].set_index("mes")["viajes_bici_casual"].reindex(meses) / 1e6
    cas_25 = monthly_mm[monthly_mm["anio"] == 2025].set_index("mes")["viajes_bici_casual"].reindex(meses) / 1e6

    ax2.plot(meses, mem_24, "--", color="#10B981", linewidth=1.8, marker="o", markersize=4, label="Member 2024")
    ax2.plot(meses, mem_25, "-", color="#047857", linewidth=2.4, marker="o", markersize=5, label="Member 2025")
    ax2.plot(meses, cas_24, "--", color="#A78BFA", linewidth=1.8, marker="s", markersize=4, label="Casual 2024")
    ax2.plot(meses, cas_25, "-", color="#6D28D9", linewidth=2.4, marker="s", markersize=5, label="Casual 2025")

    ax2.set_title("A2) Viajes mensuales en Citi Bike: Member vs. Casual", fontsize=11, fontweight="bold", loc="left", pad=8)
    ax2.set_xticks(meses)
    ax2.set_xticklabels(MESES_CORTOS, fontsize=9)
    ax2.set_ylabel("Millones de viajes / mes", fontsize=10, fontweight="bold")
    ax2.set_ylim(0, max(mem_24.max(), mem_25.max()) * 1.18)
    ax2.legend(loc="upper left", ncol=2, fontsize=8, frameon=True, facecolor="white")
    ax2.grid(axis="x", visible=False)

    # --- PANEL INFERIOR IZQ: Event Study Pre-trends 2024 + DiD Post 2025 ---
    ax3 = fig.add_subplot(gs[1, 0])
    ax3.set_facecolor("#FAFAFA")

    pre = df_did[(df_did["model"] == "2_pretrends_2024") & (df_did["term"].str.startswith("cbd:C(mes)"))].copy()
    pre["mes_num"] = pre["term"].str.extract(r"\[T\.(\d+)\]").astype(int)
    pre = pre.sort_values("mes_num")

    did_row = df_did[(df_did["model"] == "1_daily_did_taxi_2024_2025") & (df_did["term"] == "cbd_x_post")].iloc[0]

    # Incluir mes 1 (referencia = 0) y agregar barra resumen DiD Post 2025 en x=13.5
    x_pre = np.concatenate([[1], pre["mes_num"].values])
    y_pre = np.concatenate([[0.0], pre["coef"].values])
    yerr_low = np.concatenate([[0.0], pre["coef"].values - pre["ci_lower_95"].values])
    yerr_high = np.concatenate([[0.0], pre["ci_upper_95"].values - pre["coef"].values])

    ax3.axhline(0, color="#475569", linestyle="--", linewidth=1.2)
    ax3.axvline(12.5, color="#DC2626", linestyle=":", linewidth=1.5)
    ax3.errorbar(x_pre, y_pre, yerr=[yerr_low, yerr_high], fmt="o-", color="#1D4ED8", ecolor="#93C5FD", elinewidth=2, capsize=3.5, markersize=5, label="Pre-trends 2024 (CBD × Mes, ref Ene)")

    ax3.errorbar(
        [13.5],
        [did_row["coef"]],
        yerr=[[did_row["coef"] - did_row["ci_lower_95"]], [did_row["ci_upper_95"] - did_row["coef"]]],
        fmt="s",
        color="#B91C1C",
        ecolor="#FCA5A5",
        elinewidth=2.5,
        capsize=5,
        markersize=7.5,
        label=f"DiD Post 2025 (β={did_row['coef']:+.3f}, IC 95%)",
    )

    ax3.set_title("B1) Coeficientes DiD / Pre-trends (ln Viajes Taxi, IC 95%)", fontsize=11, fontweight="bold", loc="left", pad=8)
    ax3.set_xticks(list(range(1, 13)) + [13.5])
    ax3.set_xticklabels(MESES_CORTOS + ["Post\n2025"], fontsize=8.3)
    ax3.set_ylabel("Coeficiente log-lineal (β)", fontsize=10, fontweight="bold")
    ax3.legend(loc="lower left", fontsize=8, frameon=True, facecolor="white")
    ax3.grid(axis="x", visible=False)

    # --- PANEL INFERIOR DER: Demanda diaria Citi Bike vs Temperatura Media (731 días) ---
    ax4 = fig.add_subplot(gs[1, 1])
    ax4.set_facecolor("#FAFAFA")

    ax4.scatter(df_mm["temp_media_c"], df_mm["viajes_bici_member"] / 1e3, s=12, alpha=0.35, color="#059669", label="Member (miles/día)")
    ax4.scatter(df_mm["temp_media_c"], df_mm["viajes_bici_casual"] / 1e3, s=12, alpha=0.35, color="#7C3AED", label="Casual (miles/día)")

    # Curvas suavizadas polinomiales grado 2
    t_grid = np.linspace(df_mm["temp_media_c"].min(), df_mm["temp_media_c"].max(), 120)
    z_mem = np.polyfit(df_mm["temp_media_c"], df_mm["viajes_bici_member"] / 1e3, 2)
    z_cas = np.polyfit(df_mm["temp_media_c"], df_mm["viajes_bici_casual"] / 1e3, 2)
    ax4.plot(t_grid, np.polyval(z_mem, t_grid), color="#065F46", linewidth=2.4, label="Tendencia Member")
    ax4.plot(t_grid, np.polyval(z_cas, t_grid), color="#4C1D95", linewidth=2.4, label="Tendencia Casual")

    ax4.set_title("B2) Demanda diaria Citi Bike vs. Temperatura media (731 días)", fontsize=11, fontweight="bold", loc="left", pad=8)
    ax4.set_xlabel("Temperatura media diaria (°C)", fontsize=10, fontweight="bold")
    ax4.set_ylabel("Miles de viajes / día", fontsize=10, fontweight="bold")
    ax4.legend(loc="upper left", ncol=2, fontsize=8, frameon=True, facecolor="white")

    fig.suptitle(
        "Estacionalidad Multimodal, Sensibilidad Térmica y Estimación DiD (2024–2025)",
        fontsize=14.5,
        fontweight="bold",
        color="#0F172A",
        y=0.97,
    )
    fig.text(
        0.01,
        0.01,
        "Fuentes: MTA Subway (Socrata API), Citi Bike (S3), Open-Meteo (Clima) y modelo OLS-HC1 (did_model_results_2024_2025.csv).",
        fontsize=8,
        color="#64748B",
    )

    fig.subplots_adjust(left=0.06, right=0.97, top=0.90, bottom=0.07)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
    return out_path


def main() -> None:
    df_tlc = pd.read_csv(DATA_DIR / "annual_taxi_vs_apps_2024_2025.csv")
    df_mm = pd.read_csv(DATA_DIR / "annual_multimodal_weather_2024_2025.csv")
    df_did = pd.read_csv(DATA_DIR / "did_model_results_2024_2025.csv")

    fig1 = plot_competencia_y_recaudacion_tlc(df_tlc)
    fig2 = plot_estacionalidad_multimodal_clima(df_mm, df_did)

    print(f"[OK] Figura 1 generada: {fig1}")
    print(f"[OK] Figura 2 generada: {fig2}")


if __name__ == "__main__":
    main()
