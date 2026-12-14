import streamlit as st
import pandas as pd
import plotly.express as px
from io import BytesIO
from datetime import datetime

st.set_page_config(page_title="Productividad", page_icon="🛠️", layout="wide")

st.title("PRODUCTIVIDAD")
st.divider()

def find_column(df, candidates, required=True):
    lookup = {str(col).strip().upper(): col for col in df.columns}
    for candidate in candidates:
        found = lookup.get(candidate.strip().upper())
        if found is not None:
            return found
    if required:
        raise ValueError(f"Faltan: {', '.join(candidates)}")
    return None

def prepare_data(uploaded_file):
    df = pd.read_excel(uploaded_file)
    df.columns = [str(col).strip() for col in df.columns]

    col_date = find_column(df, ["Date", "Transaction Date"])
    col_owner = find_column(df, ["OWNER", "Owner"])
    col_user = find_column(df, ["User", "Username", "ADDWHO"])
    col_source = find_column(df, ["Source Type", "SourceType"])
    col_activity = find_column(df, ["Activity"])
    col_qty = find_column(df, ["Quantity", "Qty"])
    col_weight = find_column(df, ["Gross Weight", "GrossWeight"])
    col_lpn = find_column(df, ["To LPN", "ToLPN"])
    col_lottable = find_column(df, ["Lottable07", "Lottable 07"], required=False)
    col_location = find_column(df, ["To Location", "ToLocation"], required=False)

    rename = {
        col_date: "DateTime",
        col_owner: "Owner",
        col_user: "User",
        col_source: "Source Type",
        col_activity: "Activity",
        col_qty: "Quantity",
        col_weight: "Gross Weight",
        col_lpn: "To LPN",
    }
    if col_lottable:
        rename[col_lottable] = "Lottable07"
    if col_location:
        rename[col_location] = "To Location"

    df = df.rename(columns=rename)

    df["DateTime"] = pd.to_datetime(df["DateTime"], dayfirst=True, errors="coerce")
    df = df.dropna(subset=["DateTime"]).copy()

    df["Date"] = df["DateTime"].dt.date
    df["Hour"] = df["DateTime"].dt.hour
    df["Owner"] = df["Owner"].astype("string").str.strip()
    df["User"] = df["User"].astype("string").str.strip()
    df["Source Type"] = df["Source Type"].astype("string").str.strip()
    df["Activity"] = df["Activity"].astype("string").str.strip()
    df["Quantity"] = pd.to_numeric(df["Quantity"], errors="coerce").fillna(0)
    df["Gross Weight"] = pd.to_numeric(df["Gross Weight"], errors="coerce").fillna(0)

    df["Shift"] = df["DateTime"].dt.hour.map(
        lambda hour: "MAÑANA" if 6 <= hour < 14
        else "TARDE" if 14 <= hour < 22
        else "NOCHE"
    )
    df = df.dropna(subset=["Owner", "User"]).copy()
    df = df[df["Owner"].ne("") & df["User"].ne("")].copy()

    return df

