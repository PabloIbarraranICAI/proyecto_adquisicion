"""
BLOQUE 2: Análisis del Mundial 2026 con Plotly y Streamlit
    Análisis 1: Ventanas de Partidos (gráficos 1-3)
    Análisis 2: Rendimiento de Jugadores Clave (gráficos 4-6)
    Análisis 3: Impacto Arbitral (gráficos 7-8)

Uso:
    streamlit run final.py

Lee los Excel generados en el Bloque 1 (ejecute antes bloque1_limpieza_datos_grupo_15.py).
"""
import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from scipy import stats
import funciones as f


# 0. Configuramos la página y cargamos los datos
st.set_page_config(page_title="Análisis Mundial 2026", layout="wide")
st.title("⚽ Análisis del Mundial 2026")


def cargar_dataset(opciones):
    for ruta in opciones:
        if os.path.exists(ruta):
            return pd.read_excel(ruta)
    return pd.read_excel(opciones[0])


# Cargamos los archivos generados en el Bloque 1 (primero la salida del script, datasets_limpios/, y si no la copia de la raíz)
events = cargar_dataset(["./datasets_limpios/eventosWC26.xlsx", "eventosWC26.xlsx"])
matches_2026 = cargar_dataset(["./datasets_limpios/partidosWC26.xlsx", "partidosWC26.xlsx"])
players = cargar_dataset(["./datasets_limpios/jugadoresWC2026.xlsx", "jugadoresWC2026.xlsx"])

if "nombre_jugador" not in players.columns:
    players = players.reset_index(names="nombre_jugador")

# Ajustamos el índice de partidos para que coincida con index_partido (1 a 104)
if "index_partido" not in matches_2026.columns:
    matches_2026.index += 1
    matches_2026["index_partido"] = matches_2026.index
else:
    matches_2026.index = matches_2026["index_partido"]

matches_2026["arbitro_partido"] = matches_2026["arbitro_partido"].fillna("César Arturo Ramos")

# Mapeamos variables necesarias en events desde el principio
events["ronda"] = events["index_partido"].map(matches_2026["ronda"])
events["arbitro"] = events["index_partido"].map(matches_2026["arbitro_partido"])

# Creamos estas variables para juntar los códigos que cada uno escribió por su cuenta
eventos = events
partidos = matches_2026
jugadores = players

ORDEN_RONDAS = [
    "Group Stage",
    "Round of 32",
    "Round of 16",
    "Quarter-finals",
    "Semi-finals",
    "Third-place match",
    "Final",
]

# Pesos de la métrica agregada. Goles+asistencias NO cuenta porque ya es la suma de las otras dos
PESOS_METRICA_AGREGADA = {
    "goles_por_minuto": 1.0,
    "asistencias_por_minuto": 0.6,
    "tarjetas_amarillas_por_minuto": -0.15,
    "tarjetas_rojas_por_minuto": -0.5,
    "goles_concedidos_por_minuto": -0.3,  # esta métrica solo afecta a porteros
}

# Nombres de las métricas para usar como labels en las gráficas
NOMBRES_METRICAS = {
    "goles_por_minuto": "Goles por 90'",
    "goles_asistencias_por_minuto": "Goles + asistencias por 90'",
    "asistencias_por_minuto": "Asistencias por 90'",
    "goles_concedidos_por_minuto": "Goles concedidos por 90' (porteros)",
    "tarjetas_amarillas_por_minuto": "Tarjetas amarillas por 90'",
    "tarjetas_rojas_por_minuto": "Tarjetas rojas por 90'",
    "metrica_agregada": "Métrica agregada (puntos por 90')",
}

ORDEN_POSICIONES = ["GK", "DEF", "MID", "FWD"]

# Mismo color para la misma posición en todos los gráficos
COLORES_POSICION = {"GK": "#f39c12", "DEF": "#3498db", "MID": "#2ecc71", "FWD": "#e74c3c"}
MIN_MINUTOS = 180


def preparar_jugadores():
    # Añade al dataframe de jugadores las métricas por minuto, la métrica agregada, el ranking en valor de mercado y el identificador
    df = jugadores.copy()  # con una copia para no modificar el original

    # Solo nos interesan los jugadores que tienen minutos
    df = df[df["minutos_jugados"] > 0].copy()

    # Los NaN en goles/asistencias/tarjetas son jugadores sin minutos según vimos en el primer bloque, luego los ponemos a 0
    for col in ["goles", "asistencias", "tarjetas_amarillas", "tarjetas_rojas"]:
        df[col] = df[col].fillna(0)

    minutos = df["minutos_jugados"].where(df["minutos_jugados"] > 0)  # evita dividir entre 0

    # Creamos las columnas nuevas con las métricas
    df["goles_por_minuto"] = df["goles"] / minutos
    df["goles_asistencias_por_minuto"] = (df["goles"] + df["asistencias"]) / minutos
    df["asistencias_por_minuto"] = df["asistencias"] / minutos
    df["goles_concedidos_por_minuto"] = df["goles_concedidos"] / minutos  # será NaN para jugadores de campo porque solo aplica a los porteros
    df["tarjetas_amarillas_por_minuto"] = df["tarjetas_amarillas"] / minutos
    df["tarjetas_rojas_por_minuto"] = df["tarjetas_rojas"] / minutos

    # Métrica agregada (por 90 minutos); el NaN de goles concedidos cuenta como 0 en jugadores de campo
    df["metrica_agregada"] = 0.0
    for metrica, peso in PESOS_METRICA_AGREGADA.items():
        df["metrica_agregada"] += 90 * peso * df[metrica].fillna(0)
    df["metrica_agregada"] = df["metrica_agregada"].where(minutos.notna())

    # Permite crear un ranking en valor de mercado entre los jugadores del Mundial que han jugado algún minuto (1 = el más caro) y gestiona los empates
    df["ranking_valor"] = df["valor_mercado"].rank(ascending=False, method="min").astype(int)

    df["ha_marcado"] = df["goles"] > 0
    df["jugador_y_seleccion"] = df["nombre_jugador"] + " (" + df["seleccion_nacional"] + ")"

    return df


datos_jugadores = preparar_jugadores()


def filtrar_jugadores(selecciones: list = None, posiciones: list = None, num_partidos_jugados: list = None, min_minutos=MIN_MINUTOS):
    jugadores_seleccionados = datos_jugadores.copy()

    mascara_minutos_jugados = jugadores_seleccionados["minutos_jugados"] >= min_minutos
    jugadores_seleccionados = jugadores_seleccionados.loc[mascara_minutos_jugados].copy()

    if selecciones:
        mascara_seleccion = jugadores_seleccionados["seleccion_nacional"].isin(selecciones)
        jugadores_seleccionados = jugadores_seleccionados.loc[mascara_seleccion].copy()

    if num_partidos_jugados:
        minimo, maximo = num_partidos_jugados
        mascara_num_partidos = jugadores_seleccionados["partidos_jugados"].between(minimo, maximo)
        jugadores_seleccionados = jugadores_seleccionados.loc[mascara_num_partidos].copy()

    if posiciones:
        mascara_posicion = jugadores_seleccionados["posicion"].isin(posiciones)
        jugadores_seleccionados = jugadores_seleccionados.loc[mascara_posicion].copy()

    return jugadores_seleccionados


# ANÁLISIS 1: VENTANAS DE PARTIDOS
st.header("Análisis 1: Ventanas de Partidos")

# Gráfico de Barras de la Final
st.subheader("1) Eventos en la Final del Mundial")
id_partido_elegido = matches_2026.tail(1).index[0]
eventos_final = events[events["index_partido"] == id_partido_elegido].copy()
eventos_final["tamano_evento"] = 1

# Tuve que añadir una columna uniforme para el tamaño del evento, porque sino no se veía bien el gráfico de barras
bar_plot = px.bar(
    data_frame=eventos_final,
    x="minuto_evento",
    y="tamano_evento",
    color="tipo_evento",
    hover_data=["nombre_jugador"],
    labels={
        "minuto_evento": "Minuto",
        "tipo_evento": "Evento",
        "nombre_jugador": "Jugador",
    },
    title="Eventos a lo largo de la Final",
)
bar_plot.update_yaxes(showticklabels=False, title_text="")
st.plotly_chart(bar_plot, use_container_width=True)

