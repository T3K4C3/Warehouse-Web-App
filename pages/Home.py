import streamlit as st

# Configuración de la página
st.set_page_config(page_title="Inicio", page_icon="🛠️", layout="wide")

st.markdown(
    """
    <div style="
        height: 60vh;
        display: flex;
        justify-content: center;
        align-items: center;
    ">
        <div style="text-align: center;">
            <div style="font-size: 65px;">🛠️</div>
            <h1>Warehouse Web App</h1>
        </div>
    </div>
    """,
    unsafe_allow_html=True
)