def build_summary(df):
    if df.empty:
        return {}

    df_shift = (
        df.groupby(["Owner", "User", "Date"], as_index=False)
        .agg(
            Start=("DateTime", "min"),
            End=("DateTime", "max")
        )
    )
    df_shift["Duration"] = (
        (df_shift["End"] - df_shift["Start"]).dt.total_seconds() / 3600
    ).clip(lower=0).round(2)
    
    df_shift["Start"] = df_shift["Start"].dt.time
    df_shift["End"] = df_shift["End"].dt.time  
    
    df_pick_raw = df[df["Source Type"].str.upper().eq("PICKING")].copy()
    df_pick = (
        df_pick_raw.groupby(["Owner", "User", "Date"], as_index=False)
        .agg(
            Weight=("Gross Weight", "sum"),
            Qty=("Quantity", "sum"),
            Drops=("To LPN", "nunique")
        ).round(2)
    )
    df_pick = df_pick.merge(df_shift, on=["Owner", "User", "Date"], how="left")
    df_pick["Weight/h"] = (df_pick["Weight"] / df_pick["Duration"].where(df_pick["Duration"] > 0)).round(2)
    df_pick["Qty/h"] = (df_pick["Qty"] / df_pick["Duration"].where(df_pick["Duration"] > 0)).round(2)
    df_pick["Drops/h"] = (df_pick["Drops"] / df_pick["Duration"].where(df_pick["Duration"] > 0)).round(2)

    receipt_raw = df[df["Source Type"].str.casefold().eq("ntrreceiptdetailadd")].copy()
    receipt_keys = ["Owner", "Date", "To LPN"]
    receipt_raw = receipt_raw.drop_duplicates(subset=receipt_keys)

    if "Lottable07" in receipt_raw.columns:
        df_receipt = (receipt_raw.groupby(["Owner", "Date", "Lottable07"], as_index=False)
            .agg(
                Weight=("Gross Weight", "sum"),
                Qty=("Quantity", "sum"),
                LPNs=("To LPN", "nunique")
            ).round(2)
        )
    else:
        df_receipt = (
            receipt_raw.groupby(["Owner", "Date"], as_index=False)
            .agg(
                Weight=("Gross Weight", "sum"),
                Qty=("Quantity", "sum"),
                LPNs=("To LPN", "nunique")
            ).round(2)
        )

    load_raw = df[df["Activity"].str.casefold().eq("shipment")].copy()
    df_load = (load_raw.groupby(["Owner", "User", "Date"], as_index=False)
        .agg(
            Weight=("Gross Weight", "sum"),
            Drops=("To LPN", "nunique")
        ).round(2)
    )
    df_load["Weight"] = df_load["Weight"].abs()

    putaway_sources = ["NSPRFPA02", "NSPRFRL01"]
    putaway_raw = df[df["Source Type"].astype(str).str.upper().isin(putaway_sources)].copy()

    if "To Location" in putaway_raw.columns:
        putaway_raw = putaway_raw.drop_duplicates(subset=["Owner", "User", "Date", "To LPN"])
        putaway_raw["Level"] = pd.to_numeric(putaway_raw["To Location"].astype(str).str[6:8], errors="coerce")
        putaway_raw["Putaway"] = putaway_raw["Level"].ge(9).astype(int)
        putaway_raw["Replenishment"] = putaway_raw["Level"].lt(9).astype(int)
        df_putaway = (putaway_raw.groupby(["Owner", "User", "Date"], as_index=False)
            .agg(
                Putaway=("Putaway", "sum"),
                Replenishment=("Replenishment", "sum")
            )
        )
    else:
        df_putaway = pd.DataFrame(columns=["Owner", "User", "Date", "Putaway", "Replenishment"])

    df_hourly = (df_pick_raw.groupby("Hour", as_index=False)
        .agg(
            Qty=("Quantity", "sum"),
            Transactions=("Quantity", "count"),
            Users=("User", "nunique")
        )
    )
    df_hourly = (
        df_hourly.set_index("Hour")
        .reindex(range(24), fill_value=0)
        .rename_axis("Hour")
        .reset_index()
    )

    return {
        "picking": df_pick,
        "receipt": df_receipt,
        "load": df_load,
        "putaway": df_putaway,
        "hourly": df_hourly,
    }

def excel_report(summary):
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        for key, sheet in [
            ("picking", "PICKING"),
            ("receipt", "RECEIPT"),
            ("load", "LOAD"),
            ("putaway", "PUTAWAY"),
        ]:
            summary[key].to_excel(writer, sheet_name=sheet, index=False)
    output.seek(0)
    return output.getvalue()

uploaded_file = st.file_uploader(
    "Archivo Transacciones",
    type=["xlsx"],
    help="Sube la exportación de transacciones de Infor WMS."
)

st.caption("Columnas requeridas: Date, Owner, User, Source Type, Activity, Quantity, Gross Weight, To LPN, Lottable07, To Location.")

if uploaded_file is None:
    st.info("Carga el archivo para generar el dashboard.")
    st.stop()

try:
    df_transaction = prepare_data(uploaded_file)
except Exception as exc:
    st.error("No se pudo procesar el archivo. Comprueba las columnas.")
    st.exception(exc)
    st.stop()

if df_transaction.empty:
    st.warning("El archivo no es válido.")
    st.stop()

st.subheader("FILTROS")

filter_col1, filter_col2, filter_col3, filter_col4 = st.columns(4)

with filter_col1:
    owner_options = sorted(df_transaction["Owner"].dropna().unique().tolist())
    selected_owners = st.multiselect(
        "CLIENTE",
        options=owner_options,
        placeholder="Todos los clientes"
    )

with filter_col2:
    user_base = df_transaction[
        df_transaction["Owner"].isin(selected_owners)
    ] if selected_owners else df_transaction
    user_options = sorted(user_base["User"].dropna().unique().tolist())
    selected_users = st.multiselect(
        "USUARIO",
        options=user_options,
        placeholder="Todos los usuarios"
    )

with filter_col3:
    day_base = user_base[
        user_base["User"].isin(selected_users)
    ] if selected_users else user_base
    day_options = sorted(day_base["Date"].dropna().unique().tolist())
    selected_days = st.multiselect(
        "FECHA",
        options=day_options,
        format_func=lambda value: value.strftime("%d/%m/%Y"),
        placeholder="Todos los días"
    )
    
with filter_col4:
    shift_options = sorted(df_transaction["Shift"].dropna().unique().tolist())
    selected_shifts = st.multiselect(
        "TURNOS",
        options=shift_options,
        placeholder="Todos los turnos"
    )