# 1.2 Mapas de Calor (General e Interactivo)
# Hemos usado columnas porque sino salían uno debajo del otro, lo cual era difícil de visualizar cuando están relacionados
# En general, utilizamos la IA para explorar cómo podíamos mejorar el display de la web usando distintas funcionalidades
# de Streamlit. En este caso usamos las columnas, pero también los selectboxes, textos personalizados y rangos variables.
col1, col2 = st.columns(2)

with col1:
    st.subheader("2) Evolución General de Eventos")
    heatmap = px.density_heatmap(
        data_frame=events,
        x="minuto_evento",
        y="tipo_evento",
        labels={"tipo_evento": "Evento", "minuto_evento": "Minuto"},
        color_continuous_scale="Viridis",
        title="Evolución de Eventos con el Tiempo",
        text_auto=True,
    )
    # Obligamos a que salgan los 120 minutos
    heatmap.update_xaxes(range=[0, 120])
    st.plotly_chart(heatmap, use_container_width=True)

with col2:
    st.subheader("Mapa de Calor Filtrado")
    ronda_seleccionada = st.selectbox(label="Selecciona la Ronda:", options=events["ronda"].dropna().unique())
    evento_seleccionado = st.selectbox(label="Selecciona el Evento:", options=events["tipo_evento"].dropna().unique())

    df_filtrado = events[
        (events["ronda"] == ronda_seleccionada)
        & (events["tipo_evento"] == evento_seleccionado)
    ]

    fig = px.density_heatmap(
        data_frame=df_filtrado,
        x="minuto_evento",
        y="tipo_evento",
        labels={"minuto_evento": "Minuto", "tipo_evento": "Evento"},
        color_continuous_scale="Viridis",
        title=f"Densidad de {evento_seleccionado} en {ronda_seleccionada}",
        text_auto=True,
    )
    fig.update_xaxes(rangemode="tozero")
    st.plotly_chart(fig, use_container_width=True)

# 1.3 Gráfico Circular por Selección
st.subheader("3) Distribución de Eventos por País")
chosen_country = st.selectbox(label="País a Seleccionar", options=events["seleccion_evento"].unique())

df_pais = events[events["seleccion_evento"] == chosen_country]["tipo_evento"].value_counts().reset_index()
df_pais.columns = ["tipo_evento", "count"]

pie_chart = px.pie(
    data_frame=df_pais,
    names="tipo_evento",
    values="count",
    template="plotly",
    title=f"Distribución de Eventos para {chosen_country}",
    hole=0.4,
)
st.plotly_chart(pie_chart, use_container_width=True)

st.markdown("---")



# ANÁLISIS 2: RENDIMIENTO DE JUGADORES CLAVE

st.header("Análisis 2: Rendimiento de Jugadores Clave")


def top_jugadores_metrica(metrica="metrica_agregada", n=15, selecciones=None, posiciones=None, min_minutos=MIN_MINUTOS):
    # Devuelve el top n de jugadores en la métrica escogida (con su ranking en valor de mercado)
    df = filtrar_jugadores(selecciones, posiciones, None, min_minutos).dropna(subset=[metrica])

    # Las métricas por minuto se muestran por 90'; la agregada ya está en por 90'
    if metrica == "metrica_agregada":
        df["valor_metrica"] = df[metrica]
    else:
        df["valor_metrica"] = df[metrica] * 90

    return df.sort_values(by=["valor_metrica", "minutos_jugados"], ascending=[False, False]).head(n)


def scatter_valor_vs_calificacion(seleccion=None, num_partidos_jugados=None, posicion=None):
    jugadores_seleccionados = filtrar_jugadores(
        selecciones=seleccion,
        posiciones=posicion,
        num_partidos_jugados=num_partidos_jugados,
    )

    if len(jugadores_seleccionados) > 1:
        mat_corr = jugadores_seleccionados[["valor_mercado", "calificacion_media"]].corr()
        corr = f"{mat_corr.iloc[0, 1]:.2f}"
    else:
        corr = "N/A"

    texto_titulo = f"{seleccion}" if seleccion else ""

    fig = px.scatter(
        data_frame=jugadores_seleccionados.reset_index(),
        x="valor_mercado",
        y="calificacion_media",
        color="posicion",
        hover_name="nombre_jugador",
        hover_data={
            "seleccion_nacional": True,
            "posicion": True,
            "minutos_jugados": True,
            "partidos_jugados": True,
            "valor_mercado": ":.1f",
            "calificacion_media": ":.2f",
        },
        labels={
            "valor_mercado": "Valor de Mercado (M€)",
            "calificacion_media": "Calificación Media",
            "posicion": "Posición",
            "seleccion_nacional": "Selección",
            "minutos_jugados": "Minutos",
            "partidos_jugados": "Partidos",
        },
        # Así siempre tenemos la misma scala de color, lo tuvimos que buscar.
        color_discrete_sequence=px.colors.qualitative.Plotly,
        title=f"Valor de Mercado vs Calificación Media {texto_titulo} (coef correlación: {corr})",
    )
    return fig


def correlacion(df):
    # Función auxiliar para calcular el coeficiente de correlación lineal de Pearson entre valor y calificación
    return df["valor_mercado"].corr(df["calificacion_media"])


def tabla_correlaciones_por_posicion():
    # Calcula para todas las posiciones posibles cuál es la correlación entre su valor de mercado y su calificación
    filas = {"TODAS": correlacion(filtrar_jugadores())}
    for pos in ORDEN_POSICIONES:
        filas[pos] = correlacion(filtrar_jugadores(posiciones=[pos]))
    return pd.DataFrame.from_dict(filas, orient="index", columns=["pearson"]).round(2)


def tabla_correlaciones_por_seleccion():
    # Calcula para todas las selecciones posibles cuál es la correlación entre su valor de mercado y su calificación y las ordena
    df = filtrar_jugadores()
    tabla = df.groupby("seleccion_nacional").apply(correlacion)
    tabla = tabla.sort_values(ascending=False).round(2)
    return pd.DataFrame(tabla).rename(columns={0: "pearson"})


def coincidencia_top_valor(metricas=["metrica_agregada"], n=15, selecciones=None, posiciones=None, min_minutos=MIN_MINUTOS):
    # ¿Coinciden los más valiosos con los de mejor rendimiento?
    resultados = {}
    for metrica in metricas:
        top = top_jugadores_metrica(metrica, n, selecciones, posiciones, min_minutos)
        df = filtrar_jugadores(selecciones, posiciones, None, min_minutos).dropna(subset=[metrica])

        resultados[metrica] = {
            "en_top15_valor": int((top["ranking_valor"] <= 15).sum()),
            "en_top50_valor": int((top["ranking_valor"] <= 50).sum()),
            "mediana_ranking_valor": float(top["ranking_valor"].median()),
            "correlacion_metrica_valor": round(df[metrica].corr(df["valor_mercado"]), 2),
        }
    return pd.DataFrame(resultados).T


def corr_valor_puntos_por_seleccion():
    # Concatenamos resultados de local y visitante para calcular los puntos de cada selección
    local = partidos[["seleccion_local", "marcador_local", "marcador_visitante"]].copy()
    local.columns = ["seleccion", "goles_favor", "goles_contra"]

    visitante = partidos[["seleccion_visitante", "marcador_visitante", "marcador_local"]].copy()
    visitante.columns = ["seleccion", "goles_favor", "goles_contra"]

    resultados = pd.concat([local, visitante])

    # Victoria = 3 puntos, empate = 1, derrota = 0
    resultados["puntos"] = 0
    resultados.loc[resultados["goles_favor"] > resultados["goles_contra"], "puntos"] = 3
    resultados.loc[resultados["goles_favor"] == resultados["goles_contra"], "puntos"] = 1

    tabla_equipos = resultados.groupby("seleccion").agg(
        partidos=("puntos", "size"),
        puntos=("puntos", "sum"),
        goles_contra=("goles_contra", "sum"),
    )

    tabla_equipos["puntos_por_partido"] = (tabla_equipos["puntos"] / tabla_equipos["partidos"]).round(2)
    tabla_equipos["valor_plantilla"] = datos_jugadores.groupby("seleccion_nacional")["valor_mercado"].sum().round(0)

    corr_eq = tabla_equipos["valor_plantilla"].corr(tabla_equipos["puntos_por_partido"])

    fig = px.scatter(
        tabla_equipos.reset_index(),
        x="valor_plantilla",
        y="puntos_por_partido",
        text="seleccion",
        hover_name="seleccion",
        labels={
            "valor_plantilla": "Valor de la plantilla (M€)",
            "puntos_por_partido": "Puntos por partido",
        },
        title=f"Valor de la plantilla vs puntos por partido (coef correlación: {corr_eq:.2f})",
    )
    fig.update_traces(textposition="top center", marker=dict(size=11, opacity=0.8))
    return fig, corr_eq


