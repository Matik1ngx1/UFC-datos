import streamlit as st
import pandas as pd
import plotly.express as px

# Configuración general de la página (Instancia 1)
st.set_page_config(page_title="Dashboard UFC 1994-2026", layout="wide")


# ---------------------------------------------------------
# 1. CARGA Y PREPARACIÓN DE DATOS (Organizado en funciones)
# ---------------------------------------------------------
@st.cache_data
def cargar_y_limpiar_datos(ruta_csv):
    """Carga el CSV con ruta relativa, revisa duplicados/nulos y crea variables útiles."""
    df = pd.read_csv(ruta_csv)

    # Eliminar filas completamente duplicadas si existen
    df = df.drop_duplicates()

    # Normalizar nombres de columnas a minúsculas para evitar errores de escritura
    df.columns = [col.strip().lower() for col in df.columns]

    # Convertir fecha a formato datetime y extraer el año
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        df["year"] = df["date"].dt.year
    else:
        df["year"] = 2024  # Respaldo en caso de columna con otro nombre

    # Limpiar categoría de peso y método de victoria
    if "weight_class" in df.columns:
        df["weight_class"] = df["weight_class"].fillna("Sin categoría")
    if "method" in df.columns:
        df["method"] = df["method"].fillna("Desconocido")

    # Eliminar filas sin año válido para mantener coherencia en gráficos temporales
    df = df.dropna(subset=["year"])
    df["year"] = df["year"].astype(int)

    return df


def calcular_top_rachas(df, top_n=6):
    """Calcula las mayores rachas de victorias consecutivas por peleador."""
    # Verifica si el CSV trae columnas de peleador rojo/azul y ganador
    col_r = next((c for c in ["r_fighter", "red_fighter", "r_name"] if c in df.columns), None)
    col_b = next((c for c in ["b_fighter", "blue_fighter", "b_name"] if c in df.columns), None)
    col_w = next((c for c in ["winner", "win_by"] if c in df.columns), None)

    if not (col_r and col_b and col_w):
        return pd.DataFrame()

    # Ordenar cronológicamente para contar rachas reales pelea a pelea
    df_ord = df.sort_values("date") if "date" in df.columns else df.copy()
    racha_actual = {}
    racha_maxima = {}

    for _, fila in df_ord.iterrows():
        rojo = fila[col_r]
        azul = fila[col_b]
        ganador = str(fila[col_w]).strip()

        # Determinar quién ganó el combate
        if ganador == rojo or ganador.lower() == "red":
            g, p = rojo, azul
        elif ganador == azul or ganador.lower() == "blue":
            g, p = azul, rojo
        else:
            # Empate o No Contest: reinicia la racha oficial de ambos
            racha_actual[rojo] = 0
            racha_actual[azul] = 0
            continue

        racha_actual[g] = racha_actual.get(g, 0) + 1
        if racha_actual[g] > racha_maxima.get(g, 0):
            racha_maxima[g] = racha_actual[g]
        racha_actual[p] = 0

    df_rachas = (
        pd.DataFrame(list(racha_maxima.items()), columns=["Peleador", "Racha Máxima"])
        .sort_values(by="Racha Máxima", ascending=False)
        .head(top_n)
    )
    return df_rachas


# ---------------------------------------------------------
# 2. INTERFAZ Y CONTROLES DE USUARIO
# ---------------------------------------------------------
st.title("Análisis Histórico de Combates UFC (1994 - 2026)")  # Instancia 2

st.markdown(  # Instancia 3
    """
    **Propósito:** Explorar la evolución histórica de los combates, métodos de victoria y rachas 
    de los peleadores más dominantes de la UFC.  
    **Fuente de datos:** [UFC Datasets 1994-2026 en Kaggle](https://kaggle.com)  
    **Instrucciones:** Usa los filtros de la barra lateral izquierda para segmentar por categoría de peso, 
    rango de años o método de victoria. Todas las métricas, tablas y gráficos se actualizarán automáticamente.
    """
)

# Cargar datos con ruta relativa
try:
    df_ufc = cargar_y_limpiar_datos("UFC.csv")
except FileNotFoundError:
    st.error("No se encontró el archivo 'UFC.csv' en la carpeta del proyecto.")
    st.stop()

# Barra lateral con filtros (Instancia 4)
st.sidebar.header("Filtros de Exploración")

# Filtro 1: Categoría de peso (Entrada tipo 1: multiselect - Instancia 5)
categorias = sorted(df_ufc["weight_class"].unique())
seleccion_peso = st.sidebar.multiselect(
    "Categoría de peso:",
    options=categorias,
    default=categorias[:3] if len(categorias) >= 3 else categorias,
)

# Filtro 2: Rango de años (Entrada tipo 2: slider - Instancia 6)
anio_min, anio_max = int(df_ufc["year"].min()), int(df_ufc["year"].max())
rango_anios = st.sidebar.slider(
    "Rango de años:", min_value=anio_min, max_value=anio_max, value=(2010, anio_max)
)

