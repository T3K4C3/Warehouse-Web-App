import streamlit as st
import pandas as pd
from io import BytesIO


st.set_page_config(page_title="Generar dataframe", page_icon="🛠️", layout="wide")

st.title("GENERAR DATAFRAME")
st.divider()

st.subheader("PARÁMETROS GENERALES")

col1, col2 = st.columns(2)

with col1:
    loc_base = st.text_input("Localización base",value="01020300", max_chars=8, help="Número de la localización inicial.")

with col2:
    n_modules = st.number_input("Número de módulos a crear", min_value=1, max_value=100, value=1, step=1)

location_valid = (len(loc_base) == 8 and loc_base.isdigit())

if location_valid:
    sa = loc_base[0:2]
    ai = loc_base[2:4]
    field_base = int(loc_base[4:6])
    
else:
    st.error("Debe contener exactamente 8 dígitos numéricos.")
    sa = None
    ai = None
    field_base = None

modules = []

for module in range(int(n_modules)):

    current_field = (field_base + (module * 2) if location_valid else module * 2)
    field_str = f"{current_field:02d}"

    st.markdown(f"#### MÓDULO {sa}{ai}{field_str}")
    reuse_previous = False

    if module > 0:
        reuse_previous = st.checkbox("Usar la misma configuración que el módulo anterior", key=f"reuse_{module}")

    if reuse_previous:
        st.info("Se usará la configuración del módulo anterior.")
        modules.append({"reuse_previous": True})
        continue

    col1, col2, col3 = st.columns(3)
    with col1:
        n_levels = st.number_input("Número de niveles", min_value=1, max_value=100, value=4, step=1, key=f"n_levels_{module}")

    with col2:
        width = st.number_input("Ancho [mm]", min_value=0.0, value=2700.0, step=10.0, key=f"width_{module}")

    with col3:
        depth = st.number_input("Profundidad [mm]", min_value=0.0, value=1200.0, step=10.0, key=f"depth_{module}")

    heights = []
    level_columns = st.columns(int(n_levels))

    for level_index in range(int(n_levels)):
        level = level_index * 10
        with level_columns[level_index]:
            height = st.number_input(
                f"Altura [mm] (Nivel {level})", min_value=0.0, value=1500.0, step=10.0, help="Las medidas deben ser en milimetros.", key=f"height_{module}_{level_index}")
            heights.append((level, height))

    modules.append(
        {
            "reuse_previous": False,
            "n_level": int(n_levels),
            "width": float(width),
            "depth": float(depth),
            "heights": heights,
        }
    )

generate_df = st.button("GENERAR DATAFRAME", type="primary", width="stretch")

if generate_df:

    if not location_valid:
        st.error("Debe contener 8 dígitos númericos.")
        st.stop()

    resolved_modules = []
    previous_config = None

    for module in modules:
        if module["reuse_previous"]:
            if previous_config is None:
                st.error("El primer módulo no  se puede reutilizar")
                st.stop()

            current_config = previous_config.copy()
            current_config["heights"] = (previous_config["heights"].copy())

        else:
            current_config = module.copy()

        resolved_modules.append(current_config)
        previous_config = current_config

    try:
        data = []

        for module_index, config in enumerate(resolved_modules):
            current_field = (field_base + (module_index * 2))

            field_str = f"{current_field:02d}"

            for level, height in config["heights"]:

                data.append(
                    {
                        "Storage area": sa,
                        "Aisle": ai,
                        "Field": field_str,
                        "Level": level,
                        "Width [mm]": config["width"],
                        "Depth [mm]": config["depth"],
                        "Height [mm]": height,
                    }
                )

        df = pd.DataFrame(data)

        st.session_state["generated_dataframe"] = df

        st.session_state["dataframe_parameters"] = {
            "loc_base": loc_base,
            "n_modules": int(n_modules),
            "modules": resolved_modules,
        }

        st.success("Dataframe generado con éxito.")

    except Exception as e:

        st.error(f"Error: {e}")

    excel_buffer = BytesIO()

    with pd.ExcelWriter(excel_buffer, engine="openpyxl",) as writer:
        df.to_excel(writer, index=False, sheet_name="Dataframe",)

    excel_buffer.seek(0)

    st.download_button(
        label="DESCARGAR DATAFRAME",
        data=excel_buffer,
        file_name=f"DATAFRAME_{loc_base}.xlsx",
        mime=("application/vnd.openxmlformats-officedocument.""spreadsheetml.sheet"),
        width="stretch"
    )