# 2.1 Gráficos de Dispersión: Valor de Mercado vs Calificación Media
st.subheader("4) Gráfico de Dispersión: Valor de Mercado vs. Calificación Media (≥ 180 min)")



selecciones_disp = sorted(datos_jugadores["seleccion_nacional"].unique())
# Usando solamente selectbox, permitíamos una única elección, impidiendo un mejor análisis de los datos
# Por eso, vimos que era mejor usar multiselect para observar mejor posibles patrones
seleccion_scatter = st.multiselect(
    label="Filtro Selección (dejar vacío para todas)",
    options=selecciones_disp,
    default=["France"] if "France" in selecciones_disp else None,
)
posicion_scatter = st.multiselect(
    label="Filtro Posición (dejar vacío para todas)",
    options=ORDEN_POSICIONES,
    default=[],
)
min_p, max_p = int(datos_jugadores["partidos_jugados"].min()), int(datos_jugadores["partidos_jugados"].max())
partidos_scatter = st.slider(
    label="Filtro Partidos Jugados",
    min_value=min_p,
    max_value=max_p,
    value=(min_p, max_p),
)

st.plotly_chart(
    scatter_valor_vs_calificacion(
        seleccion=seleccion_scatter if seleccion_scatter else None,
        num_partidos_jugados=list(partidos_scatter),
        posicion=posicion_scatter if posicion_scatter else None,
    ),
    use_container_width=True,
)

st.markdown("#### Tablas de Correlación entre Valor de Mercado y Calificación / Rendimiento")
col_t1, col_t2, col_t3 = st.columns(3)

with col_t1:
    st.markdown("**Correlación por Posición**")
    st.dataframe(tabla_correlaciones_por_posicion(), use_container_width=True)

with col_t2:
    st.markdown("**Top Selecciones (Mayor Correlación)**")
    tabla_sel_corr = tabla_correlaciones_por_seleccion()
    st.dataframe(tabla_sel_corr.head(10), use_container_width=True)

with col_t3:
    st.markdown("**Selecciones con Correlación Negativa**")
    st.dataframe(tabla_sel_corr.tail(11), use_container_width=True)

st.markdown("**¿Coinciden los jugadores más valiosos con los de mejor rendimiento?**")
st.dataframe(
    coincidencia_top_valor(metricas=["goles_asistencias_por_minuto", "metrica_agregada"]),
    use_container_width=True,
)

# Para poner números usamos `num here` para facilitar la lectura
with st.expander("📌 Observaciones y Conclusiones del Punto 4 (Valor de Mercado vs Calificación)", expanded=True):
    st.markdown(
        """
- **Correlación global débil (0.31):** Existe una relación lineal directa positiva, pero es débil (`0.31`). Esto se debe a que la calificación mide lo que hizo el jugador durante el Mundial (en unos 3 a 8 partidos), mientras que el valor de mercado tiene en cuenta muchas otras cosas: en qué equipo o liga juega, qué edad tiene, su fama, su potencial, etc.
- **Diferencias por posición:** La posición con mayor correlación entre valor de mercado y calificación es la de los **delanteros (`FWD`, coef 0.42)**: en ataque el mercado y el rendimiento (más goles = más protagonismo) van más de la mano. En cambio, en **portería (`GK`, coef 0.18)** pasa mucho más desapercibido.
- **Gran variabilidad por selección:**
  - En selecciones como **Noruega (`0.75`), Francia (`0.69`) o Inglaterra (`0.64`)**, sus estrellas rinden acorde a lo que valen.
  - Otras como **Ghana (`-0.63`), Curaçao (`-0.61`), Arabia Saudí (`-0.61`) y México (`-0.42`)** tienen correlaciones negativas: sus jugadores más caros rindieron peor que los baratos.
  - Destaca el caso de **España (`-0.27`)**, con correlación lineal negativa pese a salir campeona.
- **Jugadores destacados en el scatter:** Los mejores casos de valor alto + calificación alta son **Mbappé (180 M€, 8.24)** y **Haaland (200 M€, 7.90)**. Y el caso curioso de **Messi (calificación 8.79, 15 M€)**, que vale mucho menos de lo que rinde.
- **Coherencia entre medidas de rendimiento:** La correlación calificación-valor (`0.31`) es casi idéntica a la de rendimiento-valor (`0.35`). Ambas medidas dan el mismo mensaje: el mercado explica poco el rendimiento individual corto en un torneo.
- **Coincidencia en el Top 15:** Si tomamos los 15 mejores jugadores según la métrica agregada, solo **4** están entre los 15 más caros (**5** para goles+asistencias), y **6** entre los 50 más caros (**7** para goles+asistencias). La mediana del ranking de valor de mercado para el Top 15 de rendimiento es **94º**, muy abajo en el ranking. Hay jugadores baratos que rinden muchísimo (Messi, 331º en valor, 8 goles + 4 asistencias) y caros que sí cumplen (Mbappé 3º, Haaland 1º, Bellingham 8º, Saka 12º, Olise 4º).
        """
    )

st.subheader("Análisis Colectivo: Valor de la Plantilla vs. Puntos por Partido por Selección")
fig_equipos, corr_equipos = corr_valor_puntos_por_seleccion()
st.plotly_chart(fig_equipos, use_container_width=True)
st.info(
    f"**Conclusión clave (Correlación lineal = {corr_equipos:.2f}):** Aquí **España sale la primera**, siendo la selección que más puntos por partido ha hecho de media (2.75) y también la plantilla más cara en total (1.814 M€). Además, las 4 selecciones que más lejos llegaron son las 4 más caras. **El valor individual de mercado de un jugador no explica necesariamente (coef ~0.31) su rendimiento individual; sin embargo, el valor de mercado total de todo el equipo sí explica muy bien (coef 0.76) cómo de bien compite una selección en su conjunto.**"
)


# 2.2 Ranking Top 15 según Métricas por 90' y Métrica Agregada
st.subheader("5) Ranking Top 15 Jugadores según Métricas y Valor de Mercado")


def grafico_top_jugadores(metrica="metrica_agregada", n=15, selecciones=None, posiciones=None, min_minutos=MIN_MINUTOS):
    top = top_jugadores_metrica(metrica, n, selecciones, posiciones, min_minutos)

    top = top.iloc[::-1].copy()  # para que el nº 1 quede arriba
    top["etiqueta_ranking"] = top["ranking_valor"].astype(str) + "º en valor"

    fig = px.bar(
        data_frame=top,
        x="valor_metrica",
        y="jugador_y_seleccion",
        orientation="h",
        color="posicion",
        text="etiqueta_ranking",
        hover_data={
            "seleccion_nacional": True,
            "minutos_jugados": True,
            "valor_mercado": ":.1f",
            "ranking_valor": True,
            "valor_metrica": ":.2f",
            "jugador_y_seleccion": False,
            "etiqueta_ranking": False,
        },
        labels={
            "valor_metrica": NOMBRES_METRICAS[metrica],
            "jugador_y_seleccion": "Jugador",
            "posicion": "Posición",
            "seleccion_nacional": "Selección",
            "minutos_jugados": "Minutos",
            "valor_mercado": "Valor de Mercado (M€)",
            "ranking_valor": "Ranking valor",
        },
        color_discrete_map=COLORES_POSICION,
        category_orders={"posicion": ORDEN_POSICIONES},
        title=f"Top {len(top)} jugadores: {NOMBRES_METRICAS[metrica]} (mín. {min_minutos} minutos)",
    )
    fig.update_layout(
        yaxis=dict(
            categoryorder="array",
            categoryarray=top["jugador_y_seleccion"].tolist(),
            automargin=True,
        )
    )
    fig.update_traces(textposition="outside", cliponaxis=False)
    return fig


