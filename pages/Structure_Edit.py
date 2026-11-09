import os
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

st.set_page_config(page_title="Editar estructuras", page_icon="🛠️", layout="wide")

# Permite importar los módulos que están dentro de /engine
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
    
from engine.structure_builder import (list_structures_file,
                                      extract_parameters,
                                      edit_structure,
                                      delete_structure)

st.title("EDITAR ESTRUCTURAS")
st.divider()
root_path =  st.session_state.get("root_path", "")

if not root_path:
    st.warning("Configura primero la carpeta principal.")
    st.stop()
if not os.path.isdir(root_path):
    st.error(f"La carpeta no existe: `{root_path}`")
    st.stop()
    
col1, col2 = st.columns(2)
with col1:
    # Seleccionar el centro
    center_options = [folder for folder in sorted(os.listdir(root_path)) if os.path.isdir(os.path.join(root_path, folder))]

    if not center_options:
        st.warning("No se han encontrado carpetas de centros.")
        st.stop()

    center = st.selectbox("Centro", center_options)
    center_path = os.path.join(root_path, center)

with col2:
    # Seleccionar el área
    area_options = [folder for folder in sorted(os.listdir(center_path)) if os.path.isdir(os.path.join(center_path, folder))]

    if not area_options:
        st.warning(f"No se han encontrado áreas dentro del centro `{center}`.")
        st.stop()

    area = st.selectbox("Área", area_options)
    area_path = os.path.join(center_path, area)

    files = list_structures_file(area_path)

if not files:
    if "deleted_structure" in st.session_state:
        st.success(f"Estructura `{st.session_state.pop('deleted_structure')}` eliminada.")
    st.info("No hay estructuras disponibles.")
    st.stop()

selected_file = st.selectbox("Selecciona una estructura", files)

selected_path = os.path.join(area_path, selected_file)

try:
    structure_df = pd.read_excel(selected_path)
except Exception as e:
    st.error(f"No se pudo leer la estructura: {e}")
    st.stop()

tab_edit, tab_delete = st.tabs(["EDITAR", "ELIMINAR"])

