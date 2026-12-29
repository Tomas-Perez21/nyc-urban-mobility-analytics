# Impacto del *Congestion Pricing* en Nueva York (2024 vs. 2025)

https://tomas-perez21.github.io/nyc-urban-mobility-analytics/web/

Análisis descriptivo y econométrico de la movilidad en Manhattan al sur de la calle 60 (Central Business District, CBD) antes y después de la entrada en vigor del peaje de congestión (5 de enero de 2025), utilizando registros públicos de NYC TLC, MTA, Citi Bike y Open-Meteo.

**Hallazgo principal:** Durante 2025, la flota comercial regulada (taxis + apps) dentro del CBD prácticamente no cambió en volumen total (+0,74% YoY), pero sí hubo una **recomposición interna** a favor de los Yellow Taxis (+13,37% YoY, +3,30 pp de cuota) frente a Uber/Lyft (-3,77% YoY), consistente con el recargo diferencial ($0,75 para taxis vs. $1,50 para apps). Los datos disponibles **no permiten confirmar** una caída de autos particulares ni un desplazamiento modal específico hacia subte o colectivos.

---

## 1. Datos y Alcance

* **NYC TLC (Yellow Taxis y Apps FHVHV — Uber/Lyft):** Serie anual completa (2024-01 a 2025-12), agregada en DuckDB directamente desde los archivos Parquet oficiales. Filtro espacial: `CBD_Tarifado` (Manhattan al sur de la calle 60) vs. `Resto_NYC`. Filtros de limpieza: distancia entre 0 y 100 millas, duración positiva menor a 3 horas.
* **MTA Subway y Bus:** Volumen horario/diario 2024–2025 consumido vía API Socrata (`wujg-7c2s` / `5wq4-mkjj`).
* **Citi Bike:** Viajes diarios 2024–2025 separados por perfil (`member` vs. `casual`).
* **Open-Meteo:** Variables climáticas diarias de Manhattan (temperatura media/mínima, precipitación y nieve).
* **Nota de escalas:** El dataset procesado de flota comercial anual consolida ~569,7 millones de viajes (2024–2025). Los archivos en `data/processed/` son agregados diarios/mensuales.

---

## 2. Resultados Descriptivos Anuales (Flota Comercial TLC: 2024 vs. 2025)

| Modo y Segmento | Viajes 2024 | Viajes 2025 | Var. YoY | Cuota CBD (2024 → 2025) | Tarifa Base Prom. | Ticket Total Prom. | Recaudación Peaje CBD 2025 |
| :--- | ---: | ---: | ---: | :---: | :---: | :---: | ---: |
| **Apps (Uber/Lyft) — CBD** | 82.814.175 | 79.691.645 | **-3,77%** | 73,68% → 70,39% (-3,30 pp) | $32,93 → $35,46 (+7,68%) | $43,10 → $47,34 (+9,85%) | $117.100.953 |
| **Apps (Uber/Lyft) — Resto NYC** | 156.585.293 | 163.828.993 | **+4,63%** | — | $22,61 → $22,74 (+0,59%) | $27,24 → $27,25 (+0,03%) | $7.035.117 |
| **Yellow Taxi — CBD** | 29.576.724 | 33.530.495 | **+13,37%** | 26,32% → 29,61% (+3,30 pp) | $18,70 → $17,76 (-5,03%) | $27,37 → $26,71 (-2,42%) | $23.910.036 |
| **Yellow Taxi — Resto NYC** | 10.788.046 | 13.238.399 | **+22,71%** | — | $20,42 → $19,96 (-2,25%) | $28,89 → $27,49 (-4,85%) | $945.512 |