col_m1, col_m2 = st.columns(2)
with col_m1:
    chosen_metrica = st.selectbox(
        "Elige la métrica a evaluar:",
        options=list(NOMBRES_METRICAS.keys()),
        index=list(NOMBRES_METRICAS.keys()).index("metrica_agregada"),
        format_func=lambda k: NOMBRES_METRICAS[k],
    )
with col_m2:
    pos_top_filtro = st.multiselect(
        "Filtrar posición en el Top 15 (vacío = todas):",
        options=ORDEN_POSICIONES,
        default=[],
    )

st.plotly_chart(
    grafico_top_jugadores(
        metrica=chosen_metrica,
        n=15,
        posiciones=pos_top_filtro if pos_top_filtro else None,
    ),
    use_container_width=True,
)

# También mostramos la comparativa directa entre Métrica Agregada y Goles + Asistencias por 90' como en el notebook
with st.expander("📊 Ver comparativa directa: Top 15 Métrica Agregada vs. Top 15 Goles + Asistencias por 90' y Top Porteros"):
    c_top1, c_top2 = st.columns(2)
    with c_top1:
        st.plotly_chart(grafico_top_jugadores("metrica_agregada"), use_container_width=True, key = "top_metrica_agregada_expander")
    with c_top2:
        st.plotly_chart(grafico_top_jugadores("goles_asistencias_por_minuto"), use_container_width=True, key = "top_goles_asistencias_expander")

    st.markdown("**Top 3 Porteros (`GK`) según la métrica agregada (aquí sí sale reflejado Unai Simón como el nº 1):**")
    st.dataframe(
        top_jugadores_metrica(posiciones=["GK"])[
            ["nombre_jugador", "seleccion_nacional", "club_jugador", "valor_mercado", "minutos_jugados", "goles_concedidos_por_minuto", "metrica_agregada", "ranking_valor"]
        ].head(3),
        use_container_width=True,
    )

with st.expander("📌 Observaciones sobre la Métrica Agregada y el caso de España", expanded=True):
    st.markdown(
        """
- **Cuidado con el sesgo ofensivo de la métrica agregada:** En el Top 15 general aparecen **13 delanteros y 2 centrocampistas**, y ningún defensa ni portero, porque las métricas disponibles premian goles y asistencias. Faltan facetas defensivas (recuperaciones, pases completados, duelos) que no están en la base de datos oficial.
- **El caso de los porteros:** A los porteros solo se les penaliza (si les meten goles), por lo que el mejor portero del torneo, **Unai Simón (`-0.036`)**, nunca puede aparecer en el Top 15 general a menos que filtremos por posición `GK`.
- **¿Por qué no sale ningún jugador de España en el Top 15 general si ganó el Mundial?**
  - España ganó el Mundial con **22 puntos en 8 partidos y solo 1 gol encajado**, la mejor defensa del torneo (`0.125` goles encajados por partido), y el mayor valor de mercado agregado (`1.814 M€`).
  - Sin embargo, España marcó `1.75` goles por partido, bastante menos que Francia, Inglaterra o Argentina. Su ventaja estuvo en la solidez defensiva y el bloque colectivo.
  - Su mejor jugador en la métrica individual es **Mikel Merino (20º, 2 goles en 194 min)**, seguido de **Oyarzabal (27º)**. Jugadores clave como **Pedri (150 M€, 6.66, 0 goles)** o **Lamine Yamal (200 M€, 7.16, 1 gol)** contribuyeron al título sin números ofensivos individuales desorbitados.
        """
    )


# 2.3 Gráfico de Burbujas y Análisis de Sobre / Infra-rendimiento
st.subheader("6) Relación Minutos, Calificación y Valor (Gráfico de Burbujas)")


def bubble_metricas(seleccion=None, posicion=None):
    jugadores_seleccionados = filtrar_jugadores(selecciones=seleccion, posiciones=posicion)
    jugadores_seleccionados = jugadores_seleccionados[
        (jugadores_seleccionados["minutos_jugados"] > 0)
        & (jugadores_seleccionados["calificacion_media"] > 0)
    ].copy()

    jugadores_seleccionados["han_marcado"] = "No ha marcado"
    mascara_han_marcado = jugadores_seleccionados["goles"] > 0
    jugadores_seleccionados.loc[mascara_han_marcado, "han_marcado"] = "Ha marcado"

    detalle = "de "
    if seleccion:
        detalle += str(seleccion) + " "
    if posicion:
        detalle += str(posicion)
    if not seleccion and not posicion:
        detalle = "(Todos los jugadores ≥ 180 min)"

    fig = px.scatter(
        data_frame=jugadores_seleccionados.reset_index(),
        x="minutos_jugados",
        y="calificacion_media",
        size="valor_mercado",
        color="han_marcado",
        hover_name="nombre_jugador",
        hover_data={
            "seleccion_nacional": True,
            "posicion": True,
            "goles": True,
            "valor_mercado": ":.1f",
            "calificacion_media": ":.2f",
            "minutos_jugados": True,
            "han_marcado": False,
        },
        labels={
            "minutos_jugados": "Minutos Jugados",
            "calificacion_media": "Calificación Media",
            "valor_mercado": "Valor de Mercado (M€)",
            "han_marcado": "Goleador",
            "seleccion_nacional": "Selección",
            "posicion": "Posición",
            "goles": "Goles",
        },
        size_max=45,
        title=f"Minutos vs Calificación Media (tamaño = Valor de Mercado) {detalle}",
        color_discrete_map={"Ha marcado": "#2ecc71", "No ha marcado": "#bdc3c7"},
        category_orders={"han_marcado": ["No ha marcado", "Ha marcado"]},
    )
    fig.update_traces(marker=dict(opacity=0.7, line=dict(width=0.5, color="white")))
    return fig


col5, col6 = st.columns(2)
with col5:
    seleccion_jugador = st.multiselect(
        label="Selección (Burbujas - vacío para todas)",
        options=sorted(datos_jugadores["seleccion_nacional"].dropna().unique()),
        default=[],
    )
with col6:
    posicion_jugador = st.multiselect(
        label="Posición (Burbujas - vacío para todas)",
        options=ORDEN_POSICIONES,
        default=["FWD"],
    )

fig_bubble_main = bubble_metricas(
    seleccion=seleccion_jugador if seleccion_jugador else None,
    posicion=posicion_jugador if posicion_jugador else None,
)
# Como los gráficos tienen los mismos nºs, tenemos que añadir key.
# Sin key, lanzaba un StreamlitDuplicateElementId
st.plotly_chart(fig_bubble_main, use_container_width=True, key = "main_bubble")

with st.expander("🔎 Ver Gráficos de Burbujas por Posición (GK, MID, General) y Versión 3D"):
    b_col1, b_col2 = st.columns(2)
    with b_col1:
        st.plotly_chart(bubble_metricas(posicion=["GK"]), use_container_width=True)
        st.caption("¡Destacado Vozinha (Cabo Verde) en su gran Mundial dentro de los porteros!")
    with b_col2:
        st.plotly_chart(bubble_metricas(posicion=["MID"]), use_container_width=True)

    st.plotly_chart(bubble_metricas(), use_container_width=True)

    df_bubbles_3d = filtrar_jugadores(
        selecciones=seleccion_jugador if seleccion_jugador else None,
        posiciones=posicion_jugador if posicion_jugador else None,
    ).copy()
    df_bubbles_3d["ha_marcado_str"] = np.where(df_bubbles_3d["goles"] > 0, "Sí", "No")
    bubble_3d = px.scatter_3d(
        data_frame=df_bubbles_3d,
        x="minutos_jugados",
        y="calificacion_media",
        z="valor_mercado",
        size="valor_mercado",
        color="ha_marcado_str",
        hover_data=["nombre_jugador", "goles"],
        template="plotly",
        color_discrete_map={"Sí": "#2ecc71", "No": "#f30b0b"},
        labels={
            "minutos_jugados": "Minutos Jugados",
            "calificacion_media": "Calificación Media",
            "valor_mercado": "Valor (M€)",
            "ha_marcado_str": "Goleador",
        },
        title="Burbujas de Rendimiento (Versión 3D)",
    )
    st.plotly_chart(bubble_3d, use_container_width=True)


