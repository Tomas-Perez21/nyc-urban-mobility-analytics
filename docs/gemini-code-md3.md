# Especificación: Ajuste de Denominador Financiero (`fare_amount > 0`) — Serie Diaria 2024–2025

## 1. Problema Detectado
En el análisis de los 731 días (1 de enero de 2024 al 31 de diciembre de 2025), ciertos sábados y feriados de 2025 presentan caídas abruptas y artificiales en `fare_prom_cbd_usd` y `ticket_prom_cbd_usd` (ej. `2025-05-24` con `$13,28` o `2025-08-23` con `$12,48` frente a `~$17` habitual). Esto ocurre porque lotes de viajes sin desglose financiero vienen imputados con `fare_amount = 0`.

## 2. Regla de Separación de Denominadores (DuckDB)
Modificar el script de generación de la serie diaria (`src/daily_cbd_series_2024_2025.py`) manteniendo intactos los conteos operativos y limpiando únicamente las métricas monetarias:

1. **Métricas Operativas y Peaje (100% de viajes físicamente válidos):**
   - Mantener el filtro base `trip_distance > 0 AND trip_distance < 100` y `tpep_dropoff_datetime > tpep_pickup_datetime` sobre todas las filas para:
     * `viajes_totales` y `viajes_cbd`
     * `duracion_prom_cbd_min` y `velocidad_prom_cbd_kmh`
     * `cbd_fee_recaudado_cbd_usd` y `cbd_fee_recaudado_total_usd`

2. **Métricas Financieras Limpias (`fare_amount > 0`):**
   - Calcular `fare_prom_cbd_usd`, `tip_prom_cbd_usd` y `ticket_prom_cbd_usd` promediando **únicamente sobre los viajes del CBD donde `fare_amount > 0`** (usando `AVG(...) FILTER (WHERE ... AND fare_amount > 0)` en DuckDB).
   - Recalcular `tip_pct_fare_cbd` como:
     `(SUM(tip_amount) FILTER (WHERE ... AND fare_amount > 0) / SUM(fare_amount) FILTER (WHERE ... AND fare_amount > 0)) * 100`
   - Incorporar la columna de auditoría `pct_viajes_cbd_sin_tarifa` midiendo el porcentaje diario de viajes en el CBD con `COALESCE(fare_amount, 0) <= 0`.

## 3. Verificación Requerida al Ejecutar
1. Regenerar el CSV diario actualizado en `data/processed/`.
2. Imprimir en consola los registros actualizados de las fechas afectadas (`2025-05-24`, `2025-08-23`, `2025-10-25`, `2025-11-01`, `2025-11-15` y `2025-11-27`) para confirmar que los promedios financieros quedaron consistentes y que `pct_viajes_cbd_sin_tarifa` captura el porcentaje de lotes en cero.