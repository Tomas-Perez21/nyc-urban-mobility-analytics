"""
Modelo Econométrico DiD / Event Study Local (2024–2025) — NYC Congestion Pricing.

Estima mediante OLS con errores estándar robustos (HC1) usando exclusivamente los
CSVs ya procesados en data/processed/:
  1. DiD diario (731 días): Yellow Taxis en CBD_Tarifado vs. Resto_NYC (Post >= 2025-01-05).
  2. Verificación de tendencias paralelas (Pre-trends 2024): interacciones CBD x Mes.
  3. DiD mensual (24 meses): Yellow Taxis vs. Apps FHVHV en viajes (DDD) y cuota de mercado.

Exporta todos los coeficientes, errores estándar, p-valores e IC 95% a:
  data/processed/did_model_results_2024_2025.csv
"""

from __future__ import annotations

from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data" / "processed"
OUT_CSV = DATA_DIR / "did_model_results_2024_2025.csv"
OUT_PRETRENDS_FIG = PROJECT_ROOT / "outputs" / "figuras" / "v3_pretrends_2024.png"


def extract_model_results(model, model_name: str) -> pd.DataFrame:
    """Extrae coeficientes, SE robustos, estadísticos t, p-valores e IC 95% de un modelo OLS."""
    conf_int = model.conf_int(alpha=0.05)
    df_res = pd.DataFrame(
        {
            "model": model_name,
            "term": model.params.index,
            "coef": model.params.values,
            "std_err": model.bse.values,
            "t_stat": model.tvalues.values,
            "p_value": model.pvalues.values,
            "ci_lower_95": conf_int[0].values,
            "ci_upper_95": conf_int[1].values,
            "n_obs": int(model.nobs),
            "r2": float(model.rsquared),
            "r2_adj": float(model.rsquared_adj),
        }
    )
    return df_res


def build_daily_panel() -> pd.DataFrame:
    """Construye el panel diario largo (CBD_Tarifado vs. Resto_NYC) para 2024–2025."""
    df_taxi = pd.read_csv(DATA_DIR / "taxi_daily_cbd_2024_2025.csv")
    df_weather = pd.read_csv(DATA_DIR / "annual_multimodal_weather_2024_2025.csv")

    df_taxi["fecha"] = pd.to_datetime(df_taxi["fecha"])
    df_weather["fecha"] = pd.to_datetime(df_weather["fecha"])

    weather_cols = ["fecha", "temp_media_c", "precipitacion_mm", "nieve_cm"]
    df_merged = pd.merge(df_taxi, df_weather[weather_cols], on="fecha", how="inner")

    df_cbd = df_merged[["fecha", "viajes_taxi_cbd", "temp_media_c", "precipitacion_mm", "nieve_cm"]].copy()
    df_cbd["segmento"] = "CBD_Tarifado"
    df_cbd["cbd"] = 1
    df_cbd = df_cbd.rename(columns={"viajes_taxi_cbd": "viajes"})

    df_resto = df_merged[["fecha", "viajes_taxi_resto", "temp_media_c", "precipitacion_mm", "nieve_cm"]].copy()
    df_resto["segmento"] = "Resto_NYC"
    df_resto["cbd"] = 0
    df_resto = df_resto.rename(columns={"viajes_taxi_resto": "viajes"})

    panel = pd.concat([df_cbd, df_resto], ignore_index=True)
    panel = panel[panel["viajes"] > 0].copy()
    panel["ln_viajes"] = np.log(panel["viajes"])
    panel["post"] = (panel["fecha"] >= pd.Timestamp("2025-01-05")).astype(int)
    panel["cbd_x_post"] = panel["cbd"] * panel["post"]
    panel["dow"] = panel["fecha"].dt.dayofweek
    panel["mes"] = panel["fecha"].dt.month
    panel["anio"] = panel["fecha"].dt.year
    panel = panel.sort_values(["segmento", "fecha"]).reset_index(drop=True)

    return panel