# Sobre-rendimiento e Infra-rendimiento por percentiles
st.subheader("Evaluación de Sobre-rendimiento e Infra-rendimiento (Percentil Calificación vs. Percentil Valor)")
st.markdown(
    """
Para medir de forma justa el **sobre-rendimiento** o **infra-rendimiento** sin penalizar por demarcación, comparamos el **percentil del jugador en Calificación** con su **percentil en Valor de Mercado** (de 0 a 1) **dentro de su misma posición**:
- $\text{Diferencia} = \text{Pct Calificación} - \text{Pct Valor}$
- Tomamos **$\pm 0.4$** como umbral porque los percentiles 10/15 y 85/90 de la diferencia corresponden aproximadamente a $\pm 0.4$, marcando así el 10% de los jugadores más extremos por cada lado.
    """
)


def tabla_rendimiento_vs_valor(selecciones=None, posiciones=None, min_minutos=MIN_MINUTOS):
    df = filtrar_jugadores(min_minutos=min_minutos)

    df["pct_calificacion"] = df.groupby("posicion")["calificacion_media"].rank(pct=True)
    df["pct_valor"] = df.groupby("posicion")["valor_mercado"].rank(pct=True)
    df["diferencia"] = df["pct_calificacion"] - df["pct_valor"]

    df["diagnostico"] = "Acorde a su valor"
    df.loc[df["diferencia"] < -0.4, "diagnostico"] = "Infra-rendimiento"
    df.loc[df["diferencia"] > 0.4, "diagnostico"] = "Sobre-rendimiento"

    if selecciones:
        df = df[df["seleccion_nacional"].isin(selecciones)]
    if posiciones:
        df = df[df["posicion"].isin(posiciones)]

    df = df.sort_values("diferencia", ascending=False)
    return df


def grafico_sobre_infra_rendimiento(n=10, selecciones=None, posiciones=None, min_minutos=MIN_MINUTOS):
    tabla = tabla_rendimiento_vs_valor(selecciones, posiciones, min_minutos)

    top = pd.concat([tabla.head(n), tabla.tail(n)]).drop_duplicates(subset=["jugador_y_seleccion"])
    top = top.sort_values("diferencia")

    etq_selecciones = f"{selecciones}" if selecciones else "(Global)"
    fig = px.bar(
        data_frame=top,
        x="diferencia",
        y="jugador_y_seleccion",
        orientation="h",
        color="diagnostico",
        hover_data={
            "seleccion_nacional": True,
            "posicion": True,
            "valor_mercado": ":.1f",
            "calificacion_media": ":.2f",
            "jugador_y_seleccion": False,
        },
        labels={
            "jugador_y_seleccion": "Jugadores",
            "diferencia": "Pct calificación - Pct valor",
            "diagnostico": "Diagnóstico",
            "seleccion_nacional": "Selección",
            "posicion": "Posición",
            "valor_mercado": "Valor de Mercado (M€)",
            "calificacion_media": "Calificación",
        },
        color_discrete_map={
            "Sobre-rendimiento": "#2ecc71",
            "Infra-rendimiento": "#e74c3c",
            "Acorde a su valor": "#bdc3c7",
        },
        title=f"Mayores sobre e infra-rendimientos respecto a su valor de mercado {etq_selecciones} (mín. {min_minutos} minutos)",
    )
    fig.update_layout(
        height=max(500, 35 * len(top)),
        yaxis=dict(
            categoryorder="array",
            categoryarray=top["jugador_y_seleccion"].tolist(),
            automargin=True,
        ),
    )
    return fig


col_si1, col_si2 = st.columns(2)
with col_si1:
    st.plotly_chart(grafico_sobre_infra_rendimiento(n=10), use_container_width=True, key = "valoramiento_1")
with col_si2:
    sel_sobre_infra = st.multiselect(
        "Filtrar Selección para Sobre/Infra-rendimiento:",
        options=sorted(datos_jugadores["seleccion_nacional"].dropna().unique()),
        default=["Spain"] if "Spain" in datos_jugadores["seleccion_nacional"].values else [],
    )
    st.plotly_chart(
        grafico_sobre_infra_rendimiento(
            n=10,
            selecciones=sel_sobre_infra if sel_sobre_infra else None,
        ),
        use_container_width=True,
        key = "infra_1"
    )

with st.expander("📌 Observaciones y Conclusiones del Punto 6 (Burbujas y Sobre/Infra-rendimiento)", expanded=True):
    st.markdown(
        """
- **Concentración con los minutos:** Con pocos minutos jugados hay mucha más dispersión de notas, pero a medida que aumentan los minutos jugados las calificaciones se concentran entre `6.5` y `7.5`.
- **Goleadores vs. Defensas/Porteros:** Los goleadores se concentran en la franja de calificaciones altas, pero muchos de los jugadores con excelente calificación no marcan (especialmente porteros como Vozinha o Kobel, y defensas).
- **Casos claros de Sobre-rendimiento:** Destacan jugadores con valor de mercado muy bajo y gran rendimiento como **Elijah Henry Just (Nueva Zelanda)**, **Ismaila Pathé Ciss y Gana Gueye (Senegal)** o **Grant Hanley (Escocia)** *(aunque ojo con el umbral de 180 minutos: Hanley juega 180' y Ciss 181', apenas 2 partidos)*.
- **Casos claros de Infra-rendimiento:** Jugadores de alto valor que rindieron muy por debajo de su percentil, como **Semenyo (Ghana)**, **Khusanov (Uzbekistán)**, **Quansah (Inglaterra)** o **Nahuel Molina (Argentina)**.
- **Las grandes estrellas "cumplen":** **Mbappé (`+0.01`)**, **Bellingham (`+0.006`)**, **Haaland (`-0.03`)** y **Dembélé (`+0.04`)** tienen diferencias prácticamente iguales a 0; rinden exactamente acorde a su altísimo valor de mercado (ni sobre ni infra-rendimiento).
- **El contraste de Argentina:** Tiene a **Messi (`+0.57`)** en sobre-rendimiento y a la vez a tres de los mayores infra-rendimientos del torneo (**Molina `-0.78`, Simeone `-0.70`, Julián Álvarez `-0.67`**).
- **El bloque de España:** Prácticamente todos sus jugadores (**Cubarsí, Rodri, Oyarzabal, Baena, Olmo, Fabián**) se sitúan en la franja gris ("Acorde a su valor"), con muy pocos casos de infra-rendimiento individual (**Pedri** o **Ferran Torres**). Al ser la plantilla más cara, era difícil que sobre-rindieran en percentil, confirmando que el título se ganó desde la regularidad colectiva.
        """
    )

st.markdown("---")



# ANÁLISIS 3: IMPACTO ARBITRAL

st.header("Análisis 3: Impacto Arbitral")

TIPOS_TARJETA = ["Yellow Card", "Red Card"]
COLUMNAS_TARJETA = ["amarillas", "rojas"]
PESOS_INDICE = {"Yellow Card": 1, "Red Card": 3, "VAR Review": 1, "Goal": 0.2}


def texto_partido(fila):
    texto = f"{fila['seleccion_local']} {int(fila['marcador_local'])}-{int(fila['marcador_visitante'])} {fila['seleccion_visitante']}"
    if fila["penalty_local"] > 0 or fila["penalty_visitante"] > 0:
        texto += f" (pen. {int(fila['penalty_local'])}-{int(fila['penalty_visitante'])})"
    elif fila["prorroga"] == "SI":
        texto += " (prórroga)"
    return texto


def crear_tabla_partidos():
    df = partidos[["index_partido", "ronda", "arbitro_partido", "seleccion_local", "seleccion_visitante"]].copy()
    df["partido"] = partidos.apply(texto_partido, axis=1)
    df["etiqueta_partido"] = "#" + df["index_partido"].astype(str) + " " + df["partido"]

    conteo = eventos[eventos["tipo_evento"].isin(TIPOS_TARJETA)].groupby("index_partido").size()
    df["tarjetas"] = df["index_partido"].map(conteo).fillna(0).astype(int)
    df["amarillas"] = df["index_partido"].map(eventos[eventos["tipo_evento"] == "Yellow Card"].groupby("index_partido").size()).fillna(0).astype(int)
    df["rojas"] = df["index_partido"].map(eventos[eventos["tipo_evento"] == "Red Card"].groupby("index_partido").size()).fillna(0).astype(int)

    eventos_seleccionados = eventos[eventos["tipo_evento"].isin(PESOS_INDICE)].copy()
    eventos_seleccionados["puntos"] = eventos_seleccionados["tipo_evento"].map(PESOS_INDICE)
    df["indice_intervencion"] = df["index_partido"].map(eventos_seleccionados.groupby("index_partido")["puntos"].sum()).fillna(0).round(2)

    return df


