# %%
import pandas as pd
import streamlit as st
import plotly.express as px
import funciones as f
import os


st.set_page_config(page_title = "Estadios del Mundial de 2026")
st.title("🏟️ Estadios del Mundial de 2026")

URL = "https://nominatim.openstreetmap.org/search"
# Nominatim pide un contacto en el User-Agent: se lee de la variable de entorno NOMINATIM_CONTACT
CONTACT = os.environ.get("NOMINATIM_CONTACT", "")
HEADERS = {"User-Agent": f"wc2026-av-project/1.0 ({CONTACT})" if CONTACT else "wc2026-av-project/1.0"} # Necesario para identificarse

ESTADIOS_PATH = "estadios.csv"

if not os.path.exists(ESTADIOS_PATH):

    cols = ["stadium_name", "capacity", "country", "city"]

    estadios = pd.read_excel("estadios_mundial.xlsx")[cols].drop_duplicates(subset = "stadium_name")

    estadios["real_name"] = estadios["stadium_name"].str.extract(r"\((.+)\)")

    # Así ya obtenemos las iniciales de los países correctamente 
    estadios["country"] = estadios["country"].str.upper()

    # Al sólo ser dos valores, llenarlos manualmente con la capacidad exacta es la mejor opción
    estadios.loc[estadios["real_name"] == "BMO Field", "capacity"] = 45736
    estadios.loc[estadios["real_name"] == "Gillette Stadium", "capacity"] = 64146



    # Para obtener el nombre de los estadios (entre paréntesis), tenemos que escapar el (), porque sino piensa que es un grupo de captura
    results = estadios["real_name"].apply(f.get_location, url = URL, headers = HEADERS)


    estadios["lat"], estadios["lon"] = (results.str[i] for i in range(2))

    estadios.to_csv("estadios.csv", index = False)

else: 
    estadios = pd.read_csv(ESTADIOS_PATH)



matches = f.load_excel("matches_2026.xlsx")

ronda = st.selectbox(label = "Ronda del Mundial", options = matches["ronda"].unique())

matches_orig = matches.copy()

matches = matches_orig[matches_orig["ronda"] == ronda].copy()


matches["goles_totales"] = matches["marcador_local"] + matches["marcador_visitante"]

resumen_estadios:pd.DataFrame = matches.groupby(by = "estadio").agg(
    partidos = ("fecha_partido", "nunique"),
    goles = ("goles_totales", "sum")
)



for col in resumen_estadios.columns:
    estadios[col] = estadios["stadium_name"].map(resumen_estadios[col])


estadios["goles_partido"] = estadios["goles"] / estadios["partidos"]

estadios_partido = estadios.dropna(subset = ["goles_partido"])


cols_show = ["lat", "lon", "city", "country"]

label_dict = {
    col: col.capitalize()
    for col in cols_show
}

label_dict["goles_partido"] = "Goals per Game"
label_dict["partidos"] = "Matches"
label_dict["goles"] = "Goals"

fig = px.scatter_map(
    data_frame = estadios_partido,
    lat = "lat", 
    lon = "lon", 
    center = {"lat": 38, "lon": -98}, # He buscado más o menos el centro norteamericano
    zoom = 2,
    map_style = "open-street-map",
    size = "partidos", 
    color = "goles",
    template = "plotly",
    height = 600,
    hover_data = ["city", "goles_partido"],
    labels = label_dict,
    title = "2026 World Cup Venues"
)


st.plotly_chart(fig)