df_filter = df_transaction.copy()
if selected_owners:
    df_filter = df_filter[df_filter["Owner"].isin(selected_owners)]
if selected_users:
    df_filter = df_filter[df_filter["User"].isin(selected_users)]
if selected_days:
    df_filter = df_filter[df_filter["Date"].isin(selected_days)]
if selected_shifts:
    df_filter = df_filter[df_filter["Shift"].isin(selected_shifts)]

if df_filter.empty:
    st.warning("No hay datos para los filtros seleccionados.")
    st.stop()

summary = build_summary(df_filter)

px.defaults.template = "plotly_white"

total_boxes = summary["picking"]["Qty"].sum()
total_load_kg = summary["load"]["Weight"].sum()
total_receipt_kg = summary["receipt"]["Weight"].sum()

k1, k2, k3 = st.columns(3)
k1.metric("CAJAS", f"{total_boxes:,.0f}")
k2.metric("KG CARGADOS", f"{total_load_kg:,.2f}")
k3.metric("KG RECIBIDOS", f"{total_receipt_kg:,.2f}")

chart_df = (
    summary["picking"].groupby("User", as_index=False)["Qty"]
    .sum().sort_values("Qty", ascending=False)
)
if not chart_df.empty:
    fig = px.bar(
        chart_df,
        x="Qty",
        y="User",
        orientation="h",
        text="Qty",
        color="User",
        color_continuous_scale=px.colors.qualitative.Safe,
        title="CAJAS POR USUARIO",
        labels={"Qty": "CAJAS", "User": "USUARIO"}
    )
    fig.update_traces(texttemplate="%{text:,.0f}", textposition="outside", cliponaxis=False)
    fig.update_layout(
        xaxis_title="CAJAS",
        yaxis_title="MOZOS",
        height=420,
        showlegend=False,
        )
    st.plotly_chart(fig, width="stretch")
else:
    st.info("No hay datos para los filtros seleccionados.")

hourly_df = summary["hourly"].copy()
if not hourly_df.empty and hourly_df["Qty"].sum() > 0:

    fig = px.line(
        hourly_df,
        x="Hour",
        y="Qty",
        title="CAJAS POR HORA",
        color_discrete_sequence=px.colors.qualitative.Safe,
        labels={"Hour": "HORA", "Qty": "CAJAS"}
    )
    
    fig.update_traces(
        mode="lines",
        line=dict(shape="spline", smoothing=1.1, width=3),
        fill="tozeroy",
        fillcolor="rgba(59, 130, 246, 0.10)",
        hovertemplate="Hora: %{x}:00<br>Cajas: %{y:,.0f}<extra></extra>"
    )

    fig.update_layout(
        height=390,
        showlegend=False,
        xaxis=dict(
            title="HORA",
            tickmode="linear",
            dtick=1,
            range=[-0.5, 23.5]
        ),
        yaxis_title="CAJAS",
        margin=dict(l=20, r=35, t=75, b=35),
        hovermode="x unified"
    )
    st.plotly_chart(fig, width="stretch")
else:
    st.info("No hay datos para los filtros seleccionados.")

movements = (
    summary["putaway"].groupby("User", as_index=False)
    [["Putaway", "Replenishment"]].sum()
)
if not movements.empty and movements[["Putaway", "Replenishment"]].to_numpy().sum() > 0:
    movements_long = movements.melt(
        id_vars="User",
        value_vars=["Putaway", "Replenishment"],
        var_name="Tipo",
        value_name="Movimientos"
    )
    fig = px.bar(
        movements_long,
        x="Movimientos",
        y="User",
        color="Tipo",
        barmode="group",
        orientation="h",
        text="Movimientos",
        title="MOVIMIENTOS POR USUARIO",
        labels={"Movimientos": "MOVIMIENTOS", "User": "USUARIO", "Tipo": "TIPO"},
        color_discrete_sequence=px.colors.qualitative.Safe
    )
    fig.update_traces(textposition="outside", cliponaxis=False)
    fig.update_layout(
        height=max(350, 65 * len(movements)),
        legend_title_text="",
        margin=dict(l=20, r=55, t=65, b=35)
    )
    st.plotly_chart(fig, width="stretch")
else:
    st.info("No hay datos para los filtros seleccionados.")

report = excel_report(summary)
stamp = datetime.now().strftime("%d-%m-%Y")
st.download_button(
    "DESCARGAR REPORTE EXCEL",
    data=report,
    file_name=f"PRODUCTIVITY_{stamp}.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    use_container_width=True
)

st.caption(
    "Nota: la duración se estima como el intervalo entre la primera y última "
    "transacción del usuario en el día. No equivale necesariamente a horas "
    "efectivas trabajadas."
)
