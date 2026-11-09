import streamlit as st
import tempfile
from pathlib import Path
import pandas as pd
import os
from io import BytesIO
import plotly.express as px
import plotly.graph_objects as go

st.set_page_config(page_title="Productividad", page_icon="🛠️", layout="wide")

st.title("PRODUCTIVIDAD")
st.divider()

if "productivity_data" not in st.session_state:
    st.session_state["productivity_data"] = None

if "productivity_excel" not in st.session_state:
    st.session_state["productivity_excel"] = None

if "productivity_filename" not in st.session_state:
    st.session_state["productivity_filename"] = None

col1, col2 = st.columns(2)

with col1:

    task_file = st.file_uploader(
        "Archivo Task",
        type=["xlsx"],
        key="productivity_task",
    )

    detail_file = st.file_uploader(
        "Archivo Pick Detail",
        type=["xlsx"],
        key="productivity_detail",
    )

    orders_file = st.file_uploader(
        "Archivo Orders",
        type=["xlsx"],
        key="productivity_orders",
    )


with col2:

    asn_file = st.file_uploader(
        "Archivo ASN / Detail",
        type=["xlsx"],
        key="productivity_asn",
    )

    trans_file = st.file_uploader(
        "Archivo Transactions / Moves",
        type=["xlsx"],
        key="productivity_trans",
    )

    pack_file = st.file_uploader(
        "Archivo Pack",
        type=["xlsx"],
        key="productivity_pack",
    )

process_button = st.button("GENERAR REPORTE", type="primary", width="stretch")

if process_button:
    if not (task_file and detail_file and orders_file and asn_file and trans_file and pack_file):

        st.error("Carga los archivos necesarios")
        st.stop()
    progress_bar = st.progress(0)
    status_box = st.empty()
    process_status = st.empty()

    with tempfile.TemporaryDirectory() as temp_dir:

        temp_path = Path(temp_dir)

        input_path = temp_path / "INPUT"
        output_path = temp_path / "OUTPUT"

        input_path.mkdir()
        output_path.mkdir()

        status_box.info("Guardando archivos en memoria")

        uploaded_files = {"task.xlsx": task_file,
                          "detail.xlsx": detail_file,
                          "orders.xlsx": orders_file,
                          "asn.xlsx": asn_file,
                          "trans.xlsx": trans_file,
                          "pack.xlsx": pack_file
                          }
        saved_paths = {}

        for i, (filename, uploaded_file) in enumerate(uploaded_files.items()):

            path = input_path / filename
            with open(path, "wb") as file:
                file.write(uploaded_file.getbuffer())
            saved_paths[filename] = path

            progress_bar.progress(int((i + 1) / len(uploaded_files) * 15))

        try:
            status_box.info("Trabajando en el reporte...")

            from engine.productivity_corrected import process_productivity

            result = process_productivity(str(saved_paths["task.xlsx"]),
                                          str(saved_paths["detail.xlsx"]),
                                          str(saved_paths["orders.xlsx"]),
                                          str(saved_paths["asn.xlsx"]),
                                          str(saved_paths["trans.xlsx"]),
                                          str(saved_paths["pack.xlsx"]),
                                          str(output_path)
                                          )
            progress_bar.progress(65)
            status_box.info("Generando archivo Excel...")

            excel_files = list(output_path.glob("*.xlsx"))

            if not excel_files:
                raise FileNotFoundError("Hubo un error al generar el archivo Excel")

            excel_path = excel_files[0]

            sheets = pd.read_excel(excel_path, sheet_name=None)

            st.session_state["productivity_data"] = sheets
            
            with open(excel_path, "rb") as file:

                excel_bytes = file.read()

            st.session_state["productivity_excel"] = excel_bytes

            st.session_state["productivity_filename"] = excel_path.name

            progress_bar.progress(100)

            status_box.success("El reporte se ha generado con éxito")

        except Exception as exc:

            progress_bar.empty()
            status_box.error("Hubo un error al generar el reporte")
            st.exception(exc)


