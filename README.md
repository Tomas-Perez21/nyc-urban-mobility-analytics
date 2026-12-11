# NYC Urban Mobility Analytics

Análisis cuantitativo y financiero sobre la movilidad urbana en Nueva York utilizando **Python** y **SQL (DuckDB)**.

El proyecto nació con una idea simple: salir de las planillas tradicionales para procesar millones de viajes reales de transporte público y privado, entendiendo primero cómo se mueve la ciudad hora por hora y evaluando después el impacto económico y operativo del **peaje de congestión de Manhattan (*Congestion Pricing*)**, vigente desde el 5 de enero de 2025.

---

## Evolución del Análisis y Hallazgos

### 1. El pulso horario de la ciudad (Línea Base: Enero 2024)
En una primera etapa crucé casi **7,6 millones de registros** de tres sistemas (**Yellow Taxis**, **Subte MTA** y **Citi Bike**) para entender cómo se reparte la demanda a lo largo del día:

![Movilidad Multimodal en NYC](outputs/figuras/cruce_multimodal_2024_01.png)

* **Subte vs. Taxis a lo largo del día:** El subte tiene un pico muy marcado a las **08:00** (concentra el **12,5%** del movimiento diario) por la entrada laboral, mientras que los taxis crecen toda la tarde hasta su máximo a las **18:00** (**208.733 viajes**). La peor congestión vehicular se da entre las **15:00 y las 17:00**, con viajes promedio de **~17,7 minutos**.
* **Dos usos muy distintos en Citi Bike (`member` vs. `casual`):**
  * **Suscriptores anuales (`member` — 89%):** Viajes cortos y parejos (~10,5 min) con picos exactos a las **08:00** (133.037 viajes) y **17:00** (150.829 viajes), funcionando como transporte cotidiano para ir y volver del trabajo.
  * **Usuarios ocasionales (`casual` — 11%):** Casi no la usan temprano; levanta recién por la tarde (pico a las **15:00** con 17.343 viajes) con recorridos más largos (~14 a 18,6 min), típicos de turismo o paseos.

![Cruce Subte vs Yellow Taxis](outputs/figuras/cruce_taxi_vs_mta_2024_01.png)

---

### 2. Impacto del *Congestion Pricing* (Enero 2024 vs. Enero 2025)
Con la entrada en vigencia del peaje en Manhattan al sur de la calle 60 (*Central Business District* — **$0,75** para Yellow Taxis, **$1,50** para apps como Uber/Lyft y **$9** para autos particulares), separé los viajes que tocan la zona tarifada (`CBD_Tarifado`) contra el resto de los cinco distritos de NYC (`Resto_NYC`) como grupo de control, sumando el clima histórico diario de Manhattan (Open-Meteo) para aislar el efecto del invierno:

![Impacto Financiero y Demanda en Yellow Taxis CBD](outputs/figuras/v2_impacto_financiero_taxi_cbd.png)

* **Yellow Taxis y fluidez en el centro:** Lejos de caer, los viajes en taxi dentro del `CBD_Tarifado` crecieron **+16,89%** interanual (de **2,08M** a **2,43M**) y circularon más rápido (**18,70 km/h** vs. 18,36 km/h en 2024), superando incluso al resto de la ciudad (+15,46%). Dado que los registros de TLC miden flotas comerciales reguladas, esta mejora en fluidez —pese al aumento del volumen comercial— sugiere una menor circulación de autos particulares (alcanzados por el peaje de $9) sumada a una sustitución competitiva desde apps como Uber/Lyft, penalizadas con el doble de recargo ($1,50 vs. $0,75).
* **Descomposición del ticket y recaudación:** El peaje de $0,75 recaudó **$1,58 millones** durante enero sobre Yellow Taxis dentro del CBD. Sin embargo, el ticket total promedio bajó **-4,04%** (**$26,26** a **$25,20**): al haber menos demoras por congestión bajó la tarifa base por tiempo detenido ($17,52 a $16,31) y los pasajeros ajustaron levemente la propina respecto a la tarifa base (de **19,31% a 18,61%**).
* **Sustitución hacia Subte y Citi Bike ajustada por clima:** Aunque enero 2025 fue **3,2 °C más frío** en promedio (-2,0 °C vs. +1,2 °C en 2024, con una ola polar de **-11,7 °C**), resultó mucho más seco (**-83,9%** de precipitaciones). En ese contexto, el Subte MTA creció **+7,93%** (**+7,36M** de pasajeros en el mes completo) y los suscriptores diarios de Citi Bike (`member`) subieron **+14,47%** (**+10,89%** en días secos y templados), confirmando el traspaso de viajes cotidianos; en contraste, los usuarios ocasionales (`casual`) cayeron **-2,96%** por el frío extremo.

![Sustitución Modal y Control Climático](outputs/figuras/v2_sustitucion_modal_clima.png)

---

### 3. Escalado Anual (2024–2025) y Próximos Pasos
Actualmente el pipeline se encuentra en fase de consolidación a escala de **24 meses completos (2024 vs. 2025 — 731 días)** incorporando también la flota completa de aplicaciones (**High Volume FHV — Uber/Lyft**) para medir la estacionalidad a lo largo de todo el año y validar la competencia intra-modal.

Como líneas de trabajo futuras:
* **Validación de flujo vehicular general y mapas:** Sumar conteos horarios de tráfico en puentes y túneles de acceso a Manhattan (NYC DOT / MTA Bridges and Tunnels) para medir directamente el parque automotor total (incluidos autos particulares) y generar un mapa coroplético de las 263 Taxi Zones delimitando visualmente el `CBD_Tarifado`.
* **Simulador web macroscópico (HTML + JavaScript):** Utilizar toda esta base empírica (curvas horarias, tiempos de viaje en congestión, elasticidades frente a peajes y sensibilidad al clima) para calibrar un simulador interactivo que permita probar escenarios de tránsito y tarifas directamente en