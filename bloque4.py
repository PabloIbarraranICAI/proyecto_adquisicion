"""
BLOQUE 4 - Apartado 7: dashboard interactivo de los estadios del Mundial 2026 (Streamlit + Plotly)

Muestra un mapa de Norteamérica con cada estadio como una burbuja en su localización:
    - tamaño de la burbuja = número de partidos jugados en el estadio
    - color de la burbuja  = goles marcados en el estadio
Incluye un selector de ronda (Fase de Grupos, 16avos, ...).

Uso:
    streamlit run bloque4.py

Las coordenadas se leen de estadios.csv, generado por geocodificar_estadios.py (apartado 6).
Si no existe, se generan en ese momento llamando a la API de OpenStreetMap.
Los partidos se leen del Excel generado en el Bloque 1 (partidosWC26.xlsx).
"""

import os

import pandas as pd
import plotly.express as px
import streamlit as st

import geocodificar_estadios as geo


st.set_page_config(page_title="Estadios del Mundial de 2026", layout="wide")
st.title("🏟️ Estadios del Mundial de 2026")

ESTADIOS_PATH = "estadios.csv"
# Buscamos primero la salida del script del Bloque 1 y, si no existe, la copia de la raíz del repositorio
RUTAS_PARTIDOS = ["datasets_limpios/partidosWC26.xlsx", "partidosWC26.xlsx"]

ORDEN_RONDAS = ["Group Stage", "Round of 32", "Round of 16", "Quarter-finals",
                "Semi-finals", "Third-place match", "Final"]
TODAS = "Todas las rondas"


@st.cache_data
def cargar_estadios() -> pd.DataFrame:
    # Si todavía no tenemos las coordenadas, ejecutamos el script del apartado 6
    if not os.path.exists(ESTADIOS_PATH):
        return geo.geocodificar(geo.ENTRADA_POR_DEFECTO, ESTADIOS_PATH)
    return pd.read_csv(ESTADIOS_PATH)


@st.cache_data
def cargar_partidos() -> pd.DataFrame:
    ruta = next((r for r in RUTAS_PARTIDOS if os.path.exists(r)), RUTAS_PARTIDOS[-1])
    partidos = pd.read_excel(ruta)
    # Por si algún nombre de ronda viene con espacios de más
    partidos["ronda"] = partidos["ronda"].str.strip()
    partidos["goles_totales"] = partidos["marcador_local"] + partidos["marcador_visitante"]
    return partidos


estadios = cargar_estadios()
partidos = cargar_partidos()

rondas = [r for r in ORDEN_RONDAS if r in partidos["ronda"].unique()]
ronda = st.selectbox("Ronda del Mundial", options=[TODAS] + rondas)

partidos_ronda = partidos if ronda == TODAS else partidos[partidos["ronda"] == ronda]

# Resumen por estadio: número de partidos y goles marcados en la ronda escogida
resumen_estadios = partidos_ronda.groupby("estadio").agg(
    partidos=("estadio", "size"),
    goles=("goles_totales", "sum"),
)

mapa = estadios.merge(resumen_estadios, left_on="stadium_name", right_index=True, how="inner")
mapa["goles_por_partido"] = (mapa["goles"] / mapa["partidos"]).round(2)

if mapa.empty:
    st.warning("No hay partidos para la ronda seleccionada.")
    st.stop()

fig = px.scatter_map(
    data_frame=mapa,
    lat="lat",
    lon="lon",
    center={"lat": 38, "lon": -98},  # más o menos el centro de Norteamérica
    zoom=2.3,
    map_style="open-street-map",
    size="partidos",
    color="goles",
    color_continuous_scale="YlOrRd",
    size_max=40,
    height=650,
    hover_name="real_name",
    hover_data={"city": True, "country": True, "partidos": True, "goles": True,
                "goles_por_partido": True, "lat": False, "lon": False},
    labels={"partidos": "Partidos jugados", "goles": "Goles marcados",
            "goles_por_partido": "Goles por partido", "city": "Ciudad", "country": "País"},
    title=f"Estadios del Mundial 2026: {ronda}",
)

st.plotly_chart(fig, width="stretch")

col1, col2, col3 = st.columns(3)
col1.metric("Estadios utilizados", len(mapa))
col2.metric("Partidos", int(mapa["partidos"].sum()))
col3.metric("Goles", int(mapa["goles"].sum()))

st.dataframe(
    mapa[["real_name", "city", "country", "partidos", "goles", "goles_por_partido"]]
    .sort_values(["partidos", "goles"], ascending=False)
    .rename(columns={"real_name": "Estadio", "city": "Ciudad", "country": "País",
                     "partidos": "Partidos", "goles": "Goles", "goles_por_partido": "Goles por partido"}),
    hide_index=True,
)
