import json
from pathlib import Path
import pandas as pd


DATA_DIR = Path("data/processed")
OUTPUT_JSON = Path("web/data/sim_data_2024_2025.json")


def pct_change(new_val: float, old_val: float) -> float | None:
    """Calcula variación porcentual redondeada a 2 decimales."""
    if not old_val:
        return None
    return round((new_val - old_val) / old_val * 100.0, 2)


def weighted_mean(df: pd.DataFrame, val_col: str, weight_col: str) -> float:
    """Promedio ponderado seguro."""
    weights = df[weight_col].sum()
    if weights <= 0:
        return 0.0
    return round(float((df[val_col] * df[weight_col]).sum() / weights), 2)


def load_bridges_tunnels() -> dict:
    """Carga perfiles horarios y totales de Puentes y Túneles MTA (Entrada I / Salida O)."""
    df = pd.read_csv(DATA_DIR / "bridges_tunnels_hourly_2024_2025.csv")
    df = df.sort_values(["direction", "hour"]).reset_index(drop=True)

    def format_rows(sub: pd.DataFrame) -> list[dict]:
        return [
            {
                "hour": int(r.hour),
                "vehicles_2024": int(r.vehicles_2024),
                "vehicles_2025": int(r.vehicles_2025),
                "yoy_pct": round(float(r.yoy_pct), 2),
                "ezpass_share_2024": round(float(r.ezpass_share_2024), 2),
                "ezpass_share_2025": round(float(r.ezpass_share_2025), 2),
            }
            for r in sub.itertuples(index=False)
        ]

    inbound = df[df["direction"] == "I"]
    outbound = df[df["direction"] == "O"]

    in_24, in_25 = int(inbound["vehicles_2024"].sum()), int(inbound["vehicles_2025"].sum())
    out_24, out_25 = int(outbound["vehicles_2024"].sum()), int(outbound["vehicles_2025"].sum())
    tot_24, tot_25 = in_24 + out_24, in_25 + out_25

    return {
        "period": "01-01 a 04-12 (like-for-like)",
        "inbound": format_rows(inbound),
        "outbound": format_rows(outbound),
        "totals": {
            "inbound": {"vehicles_2024": in_24, "vehicles_2025": in_25, "yoy_pct": pct_change(in_25, in_24)},
            "outbound": {"vehicles_2024": out_24, "vehicles_2025": out_25, "yoy_pct": pct_change(out_25, out_24)},
            "combined": {"vehicles_2024": tot_24, "vehicles_2025": tot_25, "yoy_pct": pct_change(tot_25, tot_24)},
        },
    }


def load_mta_bus() -> dict:
    """Carga perfiles horarios y totales de MTA Bus (Total NYC y Rutas Manhattan M*)."""
    df = pd.read_csv(DATA_DIR / "mta_bus_hourly_2024_2025.csv").sort_values("hour").reset_index(drop=True)

    hourly = [
        {
            "hour": int(r.hour),
            "nyc_2024": int(r.ridership_2024),
            "nyc_2025": int(r.ridership_2025),
            "nyc_yoy_pct": round(float(r.yoy_pct), 2),
            "manhattan_2024": int(r.manhattan_ridership_2024),
            "manhattan_2025": int(r.manhattan_ridership_2025),
            "manhattan_yoy_pct": round(float(r.manhattan_yoy_pct), 2),
        }
        for r in df.itertuples(index=False)
    ]

    nyc_24, nyc_25 = int(df["ridership_2024"].sum()), int(df["ridership_2025"].sum())
    mht_24, mht_25 = int(df["manhattan_ridership_2024"].sum()), int(df["manhattan_ridership_2025"].sum())

    return {
        "period": "01-01 a 12-31",
        "hourly": hourly,
        "totals": {
            "nyc": {"ridership_2024": nyc_24, "ridership_2025": nyc_25, "yoy_pct": pct_change(nyc_25, nyc_24)},
            "manhattan": {"ridership_2024": mht_24, "ridership_2025": mht_25, "yoy_pct": pct_change(mht_25, mht_24)},
        },
    }


def load_mobility_base() -> dict:
    """Carga curva horaria base (enero 2024) de Taxis, Subte MTA y Citi Bike."""
    df = pd.read_csv(DATA_DIR / "mobility_hourly_2024_01.csv").sort_values("hora_del_dia").reset_index(drop=True)
    hourly = [
        {
            "hour": int(r.hora_del_dia),
            "yellow_taxi_trips": int(r.total_viajes_taxi),
            "taxi_avg_distance_km": round(float(r.distancia_promedio_km), 2),
            "taxi_avg_duration_min": round(float(r.duracion_promedio_min), 2),
            "subway_ridership": int(r.total_pasajeros_subte),
            "active_stations": int(r.estaciones_activas),
            "bike_member_trips": int(r.viajes_bici_member),
            "bike_casual_trips": int(r.viajes_bici_casual),
            "bike_total_trips": int(r.viajes_bici_total),
            "bike_member_duration_min": round(float(r.duracion_bici_member_min), 2),
            "bike_casual_duration_min": round(float(r.duracion_bici_casual_min), 2),
        }
        for r in df.itertuples(index=False)
    ]
    return {"period": "2024-01", "hourly": hourly}


