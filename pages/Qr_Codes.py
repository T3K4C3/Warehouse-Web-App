import streamlit as st
from datetime import datetime
import tempfile
from pathlib import Path

st.set_page_config(page_title="Códigos QRs", page_icon="🛠️", layout="wide")

st.title("CÓDIGOS QR")
st.divider()

excel_file = st.file_uploader("Archivo con los datos", type=["xlsx"], help="El archivo necesita las columnas DATA y TEXT", accept_multiple_files=False)

col1, col2 = st.columns(2)
with col1:
    columns = st.number_input("Columnas por página", min_value=1, max_value=10, value=2, step=1)

with col2:
    rows = st.number_input("Filas por página", min_value=1, max_value=20, value=5, step=1)


page_title = st.text_input("Titulo de la página", value="", help="Lo puedes dejar vacío si no quieres titulo.")

pdf_title = st.text_input("Nombre del PDF", value="", placeholder="CodeQR", help="Lo puedes dejar vacío y se descargará como 'CodeQR_{timestamp}.pdf'")

generate_button = st.button("GENERAR PDF", type="primary", width="stretch")

if generate_button:
    if excel_file is None:
        st.error("Falta el archivo de datos")
        st.stop()

    if columns <= 0 or rows <= 0:
        st.error("Las columnas y filas deben ser mayor que 0")
        st.stop()

    stamp = datetime.now().strftime("%d-%m-%Y")
    
    pdf_filename = Path(f"{pdf_title}_{stamp}".strip()).name or f"CodeQR_{stamp}"
    if Path(pdf_filename).suffix.lower() != ".pdf":
        pdf_filename += ".pdf"

    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)
        excel_path = (temp_path / excel_file.name)

        pdf_path = temp_path / pdf_filename
        with open(excel_path, "wb") as file:
            file.write(excel_file.getbuffer())

        try:

            from engine.qr_label import (generate_qr_pdf,)

            generate_qr_pdf(str(excel_path), str(pdf_path), int(columns), int(rows), page_title)

            with open(pdf_path, "rb") as file:

                pdf_bytes = file.read()

            st.session_state["qr_pdf"] = pdf_bytes

            st.session_state["qr_filename"] = pdf_filename
            st.success("PDF generado con éxito.")

        except Exception as exc:
            st.error(f"Error: {exc}")

if "qr_pdf" in st.session_state:

    st.download_button(label="DESCARGAR PDF", data=st.session_state["qr_pdf"], file_name=st.session_state["qr_filename"], mime="application/pdf", width="stretch")