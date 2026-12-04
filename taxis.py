import duckdb
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

url = "https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-01.parquet"

# Consulta SQL en DuckDB con conversión a kilómetros y minutos
query = """
SELECT 
    EXTRACT(HOUR FROM tpep_pickup_datetime) AS hora_del_dia,
    COUNT(*) AS total_viajes,
    ROUND(AVG(trip_distance * 1.60934), 2) AS distancia_promedio_km,
    ROUND(AVG(EPOCH(tpep_dropoff_datetime - tpep_pickup_datetime) / 60), 2) AS duracion_promedio_min
FROM 'https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-01.parquet'
WHERE trip_distance > 0 AND trip_distance < 100
  AND tpep_dropoff_datetime > tpep_pickup_datetime
GROUP BY hora_del_dia
ORDER BY hora_del_dia;
"""

df_por_hora = duckdb.query(query).df()

# Graficar
sns.set_theme(style="whitegrid")
fig, ax1 = plt.subplots(figsize=(11, 5))

color = 'tab:blue'
ax1.set_xlabel('Hora del Día (00:00 - 23:00)', fontsize=11, fontweight='bold')
ax1.set_ylabel('Total de Viajes', color=color, fontsize=11, fontweight='bold')
ax1.bar(df_por_hora['hora_del_dia'], df_por_hora['total_viajes'], color=color, alpha=0.6)
ax1.set_xticks(range(0, 24))

ax2 = ax1.twinx()  
color = 'tab:red'
ax2.set_ylabel('Duración Promedio (Minutos)', color=color, fontsize=11, fontweight='bold')
ax2.plot(df_por_hora['hora_del_dia'], df_por_hora['duracion_promedio_min'], color=color, marker='o', linewidth=2)

plt.title('Movilidad y Congestión por Hora - NYC TLC Yellow Taxi (Enero 2024)', fontsize=13, fontweight='bold')
fig.tight_layout()
plt.show()