def run_daily_did(panel: pd.DataFrame, cov_type: str = "HAC", maxlags: int = 7):
    """Estima el modelo DiD diario con efectos fijos de día de semana, mes y clima."""
    formula = (
        "ln_viajes ~ cbd + post + cbd_x_post "
        "+ temp_media_c + precipitacion_mm + nieve_cm "
        "+ C(dow) + C(mes)"
    )
    fit_kwargs = {"cov_type": cov_type}
    if cov_type == "HAC":
        fit_kwargs["cov_kwds"] = {"maxlags": maxlags}
    model = smf.ols(formula, data=panel).fit(**fit_kwargs)
    return model


def run_pretrends_2024(panel: pd.DataFrame, cov_type: str = "HAC", maxlags: int = 7):
    """Estima interacciones mensuales CBD x Mes durante 2024 para verificar tendencias paralelas."""
    panel_2024 = panel[panel["anio"] == 2024].sort_values(["segmento", "fecha"]).copy()
    formula = (
        "ln_viajes ~ cbd * C(mes) "
        "+ temp_media_c + precipitacion_mm + nieve_cm "
        "+ C(dow)"
    )
    fit_kwargs = {"cov_type": cov_type}
    if cov_type == "HAC":
        fit_kwargs["cov_kwds"] = {"maxlags": maxlags}
    model = smf.ols(formula, data=panel_2024).fit(**fit_kwargs)

    interaction_terms = [t for t in model.params.index if t.startswith("cbd:C(mes)")]
    f_test = model.f_test(" = 0, ".join(interaction_terms) + " = 0")
    return model, f_test


def run_monthly_taxi_vs_apps():
    """Estima DiD/DDD mensual (24 meses) para viajes y cuota de mercado: Yellow Taxis vs. Apps FHVHV."""
    df_m = pd.read_csv(DATA_DIR / "annual_taxi_vs_apps_2024_2025.csv")
    df_m["post"] = (df_m["anio"] == 2025).astype(int)
    df_m["cbd"] = (df_m["segmento"] == "CBD_Tarifado").astype(int)
    df_m["taxi"] = (df_m["modo"] != "Apps_FHVHV").astype(int)
    df_m["ln_viajes"] = np.log(df_m["total_viajes"])

    # Modelo 3A: Triple Diferencia (DDD) en log(viajes) — Taxi vs. Apps en CBD vs. Resto durante 2025
    formula_trips = "ln_viajes ~ cbd * post * taxi + C(mes)"
    model_trips = smf.ols(formula_trips, data=df_m).fit(cov_type="HC1")

    # Modelo 3B: Cuota de mercado de Yellow Taxi (%) dentro de cada segmento (CBD vs. Resto)
    totals = (
        df_m.groupby(["anio", "mes", "segmento"], as_index=False)["total_viajes"]
        .sum()
        .rename(columns={"total_viajes": "total_segmento"})
    )
    df_share = df_m.merge(totals, on=["anio", "mes", "segmento"], how="left")
    df_share["share_pct"] = df_share["total_viajes"] / df_share["total_segmento"] * 100.0
    df_taxi_share = df_share[df_share["taxi"] == 1].copy()

    formula_share = "share_pct ~ cbd * post + C(mes)"
    model_share = smf.ols(formula_share, data=df_taxi_share).fit(cov_type="HC1")

    return model_trips, model_share, df_m


def pct_effect(beta: float) -> float:
    """Convierte un coeficiente log-lineal en cambio porcentual exacto."""
    return (np.exp(beta) - 1.0) * 100.0


