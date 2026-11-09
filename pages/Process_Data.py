import streamlit as st
import pandas as pd
from engine.process_data import (process_structure_file, generate_inventory_data)
from io import BytesIO
from pathlib import Path
import tempfile
import os
import shutil
import zipfile
import sys

ENGINE_DIR = Path(__file__).resolve().parent.parent / "engine"

if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))

st.set_page_config(page_title="Procesar datos", page_icon="🛠️", layout="wide",)

st.title("PROCESAR DATOS")
st.divider()

kisoft_file = st.file_uploader("Archivo dimensiones",
                               type=["xlsx"],
                               accept_multiple_files=False,
                               help="Sube el archivo Excel con las dimensiones de las estructuras."
                               )

structure_files = st.file_uploader("Archivos estructuras",
                                   type=["xlsx"],
                                   accept_multiple_files=True,
                                   help="Selecciona uno o más archivos Excel de estructura."
                                   )

TEMPLATE_PATH = ENGINE_DIR / "template_data.xlsx"

st.subheader("PARÁMETROS DE ESTRUCTURA")

col1, col2 = st.columns(2)
with col1:
    beam_height = st.number_input("Altura de la viga [cm]",
                                  min_value=0.0,
                                  value=13.0,
                                  step=0.5,
                                  help="Altura de la viga utilizada en los cálculos de la coordenada Z."
                                  )
with col2:
    output_name = st.text_input("Nombre del archivo de inventario",
                                value="WMS_INVENTORY.xlsx",
                                help="Nombre del archivo Excel de inventario consolidado."
                                )
inputs_valid = True

if not TEMPLATE_PATH.exists():
    st.warning(f"Falta la plantilla WMS en: {TEMPLATE_PATH}")
    inputs_valid = False

process_button = st.button("PROCESAR DATOS", type="primary", width="stretch")

if process_button:

    if not inputs_valid:
        st.error("Por favor corrige los archivos antes de procesar.")
        st.stop()

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
        temp_path = Path(temp_dir)
        input_path = temp_path / "INPUT"
        output_path = temp_path / "OUTPUT"
        input_path.mkdir()
        output_path.mkdir()
        kisoft_path = input_path / kisoft_file.name

        with open(kisoft_path, "wb") as file:
            file.write(kisoft_file.getbuffer())

        template_path = TEMPLATE_PATH
        structure_paths = []

        for uploaded_file in structure_files:
            structure_path = input_path / uploaded_file.name

            with open(structure_path, "wb") as file:
                file.write(uploaded_file.getbuffer())
            structure_paths.append(structure_path)

        generated_files = []
        errors = []

        progress_bar = st.progress(0)
        status_text = st.empty()
        total_files = len(structure_paths)

        for index, structure_path in enumerate(structure_paths, start=1,):
            status_text.info(f"Procesando {structure_path.name}: ({index}/{total_files})")
            try:
                output_filename = process_structure_file(structure_path=str(structure_path),
                                                         kisoft_path=str(kisoft_path),
                                                         beam_height_cm=float(beam_height),
                                                         template_path=str(template_path)
                                                         )
                if not output_filename:
                    raise ValueError("No se generó un archivo de salida.")

                generated_path = Path(output_filename)

                if not generated_path.exists():

                    raise FileNotFoundError(
                        f"Archivo generado no encontrado: {generated_path}")
                destination = output_path / generated_path.name

                shutil.move(str(generated_path), str(destination))
                st.success(f"Archivo generado: {destination.name}")
                generated_files.append(destination)

            except Exception as exc:
                errors.append(
                    {
                        "File": structure_path.name,
                        "Error": str(exc),
                    }
                )

            progress_bar.progress(index / total_files)

        if errors:
            status_text.error("Proceso con errores.")
            st.error("Algunos archivos no pudieron ser procesados.")
            error_df = pd.DataFrame(errors)

            for generated_file in generated_files:
                try:
                    generated_file.unlink()
                except Exception:
                    pass

            st.stop()

        status_text.info("Generando inventario de almacén...")

        inventory_rows = []

        for generated_file in generated_files:

            try:
                row = generate_inventory_data(str(generated_file), str(output_path))

                if row is not None:
                    inventory_rows.append(row)

            except Exception as exc:
                errors.append(
                    {
                        "File": generated_file.name,
                        "Error": str(exc),
                    }
                )

        if errors:
            status_text.error("Error al generar el inventario.")
            error_df = pd.DataFrame(errors)
            st.error("Ocurrió un error al generar el inventario de almacén.")
            st.stop()

        inventory_df = pd.DataFrame(inventory_rows)

        st.session_state["processed_wms_files"] = generated_files.copy()
        st.session_state["inventory_dataframe"] = inventory_df.copy()

        inventory_buffer = BytesIO()

        with pd.ExcelWriter(inventory_buffer, engine="openpyxl",) as writer:
            inventory_df.to_excel(writer, index=False, sheet_name="Inventory")
        inventory_buffer.seek(0)

        st.session_state["inventory_excel"] = inventory_buffer.getvalue()

        zip_buffer = BytesIO()

        with zipfile.ZipFile(zip_buffer, mode="w", compression=zipfile.ZIP_DEFLATED,) as zip_file:

            for generated_file in generated_files:
                zip_file.write(generated_file, arcname=generated_file.name)

            zip_file.writestr(output_name, inventory_buffer.getvalue())

        zip_buffer.seek(0)

        st.session_state["wms_zip"] = zip_buffer.getvalue()
        progress_bar.progress(1.0)
        status_text.success("Proceso completado con éxito.")

    st.download_button(label="DESCARGAR INVENTARIO", data=st.session_state["inventory_excel"],
                       file_name=output_name,
                       mime=("application/vnd.openxmlformats-officedocument.""spreadsheetml.sheet"),
                       width="stretch"
                       )
    
    st.download_button(label="DESCARGAR TODOS LOS ARCHIVOS WMS",
                       data=st.session_state["wms_zip"],
                       file_name="ARCHIVOS_WMS.zip",
                       mime="application/zip",
                       width="stretch"
                       )