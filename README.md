# NYC Urban Mobility Analytics

Análisis cuantitativo y financiero de la movilidad urbana en Nueva York utilizando **Python** y **SQL (DuckDB)**.

Este proyecto nació con un objetivo concreto: reemplazar las planillas tradicionales para procesar cientos de millones de viajes reales de transporte público y privado, primero mapeando cómo se mueve la ciudad hora por hora y luego evaluando ex-post el impacto económico, competitivo y modal del **peaje de congestión de Manhattan (*Congestion Pricing*)**, vigente desde el 5 de enero de 2025.

---

## Evolución del Análisis y Hallazgos Clave

### 1. El pulso horario de la ciudad (Línea Base: Enero 2024)
En una primera etapa crucé cerca de **7,6 millones de registros** de tres sistemas de transporte (**Yellow Taxis**, **Subte MTA** y **Citi Bike**) para entender cómo se distribuye la demanda a lo largo del día:

![Movilidad Multimodal en NYC](outputs/figuras/cruce_multimodal_2024_01.png)

* **Subte vs. Taxis a lo largo del día:** El subte presenta un pico abrupto a las **08:00** (concentra el **12,5%** del movimiento diario) impulsado por el ingreso laboral, mientras que los taxis crecen de forma gradual durante la tarde hasta alcanzar su máximo a las **18:00** (**208.733 viajes**). La mayor congestión vehicular ocurre entre las **15:00 y las 17:00**, con viajes promedio de **~17,7 minutos**.
* **Dos perfiles de uso muy marcados en Citi Bike (`member` vs. `casual`):**
  * **Suscriptores anuales (`member` — 89%):** Viajes cortos y regulares (~10,5 min) con picos laborales definidos a las **08:00** (133.037 viajes) y **17:00** (150.829 viajes), funcionando como transporte diario de primera y última milla.
  * **Usuarios ocasionales (`casual` — 11%):** Uso casi nulo por la mañana; la demanda repunta por la tarde (pico a las **15:00** con 17.343 viajes) con recorridos significativamente más largos (~14 a 18,6 min), característicos de turismo y recreación.

![Cruce Subte vs Yellow Taxis](outputs/figuras/cruce_taxi_vs_mta_2024_01.png)

---

### 2. Shock Inicial del Congestion Pricing (Enero 2024 vs. Enero 2025)
Tras la entrada en vigencia del peaje al sur de la calle 60 en Manhattan (*Central Business District* — **$0,75** para Yellow Taxis, **$1,50** para apps como Uber/Lyft y **$9** para autos particulares), aislé los viajes que tocan la zona tarifada (`CBD_Tarifado`) frente al resto de los cinco distritos de NYC (`Resto_NYC`) como grupo de control, incorporando datos climáticos diarios de Manhattan (Open-Meteo) para controlar el efecto del invierno:

![Impacto Financiero y Demanda en Yellow Taxis CBD](outputs/figuras/v2_impacto_financiero_taxi_cbd.png)

* **Yellow Taxis y fluidez en el centro:** Lejos de caer, los viajes en Yellow Taxi dentro del `CBD_Tarifado` crecieron **+16,89%** interanual (de **2,08M** a **2,43M**) y circularon más rápido (**18,70 km/h** vs. 18,36 km/h en 2024), superando la variación del resto de la ciudad (+15,46%). Dado que los registros TLC miden únicamente flotas comerciales reguladas, la mejora de velocidad pese al mayor volumen comercial sugiere menor circulación de autos particulares ($9 de peaje) junto con sustitución competitiva desde apps como Uber/Lyft ($1,50 de peaje frente a $0,75 del taxi).
* **Descomposición de tarifa y recaudación:** El nuevo recargo de $0,75 recaudó **$1,58 millones** durante enero sobre Yellow Taxis en el centro. Sin embargo, el ticket total promedio cayó **-4,04%** (**$26,26** a **$25,20**): la menor demora por congestión redujo el componente tarifario por tiempo detenido ($17,52 a $16,31) y los pasajeros ajustaron levemente la propina respecto a la tarifa base (de **19,31% a 18,61%**).
* **Sustitución modal hacia Subte y Bicicletas controlada por clima:** Aunque enero 2025 fue **3,2 °C más frío** en promedio (-2,0 °C vs. +1,2 °C en 2024, incluyendo una ola polar de **-11,7 °C**), resultó mucho más seco (**-83,9%** de precipitaciones). En ese contexto, el Subte MTA creció **+7,93%** (**+7,36M** de pasajeros en el mes completo) y los suscriptores diarios de Citi Bike (`member`) aumentaron **+14,47%** (**+10,89%** en días secos y templados), confirmando un desplazamiento en los viajes cotidianos; por el contrario, los usuarios recreativos (`casual`) retrocedieron **-2,96%** por el frío extremo.

![Sustitución Modal y Control Climático](outputs/figuras/v2_sustitucion_modal_clima.png)

---

### 3. Consolidación Anual (24 Meses: 2024 vs. 2025 — 731 Días)
Para validar que los efectos observados en enero no respondieran únicamente a factores estacionales o tendencias generales de crecimiento de la ciudad, escalé el pipeline a los **24 meses completos (2024 vs. 2025)** incorporando la flota completa de aplicaciones de transporte (**High Volume FHV — Uber/Lyft**, **569,7 millones** de viajes comerciales acumulados) y los **731 días** continuos de Subte MTA, Citi Bike y clima histórico:

* **Competencia intra-modal (Yellow Taxis vs. Uber/Lyft):** A lo largo de todo 2025, la brecha tarifaria ($0,75 vs. $1,50) consolidó una ganancia de **+3,30 puntos porcentuales de cuota de mercado** para Yellow Taxis dentro del `CBD_Tarifado` (pasando de **26,32% a 29,61%**). Mientras los viajes en aplicaciones (Uber/Lyft) cayeron **-3,77%** en el centro (**-3,12M** de viajes) pero crecieron **+4,63%** en el `Resto_NYC`, los Yellow Taxis mantuvieron su expansión en la zona tarifada.
* **Recaudación anual del peaje:** Durante todo 2025, el recargo específico (`cbd_congestion_fee`) generó **$148,99 millones** acumulados entre Yellow Taxis y aplicaciones de transporte (concentrado en un ~98,6% en viajes con origen o destino dentro del CBD, verificado frente a $0,00 en 2024).
* **Próximas líneas de expansión:**
  * **Validación de tráfico general y mapeo espacial:** Incorporar conteos vehiculares horarios de puentes y túneles de acceso a Manhattan (NYC DOT / MTA Bridges and Tunnels) para medir directamente el flujo total de automóviles (incluidos vehículos particulares) y generar un mapa coroplético de las 263 Taxi Zones delimitando el `CBD_Tarifado`.
  * **Simulador Web Macroscópico (HTML + JavaScript):** Utilizar esta base empírica (curvas horarias de demanda, tiempos de viaje bajo congestión, elasticidades tarifarias y sensibilidad climática) para calibrar un simulador interactivo en navegador que permita testear escenarios de tráfico y peajes.

---

## Metodología y Limpieza de Datos

* **Yellow Taxis y Apps FHVHV (NYC TLC):** Consulta directa de archivos Parquet mensuales mediante DuckDB sin almacenar datasets de varios gigabytes en el repositorio. Se filtran distancias inválidas (`<= 0` o `>= 100` millas) y marcas temporales inconsistentes. Se conserva el 100% de los viajes físicamente válidos para no sesgar los conteos horarios ni espaciales, calculando promedios monetarios sobre viajes con tarifa positiva (`fare_amount > 0`) y separando explícitamente el recargo histórico (`congestion_surcharge`, $2,50) del nuevo peaje (`cbd_congestion_fee`, $0,75 / $1,50).
* **Subte (MTA Subway):** Consulta directa a la API Socrata de NY Open Data (`wujg-7c2s.json`) mediante agregaciones horarias y diarias (`$group`) para capturar el 100% del flujo mensual sin truncamiento.
* **Citi Bike y Clima:** Descarga en directorio temporal de los archivos ZIP mensuales desde AWS S3, descartando duraciones negativas o mayores a 24 horas (`> 86.400 s`), cruzados por fecha con temperatura media/mínima y precipitaciones diarias de Manhattan desde la API histórica de Open-Meteo.

---

## Estructura del Repositorio

    ├── data/processed/
    │   ├── mobility_hourly_2024_01.csv               # Base horaria multimodal Ene 2024 (v1.0)
    │   ├── taxi_cbd_comparison_2024_vs_2025.csv      # Comparativa financiera Yellow Taxis Ene 2024 vs 2025 (v2.0)
    │   ├── multimodal_weather_2024_vs_2025.csv       # Cruce diario Subte + Citi Bike + Clima Ene 2024 vs 2025 (v2.0)
    │   ├── january_apps_vs_taxi_2024_vs_2025.csv     # Comparativa Yellow Taxis vs Uber/Lyft Ene 2024 vs 2025
    │   ├── taxi_daily_cbd_2024_2025.csv              # Serie diaria Yellow Taxis CBD vs Resto NYC (731 días)
    │   ├── annual_taxi_vs_apps_2024_2025.csv         # Consolidado anual Taxis vs Uber/Lyft (24 meses)
    │   └── annual_multimodal_weather_2024_2025.csv   # Consolidado diario Subte + Citi Bike + Clima (731 días)
    ├── outputs/figuras/
    │   ├── cruce_multimodal_2024_01.png              # Visualización v1.0
    │   ├── cruce_taxi_vs_mta_2024_01.png             # Visualización v1.0
    │   ├── v2_impacto_financiero_taxi_cbd.png        # Visualización v2.0 (Taxis CBD y Ticket)
    │   └── v2_sustitucion_modal_clima.png            # Visualización v2.0 (Subte, Bici y Clima)
    ├── src/
    │   ├── extract_transform.py                      # Extracción y limpieza por fuente (v1.0)
    │   ├── integrate_and_plot.py                     # Cruce horario y gráficos (v1.0)
    │   ├── congestion_pricing_taxi.py                # Análisis TLC CBD vs Resto NYC (v2.0)
    │   ├── congestion_pricing_multimodal_weather.py  # Análisis MTA + Citi Bike + Open-Meteo (v2.0)
    │   ├── plot_congestion_pricing_v2.py             # Gráficos ejecutivos (v2.0)
    │   ├── january_apps_vs_taxi_cbd.py               # Comparativa enero Taxis vs Apps FHVHV
    │   ├── annual_taxi_integration.py                # Integración diaria anual Yellow Taxis (24 meses)
    │   ├── annual_taxi_vs_apps_cbd.py                # Integración anual Taxis vs Uber/Lyft (24 meses)
    │   └── annual_multimodal_weather.py              # Integración diaria anual Subte + Bici + Clima (731 días)
    └── requirements.txt

Para instalar dependencias y ejecutar el pipeline base:

    pip install -r requirements.txt
    python src/integrate_and_plot.py --year 2024 --month 1