* **Volumen comercial total en el CBD:** 112,39M (2024) → 113,22M (2025), equivalente a **+0,74% YoY**.
* **Recaudación total del peaje CBD en 2025 (taxis + apps):** **$148,99M** en toda la ciudad ($124,14M de apps y $24,86M de taxis).
* **Nota de calidad de datos financieros:** En fines de semana y feriados puntuales de 2025 existen lotes de Yellow Taxis imputados con `fare_amount = 0`. Los promedios monetarios deben leerse filtrando `fare_amount > 0` para evitar caídas artificiales en la tarifa base.

### Por qué difieren las cifras de enero vs. el año completo
* En el corte parcial de **enero**, los Yellow Taxis en el CBD crecieron +16,89% YoY (vs. +15,46% en Resto NYC). En el **acumulado anual**, el crecimiento fue +13,37% en el CBD frente a +22,71% en Resto NYC. La diferencia responde a que enero es un mes de arranque sin controles estacionales, mientras que en el resto del año los viajes de taxi fuera del CBD crecieron a un ritmo relativo mayor.
* La ganancia de cuota anual descriptiva de los taxis en el CBD (**+3,30 pp**) difiere de la estimación DiD mensual porque esta última descuenta la tendencia común observada en Resto NYC (+1,03 pp).

![Competencia Modal y Recaudación TLC 2024–2025](outputs/figuras/v25_competencia_y_recaudacion_tlc_2024_2025.png)

---

## 3. Modelo de Diferencias en Diferencias (DiD) y Robustez

Se estimó un modelo DiD diario para Yellow Taxis (`2024-01-01` a `2025-12-31`, 1.462 observaciones = 731 días × 2 zonas), tomando `ln(viajes)` como variable dependiente y controlando por día de la semana, mes y variables climáticas (`temp_media_c`, `precipitacion_mm`, `nieve_cm`), usando errores estándar **Newey-West (`HAC`, `lag=7`)** para corregir autocorrelación temporal:

| Especificación | N | β (`cbd_x_post`) | SE | t-stat | p-value | Efecto % |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Completo (con Mar 2024) — `HC1` | 1.462 | -0,1909 | 0,0133 | -14,36 | 9,50e-47 | -17,38% |
| **Completo (con Mar 2024) — `HAC` (NW `lag=7`)** | **1.462** | **-0,1909** | **0,0243** | **-7,84** | **4,49e-15** | **-17,38%** |
| Sin Mar 2024 — `HC1` | 1.400 | -0,1843 | 0,0138 | -13,38 | 7,87e-41 | -16,83% |
| **Sin Mar 2024 — `HAC` (NW `lag=7`)** | **1.400** | **-0,1843** | **0,0254** | **-7,25** | **4,25e-13** | **-16,83%** |

