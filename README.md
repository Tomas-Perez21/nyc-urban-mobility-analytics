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
├── data/processed/
│   ├── mobility_hourly_2024_01.csv               # v1.0: tabla horaria integrada (00:00 a 23:00)
│   ├── taxi_cbd_comparison_2024_vs_2025.csv      # v2.0: comparativa Yellow Taxis CBD vs Resto_NYC
│   └── multimodal_weather_2024_vs_2025.csv       # v2.0: serie diaria clima + Citi Bike + Subte MTA
├── outputs/figuras/                              # Gráficos generados (v1.0 y v2.0)
├── src/
│   ├── extract_transform.py                      # v1.0: descarga, limpieza y agrupación por fuente
│   ├── integrate_and_plot.py                     # v1.0: cruce horario y armado de gráficos
│   ├── congestion_pricing_taxi.py                # v2.0: impacto financiero y operativo en Yellow Taxis
│   ├── congestion_pricing_multimodal_weather.py  # v2.0: Subte MTA, Citi Bike y clima (Open-Meteo)
│   └── plot_congestion_pricing_v2.py             # v2.0: visualizaciones ejecutivas
└── requirements.txt
```

---

## v2.0 — Evaluación Financiera y Modal del Congestion Pricing (Ene 2024 vs. Ene 2025)

En esta segunda etapa evalué el impacto del nuevo peaje de congestión en Manhattan (**$0,75 por viaje** en Yellow Taxis al sur de la calle 60, vigente desde el **5 de enero de 2025**). Para aislar el efecto de la medida, separé los viajes que tocan la zona tarifada (`CBD_Tarifado`) frente a un grupo de control (`Resto_NYC`) e incorporé el clima diario histórico de Manhattan (Open-Meteo) para controlar el efecto del invierno sobre el uso de la bicicleta.

![Impacto Financiero y Demanda en Yellow Taxis CBD](outputs/figuras/v2_impacto_financiero_taxi_cbd.png)

### Resultados clave

- **Yellow Taxis y congestión:** Los viajes dentro del `CBD_Tarifado` crecieron **+16,89%** interanual (de **2,08M** a **2,43M**) y circularon más rápido (**18,70 km/h** vs. 18,36 km/h en enero 2024). Con rigor metodológico, esta mejora en fluidez responde tanto a la caída del tránsito particular (que paga $9 de peaje) como a una **posible sustitución competitiva** desde apps como Uber/Lyft, que enfrentan el doble de recargo ($1,50 por viaje) — hipótesis abierta para validar en futuras iteraciones con los datos `fhvhv`.
- **Descomposición del ticket y recaudación:** El nuevo peaje de $0,75 recaudó **$1,58 millones** durante enero sobre Yellow Taxis en el CBD. Sin embargo, el ticket total promedio bajó **-4,04%** (**$26,26** a **$25,20**): al haber menos demoras por congestión bajó la tarifa base por tiempo detenido ($17,52 a $16,31) y los pasajeros ajustaron levemente la propina respecto a la tarifa base (de **19,31% a 18,61%**).
- **Sustitución hacia Subte y Citi Bike ajustada por clima:** Aunque enero 2025 fue **3,2 °C más frío** en promedio (-2,0 °C vs. +1,2 °C en 2024, incluyendo una ola polar de **-11,7 °C**), resultó mucho más seco (**-83,9%** de precipitaciones). En ese contexto, el Subte MTA creció **+7,93%** (**+7,36M** de pasajeros en el mes completo) y los suscriptores diarios de Citi Bike (`member`) subieron **+14,47%** (**+10,89%** en días secos y templados), confirmando el traspaso de viajes cotidianos; en contraste, los usuarios ocasionales (`casual`) cayeron **-2,96%** por el frío extremo.

![Sustitución Modal y Control Climático](outputs/figuras/v2_sustitucion_modal_clima.png)