def load_annual_taxi_apps() -> dict:
    """Agrega KPIs anuales y mensuales de Yellow Taxis vs. Apps FHVHV (CBD vs. Resto NYC)."""
    df = pd.read_csv(DATA_DIR / "annual_taxi_vs_apps_2024_2025.csv")

    by_segment = {}
    for (modo, segmento), grp in df.groupby(["modo", "segmento"]):
        key = f"{modo}__{segmento}"
        years_data = {}
        for anio, ygrp in grp.groupby("anio"):
            years_data[str(int(anio))] = {
                "total_viajes": int(ygrp["total_viajes"].sum()),
                "duracion_prom_min": weighted_mean(ygrp, "duracion_prom_min", "total_viajes"),
                "velocidad_prom_kmh": weighted_mean(ygrp, "velocidad_prom_kmh", "total_viajes"),
                "tarifa_base_prom_usd": weighted_mean(ygrp, "tarifa_base_prom_usd", "total_viajes"),
                "propina_prom_usd": weighted_mean(ygrp, "propina_prom_usd", "total_viajes"),
                "tip_pct_sobre_base": weighted_mean(ygrp, "tip_pct_sobre_base", "total_viajes"),
                "peaje_cbd_prom_usd": weighted_mean(ygrp, "peaje_cbd_prom_usd", "total_viajes"),
                "recaudacion_cbd_total_usd": round(float(ygrp["recaudacion_cbd_total_usd"].sum()), 2),
                "ticket_total_prom_usd": weighted_mean(ygrp, "ticket_total_prom_usd", "total_viajes"),
            }
        v24 = years_data.get("2024", {}).get("total_viajes", 0)
        v25 = years_data.get("2025", {}).get("total_viajes", 0)
        years_data["yoy_viajes_pct"] = pct_change(v25, v24)
        by_segment[key] = years_data

    monthly = [
        {
            "anio": int(r.anio),
            "mes": int(r.mes),
            "modo": str(r.modo),
            "segmento": str(r.segmento),
            "total_viajes": int(r.total_viajes),
            "velocidad_prom_kmh": round(float(r.velocidad_prom_kmh), 2),
            "recaudacion_cbd_total_usd": round(float(r.recaudacion_cbd_total_usd), 2),
            "ticket_total_prom_usd": round(float(r.ticket_total_prom_usd), 2),
        }
        for r in df.sort_values(["anio", "mes", "modo", "segmento"]).itertuples(index=False)
    ]

    return {"by_segment": by_segment, "monthly": monthly}


