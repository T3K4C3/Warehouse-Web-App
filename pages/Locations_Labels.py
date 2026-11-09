import streamlit as st
from datetime import datetime
import tempfile
import sys
import time
from pathlib import Path

st.set_page_config(page_title="Etiquetas de localización", page_icon="🛠️", layout="wide")

st.title("ETIQUETAS DE LOCALIZACIÓN")
st.divider()

excel_file = st.file_uploader("Archivo con las localizaciones", type=["xlsx"], help="Eliminar previamente las localizaciones que no se quieran generar.", accept_multiple_files=False)

pdf_file = st.text_input("Nombre del archivo PDF", placeholder="LocationQR.pdf", help="Lo puedes dejar vacío y se descargará como 'LocationQR_{timestamp}.pdf'")

generate_labels = st.button("CREAR ETIQUETAS",type="primary", width="stretch")

if generate_labels:

    if excel_file is None:

        st.error("Falta el archivo de las localizaciones.")
        st.stop()

    stamp = datetime.now().strftime("%d-%m-%Y")
    
    pdf_filename = Path(f"{pdf_file}_{stamp}".strip()).name or f"LocationQR_{stamp}"
    if Path(pdf_filename).suffix.lower() != ".pdf":
        pdf_filename += ".pdf"

    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)
       
        excel_path = (temp_path / excel_file.name)

        pdf_path = temp_path / pdf_filename
        
        with open(excel_path, "wb") as file:

            file.write(excel_file.getbuffer())

        progress_bar = st.progress(0)
        status_text = st.empty()
        start_time = time.perf_counter()

        def update_progress(processed, total):
            progress_bar.progress(processed / total)
            status_text.info(f"Etiquetas generadas: {processed}/{total}")

        try:

            from engine.qr_location import (generate_pdf)

            generate_pdf(str(excel_path), str(pdf_path), progress_callback=update_progress)

            with open(pdf_path, "rb") as file:

                pdf_bytes = file.read()

            st.session_state["location_labels_pdf"] = pdf_bytes

            st.session_state["location_labels_filename"] = pdf_filename

            st.success("Etiquetas generadas con éxito.")

            st.session_state.pop("location_dashboard_pdf", None)
            try:
                from engine.qr_location import dashboard

                with st.spinner("Generando reporte..."): dashboard(str(excel_path), str(temp_path))

                with open(temp_path / "DASHBOARD_UBICACIONES.pdf", "rb",) as file:
                    st.session_state["location_dashboard_pdf"] = file.read()

                st.session_state["location_dashboard_filename"] = f"DASHBOARD_UBICACIONES_{pdf_filename}"

            except Exception as exc:
                st.warning(f"Error al generar el reporte: {exc}")

        except Exception as exc:
            st.error(f"Error: {exc}")

if "location_labels_pdf" in st.session_state:
    st.download_button(
        label="DESCARGAR ETIQUETAS",
        data=st.session_state["location_labels_pdf"],
        file_name=st.session_state["location_labels_filename"],
        mime="application/pdf",
        width="stretch"
    )

if "location_dashboard_pdf" in st.session_state:
    st.download_button(
        label="DESCARGAR REPORTE DE CAPACIDAD",
        data=st.session_state["location_dashboard_pdf"],
        file_name=st.session_state["location_dashboard_filename"],
        mime="application/pdf",
        width="stretch"
    )