import os
import sys
import tkinter as tk
from tkinter import filedialog
from pathlib import Path
import streamlit as st
import pandas as pd
import json
from io import BytesIO
from engine.structure_builder import (generate_rack, generate_drive_in, next_count, save_excel,)

# Permite importar los módulos que están dentro de /engine
project_root = Path(__file__).resolve().parent.parent

if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

# Configuración de la página
st.set_page_config(page_title="Crear estructura", page_icon="🛠️", layout="wide",)

# Título de la página
st.title("CREAR ESTRUCTURA")
st.divider()

if "structure_form_id" not in st.session_state:
    st.session_state["structure_form_id"] = 0

form_key = f"structure_form_{st.session_state['structure_form_id']}"

def reset_structure_form():
    current_form = (f"structure_form_{st.session_state['structure_form_id']}_")
    for key in list(st.session_state.keys()):
        if key.startswith(current_form):
            del st.session_state[key]
    for key in ("structure_df", "structure_parameters", "saved_path"):
        st.session_state.pop(key, None)
    st.session_state["structure_form_id"] += 1

# Configuración de la carpeta raíz del proyecto
st.subheader("CONFIGURACIÓN")

if "root_path" not in st.session_state:
    st.session_state["root_path"] = ""

col_path, col_button = st.columns([5, 1])

with col_path:
    st.session_state["root_path"] = st.text_input("CARPETA PRINCIPAL", value=st.session_state["root_path"])

with col_button:
    st.write("")
    st.write("")
    if st.button("Seleccionar carpeta", width="content"):

        root = tk.Tk()
        root.withdraw()
        root.wm_attributes("-topmost", 1)
        initial_path = st.session_state["root_path"]
        if os.path.isdir(initial_path):
            selected = filedialog.askdirectory(initialdir=initial_path)
        else:
            selected = filedialog.askdirectory()
        root.destroy()

        if selected:
            st.session_state["root_path"] = selected
            st.rerun()

root_path = st.session_state["root_path"]

if not root_path:
    st.warning("Selecciona o escribe la carpeta principal para continuar.")
    st.stop()

if not os.path.isdir(root_path):
    st.error(f"La carpeta no existe: `{root_path}`")
    st.stop()


col1, col2 = st.columns(2)

# Selecciona o crea un centro
center_options = [
    folder
    for folder in sorted(os.listdir(root_path))
    if os.path.isdir(os.path.join(root_path, folder))
]

with col1:
    center = st.selectbox("CENTRO", center_options + ["Añade un centro..."], key=f"{form_key}_center")
    if center == "Añade un centro...":
        center = st.text_input("Nombre del centro", value="", key=f"{form_key}_new_center")

if not center:
    st.warning("Selecciona un centro para continuar")
    st.stop()

center_path = os.path.join(root_path, center)

# Selecciona o crea un área
area_options = ([folder for folder in sorted(os.listdir(center_path)) if os.path.isdir(os.path.join(center_path, folder))] if os.path.isdir(center_path) else [])

with col2:
    area = st.selectbox("ÁREA", area_options + ["Añade un área..."], key=f"{form_key}_area",)

    if area == "Añade un área...":
        area = st.text_input("Nombre del área", value="", key=f"{form_key}_new_area")

if not area:
    st.warning("Selecciona un área para continuar")
    st.stop()

area_path = os.path.join(center_path, area)

# Se crean las carpetas del centro y del área si todavía no existen
os.makedirs(area_path, exist_ok=True)
st.divider()

# Parametros Generales
st.subheader("PARÁMETROS GENERALES")

col1, col2, col3 = st.columns(3)

with col1:
    structure_type = st.selectbox("Tipo de estructura",
                                  options=["R", "D"],
                                  format_func=lambda x: ("Rack" if x == "R" else "Drive-In"),
                                  key=f"{form_key}_structure_type"
                                  )

with col2:
    location = st.text_input("Localización base",
                             value="01010101",
                             max_chars=8,
                             help="Número de localización base sin nivel.",
                             key=f"{form_key}_location"
                             )

