import numpy as np
import os
import seaborn as sns # type: ignore
import pandas as pd # type: ignore
import matplotlib.pyplot as plt # type: ignore
from sklearn.linear_model import LinearRegression # type: ignore
import streamlit as st
import requests
import time




def separator(file_path:str) -> str:

    """Devuelve el tipo de separador que delimita el archivo csv.
    Esta función ha sido creada porque depende del fichero, tienen 
    un tipo de separador u otro.

    Args:
        file_path (str): dirección válida del archivo a explorar

    Returns:
        str: Tipo de separador, será "," ó ";" por lo general. Por defecto devuelve ","
    """

    with(open(file_path, mode="r", encoding="utf-8-sig")) as f:
        header = f.readline()

    return ";" if ";" in header else ","

def create_compare_linear_interpolation(df:pd.DataFrame, col:str) -> pd.Series:
    """Realiza una interpolación lineal y a continuación muestra los nuevos 
    puntos que se han creado frente a los originales.

    Args:
        df (pd.DataFrame): dataframe sobre el que operar
        col (str): columna que se quiere imputar

    Returns:
        pd.Series: valores con imputación actualizados
    """

    df_imputed = df[col].interpolate("linear")

    new_data = df_imputed.loc[df[col].isna()]

    fig = plt.figure(1, figsize=(8, 6))
    plt.scatter(x = df.index, y = df[col], label="original data")
    plt.scatter(x = new_data.index, y = new_data, label="new_points", color="red")
    plt.grid(), plt.legend()
    plt.show()

    return df_imputed


def weighted_column_sum(weights:dict, df:pd.DataFrame) -> pd.Series:
    """Devuelve una suma ponderada de varias columnas de un DataFrame.

    Args:
        weights (dict): Diccionario de pesos asociados
        df (pd.DataFrame): DataFrame del cual realizar la suma

    Returns:
        pd.Series: Resultado de la operación
    """

    return (
        sum([
            weight * df[col] for col, weight in weights.items()
        ])
    )


# He tenido que usar el decorador st.cache_data para evitar llamadas a la API cada vez que seleccionásemos una nueva ronda
@st.cache_data
def get_location(stadium_name: str, url: str, headers:dict ) -> tuple[float, float]:
    

    params = {"q": stadium_name, "format": "json", "limit": 1}
    
    r = requests.get(url = url, headers = headers, params = params, timeout = 10)
    r.raise_for_status()

    time.sleep(1)

    # Al limpiar los nombres de los estadios, las llamadas no fallan y devuelven la información esperada.
    json = r.json()[0]

    return (float(json["lat"]), float(json["lon"]))

@st.cache_data
def load_excel(path:str) -> pd.DataFrame:
    return pd.read_excel(path)