def load_annual_multimodal_weather() -> tuple[dict, dict]:
    """Agrega KPIs anuales/mensuales de Subte + Citi Bike y sensibilidad al clima."""
    df = pd.read_csv(DATA_DIR / "annual_multimodal_weather_2024_2025.csv")

    annual_totals = {}
    for anio, ygrp in df.groupby("anio"):
        annual_totals[str(int(anio))] = {
            "dias": int(len(ygrp)),
            "pasajeros_subte": int(ygrp["pasajeros_subte"].sum()),
            "viajes_bici_member": int(ygrp["viajes_bici_member"].sum()),
            "viajes_bici_casual": int(ygrp["viajes_bici_casual"].sum()),
            "viajes_bici_total": int(ygrp["viajes_bici_total"].sum()),
            "temp_media_c_prom": round(float(ygrp["temp_media_c"].mean()), 2),
            "precipitacion_total_mm": round(float(ygrp["precipitacion_mm"].sum()), 2),
            "nieve_total_cm": round(float(ygrp["nieve_cm"].sum()), 2),
            "dias_seco_templado": int(ygrp["es_seco_templado"].sum()),
        }

    annual_totals["yoy_pct"] = {
        "pasajeros_subte": pct_change(
            annual_totals["2025"]["pasajeros_subte"], annual_totals["2024"]["pasajeros_subte"]
        ),
        "viajes_bici_member": pct_change(
            annual_totals["2025"]["viajes_bici_member"], annual_totals["2024"]["viajes_bici_member"]
        ),
        "viajes_bici_casual": pct_change(
            annual_totals["2025"]["viajes_bici_casual"], annual_totals["2024"]["viajes_bici_casual"]
        ),
        "viajes_bici_total": pct_change(
            annual_totals["2025"]["viajes_bici_total"], annual_totals["2024"]["viajes_bici_total"]
        ),
    }

    monthly = []
    for (anio, mes), mgrp in df.groupby(["anio", "mes"]):
        monthly.append(
            {
                "anio": int(anio),
                "mes": int(mes),
                "pasajeros_subte": int(mgrp["pasajeros_subte"].sum()),
                "viajes_bici_member": int(mgrp["viajes_bici_member"].sum()),
                "viajes_bici_casual": int(mgrp["viajes_bici_casual"].sum()),
                "viajes_bici_total": int(mgrp["viajes_bici_total"].sum()),
                "temp_media_c": round(float(mgrp["temp_media_c"].mean()), 2),
                "precipitacion_mm": round(float(mgrp["precipitacion_mm"].sum()), 2),
                "nieve_cm": round(float(mgrp["nieve_cm"].sum()), 2),
                "dias_seco_templado": int(mgrp["es_seco_templado"].sum()),
            }
        )

    def summarize_weather_group(sub: pd.DataFrame) -> dict:
        return {
            "dias": int(len(sub)),
            "avg_subway_daily": round(float(sub["pasajeros_subte"].mean()), 0),
            "avg_bike_total_daily": round(float(sub["viajes_bici_total"].mean()), 0),
            "avg_bike_member_daily": round(float(sub["viajes_bici_member"].mean()), 0),
            "avg_bike_casual_daily": round(float(sub["viajes_bici_casual"].mean()), 0),
            "avg_temp_c": round(float(sub["temp_media_c"].mean()), 2),
            "avg_precip_mm": round(float(sub["precipitacion_mm"].mean()), 2),
        }

    dry_mild = summarize_weather_group(df[df["es_seco_templado"]])
    adverse = summarize_weather_group(df[~df["es_seco_templado"]])
    adverse_impact_pct = {
        "subway_daily": pct_change(adverse["avg_subway_daily"], dry_mild["avg_subway_daily"]),
        "bike_total_daily": pct_change(adverse["avg_bike_total_daily"], dry_mild["avg_bike_total_daily"]),
        "bike_member_daily": pct_change(adverse["avg_bike_member_daily"], dry_mild["avg_bike_member_daily"]),
        "bike_casual_daily": pct_change(adverse["avg_bike_casual_daily"], dry_mild["avg_bike_casual_daily"]),
    }

    temp_bins = pd.cut(
        df["temp_media_c"],
        bins=[-100, 0, 10, 20, 100],
        labels=["<0C", "0-10C", "10-20C", ">=20C"],
        right=False,
    )
    by_temp_bin = {
        str(label): summarize_weather_group(grp)
        for label, grp in df.groupby(temp_bins, observed=True)
    }

    precip_bins = pd.cut(
        df["precipitacion_mm"],
        bins=[-0.1, 1.0, 10.0, 1000.0],
        labels=["Seco (<1mm)", "Lluvia moderada (1-10mm)", "Lluvia fuerte (>=10mm)"],
        right=False,
    )
    by_precip_bin = {
        str(label): summarize_weather_group(grp)
        for label, grp in df.groupby(precip_bins, observed=True)
    }

    multimodal_kpis = {
        "annual": annual_totals,
        "monthly": sorted(monthly, key=lambda x: (x["anio"], x["mes"])),
    }
    weather_sensitivity = {
        "seco_templado": dry_mild,
        "adverso_frio_o_lluvia": adverse,
        "impacto_adverso_pct": adverse_impact_pct,
        "by_temp_bin": by_temp_bin,
        "by_precip_bin": by_precip_bin,
    }
    return multimodal_kpis, weather_sensitivity


def main() -> None:
    multimodal_kpis, weather_sensitivity = load_annual_multimodal_weather()

    payload = {
        "metadata": {
            "version": "3.0",
            "sources": [
                "bridges_tunnels_hourly_2024_2025.csv",
                "mta_bus_hourly_2024_2025.csv",
                "mobility_hourly_2024_01.csv",
                "annual_taxi_vs_apps_2024_2025.csv",
                "annual_multimodal_weather_2024_2025.csv",
            ],
        },
        "hourly_profiles": {
            "hours": list(range(24)),
            "bridges_tunnels": load_bridges_tunnels(),
            "mta_bus": load_mta_bus(),
            "mobility_base_2024_01": load_mobility_base(),
        },
        "annual_kpis": {
            "taxi_vs_apps": load_annual_taxi_apps(),
            "subway_and_bike": multimodal_kpis,
        },
        "weather_sensitivity": weather_sensitivity,
    }

    OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_JSON.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))

    size_kb = OUTPUT_JSON.stat().st_size / 1024.0
    print(f"JSON exportado en: {OUTPUT_JSON}")
    print(f"Peso del archivo: {size_kb:.2f} KB ({OUTPUT_JSON.stat().st_size:,} bytes)")
    print(f"Claves principales: {list(payload.keys())}")
    for key, val in payload.items():
        if isinstance(val, dict):
            print(f"  - {key}: {list(val.keys())}")


if __name__ == "__main__":
    main()
