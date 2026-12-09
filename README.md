# Análisis del Mundial 2026 · Adquisición y Visualización de Datos

Proyecto Colaborativo de la asignatura Adquisición y Visualización de Datos (Grado IMAT, Comillas ICAI, curso 2026/27). Grupo 15: Antonio Díaz Ballesteros y Pablo Ibarrarán Olivares.

El proyecto analiza los partidos, eventos y jugadores del Mundial 2026 en cuatro bloques: limpieza de datos, análisis visual con Plotly y Streamlit, cuadro de mando en Power BI y enriquecimiento con datos de APIs (football-data.org y OpenStreetMap).

## Instalación

```bash
python -m venv .venv
source .venv/bin/activate        # En Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Todos los comandos se ejecutan desde la raíz del repositorio.

## Orden de ejecución

| Paso | Bloque | Comando | Qué hace |
|---|---|---|---|
| 1 | Bloque 1 | `python bloque1_limpieza_datos_grupo_15.py` | Lee los CSV de `datasetsWC26/`, limpia e imputa los datos y genera `datasets_limpios/partidosWC26.xlsx`, `eventosWC26.xlsx` y `jugadoresWC2026.xlsx` |
| 2 | Bloque 2 | `streamlit run final.py` | Dashboard con los tres análisis (Ventanas de Partidos, Rendimiento de Jugadores Clave e Impacto Arbitral) y sus conclusiones |
| 3 | Bloque 3 | Abrir `bloque3_terminado_grupo15.pbix` en Power BI Desktop | Cuadro de mando por Selección |
| 4 | Bloque 4 | `jupyter notebook bloque4_v21.ipynb` | Descarga las plantillas de football-data.org y analiza fechas de nacimiento y las 5 grandes ligas (necesita token, ver abajo) |
| 5 | Bloque 4 | `python geocodificar_estadios.py` | Lee `estadios_mundial.xlsx`, consulta OpenStreetMap (Nominatim) y guarda latitud y longitud en `estadios.csv` |
| 6 | Bloque 4 | `streamlit run bloque4.py` | Mapa de Norteamérica con cada estadio como burbuja (tamaño = partidos jugados, color = goles marcados) y selector de ronda |

En la raíz se incluye también una copia de los tres Excel del Bloque 1, de modo que los pasos 2 y 6 funcionan aunque no se haya ejecutado el paso 1. Si existe `datasets_limpios/`, se usa esa versión.

`estadios.csv` ya está en el repositorio, así que el paso 5 solo es necesario para regenerar las coordenadas. `geocodificar_estadios.py` acepta otro Excel con una columna `stadium_name`: `python geocodificar_estadios.py otro_fichero.xlsx salida.csv`.

## Token de football-data.org (Bloque 4)

El notebook `bloque4_v21.ipynb` lee el token de un fichero `.env`, que no se sube al repositorio. Para ejecutarlo:

1. Regístrese gratis en https://www.football-data.org/ y copie el token que llega por correo.
2. Cree en la raíz del repositorio un fichero `.env` con esta línea:
   ```
   FD_TOKEN=su_token
   ```
3. Ejecute el notebook desde el principio. La primera celda de descarga guarda las respuestas de la API en `data/*.json`, y el resto del notebook trabaja sobre esos ficheros.

## Estructura del repositorio

| Fichero o carpeta | Contenido |
|---|---|
| `datasetsWC26/` | CSV originales del enunciado |
| `bloque1_limpieza_datos_grupo_15.py` | Bloque 1: script de limpieza (entregable) |
| `bloque1_version_ipynb.ipynb` | Bloque 1: versión notebook con la exploración y las justificaciones |
| `partidosWC26.xlsx`, `eventosWC26.xlsx`, `jugadoresWC2026.xlsx` | Resultados del Bloque 1 |
| `final.py` | Bloque 2: dashboard de Streamlit (entregable) |
| `bloque_2_apartados_2_3.ipynb`, `bloque_2_apartado_3.ipynb` | Bloque 2: notebooks de trabajo con los análisis y contrastes de hipótesis |
| `bloque3_terminado_grupo15.pbix` | Bloque 3: cuadro de mando de Power BI |
| `bloque4_v21.ipynb` | Bloque 4: API de football-data.org |
| `geocodificar_estadios.py`, `estadios_mundial.xlsx`, `estadios.csv` | Bloque 4: geolocalización de estadios con OpenStreetMap |
| `bloque4.py` | Bloque 4: mapa interactivo de estadios |
| `funciones.py` | Funciones auxiliares compartidas |
| `notebook.ipynb`, `matches_2026.xlsx` | Exploración inicial de los datos |

## Flujo de trabajo con Git

Cada cambio se desarrolla en una rama propia y se integra en `main` mediante una pull request revisada por el otro miembro del grupo.