if st.session_state["productivity_data"] is not None:

    data = st.session_state["productivity_data"]

    orders = data.get("Order Analysis", pd.DataFrame()).copy()

    user_summary = data.get("User Summary", pd.DataFrame()).copy()

    hour_summary = data.get("Work Summary", pd.DataFrame()).copy()
      
    owner_group = data.get("QTY/H Owner and Order Group", pd.DataFrame()).copy()

    if not orders.empty and "DATE" in orders.columns:

        orders["DATE_DT"] = pd.to_datetime(orders["DATE"], dayfirst=True, errors="coerce")

    st.divider()
    st.subheader("FILTROS")

    filter_col1, filter_col2, filter_col3, filter_col4 = (st.columns(4))

    with filter_col1:
        if (not orders.empty and "DATE_DT" in orders.columns and orders["DATE_DT"].notna().any()):
            min_date = orders["DATE_DT"].min().date()
            max_date = orders["DATE_DT"].max().date()
            selected_dates = st.date_input("FECHAS",
                                           value=(min_date, max_date),
                                           min_value=min_date,
                                           max_value=max_date
                                           )
        else:
            selected_dates = None

    with filter_col2:
        users = sorted(orders["USER"].dropna().astype(str).unique()) if not orders.empty and "USER" in orders.columns else []

        selected_users = st.multiselect("MOZOS", users, placeholder="Escriba para buscar...",)

    with filter_col3:
        order_groups = sorted(orders["ORDER GROUP"].dropna().astype(str).unique()) if (not orders.empty and "ORDER GROUP" in orders.columns) else []

        selected_order_groups = st.multiselect("GRUPO PICKING", order_groups, placeholder="Escriba para buscar...")

    with filter_col4:
        owners = sorted(orders["OWNER"].dropna().astype(str).unique()) if (not orders.empty and "OWNER" in orders.columns) else []

        selected_owners = st.multiselect("CLIENTE", owners, placeholder="Escriba para buscar...")

    filtered_orders = orders.copy()

    if (selected_dates and len(selected_dates) == 2 and "DATE_DT" in filtered_orders.columns):

        start_date = pd.Timestamp(selected_dates[0])
        
        end_date = (pd.Timestamp(selected_dates[1]) + pd.Timedelta(days=1) - pd.Timedelta(microseconds=1))

        filtered_orders = filtered_orders[(filtered_orders["DATE_DT"] >= start_date) & (filtered_orders["DATE_DT"] <= end_date)]

    if selected_users:

        filtered_orders = filtered_orders[filtered_orders["USER"].astype(str).isin(selected_users)]

    if selected_order_groups:
        
        filtered_orders = filtered_orders[filtered_orders["ORDER GROUP"].astype(str).isin(selected_order_groups)]

    if selected_owners:
        
        filtered_orders = filtered_orders[filtered_orders["OWNER"].astype(str).isin(selected_owners)]
        

    total_cases = (filtered_orders["PICK QTY"].sum() if not filtered_orders.empty else 0)

    total_orders = (filtered_orders["ORDERKEY"].nunique() if not filtered_orders.empty else 0)

    total_users = (filtered_orders["USER"].nunique() if not filtered_orders.empty else 0)

    total_hour = 0
    if not hour_summary.empty and {"USER", "TOTAL SHIFT"}.issubset(hour_summary.columns):
        shift_df = hour_summary.copy()
        if selected_users:
            shift_df = shift_df[shift_df["USER"].astype(str).isin(selected_users)]
        if selected_dates and len(selected_dates) == 2 and "DATE" in shift_df.columns:
            shift_dates = pd.to_datetime(shift_df["DATE"], dayfirst=True, errors="coerce")
            shift_df = shift_df[(shift_dates >= pd.Timestamp(selected_dates[0])) & (shift_dates < pd.Timestamp(selected_dates[1]) + pd.Timedelta(days=1))]
        total_hour = pd.to_timedelta(shift_df["TOTAL SHIFT"].astype(str), errors="coerce").sum().total_seconds() / 3600

    kpi1, kpi2, kpi3, kpi4 = st.columns(4)

    kpi1.metric("CAJAS", f"{total_cases:,.0f}")

    kpi2.metric("PEDIDOS", f"{total_orders:,.0f}")

    kpi3.metric("MOZOS", f"{total_users:,.0f}")

    kpi4.metric("HORAS EFECTIVAS", f"{total_hour:,.1f}")
    
    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        if not filtered_orders.empty:
            cases_user = (filtered_orders.groupby("USER")["PICK QTY"].sum().reset_index())

            fig = px.bar(cases_user, x="PICK QTY", y="USER", color_discrete_sequence=px.colors.qualitative.Safe, orientation="h", title="CAJAS POR MOZO", text="PICK QTY")            
            fig.update_traces(texttemplate="%{text:,.0f}", textposition="auto")
            fig.update_layout(xaxis_title="CAJAS", yaxis_title="MOZOS", height=400)
            st.plotly_chart(fig, width="stretch")
        
        else:
            st.info("No hay datos disponibles para los filtros seleccionados.")

    with chart_col2:
        if not filtered_orders.empty:
            daily_cases = filtered_orders.copy()
            daily_cases["USER"] = daily_cases["USER"].astype(str)
            daily_cases["DAY"] = pd.to_datetime(daily_cases["DATE"], dayfirst=True, errors="coerce").dt.normalize()
            daily_cases = daily_cases.groupby(["USER", "DAY"], as_index=False)["PICK QTY"].sum().rename(columns={"PICK QTY": "CASES"})

            if (not hour_summary.empty and {"USER", "DATE", "TOTAL SHIFT"}.issubset(hour_summary.columns)):
                daily_shift = hour_summary[["USER", "DATE", "TOTAL SHIFT"]].copy()
                daily_shift["USER"] = daily_shift["USER"].astype(str)
                daily_shift["DAY"] = pd.to_datetime(daily_shift["DATE"], dayfirst=True, errors="coerce").dt.normalize()
                daily_shift["SHIFT_HOURS"] = pd.to_timedelta(daily_shift["TOTAL SHIFT"].astype(str), errors="coerce").dt.total_seconds() / 3600
                daily_shift = daily_shift.groupby(["USER", "DAY"], as_index=False)["SHIFT_HOURS"].sum()
                daily = daily_cases.merge(daily_shift, on=["USER", "DAY"], how="inner")
            else:
                daily = daily_cases.assign(SHIFT_HOURS=pd.NA).iloc[0:0]

            user_productivity_chart = daily.groupby("USER", as_index=False).agg(CASES=("CASES", "sum"), HOURS=("SHIFT_HOURS", "sum"))
            user_productivity_chart["CASES / HOUR"] = (user_productivity_chart["CASES"] / user_productivity_chart["HOURS"].replace(0, pd.NA))
            user_productivity_chart["CASES / HOUR"] = (user_productivity_chart["CASES / HOUR"].fillna(0).astype(float).round(1))

            fig = px.bar(user_productivity_chart, x="CASES / HOUR", y="USER", color_discrete_sequence=px.colors.qualitative.Safe, orientation="h", title="CAJAS POR HORA", text="CASES / HOUR")
            fig.update_traces(texttemplate="%{text:.1f}", textposition="auto")
            fig.update_layout(xaxis_title="CAJAS/HORA", yaxis_title="MOZOS", height=400)
            st.plotly_chart(fig, width="stretch")

        else:
            st.info("No hay datos disponibles para los filtros seleccionados.")

    chart_col3, chart_col4 = st.columns(2)

    with chart_col3:
        if not filtered_orders.empty:
            temp_hour = filtered_orders.copy()

            temp_hour["START ORDER"] = pd.to_datetime(temp_hour["START ORDER"].astype(str), errors="coerce")
            temp_hour["HOUR"] = (temp_hour["START ORDER"].dt.hour)

            cases_hour = (temp_hour.groupby("HOUR")["PICK QTY"].sum().reset_index())

            fig = px.line(cases_hour, x="HOUR", y="PICK QTY", markers=True, color_discrete_sequence=px.colors.qualitative.Safe, title="PRODUCTIVIDAD POR HORA")
            fig.update_layout(xaxis_title="HORA", yaxis_title="CAJAS", height=400)
            st.plotly_chart(fig, width="stretch")

    with chart_col4:
        if not filtered_orders.empty:
            group_user = (filtered_orders.groupby(["ORDER GROUP"])["PICK QTY"].sum().reset_index())

            fig = px.pie(group_user,names="ORDER GROUP", color_discrete_sequence=px.colors.qualitative.Safe, values="PICK QTY", color="ORDER GROUP", title="CAJAS POR GRUPO PICKING",)
            fig.update_layout(height=400)
            st.plotly_chart(fig, width="stretch")

    if st.session_state["productivity_excel"]:
        st.download_button(label="DESCARGAR REPORTE",
                           data=st.session_state["productivity_excel"],
                           file_name=st.session_state["productivity_filename"],
                           mime=("application/vnd.openxmlformats-" "officedocument.spreadsheetml.sheet"), width="stretch")