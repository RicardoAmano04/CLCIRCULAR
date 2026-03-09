import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
from datetime import datetime

# =========================
# Carga de datos
# =========================
@st.cache_data
def load_data():
    farma = pd.read_excel("Farma_Imports_BBDD_Final.xlsx", sheet_name=None)
    df_total = farma["Imports_Total_Mensual"]
    df_total["Fecha"] = pd.to_datetime(df_total["Fecha"])

    df_mun = pd.read_excel("Imports-by-Municipality-2024-Click-on-the-Visualization-to-Select.xlsx")
    df_mun.columns = [c.strip().replace(" ", "_") for c in df_mun.columns]

    return df_total, df_mun

df_total, df_mun = load_data()

# =========================
# Utilidades
# =========================
def aggregate_time(df, freq="M"):
    tmp = df.copy().set_index("Fecha")
    if freq == "M":
        agg = tmp["Imports_Total"].resample("M").sum()
    elif freq == "Q":
        agg = tmp["Imports_Total"].resample("Q").sum()
    else:
        agg = tmp["Imports_Total"].resample("A").sum()
    agg = agg.reset_index()
    agg["Año"] = agg["Fecha"].dt.year
    return agg

def naive_forecast(df, horizon_months=24):
    last_date = df["Fecha"].max()
    last_value = df.loc[df["Fecha"] == last_date, "Imports_Total"].iloc[0]
    future_dates = pd.date_range(
        start=last_date + pd.offsets.MonthBegin(1),
        periods=horizon_months,
        freq="MS"
    )
    df_forecast = pd.DataFrame({
        "Fecha": future_dates,
        "Imports_Total": [last_value] * horizon_months
    })
    df_forecast["Año"] = df_forecast["Fecha"].dt.year
    df_forecast["Mes"] = df_forecast["Fecha"].dt.month
    return df_forecast

def compute_kpis(df):
    df = df.sort_values("Fecha")
    total_2024 = df[df["Año"] == 2024]["Imports_Total"].sum()
    first = df.iloc[0]["Imports_Total"]
    last = df.iloc[-1]["Imports_Total"]
    n_years = df["Año"].max() - df["Año"].min()
    if n_years > 0 and first > 0:
        cagr = (last / first) ** (1 / n_years) - 1
    else:
        cagr = np.nan
    volatility = df["Imports_Total"].pct_change().std()
    return total_2024, cagr, volatility

# =========================
# Config general
# =========================
st.set_page_config(
    page_title="Farma Imports Observatory",
    layout="wide",
)

PAGES = ["🏠 Resumen", "📈 Serie de tiempo", "📊 Destinos 2024", "🧪 Forecast simple"]

st.sidebar.title("Farma Imports Observatory")
page = st.sidebar.radio("Navegación", PAGES)

# =========================
# Página 0 – Resumen
# =========================
if page == "🏠 Resumen":
    st.title("Farma Imports Observatory – México")
    st.markdown(
        "Evolución de las importaciones farmacéuticas de México, "
        "sus principales destinos municipales y proyecciones simples."
    )

    total_2024, cagr, volatility = compute_kpis(df_total)
    col1, col2, col3 = st.columns(3)
    col1.metric("Total importado 2024", f"{total_2024:,.0f}")
    col2.metric("CAGR 2006–2024", f"{cagr*100:.2f} %" if not np.isnan(cagr) else "N/D")
    col3.metric("Volatilidad mensual", f"{volatility*100:.2f} %" if not np.isnan(volatility) else "N/D")

    st.subheader("Top 10 municipios por Trade Value (2024)")
    df_top10 = df_mun.sort_values("Trade_Value", ascending=False).head(10)
    fig_bar = px.bar(
        df_top10,
        x="Trade_Value",
        y="Municipality",
        orientation="h",
        color="State",
        title="Top 10 municipios por Trade Value – 2024",
        labels={"Trade_Value": "Trade Value", "Municipality": "Municipio"}
    )
    fig_bar.update_layout(yaxis=dict(autorange="reversed"))
    st.plotly_chart(fig_bar, use_container_width=True)
    st.dataframe(df_top10[["Nation", "State", "Municipality", "Trade_Value", "Share"]])