### Limitaciones metodológicas
1. **Pre-tendencias no paralelas en 2024:** El test de *pre-trends* sobre 2024 rechaza tendencias paralelas ($F = 2,66, p = 0,0024$), con divergencia concentrada en marzo (`coef = +0,0737, p = 0,0207`). Al excluir marzo como chequeo de robustez, el coeficiente apenas varía (`-17,38%` → `-16,83%`).
2. **Unidad tratada única:** El diseño cuenta con una sola unidad tratada (el CBD) frente a un único agregado de control (`Resto_NYC`), por lo que la inferencia debe interpretarse como evidencia descriptivo-cuantitativa y no como un efecto causal definitivo.
3. **Ausencia de elasticidades tarifarias:** Con un único cambio de tarifa y sin variación cruzada de precios, este estudio no estima elasticidades precio-demanda.
```[cite: 2]

![Event Study Pre-Trends 2024 (IC 95%, HAC)](outputs/figuras/v3_pretrends_2024.png)
---
## 4. Otros Modos de Transporte (Solo Descriptivo)

* **MTA Bus (2024 vs. 2025, año completo):** El volumen total de la ciudad creció **+7,33% YoY** (382,60M → 410,65M) y **Manhattan creció +7,19% YoY** (80,37M → 86,15M), manteniendo estable su participación en **21,0%**. No se observa un crecimiento diferencial en Manhattan atribuible al peaje.
* **Subte (MTA) y Citi Bike:** Los aumentos observados carecen de grupo de control comparable y están afectados por tendencias generales de recuperación y clima. No constituyen evidencia causal de sustitución modal.
* **Tráfico vehicular general (Puentes y Túneles MTA B&T):** El agregado público mezcla cruces fuera del CBD, excluye túneles de Port Authority (Holland y Lincoln) y solo cubre hasta el 12/04/2025 (103 días en 2024 bisiesto vs. 102 días en 2025). **No permite inferir una caída de autos particulares** distinguible del ruido de calendario.
* **Velocidad comercial:** La variación en velocidad promedio de Yellow Taxis en el CBD (+0,81% anual, 17,82 → 17,96 km/h) es demasiado pequeña y carece de intervalos de confianza para inferir menor congestión general.

![MTA Bus Hourly Ridership 2024 vs. 2025](outputs/figuras/v3_mta_bus_hourly.png)
![MTA Bridges & Tunnels — Cociente 2025/2024 normalizado por día](outputs/figuras/v3_bridges_tunnels_hourly.png)

---

## 5. Resultados Econométricos Complementarios (`data/processed/did_model_results_2024_2025.csv`)

| Modelo | Estimador clave | Valor | p-value | Notas |
| :--- | :--- | ---: | ---: | :--- |
| **DiD diario Yellow Taxis** | `cbd_x_post` | `-0,1909` | `< 0,0001` | `R² = 0,9795` |
| **Pre-trends 2024 (abr–dic)** | Coefs. mensuales | No significativos | `> 0,19` | Divergencia concentrada en mar 2024 |
| **DDD mensual Apps (FHVHV)** | `cbd:post` | `-0,0837` | `0,0022` | Contracción relativa en el CBD |
| **DiD cuota Yellow Taxi** | Efecto en cuota | `+2,28 p.p.` | `< 0,0001` | IC 95%: `+1,48` a `+3,09 p.p.` |

### Limitaciones explícitas de los datos
* **MTA Bridges & Tunnels (`qzve-kjga`):** solo cubre hasta **`2025-04-12`**, mezcla cruces fuera del CBD y **no incluye los túneles Holland ni Lincoln** (Port Authority). No se proyecta mayo–diciembre con factores de Q1.
* **Colectivos MTA:** el crecimiento en Manhattan (`+7,19%`) es prácticamente idéntico al del resto de la ciudad (`+7,33%`), por lo que no es exclusivo del CBD.

---

## 6. Simulador Web Interactivo (v3.0)

Disponible en `https://tomas-perez21.github.io/nyc-urban-mobility-analytics/web/`:
* **Mapa dark mode** sobre OpenStreetMap con límites de cámara centrados en el CBD y los 8 accesos principales.
* **Rutas reales dirigidas (`oneway`)** extraídas de Overpass API (`web/data/cbd_road_graph.json`) para todos los modos (autos, yellow taxis, apps, colectivos y Citi Bike).
* **Control temporal completo** (hora `00:00`–`23:59`, mes `Ene–Dic`, año `2024` vs. `2025` y velocidad acoplada visualmente).
* **Panel de KPIs en vivo, clima y recaudación TLC** (`$0` en 2024; `$148,99M` anuales acumulados en 2025, con *bottom sheet* responsive en móvil).

---

## 7. Reproducibilidad

Orden de ejecución de los scripts principales en `src/`:
1. `python src/annual_taxi_vs_apps_cbd.py` — Genera `data/processed/annual_taxi_vs_apps_2024_2025.csv`.
2. `python src/annual_multimodal_weather.py` — Extrae Subte MTA, Citi Bike y Open-Meteo (2024–2025).
3. `python src/annual_taxi_integration.py` — Integra la serie diaria de 731 días de Yellow Taxis.
```[cite: 1, 2, 3]

---
