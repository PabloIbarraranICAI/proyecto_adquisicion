"""
BLOQUE 4 - Apartado 6: geolocalización de estadios con la API de OpenStreetMap (Nominatim)

Script ejecutable que, partiendo de un fichero Excel con nombres de estadios de fútbol,
consulta la API de OpenStreetMap para obtener su latitud y longitud.

Uso:
    python geocodificar_estadios.py [entrada.xlsx] [salida.csv]

    entrada.xlsx  Excel con una columna "stadium_name" (por defecto: estadios_mundial.xlsx,
                  que contiene los 16 estadios del Mundial 2026). Si el nombre tiene el
                  nombre comercial entre paréntesis, p. ej. "Mexico City Stadium (Estadio Azteca)",
                  se busca por el nombre entre paréntesis, que es el que reconoce OpenStreetMap.
    salida.csv    fichero donde se guardan las coordenadas (por defecto: estadios.csv,
                  que es el que lee el dashboard bloque4.py).

Nominatim pide identificarse con un User-Agent y como máximo 1 consulta por segundo.
Opcionalmente se puede añadir un contacto con la variable de entorno NOMINATIM_CONTACT.
"""

import os
import sys
import time

import pandas as pd
import requests

URL = "https://nominatim.openstreetmap.org/search"
CONTACT = os.environ.get("NOMINATIM_CONTACT", "")
HEADERS = {"User-Agent": f"wc2026-av-project/1.0 ({CONTACT})" if CONTACT else "wc2026-av-project/1.0"}

ENTRADA_POR_DEFECTO = "estadios_mundial.xlsx"
SALIDA_POR_DEFECTO = "estadios.csv"


def nombre_busqueda(stadium_name: str) -> str:
    """Devuelve el nombre a buscar: el que va entre paréntesis si existe, si no el nombre completo."""
    extraido = pd.Series([stadium_name]).str.extract(r"\((.+)\)")[0].iloc[0]
    return extraido if isinstance(extraido, str) else stadium_name.strip()


def get_location(nombre: str) -> tuple:
    """Consulta Nominatim y devuelve (lat, lon) del primer resultado, o (None, None) si no lo encuentra."""
    params = {"q": nombre, "format": "json", "limit": 1}
    r = requests.get(URL, headers=HEADERS, params=params, timeout=10)
    r.raise_for_status()
    time.sleep(1)  # política de uso de Nominatim: máximo 1 petición por segundo

    datos = r.json()
    if not datos:
        return (None, None)
    return (float(datos[0]["lat"]), float(datos[0]["lon"]))


def geocodificar(entrada: str = ENTRADA_POR_DEFECTO, salida: str = SALIDA_POR_DEFECTO) -> pd.DataFrame:
    """Lee el Excel de estadios, añade lat/lon de cada uno y guarda el resultado en un csv."""
    estadios = pd.read_excel(entrada)
    if "stadium_name" not in estadios.columns:
        raise ValueError(f"{entrada} debe tener una columna 'stadium_name'")

    estadios = estadios.drop_duplicates(subset="stadium_name").copy()
    estadios["real_name"] = estadios["stadium_name"].apply(nombre_busqueda)

    coordenadas = []
    for nombre in estadios["real_name"]:
        lat, lon = get_location(nombre)
        print(f"{nombre:45s} -> {lat}, {lon}")
        coordenadas.append((lat, lon))

    estadios["lat"] = [c[0] for c in coordenadas]
    estadios["lon"] = [c[1] for c in coordenadas]

    sin_coordenadas = estadios["lat"].isna().sum()
    if sin_coordenadas:
        print(f"ATENCIÓN: {sin_coordenadas} estadios sin coordenadas, revise sus nombres en {entrada}")

    estadios.to_csv(salida, index=False)
    print(f"Guardado {salida} con {len(estadios)} estadios")
    return estadios


if __name__ == "__main__":
    entrada = sys.argv[1] if len(sys.argv) > 1 else ENTRADA_POR_DEFECTO
    salida = sys.argv[2] if len(sys.argv) > 2 else SALIDA_POR_DEFECTO
    geocodificar(entrada, salida)