with col3:
    numeric_direction = st.selectbox("Dirección numérica",
                                     options=["A", "D"],
                                     format_func=lambda x: ("Ascendente" if x == "A" else "Descendente"),
                                     key=f"{form_key}_numeric_direction",
                                     help="Aumenta o disminuye la numeración de las localizaciones."
                                     )

# Validación de la localización base
if location:
    if len(location) != 8 or not location.isdigit():
        st.error("Debe contener exactamente 8 dígitos numéricos.")

col1, col2, col3, col4 = st.columns(4)
with col1:
    stacklimit = st.number_input("Stacklimit",
                                 min_value=1,
                                 value=1,
                                 step=1,
                                 help="Bins apilables en la estructura.",
                                 key=f"{form_key}_stacklimit"
                                 )
with col2:
    footprint = st.number_input("Footprint",
                                min_value=1,
                                value=1,
                                step=1,
                                help="Bins de fondo en la estructura.",
                                key=f"{form_key}_footprint"
                                )
with col3:
    orientation = st.selectbox("Orientación de la estructura",
                               options=[0, 90, 180, 270],
                               key=f"{form_key}_orientation",
                               help="Orientación de la estructura en grados."
                               )
with col4:
    id_pick = st.text_input("ID de la secuencia de picking",
                            value="000",
                            max_chars=3,
                            help="Número que identifica la secuencia de picking.",
                            key=f"{form_key}_id_pick"
                            )
    
def pool_options(form_key):
    pool_key = f"{form_key}_pool"
    items_key = f"{form_key}_items"
    bbds_key = f"{form_key}_bbds"
    if st.session_state.get(pool_key, False):
        st.session_state[items_key] = True
        st.session_state[bbds_key] = True
    else:
        st.session_state[items_key] = False
        st.session_state[bbds_key] = False

col1, col2, col3 = st.columns(3)
with col1:
    zone_pick = st.text_input("ID de la zona de picking",
                              value="",
                              help="Número de la zona de picking.",
                              key=f"{form_key}_zone_pick"
                              )
with col2:
    zone_reserve = st.text_input("ID de la zona de reserva",
                                 value="",
                                 help="Número de la zona de reserva.",
                                 key=f"{form_key}_zone_reserve"
                                 )

with col3:
    ploc_mode = st.selectbox("Dirección secuencia de picking",
                             options=["P", "F"],
                             format_func=lambda x: ("Principio" if x == "P" else "Final"),
                             help="Indica si la secuencia de picking comienza desde el principio o desde el final de la estructura.",
                             key=f"{form_key}_ploc_mode"
                             )


col1, col2, col3, col4 = st.columns(4)

with col1:
    pool = st.toggle("¿Es pool?",
                     value=st.session_state.get(f"{form_key}_pool", False),
                     key=f"{form_key}_pool",
                     on_change=pool_options,
                     args=(form_key,)
                     )
with col2:
    items = st.toggle("¿Mezclar items?",
                      value=st.session_state.get(f"{form_key}_items", False),
                      key=f"{form_key}_items",
                      disabled=pool
                      )
with col3:
    bbds = st.toggle("¿Mezclar BBDS?",
                     value=st.session_state.get(f"{form_key}_bbds", False),
                     key=f"{form_key}_bbds",
                     disabled=pool
                     )
with col4:
    add_levels = st.toggle("¿Añadir niveles adicionales?",
                           value=False,
                           key=f"{form_key}_add_levels"
                           )

number_levels = 0

if add_levels:
    number_levels = st.number_input("¿Número de niveles adicionales?",
                                    min_value=1,
                                    value=1,
                                    step=1,
                                    key=f"{form_key}_number_levels"
                                    )

# Crear diccionario de parámetros comunes
parameters = None

