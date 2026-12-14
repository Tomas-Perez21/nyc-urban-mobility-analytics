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
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data" / "processed"
OUT_CSV = DATA_DIR / "did_model_results_2024_2025.csv"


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

    return panel


def run_daily_did(panel: pd.DataFrame):
    """Estima el modelo DiD diario (731 días) con efectos fijos de día de semana, mes y clima."""
    formula = (
        "ln_viajes ~ cbd + post + cbd_x_post "
        "+ temp_media_c + precipitacion_mm + nieve_cm "
        "+ C(dow) + C(mes)"
    )
    model = smf.ols(formula, data=panel).fit(cov_type="HC1")
    return model


def run_pretrends_2024(panel: pd.DataFrame):
    """Estima interacciones mensuales CBD x Mes durante 2024 para verificar tendencias paralelas."""
    panel_2024 = panel[panel["anio"] == 2024].copy()
    formula = (
        "ln_viajes ~ cbd * C(mes) "
        "+ temp_media_c + precipitacion_mm + nieve_cm "
        "+ C(dow)"
    )
    model = smf.ols(formula, data=panel_2024).fit(cov_type="HC1")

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


def main() -> None:
    print("=" * 86)
    print("MODELO ECONOMÉTRICO DiD / EVENT STUDY — NYC CONGESTION PRICING (2024–2025)")
    print("=" * 86)

    panel = build_daily_panel()
    print(f"\nPanel diario cargado: {len(panel):,} observaciones ({panel['fecha'].nunique()} días x 2 segmentos)")

    # 1. DiD Diario
    m1 = run_daily_did(panel)
    print("\n" + "-" * 86)
    print("1. ESPECIFICACIÓN DiD DIARIA (731 días — Yellow Taxis CBD vs. Resto NYC | Post >= 2025-01-05)")
    print("-" * 86)
    print(m1.summary())
    b_did = m1.params["cbd_x_post"]
    se_did = m1.bse["cbd_x_post"]
    p_did = m1.pvalues["cbd_x_post"]
    print(
        f"\n>>> Efecto DiD (CBD x Post): beta = {b_did:+.4f} (SE = {se_did:.4f}, p = {p_did:.4e}) "
        f"| Cambio relativo = {pct_effect(b_did):+.2f}%"
    )

    # 2. Pre-trends 2024
    m2, f_pre = run_pretrends_2024(panel)
    print("\n" + "-" * 86)
    print("2. VERIFICACIÓN DE TENDENCIAS PARALELAS (Pre-trends 2024 — Interacciones CBD x Mes, ref: Ene 2024)")
    print("-" * 86)
    pre_rows = extract_model_results(m2, "2_pretrends_2024")
    pre_inter = pre_rows[pre_rows["term"].str.startswith("cbd:C(mes)")]
    print(pre_inter[["term", "coef", "std_err", "t_stat", "p_value", "ci_lower_95", "ci_upper_95"]].to_string(index=False))
    print(
        f"\n>>> Test F conjunto (todas las interacciones CBD x Mes 2024 = 0): "
        f"F = {float(f_pre.fvalue):.3f}, p-valor = {float(f_pre.pvalue):.4f}"
    )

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