datos_partidos = crear_tabla_partidos()


def grafico_boxplot_tarjetas(rondas=None, tipos_tarjeta=None):
    texto_para_titulo = COLUMNAS_TARJETA if tipos_tarjeta is None else tipos_tarjeta

    if rondas is not None:
        df = datos_partidos[datos_partidos["ronda"].isin(rondas)].copy()
    else:
        df = datos_partidos.copy()

    def contar_num_tarjetas(row):
        num_tarjetas = 0
        for tipo_tarjeta in COLUMNAS_TARJETA:
            if tipos_tarjeta is None or tipo_tarjeta in tipos_tarjeta:
                num_tarjetas += row[tipo_tarjeta]
        return num_tarjetas

    df["n_tarjetas"] = df.apply(contar_num_tarjetas, axis=1)

    fig = px.box(
        data_frame=df,
        x="ronda",
        y="n_tarjetas",
        color="ronda",
        points="all",  # ponemos un punto en cada partido para identificarlo
        hover_name="etiqueta_partido",
        hover_data={"arbitro_partido": True, "amarillas": True, "rojas": True, "ronda": False, "n_tarjetas": False},
        labels={
            "ronda": "Ronda",
            "n_tarjetas": "Tarjetas por partido",
            "arbitro_partido": "Árbitro",
            "amarillas": "Amarillas",
            "rojas": "Rojas",
        },
        category_orders={"ronda": ORDEN_RONDAS},
        title=f"Tarjetas por partido según la ronda {texto_para_titulo}",
        color_discrete_sequence=px.colors.qualitative.Plotly,
    )
    fig.update_traces(jitter=0.5, pointpos=0, marker=dict(size=6, opacity=0.7))
    return fig


def grafico_rojas_por_ronda():
    rojas = datos_partidos.groupby("ronda")["rojas"].sum().reindex(ORDEN_RONDAS).reset_index()
    return px.bar(
        rojas,
        x="ronda",
        y="rojas",
        text_auto=True,
        title="Tarjetas rojas totales por ronda",
        labels={"ronda": "Ronda", "rojas": "Tarjetas Rojas"},
        color_discrete_sequence=["#e74c3c"],
    )


def resumen_tarjetas_por_ronda():
    resumen = datos_partidos.groupby("ronda").agg(
        partidos=("index_partido", "count"),
        tarjetas_media=("tarjetas", "mean"),
        tarjetas_mediana=("tarjetas", "median"),
        tarjetas_max=("tarjetas", "max"),
        amarillas_total=("amarillas", "sum"),
        rojas_total=("rojas", "sum"),
    )
    return resumen.reindex(ORDEN_RONDAS).round(2)


# 3.1 Box Plot de Tarjetas por Ronda
st.subheader("7) Distribución del Número de Tarjetas por Partido según la Ronda")

c_box_f1, c_box_f2 = st.columns(2)
with c_box_f1:
    rondas_box = st.multiselect("Filtrar Rondas:", options=ORDEN_RONDAS, default=ORDEN_RONDAS)
with c_box_f2:
    tipos_box = st.multiselect("Tipo de Tarjetas:", options=COLUMNAS_TARJETA, default=COLUMNAS_TARJETA)

st.plotly_chart(
    grafico_boxplot_tarjetas(
        rondas=rondas_box if rondas_box else None,
        tipos_tarjeta=tipos_box if tipos_box else None,
    ),
    use_container_width=True,
)

c_roj, c_res = st.columns(2)
with c_roj:
    st.plotly_chart(grafico_rojas_por_ronda(), use_container_width=True)
with c_res:
    st.markdown("**Resumen estadístico de tarjetas por ronda**")
    st.dataframe(resumen_tarjetas_por_ronda(), use_container_width=True)

with st.expander("📌 Observaciones sobre las Tarjetas por Ronda", expanded=True):
    st.markdown(
        """
- **Ronda más permisiva vs. más dura:** La ronda más permisiva fue **Dieciseisavos (`Round of 32`)** con `2.06` tarjetas de media por partido, y la más dura (sin contar la Final) fueron las **Semifinales** con `3.00` tarjetas por partido. Con pocos partidos en las rondas finales, parte de la variación responde al tamaño muestral.
- **El caso único de la Final:** Es el valor más alto de todo el torneo (**8 tarjetas**, máximo absoluto, ayudado también por las rojas a Argentina), pero al ser un único partido ($n=1$) constituye un caso particular.
- **Tercer y cuarto puesto:** Se mostraron **0 tarjetas**; al ser un partido con menor tensión competitiva, los jugadores evitaron faltas bruscas.
- **Tarjetas rojas y prórrogas:** El boxplot no es útil sólo para rojas porque son muy pocas (se ven mucho mejor en el gráfico de barras adjunto). Además, en eliminatorias hay prórrogas (más minutos de juego implican mayor exposición a tarjetas).
        """
    )

# Contraste de hipótesis 1 (Bilateral): Tarjetas en Eliminatorias vs Fase de Grupos
st.subheader("🔬 Verificación por Contraste de Hipótesis (Bilateral): ¿Cambia el criterio arbitral en las eliminatorias?")
st.markdown(
    """
Nos preguntamos si es estadísticamente significativo afirmar que conforme avanza la competición hay más tarjetas por partido. Aplicamos un **contraste bilateral de la media con varianza desconocida ($t$ de Student)**:
- **$H_0$:** La media de tarjetas en las eliminatorias es igual a la media en la fase de grupos ($\mu = \mu_0$).
- **$H_1$:** La media de tarjetas en las eliminatorias es distinta ($\mu \neq \mu_0$).
- Con $n = 32$ partidos de eliminatorias, por el Teorema Central del Límite la media muestral se aproxima a una normal, y tomamos como referencia $\mu_0$ la media de los 72 partidos de la Fase de Grupos.
    """
)


def contraste_media_two_sided_streamlit(x, mu_0, alfa=0.05):
    res = stats.ttest_1samp(x, popmean=mu_0, alternative="two-sided")
    n = len(x)
    x_media = np.mean(x)
    sx = np.std(x, ddof=1)
    t0 = (x_media - mu_0) / (sx / np.sqrt(n))

    gl = n - 1
    T0 = stats.t(gl)
    pvalor = 2 * (1 - T0.cdf(abs(t0)))

    t_crit_iz = T0.ppf(alfa / 2)
    t_crit_de = T0.ppf(1 - alfa / 2)

    xmin = T0.ppf(0.000001)
    xmax = T0.ppf(1 - 0.000001)
    xs = np.linspace(xmin, xmax, 1000)
    xRA = np.linspace(t_crit_iz, t_crit_de, 1000)
    xRRiz = np.linspace(xmin, t_crit_iz, 1000)
    xRRde = np.linspace(t_crit_de, xmax, 1000)

    fig, ax = plt.subplots(figsize=(14, 4.5))
    ax.plot(xs, T0.pdf(xs), linewidth=3, label="Distribución T0 si H0 es cierta")
    ax.fill_between(xRA, T0.pdf(xRA), color="green", alpha=0.5, label=f"Región de Aceptación (1 - α = {1-alfa:.2f})")
    ax.fill_between(xRRiz, T0.pdf(xRRiz), color="red", alpha=0.5, label=f"P(T0 < {t_crit_iz:.2f}) = {alfa/2:.3f}")
    ax.fill_between(xRRde, T0.pdf(xRRde), color="red", alpha=0.5, label=f"P(T0 > {t_crit_de:.2f}) = {alfa/2:.3f}")
    ax.vlines(t0, 0, np.max(T0.pdf(xs)), color="black", linewidth=2.5, label=f"Estadístico observado t0 = {t0:.3f}")
    ax.hlines(-0.02, t_crit_iz, t_crit_de, color="green", linewidth=4, label=f"RA: [{t_crit_iz:.2f}, {t_crit_de:.2f}]")
    ax.hlines(-0.02, xmin, t_crit_iz, color="red", linewidth=4, label="RR (izq)")
    ax.hlines(-0.02, t_crit_de, xmax, color="red", linewidth=4, label="RR (der)")
    ax.set_title("Distribución del estadístico de contraste T0 (Bilateral - Tarjetas Eliminatorias vs Grupos)")
    ax.set_xlabel("T0")
    ax.legend(loc="upper right", fontsize=8)

    return res, t0, pvalor, x_media, fig