# Editar una estructura
with tab_edit:
    try:
        common_params, specific_params = extract_parameters(selected_path)
    except Exception as e:
        st.error(f"No se pudieron extraer los parámetros de la estructura: {e}")
        st.stop()

    form_key = f"edit_form_{area_path}_{selected_file}"

    structure_type = common_params.get("structure_type", common_params.get("type", "R"))
    coord_dirs = ["X+", "X-", "Y+", "Y-"]
    orientations = [0, 90, 180, 270]

    st.subheader("PARÁMETROS GENERALES")

    col1, col2, col3 = st.columns(3)

    with col1:
        structure_type_ui = st.selectbox("Tipo de estructura",
                                         options=["R", "D"],
                                         index=0 if structure_type == "R" else 1,
                                         format_func=lambda x: ("Rack" if x == "R" else "Drive-In"),
                                         key=f"{form_key}_structure_type"
                                         )

    with col2:
        location = st.text_input("Localización base",
                                 value=str(common_params.get("loc", "01010101")),
                                 max_chars=8,
                                 help="Número de localización base sin nivel.",
                                 key=f"{form_key}_location"
                                 )

    with col3:
        numeric_direction = st.selectbox("Dirección numérica",
                                         options=["A", "D"],
                                         index=0 if common_params.get("numeric_direction", "A") == "A" else 1,
                                         format_func=lambda x: ("Ascendente" if x == "A" else "Descendente"),
                                         help="Aumenta o disminuye la numeración de las localizaciones.",
                                         key=f"{form_key}_numeric_direction"
                                         )

    if location and (len(location) != 8 or not location.isdigit()):
        st.error("Debe contener exactamente 8 dígitos numéricos.")

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        stacklimit = st.number_input("Stacklimit",
                                     min_value=1,
                                     value=int(common_params.get("stacklimit", 1)),
                                     step=1,
                                     help="Bins apilables en la estructura.",
                                     key=f"{form_key}_stacklimit"
                                     )

    with col2:
        footprint = st.number_input("Footprint",
                                    min_value=1,
                                    value=int(common_params.get("footprint", 1)),
                                    step=1,
                                    help="Bins de fondo en la estructura.",
                                    key=f"{form_key}_footprint"
                                    )

    with col3:
        current_orientation = int(common_params.get("orientation", 0))
        orientation = st.selectbox("Orientación de la estructura",
                                   options=orientations,
                                   index=orientations.index(current_orientation) if current_orientation in orientations else 0,
                                   help="Orientación de la estructura en grados.",
                                   key=f"{form_key}_orientation"
                                   )

    with col4:
        id_pick = st.text_input("ID de la secuencia de picking",
                                value=str(common_params.get("id_pick", "000")).zfill(3),
                                max_chars=3,
                                help="Número que identifica la secuencia de picking.",
                                key=f"{form_key}_id_pick"
                                )

    def pool_options(form_key):
        pooled = st.session_state.get(f"{form_key}_pool", False)
        st.session_state[f"{form_key}_items"] = pooled
        st.session_state[f"{form_key}_bbds"] = pooled

    is_pool = str(common_params.get("pool", "0")) == "1"

    col1, col2, col3 = st.columns(3)

    with col1:
        zone_pick = st.text_input("ID de la zona de picking",
                                  value=str(common_params.get("zone_pick", "")),
                                  help="Número de la zona de picking.",
                                  key=f"{form_key}_zone_pick"
                                  )

    with col2:
        zone_reserve = st.text_input("ID de la zona de reserva",
                                     value=str(common_params.get("zone_reserve", "")),
                                     help="Número de la zona de reserva.",
                                     key=f"{form_key}_zone_reserve"
                                     )

    with col3:
        ploc_mode = st.selectbox("Dirección secuencia de picking",
                                 options=["P", "F"],
                                 index=0 if common_params.get("ploc_mode", "P") == "P" else 1,
                                 format_func=lambda x: ("Principio" if x == "P" else "Final"),
                                 help="Indica si la secuencia de picking comienza desde el principio o desde el final de la estructura.",
                                 key=f"{form_key}_ploc_mode"
                                 )

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        pool = st.toggle("¿Es pool?",
                         value=is_pool,
                         key=f"{form_key}_pool",
                         on_change=pool_options,
                         args=(form_key,)
                         )

    with col2:
        items = st.toggle("¿Mezclar items?",
                          value=is_pool or str(common_params.get("items", "0")) == "1",
                          key=f"{form_key}_items",
                          disabled=pool
                          )

    with col3:
        bbds = st.toggle("¿Mezclar BBDS?",
                         value=is_pool or str(common_params.get("bbds", "0")) == "1",
                         key=f"{form_key}_bbds",
                         disabled=pool
                         )

    with col4:
        add_levels = st.toggle("¿Añadir niveles adicionales?",
                               value=str(common_params.get("add_levels", "N")) == "S",
                               key=f"{form_key}_add_levels"
                               )

    number_levels = 0

    if add_levels:
        number_levels = st.number_input("¿Número de niveles adicionales?",
                                        min_value=1,
                                        value=max(int(common_params.get("number_levels", 1)), 1),
                                        step=1,
                                        key=f"{form_key}_number_levels"
                                        )

    st.divider()
    current_coord_dir = specific_params.get("coord_dir", "X+")
    coord_dir_index = (
        coord_dirs.index(current_coord_dir)
        if current_coord_dir in coord_dirs
        else 0
    )

    if structure_type_ui == "R":

        st.subheader("PARÁMETROS RACK")

        col1, col2 = st.columns(2)
        with col1:
            x_start = st.number_input("Coordenada X Inicial",
                                      value=float(specific_params.get("x_start", 0.0)),
                                      step=1.0,
                                      key=f"{form_key}_x_start"
                                      )
        with col2:
            y_start = st.number_input("Coordenada Y Inicial",
                                      value=float(specific_params.get("y_start", 0.0)),
                                      step=1.0,
                                      key=f"{form_key}_y_start"
                                      )

        col1, col2, col3 = st.columns(3)
        with col1:
            width_bin = st.number_input("Ancho del bin (cm)",
                                        min_value=0.0,
                                        value=float(specific_params.get("width_bin", 90.0)),
                                        step=1.0,
                                        help="Ancho que ocupa cada bin en la estructura.",
                                        key=f"{form_key}_width_bin"
                                        )
        with col2:
            bins_base = st.number_input("Bins por módulo",
                                        min_value=1,
                                        value=int(specific_params.get("bins_base", 1)),
                                        step=1,
                                        help="Número de bins por módulo.",
                                        key=f"{form_key}_bins_base"
                                        )
        with col3:
            width_beam = st.number_input("Ancho de la viga (cm)",
                                         min_value=0.0,
                                         value=float(specific_params.get("width_beam", 10.0)),
                                         step=1.0,
                                         help="Ancho que ocupa cada viga en la estructura.",
                                         key=f"{form_key}_width_beam"
                                         )

        col1, col2 = st.columns(2)
        with col1:
            n_modules = st.number_input("Número de módulos",
                                        min_value=1,
                                        value=int(specific_params.get("n_modules", 1)),
                                        step=1,
                                        help="Número total de módulos en la estructura.",
                                        key=f"{form_key}_n_modules"
                                        )
        with col2:
            coord_dir = st.selectbox("Dirección de la estructura",
                                     options=coord_dirs,
                                     index=coord_dir_index,
                                     help="Dirección en la que se orienta la estructura.",
                                     key=f"{form_key}_coord_dir"
                                     )

        existing_custom_bins = {
            int(module): int(bins)
            for module, bins in dict(specific_params.get("custom_bins", {})).items()
            if int(module) < int(n_modules)
        }
        existing_modules = sorted(existing_custom_bins)

        use_custom_bins = st.toggle("¿Hay módulos diferentes?",
                                    value=bool(existing_custom_bins),
                                    help="Indica si hay módulos con un número de bins diferente al estándar.",
                                    key=f"{form_key}_use_custom_bins"
                                    )

        custom_bins = {}

        if use_custom_bins:
            quantity = st.number_input("Número de módulos a modificar",
                                       min_value=1,
                                       max_value=int(n_modules),
                                       value=max(1, len(existing_modules)),
                                       step=1,
                                       help="Cantidad de módulos que se desea modificar con un número de bins diferente.",
                                       key=f"{form_key}_quantity"
                                       )

            for i in range(int(quantity)):
                st.markdown(f"**Módulo {i + 1} a modificar**")

                default_module = (existing_modules[i] if i < len(existing_modules) else min(i, int(n_modules) - 1))

                col1, col2 = st.columns(2)
                with col1:
                    module_number = st.number_input("Número del módulo a modificar",
                                                    help="Número del módulo que se desea modificar.",
                                                    min_value=1,
                                                    max_value=int(n_modules),
                                                    value=default_module + 1,
                                                    step=1,
                                                    key=f"{form_key}_module_number_{i}"
                                                    )
                with col2:
                    module_bins = st.number_input("Número de bins del módulo",
                                                  help="Número de bins que tendrá el módulo a modificar.",
                                                  min_value=1,
                                                  value=existing_custom_bins.get(default_module, int(bins_base)),
                                                  step=1,
                                                  key=f"{form_key}_module_bins_{i}"
                                                  )
                custom_bins[int(module_number) - 1] = int(module_bins)

    else:

        st.subheader("PARÁMETROS DRIVE-IN")

        col1, col2 = st.columns(2)
        with col1:
            x_start = st.number_input("Coordenada X Inicial",
                                      value=float(specific_params.get("x_start", 0.0)),
                                      step=1.0,
                                      key=f"{form_key}_x_start"
                                      )
        with col2:
            y_start = st.number_input("Coordenada Y Inicial",
                                      value=float(specific_params.get("y_start", 0.0)),
                                      step=1.0,
                                      key=f"{form_key}_y_start"
                                      )

        col1, col2, col3 = st.columns(3)
        with col1:
            n_channels = st.number_input("Número de canales",
                                         min_value=1,
                                         value=int(specific_params.get("n_channels", 1)),
                                         step=1,
                                         help="Número total de canales en la estructura",
                                         key=f"{form_key}_n_channels"
                                         )
        with col2:
            width_channel = st.number_input("Ancho del canal (cm)",
                                            min_value=0.0,
                                            value=float(specific_params.get("width_channel", 125.0)),
                                            step=1.0,
                                            help="Ancho del canal en centímetros.",
                                            key=f"{form_key}_width_channel"
                                            )
        with col3:
            separation_channels = st.number_input("Separación entre canales (cm)",
                                                  min_value=0.0,
                                                  value=float(specific_params.get("separation_channels", 10.0)),
                                                  step=1.0,
                                                  help="Separación entre canales en centímetros.",
                                                  key=f"{form_key}_separation_channels"
                                                  )

        coord_dir = st.selectbox("Dirección de la estructura",
                                 options=coord_dirs,
                                 index=coord_dir_index,
                                 help="Dirección en la que se orienta la estructura.",
                                 key=f"{form_key}_coord_dir"
                                 )
        
    if st.button(
        "GUARDAR CAMBIOS",
        type="primary",
        use_container_width=True,
    ):
        if (
            not location.isdigit()
            or len(location) != 8
        ):
            st.error(
                "La localización base debe tener exactamente "
                "8 dígitos."
            )
            st.stop()
        sa = int(location[0:2])
        ai = int(location[2:4])
        field_base = int(location[4:6])
        bin_base = int(location[6:8])

        step = (
            2
            if numeric_direction == "A"
            else -2
        )
        
        common = {
            "type": structure_type_ui,
            "structure_type": structure_type_ui,
            "loc": location,
            "sa": sa,
            "ai": ai,
            "field_base": field_base,
            "bin_base": bin_base,
            "numeric_direction": numeric_direction,
            "step": step,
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
            "add_levels": "S" if add_levels else "N",
            "number_levels": (
                int(number_levels)
                if add_levels
                else 0
            ),
        }

        if structure_type_ui == "R":

            specific = {
                "x_start": float(x_start),
                "y_start": float(y_start),
                "width_bin": float(width_bin),
                "bins_base": int(bins_base),
                "width_beam": float(width_beam),
                "n_modules": int(n_modules),
                "coord_dir": coord_dir,
                "custom_bins": custom_bins,
            }

        else:

            specific = {
                "x_start": float(x_start),
                "y_start": float(y_start),
                "n_channels": int(n_channels),
                "width_channel": float(width_channel),
                "separation_channels": float(
                    separation_channels
                ),
                "coord_dir": coord_dir,
            }

        try:
            result = edit_structure(
                area=area,
                area_path=area_path,
                selected_file=selected_file,
                common=common,
                specific=specific,
            )
            st.session_state["edited_structure_saved"] = result["name"]
            st.rerun()

        except Exception as e:
            st.error(f"No se pudo guardar la estructura: {e}")

    if "edited_structure_saved" in st.session_state:
        st.success(f"Nueva versión guardada: `{st.session_state.pop('edited_structure_saved')}`")

with tab_delete:
    confirm_delete = st.toggle(f"Eliminar el archivo {selected_file}")

    if st.button("ELIMINAR ESTRUCTURA", type="primary", disabled=not confirm_delete, width="stretch"):
        try:
            delete_structure(area_path=area_path, selected_file=selected_file)
            # También eliminar JSON asociado si existe
            json_path = os.path.splitext(selected_path)[0] + ".json"

            if os.path.exists(json_path):
                os.remove(json_path)
            st.session_state["deleted_structure"] = selected_file
            st.rerun()

        except Exception as e:
            st.error(f"No se pudo eliminar la estructura: {e}")

    if "deleted_structure" in st.session_state:
        st.success(f"Archivo eliminado: `{st.session_state.pop('deleted_structure')}`")