# =========================
# Página 1 – Serie de tiempo
# =========================
elif page == "📈 Serie de tiempo":
    st.title("Serie de tiempo de importaciones totales")

    st.sidebar.subheader("Filtros de serie de tiempo")
    min_year = int(df_total["Año"].min())
    max_year = int(df_total["Año"].max())
    year_range = st.sidebar.slider("Rango de años", min_year, max_year, (min_year, max_year), step=1)
    freq_label = st.sidebar.radio("Frecuencia", ["Mensual", "Trimestral", "Anual"])

    freq = {"Mensual": "M", "Trimestral": "Q", "Anual": "A"}[freq_label]
    df_total_filtered = df_total[(df_total["Año"] >= year_range[0]) & (df_total["Año"] <= year_range[1])]
    df_agg = aggregate_time(df_total_filtered, freq=freq)

    st.subheader(f"Importaciones totales ({freq_label})")
    fig_ts = px.line(
        df_agg,
        x="Fecha",
        y="Imports_Total",
        title=f"Importaciones farmacéuticas – {freq_label}",
        labels={"Fecha": "Fecha", "Imports_Total": "Importaciones Totales"}
    )
    st.plotly_chart(fig_ts, use_container_width=True)
    st.dataframe(df_agg)

# =========================
# Página 2 – Destinos 2024
# =========================
elif page == "📊 Destinos 2024":
    st.title("Principales destinos municipales – 2024")

    st.sidebar.subheader("Filtros de destinos")
    estados = ["Todos"] + sorted(df_mun["State"].unique().tolist())
    estado_sel = st.sidebar.selectbox("Estado", estados)

    if estado_sel == "Todos":
        df_m = df_mun.copy()
    else:
        df_m = df_mun[df_mun["State"] == estado_sel]

    top_n = st.sidebar.slider("Número de municipios a mostrar", 5, 30, 15, step=1)
    df_m = df_m.sort_values("Trade_Value", ascending=False)
    df_top = df_m.head(top_n)

    st.subheader(f"Top {top_n} municipios por Trade Value – 2024")
    fig = px.bar(
        df_top,
        x="Trade_Value",
        y="Municipality",
        orientation="h",
        color="State",
        title=f"Top {top_n} municipios por Trade Value – 2024",
        labels={"Trade_Value": "Trade Value", "Municipality": "Municipio"}
    )
    fig.update_layout(yaxis=dict(autorange="reversed"))
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(df_top[["Nation", "State", "Municipality", "Trade_Value", "Share"]])

# =========================
# Página 3 – Forecast simple
# =========================
elif page == "🧪 Forecast simple":
    st.title("Forecast simple de importaciones totales")

    st.sidebar.subheader("Parámetros de forecast")
    horizon = st.sidebar.slider("Horizonte (meses)", 12, 36, 24, step=6)

    df_forecast = naive_forecast(df_total, horizon_months=horizon)

    df_hist = df_total[["Fecha", "Imports_Total"]].copy()
    df_hist["Tipo"] = "Histórico"
    df_forecast_plot = df_forecast[["Fecha", "Imports_Total"]].copy()
    df_forecast_plot["Tipo"] = "Forecast"

    df_plot = pd.concat([df_hist, df_forecast_plot], ignore_index=True)

    st.subheader("Serie histórica + forecast naive")
    fig_f = px.line(
        df_plot,
        x="Fecha",
        y="Imports_Total",
        color="Tipo",
        title="Importaciones totales: histórico vs forecast naive",
        labels={"Fecha": "Fecha", "Imports_Total": "Importaciones Totales"}
    )
    st.plotly_chart(fig_f, use_container_width=True)
    st.dataframe(df_forecast)
