import streamlit as st

# Configuración de la página
st.set_page_config(page_title="Warehouse Web App", page_icon="🛠️", layout="wide")


# Páginas
home = st.Page(
    "pages/Home.py",
    title="INICIO",
)

create_structure = st.Page(
    "pages/Modelling.py",
    title="CREAR ESTRUCTURA",
)

manage_structures = st.Page(
    "pages/Structure_Edit.py",
    title="EDITAR ESTRUCTURAS",
)

process_data = st.Page(
    "pages/Process_Data.py",
    title="PROCESAR DATOS",
)

generate_dataframe = st.Page(
    "pages/Generate_Dataframe.py",
    title="GENERAR DATAFRAME",
)

qr_code = st.Page(
    "pages/Qr_Codes.py",
    title="CÓDIGOS QR",
)

location_labels = st.Page(
    "pages/Locations_Labels.py",
    title="ETIQUETAS DE LOCALIZACIÓN",
)

productivity = st.Page(
    "pages/Productivity_Dashboard.py",
    title="PRODUCTIVIDAD",
)

occupation = st.Page(
    "pages/Ocupation_Dashboard.py",
    title="OCUPACIÓN DEL ALMACÉN",
)


# Navegación
pg = st.navigation(
    {
        "": [
            home,
        ],

        "MODELLING": [
            create_structure,
            manage_structures,
        ],

        "DATOS": [
            process_data,
            generate_dataframe,
        ],

        "ETIQUETAS": [
            qr_code,
            location_labels,
        ],
        
        "REPORTES": [
            productivity,
            occupation,
        ],
    }
    ,position="top"
)

# Ejecutar 
pg.run()

# Pie de página
st.markdown(
    """
    <div style="
        margin-top: 3rem;
        padding: 1rem 0;
        border-top: 1px solid rgba(128, 128, 128, 0.25);
        text-align: center;
        color: #8A9299;
        font-size: 0.75rem;
        letter-spacing: 0.3px;
    ">
        Warehouse Web App
        <span style="padding: 0 6px;">|</span>
        Developed by Antonio Ramírez <strong> © 2026</strong>
    </div>
    """,
    unsafe_allow_html=True,
)