mu_0_tarjetas = datos_partidos.loc[datos_partidos["ronda"] == "Group Stage", "tarjetas"].mean()
tarjetas_elim = datos_partidos.loc[datos_partidos["ronda"] != "Group Stage", "tarjetas"]
res_c1, t0_c1, pval_c1, media_elim_c1, fig_c1 = contraste_media_two_sided_streamlit(tarjetas_elim, mu_0_tarjetas)

m_c1, m_c2, m_c3, m_c4 = st.columns(4)
m_c1.metric("Media Fase de Grupos (μ0)", f"{mu_0_tarjetas:.3f}")
m_c2.metric("Media Eliminatorias (n=32)", f"{media_elim_c1:.2f}")
m_c3.metric("Estadístico t0", f"{t0_c1:.3f}")
m_c4.metric("p-valor (bilateral)", f"{pval_c1:.3f}")

st.pyplot(fig_c1)
# Usamos success para que el fondo sea verde
st.success(
    f"**Conclusión del Contraste 1:** Como `p-valor = {pval_c1:.3f} > α = 0.05`, **no se rechaza $H_0$**. No existe evidencia estadísticamente significativa de que el criterio arbitral en cuanto al número de tarjetas cambie al avanzar el torneo."
)


# 3.2 Índice de Intervención Arbitral
st.subheader("8) Índice de Intervención Arbitral")


def filtrar_partidos(rondas=None, selecciones=None):
    df = datos_partidos
    if rondas is not None:
        df = df[df["ronda"].isin(rondas)]
    if selecciones is not None:
        df = df[df["seleccion_local"].isin(selecciones) | df["seleccion_visitante"].isin(selecciones)]
    return df.copy()


def tabla_indice_arbitros(rondas=None, selecciones=None):
    df = filtrar_partidos(rondas, selecciones)
    resumen = df.groupby("arbitro_partido").agg(
        partidos=("index_partido", "count"),
        indice_medio=("indice_intervencion", "mean"),
        indice_max=("indice_intervencion", "max"),
        tarjetas_medias=("tarjetas", "mean"),
    )
    return resumen.sort_values("indice_medio", ascending=False).round(2)


def grafico_indice_arbitros(rondas=None, selecciones=None):
    df = filtrar_partidos(rondas, selecciones)
    resumen = tabla_indice_arbitros(rondas, selecciones)

    etiquetas = {}
    for arbitro, fila in resumen.iterrows():
        etiquetas[arbitro] = f"{arbitro} ({int(fila['partidos'])})"

    df["arbitro"] = df["arbitro_partido"].map(etiquetas)

    orden = [etiquetas[a] for a in resumen.index[::-1]]

    fig = px.strip(
        data_frame=df,
        x="indice_intervencion",
        y="arbitro",
        color="ronda",
        hover_name="etiqueta_partido",
        hover_data={"ronda": True, "tarjetas": True, "arbitro": False, "indice_intervencion": True},
        labels={
            "indice_intervencion": "Índice de Intervención Arbitral",
            "arbitro": "Árbitro (nº partidos)",
            "ronda": "Ronda",
            "tarjetas": "Tarjetas",
        },
        category_orders={"arbitro": orden, "ronda": ORDEN_RONDAS},
        title="Índice de Intervención Arbitral por árbitro (Puntos = Partidos, Diamante negro = Media)",
        color_discrete_sequence=px.colors.qualitative.Plotly,
        stripmode="overlay",
    )
    fig.update_traces(marker=dict(size=9, opacity=0.8))

    # Añadimos los diamantes negros con la media de cada árbitro
    fig.add_trace(
        go.Scatter(
            x=resumen["indice_medio"],
            y=[etiquetas[a] for a in resumen.index],
            mode="markers",
            name="Media del árbitro",
            marker=dict(symbol="diamond", size=11, color="black", line=dict(width=1, color="white")),
            hovertemplate="%{y}<br>Media: %{x:.2f}<extra></extra>",
        )
    )

    fig.update_layout(
        height=max(500, 26 * len(resumen) + 150),
        margin=dict(l=220, r=50, t=80, b=60),
        yaxis=dict(categoryorder="array", categoryarray=orden, automargin=True),
    )
    return fig


col_f_arb1, col_f_arb2 = st.columns(2)
with col_f_arb1:
    rondas_arb_sel = st.multiselect("Filtrar Rondas (Índice Arbitral - vacío = todas):", options=ORDEN_RONDAS, default=[])
with col_f_arb2:
    selecciones_todas = sorted(
        list(set(partidos["seleccion_local"].dropna()).union(set(partidos["seleccion_visitante"].dropna())))
    )
    selecciones_arb_sel = st.multiselect("Filtrar Selecciones (Índice Arbitral - vacío = todas):", options=selecciones_todas, default=[])

st.plotly_chart(
    grafico_indice_arbitros(
        rondas=rondas_arb_sel if rondas_arb_sel else None,
        selecciones=selecciones_arb_sel if selecciones_arb_sel else None,
    ),
    use_container_width=True,
)

st.markdown("**Top 10 Árbitros por Índice Medio de Intervención**")
st.dataframe(
    tabla_indice_arbitros(
        rondas=rondas_arb_sel if rondas_arb_sel else None,
        selecciones=selecciones_arb_sel if selecciones_arb_sel else None,
    ).head(10),
    use_container_width=True,
)

with st.expander("📌 Observaciones sobre el Índice de Intervención Arbitral", expanded=True):
    st.markdown(
        """
- **Gran disparidad entre árbitros:** Mientras algunos tienen un valor medio inferior a `1.5`, otros superan el `10.0`.
- **El fenómeno de los árbitros de un solo partido:** La mayoría de los árbitros que solo dirigieron un encuentro en el Mundial tienen un índice de intervención mucho más alto. ¿Quieren tener más protagonismo o "les meten en la nevera" tras un primer partido demasiado polémico/intervencionista y ya no vuelven a ser designados?
- **Los grandes outliers (Índice ≥ 12):** Los 3 partidos con mayor índice son, en orden: **#1 México–Sudáfrica (partido inaugural)**, **#104 la Final (España–Argentina)** y **#92 México–Inglaterra**. Resulta llamativo que citas tan señaladas como el partido inaugural y la final sean donde más intervención arbitral hubo.
        """
    )


# Contraste de hipótesis 2 (Unilateral derecho): Árbitros de 1 partido vs >1 partido
st.subheader("🔬 Verificación por Contraste de Hipótesis (Unilateral): ¿Intervienen más los árbitros de un solo partido?")
st.markdown(
    """
Contrastamos estadísticamente si los árbitros que solo dirigieron **1 partido** ($n=12$) tienen un índice de intervención mayor que la media de los árbitros que dirigieron **más de 1 partido** ($\mu_0$):
- **$H_0$:** El índice medio de los árbitros de un solo partido es igual al del resto ($\mu = \mu_0$).
- **$H_1$:** El índice medio de los árbitros de un solo partido es **mayor** al del resto ($\mu > \mu_0$, contraste unilateral derecho).
    """
)


