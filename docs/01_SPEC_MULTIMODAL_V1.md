# Especificación Técnica — NYC Urban Mobility Analytics (v1.0: Radiografía Multimodal Enero 2024)

## 1. Contexto y Objetivo del Proyecto
- **Propósito:** Caso de estudio cuantitativo y operativo sobre movilidad urbana en Nueva York (línea base Enero 2024), diseñado como proyecto modular y parametrizable (`YEAR`, `MONTH`) para escalar en una v2.0 hacia el análisis financiero/tarifario del *Congestion Pricing* (Enero 2024 vs. Enero 2025).
- **Regla de Alcance:** Cerrar primero esta **v1.0 funcional y publicable** con datos operacionales de enero 2024 antes de incorporar comparativas interanuales, encuestas (Citywide Mobility Survey) o simulaciones.
- **Stack Tecnológico:** Python, DuckDB (SQL), Pandas, Requests, Matplotlib y Seaborn.

## 2. Arquitectura Actual Validada (NO modificar endpoints ni métodos)
1. **NYC TLC Yellow Taxis (`get_taxi_hourly`):**
   - Fuente: `https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_{YEAR}-{MONTH:02d}.parquet` leída directamente con DuckDB.
   - Calidad validada (Enero 2024): 2.964.624 viajes, 0 nulos en timestamps, distancia y ubicaciones. Se conserva el 100% de registros (el 4,73% de nulos corresponde solo a recargos/pasajeros).
2. **MTA Subway Ridership (`get_mta_hourly`):**
   - Fuente: API Socrata `https://data.ny.gov/resource/wujg-7c2s.json` consultada con `requests.get()` filtrando el mes por `$where` y procesada en memoria con DuckDB (evitando los CSV históricos de +2,5 GB).
3. **Salida Actual:** `data/processed/mobility_hourly_2024_01.csv` y gráfico `outputs/figuras/cruce_taxi_vs_mta_2024_01.png`.

## 3. Tareas para Completar la v1.0 (Integración Citi Bike)

### Paso 1: Extracción y Transformación de Citi Bike (`src/extract_transform.py`)
Agregar la función parametrizada `get_citibike_hourly(year: int, month: int) -> pd.DataFrame`:
- **Endpoint oficial AWS S3:** `https://s3.amazonaws.com/tripdata/{year}{month:02d}-citibike-tripdata.csv.zip`
- **Procesamiento:** Descargar/leer el archivo `.zip` (teniendo en cuenta que puede contener uno o varios CSV internos del mes) y procesarlo eficientemente con DuckDB / Pandas.
- **Métricas a agrupar por `hora_del_dia` (0 a 23) extraída de `started_at`:**
  - `viajes_bici_member`: cantidad de viajes donde `member_casual == 'member'` (proxy de residentes / commuters).
  - `viajes_bici_casual`: cantidad de viajes donde `member_casual == 'casual'` (proxy de turistas / visitantes).
  - `viajes_bici_total`: total de viajes en bicicleta en esa hora.
  - `duracion_bici_member_min`: duración promedio en minutos (`ended_at - started_at`) para usuarios `member`.
  - `duracion_bici_casual_min`: duración promedio en minutos para usuarios `casual`.
  *(Nota: filtrar valores atípicos extremos de duración negativa o mayores a 24 horas si los hubiera, documentándolo).*

### Paso 2: Integración y Visualización Multimodal (`src/integrate_and_plot.py`)
- Unificar `df_taxi`, `df_mta` y `df_citibike` mediante `LEFT JOIN` por `hora_del_dia` (0 a 23).
- Actualizar el dataset consolidado en `data/processed/mobility_hourly_2024_01.csv`.
- Generar un gráfico de calidad portfolio en `outputs/figuras/cruce_multimodal_2024_01.png` con **dos paneles (subplots)**:
  - **Panel Superior:** Pulso horario normalizado o en ejes comparables de los **3 modos de transporte** (Subte MTA vs. Taxis TLC vs. Citi Bike) a lo largo de las 24 horas.
  - **Panel Inferior:** Contraste horario de Citi Bike entre **Residentes/Commuters (`member`)** y **Turistas/Visitantes (`casual`)**, evidenciando los picos laborales (8 AM / 6 PM) frente al uso recreativo vespertino.

### Paso 3: Documentación y Ejecución (`README.md`)
- Actualizar el `README.md` reflejando la arquitectura completa de 3 fuentes, la metodología de limpieza/filtrado y los hallazgos clave de la línea base Enero 2024 (incluyendo la segmentación de usuarios en Citi Bike).
- Ejecutar el pipeline completo en la terminal para verificar que `mobility_hourly_2024_01.csv` y `cruce_multimodal_2024_01.png` se generan sin errores.
