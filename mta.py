import duckdb
import pandas as pd
import requests

print("Procesando curva horaria de la MTA (Enero 2024)...")

# 1. URL base de la API
url_base = "https://data.ny.gov/resource/wujg-7c2s.json"

# 2. Parámetros limpios sin problemas de comillas en SQL
params = {
    "$where": "transit_timestamp >= '2024-01-01T00:00:00' AND transit_timestamp <= '2024-01-31T23:59:59'",
    "$limit": 100000
}

response = requests.get(url_base, params=params)

if response.status_code == 200:
    # Cargar JSON a un DataFrame de Pandas
    df_raw = pd.DataFrame(response.json())
    
    # 3. Consultar y agrupar con DuckDB sobre el DataFrame
    query = """
    SELECT 
        EXTRACT(HOUR FROM CAST(transit_timestamp AS TIMESTAMP)) AS hora_del_dia,
        SUM(CAST(ridership AS DOUBLE)) AS total_pasajeros_subte,
        COUNT(DISTINCT station_complex) AS estaciones_activas
    FROM df_raw
    GROUP BY hora_del_dia
    ORDER BY hora_del_dia;
    """
    
    df_mta_por_hora = duckdb.query(query).df()

    print("\n=== RESUMEN MTA SUBWAY POR HORA (ENERO 2024) ===")
    print(df_mta_por_hora)
else:
    print(f"Error {response.status_code}: {response.text}")