if (len(location) == 8 and location.isdigit()):
    parameters = {
        "type": structure_type,
        "loc": location,
        "sa": int(location[0:2]),
        "ai": int(location[2:4]),
        "field_base": int(location[4:6]),
        "bin_base": int(location[6:8]),
        "numeric_direction": numeric_direction,
        "step": (
            2
            if numeric_direction == "A"
            else -2
        ),
        "stacklimit": int(stacklimit),
        "footprint": int(footprint),
        "pool": "1" if pool else "0",
        "items": "1" if items else "0",
        "bbds": "1" if bbds else "0",
        "orientation": int(orientation),
        "zone_pick": zone_pick,
        "zone_reserve": zone_reserve,
        "id_pick": id_pick.zfill(3),
        "ploc_mode": ploc_mode,
        "add_levels": (
            "S"
            if add_levels
            else "N"
        ),
        "number_levels": int(number_levels),
    }

# Estructura tipo Rack
if structure_type == "R":
    
    st.subheader("PARÁMETROS RACK")

    col1, col2 = st.columns(2)
    with col1:
        x_start = st.number_input("Coordenada X Inicial",
                                  value=0.0,
                                  step=1.0,
                                  key=f"{form_key}_x_start"
                                  )
    with col2:
        y_start = st.number_input("Coordenada Y Inicial",
                                  value=0.0,
                                  step=1.0,
                                  key=f"{form_key}_y_start"
                                  )

    col1, col2, col3 = st.columns(3)
    with col1:
        width_bin = st.number_input("Ancho del bin (cm)",
                                    min_value=0.0,
                                    value=90.0,
                                    step=1.0,
                                    help="Ancho que ocupa cada bin en la estructura.",
                                    key=f"{form_key}_width_bin"
                                    )
    with col2:
        bins_base = st.number_input("Bins por módulo",
                                    min_value=1,
                                    value=1,
                                    help="Número de bins por módulo.",
                                    step=1,
                                    key=f"{form_key}_bins_base"
                                    )
    with col3:
        width_beam = st.number_input("Ancho de la viga (cm)",
                                     min_value=0.0,
                                     value=10.0,
                                     step=1.0,
                                     help="Ancho que ocupa cada viga en la estructura.",
                                     key=f"{form_key}_width_beam"
                                     )

    col1, col2 = st.columns(2)
    with col1:
        n_modules = st.number_input("Número de módulos",
                                    min_value=1,
                                    value=1,
                                    step=1,
                                    help="Número total de módulos en la estructura.",
                                    key=f"{form_key}_n_modules"
                                    )
    with col2:
        coord_dir = st.selectbox("Dirección de la estructura",
                                 options=["X+", "X-", "Y+", "Y-"],
                                 key=f"{form_key}_coord_dir",
                                 help="Dirección en la que se orienta la estructura."
                                 )

# Módulos personalizados
    use_custom_bins = st.toggle("¿Hay módulos diferentes?",
                                value=False,
                                help="Indica si hay módulos con un número de bins diferente al estándar.",
                                key=f"{form_key}_use_custom_bins"
                                )
    custom_bins = {}

    if use_custom_bins:
        quantity = st.number_input("Número de módulos a modificar",
                                   min_value=1,
                                   max_value=int(n_modules),
                                   value=1,
                                   step=1,
                                   help="Cantidad de módulos que se desea modificar con un número de bins diferente.",
                                   key=f"{form_key}_quantity"
                                   )

        for i in range(int(quantity)):
            st.markdown(f"**Módulo {i + 1} a modificar**")
            col1, col2 = st.columns(2)
            with col1:
                module_number = st.number_input("Número del módulo a modificar",
                                                help="Número del módulo que se desea modificar.",
                                                min_value=1,
                                                max_value=int(n_modules),
                                                value=min(i + 1, int(n_modules)),
                                                step=1,
                                                key=f"{form_key}_module_number_{i}"
                                                )
            with col2:
                module_bins = st.number_input("Número de bins del módulo",
                                              help="Número de bins que tendrá el módulo a modificar.",
                                              min_value=1,
                                              value=int(bins_base),
                                              step=1,
                                              key=f"{form_key}_module_bins_{i}"
                                              )
            custom_bins[int(module_number) - 1] = int(module_bins)

