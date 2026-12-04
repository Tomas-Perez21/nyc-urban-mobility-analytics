# NYC Urban Mobility Analytics (Enero 2024)

En este proyecto crucé datos abiertos de tres medios de transporte de Nueva York (**Yellow Taxis**, **Subte MTA** y **Citi Bike**) durante enero de 2024 para entender cómo se mueve la ciudad hora por hora.

La idea fue armar un flujo automatizado en **Python** y **SQL (DuckDB)** capaz de procesar casi **7,6 millones de registros** en pocos segundos, armando los scripts de forma que sirvan para analizar cualquier mes o año, pensando en poder comparar más adelante enero 2024 contra enero 2025.

---

## Qué muestran los datos

![Movilidad Multimodal en NYC](outputs/figuras/cruce_multimodal_2024_01.png)

- **Subte vs. Taxis a lo largo del día:** El subte tiene un pico muy marcado a las **08:00** (concentra el **12,5%** del movimiento diario) por la entrada laboral, mientras que los taxis van subiendo durante toda la tarde hasta llegar a su máximo a las **18:00** (**208.733 viajes**). La peor congestión en la calle se da entre las **15:00 y las 17:00**, donde el viaje promedio tarda unos **17,7 minutos**.
- **Dos usos muy distintos en Citi Bike (`member` vs. `casual`):**
  - **Suscriptores anuales (`member` — 89% de los viajes):** Hacen viajes cortos y parejos (~10,5 min) con dos picos bien marcados a las **08:00** (133.037 viajes) y a las **17:00** (150.829 viajes). Claramente es gente que vive ahí y la usa para ir y volver del trabajo.
  - **Usuarios ocasionales (`casual` — 11% de los viajes):** Casi no la usan temprano; recién levanta a la tarde (pico a las **15:00** con 17.343 viajes) y los recorridos duran bastante más (~14 a 18,6 min), típico de turistas o paseos.

![Cruce Subte vs Yellow Taxis](outputs/figuras/cruce_taxi_vs_mta_2024_01.png)

---

## Cómo trabajé los datos

- **Yellow Taxis (NYC TLC):** Leí el archivo Parquet de enero 2024 directo con DuckDB. Quedaron **2.904.082 viajes válidos** tras filtrar distancias negativas, mayores a 100 millas o tiempos inválidos. Un 4,73% de las filas tenía nulos en columnas de recargos, pero las dejé para no distorsionar el conteo de viajes por hora.
- **Subte (MTA Subway):** Consulté la API de NY Open Data (`wujg-7c2s.json`) filtrando enero 2024 (una muestra de 100.000 registros horarios sobre 428 estaciones activas, con 2.799.706 pasajeros) para sacar la curva porcentual por hora.
- **Citi Bike:** Procesé **1.887.478 viajes** del mes, descartando los que tenían duración negativa o mayor a 24 horas (bicis mal trabadas o devueltas al día siguiente) para que no ensucien los promedios.

---

## Archivos del repositorio

```text
├── data/processed/mobility_hourly_2024_01.csv   # Tabla final agrupada de 00:00 a 23:00
├── outputs/figuras/                            # Gráficos generados
├── src/
│   ├── extract_transform.py                    # Descarga, limpieza y agrupación por fuente
│   └── integrate_and_plot.py                   # Cruce horario y armado de los gráficos
└── requirements.txt
```