# Filtro 3: Método de victoria (Entrada tipo 3: selectbox - Instancia 7)
metodos = ["Todos"] + sorted(df_ufc["method"].unique().tolist())
seleccion_metodo = st.sidebar.selectbox("Método de victoria:", options=metodos)

# Control extra: Checkbox para mostrar datos crudos (Entrada tipo 4 - Instancia 8)
mostrar_tabla = st.sidebar.checkbox("Mostrar tabla de peleas filtradas", value=True)

# Aplicar filtros al DataFrame
df_filtrado = df_ufc[
    (df_ufc["weight_class"].isin(seleccion_peso))
    & (df_ufc["year"].between(rango_anios[0], rango_anios[1]))
]
if seleccion_metodo != "Todos":
    df_filtrado = df_filtrado[df_filtrado["method"] == seleccion_metodo]

# Validación por si la combinación de filtros deja 0 filas
if df_filtrado.empty:
    st.warning("No hay peleas que coincidan con los filtros seleccionados. Amplía tu búsqueda.")
    st.stop()

# ---------------------------------------------------------
# 3. INDICADORES CALCULADOS (Métricas)
# ---------------------------------------------------------
col1, col2, col3 = st.columns(3)  # Instancia 9 (columnas)

total_peleas = len(df_filtrado)
finalizaciones = df_filtrado["method"].str.contains("KO|TKO|SUB", case=False, na=False).sum()
tasa_finalizacion = (finalizaciones / total_peleas) * 100

col1.metric("Total de Peleas Analizadas", f"{total_peleas:,}")  # Instancia 10
col2.metric("Peleas Finalizadas (KO/Sub)", f"{finalizaciones:,}")  # Instancia 11
col3.metric("Tasa de Finalización", f"{tasa_finalizacion:.1f} %")  # Instancia 12

# ---------------------------------------------------------
# 4. VISUALIZACIONES (3 tipos de gráficos distintos)
# ---------------------------------------------------------
tab1, tab2, tab3 = st.tabs(["Métodos y Tendencia", "Rachas Históricas", "Comparativa Física"])  # Instancia 13

with tab1:
    c_izq, c_der = st.columns(2)

    # GRÁFICO 1: Barras (Métodos de victoria)
    conteo_metodos = df_filtrado["method"].value_counts().reset_index()
    conteo_metodos.columns = ["Método", "Cantidad"]
    fig_barras = px.bar(
        conteo_metodos.head(8),
        x="Método",
        y="Cantidad",
        title="Distribución de Victorias por Método",
        labels={"Método": "Método de Victoria", "Cantidad": "Número de Peleas"},
        color="Método",
    )
    c_izq.plotly_chart(fig_barras, use_container_width=True)  # Instancia 14

    # GRÁFICO 2: Líneas (Evolución de peleas por año)
    peleas_anio = df_filtrado.groupby("year").size().reset_index(name="Cantidad")
    fig_lineas = px.line(
        peleas_anio,
        x="year",
        y="Cantidad",
        markers=True,
        title="Evolución Anual de Combates",
        labels={"year": "Año del Evento", "Cantidad": "Peleas Registradas"},
    )
    c_der.plotly_chart(fig_lineas, use_container_width=True)

with tab2:
    st.subheader("Top Peleadores por Racha de Victorias Consecutivas")
    top_n = st.slider("Cantidad de peleadores a mostrar en el ranking:", 3, 15, 6)  # Instancia 15
    df_top_rachas = calcular_top_rachas(df_filtrado, top_n=top_n)

    if not df_top_rachas.empty:
        fig_rachas = px.bar(
            df_top_rachas,
            x="Racha Máxima",
            y="Peleador",
            orientation="h",
            title=f"Top {top_n} Mayores Rachas de Victorias (Según filtros activos)",
            labels={"Racha Máxima": "Victorias Consecutivas", "Peleador": "Peleador"},
            text="Racha Máxima",
        )
        fig_rachas.update_layout(yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(fig_rachas, use_container_width=True)
    else:
        st.info("Verifica los nombres de columnas de peleadores en tu versión del CSV.")

with tab3:
    # GRÁFICO 3: Dispersión (Scatter) buscando columnas numéricas disponibles
    cols_num = [c for c in df_filtrado.select_dtypes(include="number").columns if c != "year"]
    if len(cols_num) >= 2:
        ejex = st.selectbox("Variable Eje X:", cols_num, index=0)
        ejey = st.selectbox("Variable Eje Y:", cols_num, index=1)
        fig_scatter = px.scatter(
            df_filtrado.sample(min(500, len(df_filtrado))),
            x=ejex,
            y=ejey,
            color="weight_class",
            title=f"Relación entre {ejex} y {ejey}",
            labels={ejex: ejex.upper(), ejey: ejey.upper(), "weight_class": "División"},
        )
        st.plotly_chart(fig_scatter, use_container_width=True)

# ---------------------------------------------------------
# 5. TABLA DE DATOS FILTRADOS
# ---------------------------------------------------------
if mostrar_tabla:
    st.subheader("Detalle de Combates Filtrados")
    st.dataframe(df_filtrado.head(100), use_container_width=True)  # Instancia 16

