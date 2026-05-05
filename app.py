import streamlit as st
import asyncio
import pandas as pd
from bot_logic import BinanceScanner, human_format
import time
from datetime import datetime

st.set_page_config(page_title="Binance Futures Scanner", layout="wide", page_icon="📈")

# Custom CSS
st.markdown("""
    <style>
    .main {
        background-color: #0e1117;
    }
    .stDataFrame {
        border: 1px solid #30363d;
        border-radius: 5px;
    }
    </style>
    """, unsafe_allow_html=True)

st.title("📈 Binance Futures Signal Scanner")
st.markdown("Escaner de señales basado en reversión a la media y movimientos rápidos.")

# Sidebar Configuration
st.sidebar.header("⚙️ Configuración")
variacion = st.sidebar.slider("Variación 30m (%)", 0.5, 20.0, 5.0, 0.5, help="Cambio de precio en los últimos 30 min")
variacion_100 = st.sidebar.slider("Variación < 100M Vol (%)", 1.0, 30.0, 7.0, 0.5, help="Cambio de precio para monedas con poco volumen")
variacionfast = st.sidebar.slider("Variación Rápida 2m (%)", 0.1, 10.0, 2.0, 0.1, help="Cambio de precio en los últimos 2 min")
refresh_rate = st.sidebar.slider("Refresco (segundos)", 5, 60, 30, 5)

config = {
    'variacion': variacion,
    'variacion_100': variacion_100,
    'variacionfast': variacionfast
}

# Initialize state for signals history
if 'history' not in st.session_state:
    st.session_state.history = pd.DataFrame(columns=[
        "Hora", "Símbolo", "Tipo", "Variación %", "Volumen", "Precio Max", "Precio Min", "Enlace"
    ])

scanner = BinanceScanner()

# Main UI layout
col_status, col_last_update = st.columns([1, 1])

with col_status:
    status_placeholder = st.empty()
with col_last_update:
    last_update_placeholder = st.empty()

st.subheader("🔔 Señales Recientes")
signals_placeholder = st.empty()

st.divider()

st.subheader("📜 Historial de Señales (Últimas 100)")
history_placeholder = st.empty()

async def run_scanner():
    while True:
        status_placeholder.info("🔍 Escaneando mercado...")
        try:
            signals = await scanner.scan(config)

            if signals:
                new_signals_data = []
                for s in signals:
                    binance_url = f"https://www.binance.com/es/futures/{s['symbol']}"
                    new_signals_data.append({
                        "Hora": s['time'],
                        "Símbolo": s['symbol'],
                        "Tipo": s['type'],
                        "Variación %": s['variation'],
                        "Volumen": human_format(s['volume']),
                        "Precio Max": s['high'],
                        "Precio Min": s['low'],
                        "Enlace": binance_url
                    })

                new_df = pd.DataFrame(new_signals_data)

                # Show current signals with clickable links (using st.column_config)
                signals_placeholder.dataframe(
                    new_df,
                    column_config={
                        "Enlace": st.column_config.LinkColumn("Ver en Binance")
                    },
                    use_container_width=True,
                    hide_index=True
                )

                # Update history (avoid duplicate signals in the same second/symbol)
                combined = pd.concat([new_df, st.session_state.history]).drop_duplicates(subset=["Hora", "Símbolo"]).iloc[:100]
                st.session_state.history = combined
                history_placeholder.dataframe(
                    st.session_state.history,
                    column_config={
                        "Enlace": st.column_config.LinkColumn("Ver en Binance")
                    },
                    use_container_width=True,
                    hide_index=True
                )
            else:
                signals_placeholder.write("No se detectaron señales en este ciclo.")

            last_update_placeholder.success(f"✅ Última actualización: {datetime.now().strftime('%H:%M:%S')}")

        except Exception as e:
            st.error(f"❌ Error en el escaneo: {e}")

        status_placeholder.info(f"⏳ Esperando {refresh_rate} segundos...")
        await asyncio.sleep(refresh_rate)

# Streamlit workaround for running async loop
if __name__ == "__main__":
    try:
        asyncio.run(run_scanner())
    except Exception as e:
        # This handles cases where the event loop is already running or closed
        st.error(f"Error en la ejecución: {e}")