# Diccionario de parámetros específicos del rack
    specific_parameters = {
        "x_start": float(x_start),
        "y_start": float(y_start),
        "width_bin": float(width_bin),
        "bins_base": int(bins_base),
        "width_beam": float(width_beam),
        "n_modules": int(n_modules),
        "coord_dir": coord_dir,
        "custom_bins": custom_bins,
    }

# Estructura tipo Drive-In
else:
    st.subheader("PARÁMETROS DRIVE-IN")

    col1, col2 = st.columns(2)
    with col1:
        x_start = st.number_input("Coordenada X Inicial",
                                  value=0.0,
                                  step=1.0,
                                  key=f"{form_key}_x_start"
                                  )
    with col2:
        y_start = st.number_input("Coordenada Y Inicial",
                                  value=0.0,
                                  step=1.0,
                                  key=f"{form_key}_y_start"
                                  )

    col1, col2, col3 = st.columns(3)
    with col1:
        n_channels = st.number_input("Número de canales",
                                     min_value=1,
                                     value=1,
                                     step=1,
                                     help="Número total de canales en la estructura",
                                     key=f"{form_key}_n_channels")

    with col2:
        width_channel = st.number_input("Ancho del canal (cm)",
                                        min_value=0.0,
                                        value=125.0,
                                        step=1.0,
                                        help="Ancho del canal en centímetros.",
                                        key=f"{form_key}_width_channel"
                                        )

    with col3:
        separation_channels = st.number_input("Separación entre canales (cm)",
                                              min_value=0.0,
                                              value=10.0,
                                              step=1.0,
                                              help="Separación entre canales en centímetros.",
                                              key=f"{form_key}_separation_channels"
                                              )

    coord_dir = st.selectbox("Dirección de la estructura",
                             options=["X+", "X-", "Y+", "Y-"],
                             key=f"{form_key}_coord_dir",
                             help="Dirección en la que se orienta la estructura."
                             )

# Diccionario de parámetros específicos del Drive-In
    specific_parameters = {
        "x_start": float(x_start),
        "y_start": float(y_start),
        "n_channels": int(n_channels),
        "width_channel": float(width_channel),
        "separation_channels": float(
            separation_channels
        ),
        "coord_dir": coord_dir,
    }

generate_button = st.button("GENERAR ESTRUCTURA", type="primary", width="stretch")

# Generación de la estructura
if generate_button:
# Validación de los parámetros de entrada
    if not location:
        st.error("Ingresa una localización base.")
        st.stop()
        
    if (len(location) != 8 or not location.isdigit()):
        st.error("La localización base debe contener exactamente " + "8 dígitos.")
        st.stop()
        
    if (not id_pick.isdigit() or len(id_pick) > 3):
        st.error("El ID de la secuencia de picking debe contener " + "máximo 3 dígitos.")
        st.stop()

# Generación de la estructura
    with st.spinner("Generando estructura..."):
        try:
            if structure_type == "R":
                df = generate_rack(parameters, specific_parameters)
            else:
                df = generate_drive_in(parameters, specific_parameters)
                
        except Exception as e:
            st.error(f"Error al generar la estructura: {e}")
            st.exception(e)
            st.stop()

# Guardar la estructura generada en disco
    all_parameters = {**parameters,**specific_parameters,}
    count = next_count(area_path, area, structure_type)
    saved_path = save_excel(df, area_path, area, structure_type, count, parameters=all_parameters)

# Guardar la estructura generada en la memoria de sesión
    st.session_state["structure_df"] = df
    st.session_state["structure_parameters"] = all_parameters
    st.session_state["saved_path"] = saved_path

# Mostrar la estructura generada si existe en la memoria de sesión
if "structure_df" in st.session_state:
    df = st.session_state["structure_df"]
    st.divider()
    st.success("Estructura generada con éxito.")
    
    if "saved_path" in st.session_state:
        st.info(f"Archivo guardado en: `{st.session_state['saved_path']}`")

    st.button("CREAR NUEVA ESTRUCTURA", on_click=reset_structure_form, width="stretch")