def plot_pretrends_2024(pre_rows: pd.DataFrame, f_pre) -> None:
    """Genera gráfico Event Study de pre-trends 2024 (coeficientes mensuales CBD x Mes e IC 95%)."""
    OUT_PRETRENDS_FIG.parent.mkdir(parents=True, exist_ok=True)
    inter = pre_rows[pre_rows["term"].str.startswith("cbd:C(mes)")].copy()
    inter["mes"] = inter["term"].str.extract(r"T\.(\d+)").astype(int)

    ref_row = pd.DataFrame(
        [
            {
                "mes": 1,
                "coef": 0.0,
                "ci_lower_95": 0.0,
                "ci_upper_95": 0.0,
                "p_value": 1.0,
            }
        ]
    )
    plot_df = pd.concat([ref_row, inter[["mes", "coef", "ci_lower_95", "ci_upper_95", "p_value"]]], ignore_index=True)
    plot_df = plot_df.sort_values("mes").reset_index(drop=True)

    yerr_low = plot_df["coef"] - plot_df["ci_lower_95"]
    yerr_high = plot_df["ci_upper_95"] - plot_df["coef"]

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.axhline(0.0, color="#333333", linestyle="--", linewidth=1.2)
    ax.errorbar(
        plot_df["mes"],
        plot_df["coef"],
        yerr=[yerr_low, yerr_high],
        fmt="o-",
        color="#4C78A8",
        ecolor="#4C78A8",
        elinewidth=1.6,
        capsize=4,
        markersize=6,
        label="Coeficiente CBD × Mes (IC 95%, HAC)",
    )

    sig_df = plot_df[(plot_df["mes"] > 1) & (plot_df["p_value"] < 0.05)]
    if not sig_df.empty:
        ax.scatter(
            sig_df["mes"],
            sig_df["coef"],
            color="#E45756",
            s=75,
            zorder=5,
            label="p < 0.05",
        )

    month_labels = ["Ene\n(ref)", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
    ax.set_xticks(range(1, 13))
    ax.set_xticklabels(month_labels)
    ax.set_ylabel("Efecto diferencial log(viajes) CBD vs. Resto NYC")
    ax.set_xlabel("Mes de 2024")
    ax.set_title(
        f"Event Study Pre-Trends 2024 (ref: Ene 2024) — Test F = {float(f_pre.fvalue):.3f} (p = {float(f_pre.pvalue):.4f})",
        fontsize=12,
        fontweight="bold",
    )
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(OUT_PRETRENDS_FIG, dpi=150)
    plt.close(fig)
    print(f"[OK] Gráfico de pre-trends guardado en: {OUT_PRETRENDS_FIG}")


def main() -> None:
    print("=" * 86)
    print("MODELO ECONOMÉTRICO DiD / EVENT STUDY — NYC CONGESTION PRICING (2024–2025)")
    print("=" * 86)

    panel = build_daily_panel()
    panel_no_mar24 = panel[~((panel["anio"] == 2024) & (panel["mes"] == 3))].copy()
    print(f"\nPanel diario cargado: {len(panel):,} observaciones ({panel['fecha'].nunique()} días x 2 segmentos)")

    # 1. DiD Diario: comparación HC1 vs HAC (con y sin marzo 2024)
    m1_hc1 = run_daily_did(panel, cov_type="HC1")
    m1 = run_daily_did(panel, cov_type="HAC", maxlags=7)
    m1_nomar_hc1 = run_daily_did(panel_no_mar24, cov_type="HC1")
    m1_nomar_hac = run_daily_did(panel_no_mar24, cov_type="HAC", maxlags=7)

    comp_rows = []
    for label, mod in [
        ("Completo (con Mar 2024) - HC1", m1_hc1),
        ("Completo (con Mar 2024) - HAC (NW lag=7)", m1),
        ("Sin Mar 2024 - HC1", m1_nomar_hc1),
        ("Sin Mar 2024 - HAC (NW lag=7)", m1_nomar_hac),
    ]:
        beta = float(mod.params["cbd_x_post"])
        se = float(mod.bse["cbd_x_post"])
        pval = float(mod.pvalues["cbd_x_post"])
        comp_rows.append(
            {
                "especificacion": label,
                "n_obs": int(mod.nobs),
                "beta": round(beta, 4),
                "se": round(se, 4),
                "t_stat": round(float(mod.tvalues["cbd_x_post"]), 2),
                "p_value": f"{pval:.4e}",
                "efecto_pct": round(pct_effect(beta), 2),
            }
        )

    print("\n" + "-" * 86)
    print("1. ESPECIFICACIÓN DiD DIARIA — COMPARATIVA HC1 vs. HAC Y ROBUSTEZ SIN MARZO 2024")
    print("-" * 86)
    print(pd.DataFrame(comp_rows).to_string(index=False))

    b_did = m1.params["cbd_x_post"]
    se_did = m1.bse["cbd_x_post"]
    p_did = m1.pvalues["cbd_x_post"]
    print(
        f"\n>>> Modelo Principal (HAC, maxlags=7): beta = {b_did:+.4f} (SE = {se_did:.4f}, p = {p_did:.4e}) "
        f"| Cambio relativo = {pct_effect(b_did):+.2f}%"
    )

    # 2. Pre-trends 2024 (HAC)
    m2, f_pre = run_pretrends_2024(panel, cov_type="HAC", maxlags=7)
    print("\n" + "-" * 86)
    print("2. VERIFICACIÓN DE TENDENCIAS PARALELAS (Pre-trends 2024 HAC — Interacciones CBD x Mes, ref: Ene 2024)")
    print("-" * 86)
    pre_rows = extract_model_results(m2, "2_pretrends_2024")
    pre_inter = pre_rows[pre_rows["term"].str.startswith("cbd:C(mes)")]
    print(pre_inter[["term", "coef", "std_err", "t_stat", "p_value", "ci_lower_95", "ci_upper_95"]].to_string(index=False))
    print(
        f"\n>>> Test F conjunto (todas las interacciones CBD x Mes 2024 = 0): "
        f"F = {float(f_pre.fvalue):.3f}, p-valor = {float(f_pre.pvalue):.4f}"
    )
    plot_pretrends_2024(pre_rows, f_pre)

    # 3. DiD Mensual Taxi vs. Apps
    m3_trips, m3_share, df_m = run_monthly_taxi_vs_apps()
    print("\n" + "-" * 86)
    print(f"3A. ESPECIFICACIÓN MENSUAL DDD VIAJES (24 meses, N={len(df_m)} — Yellow Taxis vs. Apps FHVHV)")
    print("-" * 86)
    print(m3_trips.summary())
    b_ddd = m3_trips.params["cbd:post:taxi"]
    se_ddd = m3_trips.bse["cbd:post:taxi"]
    p_ddd = m3_trips.pvalues["cbd:post:taxi"]
    print(
        f"\n>>> Efecto DDD (CBD x Post x Taxi): beta = {b_ddd:+.4f} (SE = {se_ddd:.4f}, p = {p_ddd:.4e}) "
        f"| Cambio diferencial Taxi vs Apps = {pct_effect(b_ddd):+.2f}%"
    )

    print("\n" + "-" * 86)
    print("3B. ESPECIFICACIÓN MENSUAL DiD CUOTA DE MERCADO YELLOW TAXI (%) (24 meses, CBD vs. Resto)")
    print("-" * 86)
    print(m3_share.summary())
    b_sh = m3_share.params["cbd:post"]
    se_sh = m3_share.bse["cbd:post"]
    p_sh = m3_share.pvalues["cbd:post"]
    print(
        f"\n>>> Efecto DiD Cuota Yellow Taxi (CBD x Post): {b_sh:+.2f} pp "
        f"(SE = {se_sh:.2f}, p = {p_sh:.4e})"
    )

    # Exportar resultados consolidados
    res_all = pd.concat(
        [
            extract_model_results(m1, "1_daily_did_taxi_2024_2025"),
            extract_model_results(m1_nomar_hac, "1b_daily_did_taxi_no_mar2024"),
            pre_rows,
            extract_model_results(m3_trips, "3a_monthly_ddd_taxi_vs_apps_trips"),
            extract_model_results(m3_share, "3b_monthly_did_taxi_market_share_pct"),
        ],
        ignore_index=True,
    )
    res_all.to_csv(OUT_CSV, index=False)
    print(f"\n[OK] Resultados econométricos exportados a: {OUT_CSV} ({len(res_all)} filas)")


if __name__ == "__main__":
    main()