def contraste_media_greater_streamlit(x, mu_0, alfa=0.05):
    res = stats.ttest_1samp(x, popmean=mu_0, alternative="greater")
    n = len(x)
    x_media = np.mean(x)
    sx = np.std(x, ddof=1)
    t0 = (x_media - mu_0) / (sx / np.sqrt(n))

    gl = n - 1
    T0 = stats.t(gl)
    pvalor = 1 - T0.cdf(t0)
    t_crit_de = T0.ppf(1 - alfa)

    xmin = T0.ppf(0.000001)
    xmax = T0.ppf(1 - 0.000001)
    xs = np.linspace(xmin, xmax, 1000)
    xRA = np.linspace(xmin, t_crit_de, 1000)
    xRRde = np.linspace(t_crit_de, xmax, 1000)

    fig, ax = plt.subplots(figsize=(14, 4.5))
    ax.plot(xs, T0.pdf(xs), linewidth=3, label="Distribución T0 si H0 es cierta")
    ax.fill_between(xRA, T0.pdf(xRA), color="green", alpha=0.5, label=f"Región de Aceptación (1 - α = {1-alfa:.2f})")
    ax.fill_between(xRRde, T0.pdf(xRRde), color="red", alpha=0.5, label=f"Región de Rechazo P(T0 > {t_crit_de:.2f}) = {alfa:.2f}")
    ax.vlines(t0, 0, np.max(T0.pdf(xs)), color="black", linewidth=2.5, label=f"Estadístico observado t0 = {t0:.3f}")
    ax.hlines(-0.02, xmin, t_crit_de, color="green", linewidth=4, label=f"RA: (-∞, {t_crit_de:.2f}]")
    ax.hlines(-0.02, t_crit_de, xmax, color="red", linewidth=4, label="RR (der)")
    ax.set_title("Distribución del estadístico de contraste T0 (Unilateral Derecho - Árbitros de 1 partido)")
    ax.set_xlabel("T0")
    ax.legend(loc="upper left", fontsize=8)

    return res, t0, pvalor, x_media, fig


n_partidos_arbitro = datos_partidos.groupby("arbitro_partido")["index_partido"].transform("count")
indice_un_partido = datos_partidos.loc[n_partidos_arbitro == 1, "indice_intervencion"]
mu_0_arbitros = datos_partidos.loc[n_partidos_arbitro > 1, "indice_intervencion"].mean()

res_c2, t0_c2, pval_c2, media_un_p, fig_c2 = contraste_media_greater_streamlit(indice_un_partido, mu_0_arbitros)

a_c1, a_c2, a_c3, a_c4 = st.columns(4)
a_c1.metric("Media Árbitros >1 partido (μ0)", f"{mu_0_arbitros:.2f}")
a_c2.metric("Media Árbitros 1 partido (n=12)", f"{media_un_p:.2f}")
a_c3.metric("Estadístico t0", f"{t0_c2:.3f}")
a_c4.metric("p-valor (unilateral)", f"{pval_c2:.3f}")

st.pyplot(fig_c2)
# Así el fondo es amarillento
st.warning(
    f"**Conclusión del Contraste 2:** Como `p-valor = {pval_c2:.3f} < α = 0.05`, **se rechaza $H_0$ al 5% de significación**: los árbitros de un solo partido tienen un índice significativamente mayor de intervención que los que han arbitrado más de uno. *(Matiz: $n=12$ es una muestra pequeña y el índice presenta cierta asimetría, por lo que es un resultado muy ilustrativo de la hipótesis de 'la nevera' o el afán de protagonismo)*."
)


# Severidad de Árbitros por Selección y Coincidencias
st.subheader("Árbitros Más y Menos Severos por Selección y Coincidencias")


def severidad_arbitros_seleccion(seleccion, rondas=None):
    df = filtrar_partidos(rondas, seleccion)
    resumen = df.groupby("arbitro_partido").agg(
        partidos=("index_partido", "count"),
        indice_medio=("indice_intervencion", "mean"),
    )
    return resumen.sort_values(["indice_medio", "partidos"], ascending=[True, False]).round(2)


def grafico_arbitros_seleccion(seleccion, rondas=None):
    df = filtrar_partidos(rondas, seleccion)
    df = df.sort_values("indice_intervencion")
    df["etiqueta"] = df["arbitro_partido"] + " – " + df["partido"]

    minimo = df["indice_intervencion"].min()
    maximo = df["indice_intervencion"].max()

    def asignar_como_de_severo(row):
        if row["indice_intervencion"] == maximo:
            return "Más severo"
        elif row["indice_intervencion"] == minimo:
            return "Menos severo"
        return "Intermedio"

    df["severidad"] = df.apply(asignar_como_de_severo, axis=1)

    fig = px.bar(
        data_frame=df,
        x="indice_intervencion",
        y="etiqueta",
        orientation="h",
        color="severidad",
        hover_name="etiqueta_partido",
        hover_data={"ronda": True, "tarjetas": True, "etiqueta": False, "severidad": False},
        labels={
            "indice_intervencion": "Índice de Intervención Arbitral",
            "etiqueta": "Árbitro – partido",
            "ronda": "Ronda",
            "tarjetas": "Tarjetas",
            "severidad": "",
        },
        color_discrete_map={"Menos severo": "#2ecc71", "Más severo": "#e74c3c", "Intermedio": "#95a5a6"},
        title=f"Árbitros de los partidos de {seleccion} (de menos a más severo)",
    )
    fig.update_layout(yaxis=dict(categoryorder="array", categoryarray=df["etiqueta"].tolist()))
    return fig


def tabla_severidad_selecciones(rondas=None):
    selecciones = sorted(
        list(set(partidos["seleccion_local"].dropna()).union(set(partidos["seleccion_visitante"].dropna())))
    )
    filas = []
    for seleccion in selecciones:
        s = severidad_arbitros_seleccion([seleccion], rondas)
        if s.empty:
            continue
        menos = s.iloc[0]
        mas = s.iloc[-1]
        filas.append(
            {
                "seleccion": seleccion,
                "partidos": int(s["partidos"].sum()),
                "arbitro_menos_severo": s.index[0],
                "indice_menos_severo": menos["indice_medio"],
                "arbitro_mas_severo": s.index[-1],
                "indice_mas_severo": mas["indice_medio"],
            }
        )
    return pd.DataFrame(filas)


def coincidencias_arbitros(rondas=None):
    tabla = tabla_severidad_selecciones(rondas)
    menos = tabla["arbitro_menos_severo"].value_counts().rename("veces_menos_severo")
    mas = tabla["arbitro_mas_severo"].value_counts().rename("veces_mas_severo")
    tabla_coincidencias = pd.concat([menos, mas], axis=1).fillna(0).astype(int)
    tabla_coincidencias["partidos_arbitrados"] = tabla_coincidencias.index.map(
        filtrar_partidos(rondas)["arbitro_partido"].value_counts()
    )
    return tabla_coincidencias.sort_values(["veces_mas_severo", "veces_menos_severo"], ascending=False)


seleccion_sev = st.selectbox(
    "Selecciona un país para analizar la severidad arbitral en sus partidos:",
    options=selecciones_todas,
    index=selecciones_todas.index("Spain") if "Spain" in selecciones_todas else 0,
)

col_sev1, col_sev2 = st.columns([2, 1])
with col_sev1:
    st.plotly_chart(grafico_arbitros_seleccion([seleccion_sev]), use_container_width=True)
with col_sev2:
    st.markdown(f"**Resumen de árbitros para {seleccion_sev}**")
    st.dataframe(severidad_arbitros_seleccion([seleccion_sev]), use_container_width=True)

col_coinc1, col_coinc2 = st.columns(2)
with col_coinc1:
    st.markdown("**Árbitro menos y más severo para cada Selección**")
    st.dataframe(tabla_severidad_selecciones(), use_container_width=True)
with col_coinc2:
    st.markdown("**Coincidencias de Árbitros (Veces más / menos severo)**")
    st.dataframe(coincidencias_arbitros().head(12), use_container_width=True)

with st.expander("📌 Observaciones Finales sobre Severidad y Coincidencias Arbitrales", expanded=True):
    st.markdown(
        """
- **Coincidencias en el más severo (Vincic y Barton):** Slavko Vincic e Iván Barton aparecen como el árbitro "más severo" en **4 selecciones cada uno** habiendo arbitrado 4 partidos. Sin embargo, esto se explica porque **un mismo partido cuenta para las dos selecciones implicadas** (por ejemplo, la Final con Vincic e índice `12.2` lo convierte automáticamente en el árbitro más severo tanto para España como para Argentina) y porque las selecciones eliminadas en Fase de Grupos solo tuvieron 3 árbitros distintos. En conclusión, no hay evidencia de que exista un árbitro sistemáticamente más duro con selecciones concretas.
- **Qué mide realmente el Índice:** Dado que los goles ponderan `0.2` y apenas hubo `15` revisiones de VAR en todo el Mundial, el índice mide fundamentalmente la **tendencia tarjetera del árbitro**, dejando fuera aspectos intangibles (faltas menores señaladas, ventaja, tiempo añadido) que no recogen los datasets oficiales.
        """
    )
