# %% [markdown]
# # Carga y Muestra de Datos NYC TLC (Enero 2024)

# %%
import pandas as pd
import duckdb

pd.set_option('display.max_columns', None)

url = "https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-01.parquet"
df_sample = duckdb.query(f"SELECT * FROM '{url}' LIMIT 10").df()

# En un cuaderno o celda interactiva, poner la variable al final renderiza la tabla bonita
df_sample
# %%
