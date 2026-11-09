import streamlit as st
import pandas as pd
import plotly.express as px
from io import BytesIO
from datetime import datetime

st.set_page_config(page_title="Ocupación Almacén", page_icon="🛠️",layout="wide")
st.title("OCUPACIÓN ALMACÉN")
st.divider()

for key, default in {
    "warehouse_data": None,
    "warehouse_excel": None,
    "warehouse_filename": None,
}.items():
    if key not in st.session_state:
        st.session_state[key] = default

def num(series, default=0):
    return pd.to_numeric(series, errors="coerce").fillna(default)

def normalize_loc(series):
    return (
        series.astype(str)
        .str.strip()
        .str.replace(".0", "", regex=False)
        .str.replace(" ", "", regex=False)
        .str.zfill(10)
    )

def split_loc(loc_series):
    loc = normalize_loc(loc_series)
    return pd.DataFrame({
        "LOC": loc,
        "SA": loc.str[0:2],
        "AI": loc.str[2:4],
        "PP": loc.str[4:6],
        "LEVEL": num(loc.str[6:8], 0).astype(int),
        "BIN": loc.str[8:10],
    })

def safe_sheet_name(value, used):
    name = "".join(ch for ch in str(value) if ch not in r"[]:*?/\\")
    name = name.strip() or "UNKNOWN"
    name = name[:31]
    base = name
    suffix = 1
    while name in used:
        suffix_text = f"_{suffix}"
        name = f"{base[:31 - len(suffix_text)]}{suffix_text}"
        suffix += 1
    used.add(name)
    return name

def process_dashboard(pack_file, location_file, balance_file):
    df_pack = pd.read_excel(pack_file)
    df_loc = pd.read_excel(location_file)
    df_balance = pd.read_excel(balance_file)

    required = {
        "PACK": {"PACKKEY", "HEIGHTUOM3", "LENGTHUOM3", "WIDTHUOM3"},
        "LOCATION": {
            "LOC", "LOCATIONTYPE", "LOCATIONCATEGORY", "PUTAWAYZONE",
            "CUBICCAPACITY", "StackLimit", "FootPrint"
        },
        "BALANCE": {"Owner", "Item", "Location", "LPN", "On Hand"},
    }
    for label, columns in [
        ("PACK", required["PACK"]),
        ("LOCATION", required["LOCATION"]),
        ("BALANCE", required["BALANCE"]),
    ]:
        current = {
            "PACK": set(df_pack.columns),
            "LOCATION": set(df_loc.columns),
            "BALANCE": set(df_balance.columns),
        }[label]
        missing = columns - current
        if missing:
            raise ValueError(
                f"Faltan las columnas: {label}"
                + ", ".join(sorted(missing))
            )

    df_loc["CUBICCAPACITY"] = (
        df_loc["CUBICCAPACITY"].astype(str).str.replace(",", "", regex=False)
    )
    df_loc = df_loc[
        df_loc["LOCATIONTYPE"].astype(str).str.strip().eq("OTHER")
    ].copy()

    df_pack = df_pack[
        ["PACKKEY", "HEIGHTUOM3", "LENGTHUOM3", "WIDTHUOM3"]
    ].rename(columns={"PACKKEY": "SKU"})

    df_loc = df_loc[
        [
            "LOC", "LOCATIONTYPE", "LOCATIONCATEGORY", "PUTAWAYZONE",
            "CUBICCAPACITY", "StackLimit", "FootPrint"
        ]
    ].rename(columns={
        "StackLimit": "STACKLIMIT",
        "FootPrint": "FOOTPRINT"
    })

    df_balance = df_balance[
        ["Owner", "Item", "Location", "LPN", "On Hand"]
    ].rename(columns={
        "Owner": "OWNER",
        "Item": "SKU",
        "Location": "LOC",
        "On Hand": "QTY"
    })
    virtual_inventory = df_balance[["OWNER", "LOC", "LPN"]].copy()
    virtual_inventory["LOC"] = (
        virtual_inventory["LOC"].astype(str).str.strip()
        .str.replace(".0", "", regex=False)
        .str.replace(" ", "", regex=False)
    )
    virtual_inventory = virtual_inventory[
        virtual_inventory["LOC"].isin(["STAGE", "R1001"])
    ].copy()
    virtual_inventory["OWNER"] = (
        virtual_inventory["OWNER"].astype(str).str.strip()
    )

    locs = df_loc.drop(columns=["LOC"]).join(split_loc(df_loc["LOC"]))
    locs = locs[locs["LOCATIONTYPE"].astype(str).str.strip().eq("OTHER")].copy()
    locs["PUTAWAYZONE"] = (locs["PUTAWAYZONE"].astype(str).str.strip().str.replace(r"\.0$", "", regex=True))
    locs = locs[locs["PUTAWAYZONE"].str.endswith("1", na=False)].copy()
    locs["STACKLIMIT"] = num(locs["STACKLIMIT"], 1)
    locs["FOOTPRINT"] = num(locs["FOOTPRINT"], 0)
    locs["CUBICCAPACITY"] = num(locs["CUBICCAPACITY"], 0)
    locs["CAPACITYMODULE"] = locs["STACKLIMIT"] * locs["FOOTPRINT"]

    df_pack["SKU"] = df_pack["SKU"].astype(str).str.strip()
    
    inv = df_balance.merge(df_pack, on="SKU", how="left")
    inv["LOC"] = normalize_loc(inv["LOC"])
    inv = inv[inv["LOC"].isin(locs["LOC"])].copy()
    inv["OWNER"] = inv["OWNER"].astype(str).str.strip()
    inv["SKU"] = inv["SKU"].astype(str).str.strip()
    inv["QTY"] = num(inv["QTY"], 0)

    for col in ["HEIGHTUOM3", "LENGTHUOM3", "WIDTHUOM3"]:
        inv[col] = num(inv[col], 0)

    inv["VOLUMENSKU"] = (inv["HEIGHTUOM3"] * inv["LENGTHUOM3"] * inv["WIDTHUOM3"]).round(2)
    inv["VOLUMENINV"] = (inv["VOLUMENSKU"] * inv["QTY"]).round(2)
    volume_loc = (inv.groupby("LOC", as_index=False)["VOLUMENINV"].sum().rename(columns={"VOLUMENINV": "VOLUMEN INV"}))
    lpn_loc = (inv.groupby("LOC", as_index=False)["LPN"].nunique().rename(columns={"LPN": "NUM LPN"}))
    total = (locs.merge(volume_loc, on="LOC", how="left").merge(lpn_loc, on="LOC", how="left"))
    total["VOLUMEN INV"] = total["VOLUMEN INV"].fillna(0)
    total["NUM LPN"] = total["NUM LPN"].fillna(0)

    pool_mask = total["LOCATIONCATEGORY"].eq("PCAROUSEL")
    capacity_valid = total["CAPACITYMODULE"] > 0
    use_normal = (~pool_mask) | (pool_mask & capacity_valid &(total["NUM LPN"] <= total["CAPACITYMODULE"]))
    use_pool = (pool_mask & capacity_valid &(total["NUM LPN"] > total["CAPACITYMODULE"]))

    occ_normal = (total["NUM LPN"].div(total["CAPACITYMODULE"].where(total["CAPACITYMODULE"] > 0)).mul(100))
    occ_pool = (total["VOLUMEN INV"].div(total["CUBICCAPACITY"].where(total["CUBICCAPACITY"] > 0)).mul(100))
    total["LOC OCCUPATION(%)"] = (occ_normal.where(use_normal, occ_pool).fillna(0).clip(lower=0, upper=100).round(2))

    total["CAPACITYDISP"] = (total["CAPACITYMODULE"] - total["NUM LPN"]).clip(lower=0)
    total["CAPACITYOCUP"] = total["CAPACITYMODULE"] - total["CAPACITYDISP"]
    for col in ["CAPACITYMODULE", "CAPACITYDISP", "CAPACITYOCUP"]:
        total[col] = pd.to_numeric(total[col], errors="coerce").fillna(0)

    total = total[[
        "LOC", 
        "LOCATIONCATEGORY", 
        "PUTAWAYZONE", 
        "NUM LPN",
        "CAPACITYMODULE", 
        "CAPACITYOCUP", 
        "CAPACITYDISP",
        "CUBICCAPACITY", 
        "LOC OCCUPATION(%)"
    ]].copy()

    owner_loc = (inv.groupby(["OWNER", "LOC"], as_index=False)["LPN"].nunique().rename(columns={"LPN": "NUM LPN OWNER"}))
    owners = pd.DataFrame({"OWNER": sorted(inv["OWNER"].astype(str).str.strip().unique())})

    owner_occup = owners.assign(_key=1).merge(locs[["LOC", "LOCATIONCATEGORY", "PUTAWAYZONE", "CAPACITYMODULE"]].assign(_key=1),on="_key", how="inner").drop(columns="_key")

    owner_occup = owner_occup.merge(owner_loc, on=["OWNER", "LOC"], how="left")
    owner_occup = owner_occup.merge(total[["LOC", "LOC OCCUPATION(%)"]], on="LOC", how="left")
    owner_occup["NUM LPN OWNER"] = (owner_occup["NUM LPN OWNER"].fillna(0).astype(int))
    owner_occup["OWNER OCCUPATION(%)"] = (owner_occup["LOC OCCUPATION(%)"].fillna(0).round(2))

    category_upper = owner_occup["LOCATIONCATEGORY"].astype(str).str.upper()
    drive_in_mask = category_upper.str.contains("DRIVE", na=False)
    carousel_mask = category_upper.eq("PCAROUSEL")
    has_lpn_mask = owner_occup["NUM LPN OWNER"].gt(0)

    owner_occup["DRIVEIN STATUS"] = "DISPONIBLE"
    owner_occup.loc[drive_in_mask, "DRIVEIN STATUS"] = (owner_occup.loc[drive_in_mask, "OWNER OCCUPATION(%)"].gt(70).map({True: "NO DISPONIBLE", False: "DISPONIBLE"}))
    owner_occup.loc[carousel_mask, "DRIVEIN STATUS"] = (owner_occup.loc[carousel_mask, "OWNER OCCUPATION(%)"].gt(50).map({True: "NO DISPONIBLE", False: "DISPONIBLE"}))
    owner_occup.loc[~drive_in_mask & ~carousel_mask & has_lpn_mask, "DRIVEIN STATUS"] = "NO DISPONIBLE"
    owner_occup["OWNER OCCUPATION(%)"] = (owner_occup["OWNER OCCUPATION(%)"].where(owner_occup["DRIVEIN STATUS"].ne("NO DISPONIBLE"), 100).round(2))

    owner_occup = owner_occup[[
        "OWNER", 
        "LOC", 
        "PUTAWAYZONE", 
        "LOCATIONCATEGORY",
        "NUM LPN OWNER", 
        "CAPACITYMODULE",
        "OWNER OCCUPATION(%)", 
        "DRIVEIN STATUS"
    ]].sort_values(["OWNER", "LOC"]).reset_index(drop=True)

    owner_occup_summary = (owner_occup.groupby("OWNER", as_index=False)
        .agg(**{
                "TOTAL LOCATIONS": ("LOC", "count"),
                "OCCUPIED LOCATIONS": ("NUM LPN OWNER", lambda s: int((s > 0).sum()))
            }
        )
    )
    total_warehouse_locations = owner_occup["LOC"].nunique()
    total_occupied_locations = (owner_occup["NUM LPN OWNER"] > 0).sum()

    owner_occup_summary["OWNER TOTAL OCCUPATION(%)"] = (owner_occup_summary["OCCUPIED LOCATIONS"].div(total_warehouse_locations if total_warehouse_locations else 1).mul(100).round(2))
    owner_occup_summary["OWNERS OCCUPIED(%)"] = (owner_occup_summary["OCCUPIED LOCATIONS"].div(total_occupied_locations if total_occupied_locations else 1).mul(100).round(2))
    owner_occup_summary = owner_occup_summary[
    owner_occup_summary["OWNER TOTAL OCCUPATION(%)"] > 0].sort_values("OWNER TOTAL OCCUPATION(%)", ascending=False).reset_index(drop=True)

    zone_occup = (
        total.groupby("PUTAWAYZONE", as_index=False)
        .agg(
            TOTAL_UBICACIONES=("LOC", "count"),
            TOTAL_CAPACITYMODULE=("CAPACITYMODULE", "sum"),
            TOTAL_CAPACITYDISP=("CAPACITYDISP", "sum"),
            TOTAL_CAPACITYOCUP=("CAPACITYOCUP", "sum")
        )
    )
    zone_occup["ZONE_OCCUPATION(%)"] = (zone_occup["TOTAL_CAPACITYOCUP"].div(zone_occup["TOTAL_CAPACITYMODULE"].where(zone_occup["TOTAL_CAPACITYMODULE"] > 0)).fillna(0).mul(100).round(2))

    virtual_locs = ["STAGE", "R1001"]
    bal_lpn = df_balance[["LOC", "LPN"]].copy()
    bal_lpn["LOC"] = (bal_lpn["LOC"].astype(str).str.strip().str.replace(".0", "", regex=False).str.replace(" ", "", regex=False))
    lpn_virtual = (
        bal_lpn[bal_lpn["LOC"].isin(virtual_locs)].assign(ZONE=lambda d: d["LOC"]))
    zone_map = locs[["LOC", "PUTAWAYZONE"]].drop_duplicates("LOC")
    lpn_real = (bal_lpn.assign(LOC=normalize_loc(bal_lpn["LOC"])).merge(zone_map, on="LOC", how="inner").rename(columns={"PUTAWAYZONE": "ZONE"}))
    zone_lpn = (pd.concat([lpn_real[["ZONE", "LPN"]], lpn_virtual[["ZONE", "LPN"]]]).groupby("ZONE", as_index=False)["LPN"].nunique().rename(columns={"LPN": "NUM LPN"}))
    zone_lpn["LPN(%)"] = (zone_lpn["NUM LPN"].div(zone_lpn["NUM LPN"].sum() if zone_lpn["NUM LPN"].sum() else 1).mul(100).round(2))

    area_map = {"4": "SECO", "3": "CONGELADO", "2": "REFRIGERADO"}
    zone_occup["AREA"] = (zone_occup["PUTAWAYZONE"].astype(str).str[0:1].map(area_map).fillna("OTRAS"))
    area_occup = (zone_occup.groupby("AREA", as_index=False)
        .agg(
            TOTAL_CAPACITYMODULE=("TOTAL_CAPACITYMODULE", "sum"),
            TOTAL_CAPACITYDISP=("TOTAL_CAPACITYDISP", "sum"),
            TOTAL_CAPACITYOCUP=("TOTAL_CAPACITYOCUP", "sum")
        )
    )
    area_occup["AREA_OCCUPATION(%)"] = (area_occup["TOTAL_CAPACITYOCUP"].div(area_occup["TOTAL_CAPACITYMODULE"].where(area_occup["TOTAL_CAPACITYMODULE"] > 0)).fillna(0).mul(100).round(2))

    total_export = total[[
        "LOC", "LOCATIONCATEGORY", "PUTAWAYZONE", "NUM LPN",
        "CAPACITYMODULE", "LOC OCCUPATION(%)"
    ]].rename(columns={
        "LOC": "LOCATION",
        "LOCATIONCATEGORY": "CATEGORY",
        "PUTAWAYZONE": "ZONE",
        "CAPACITYMODULE": "CAPACITY MODULE"
    })
    category_upper_total = total_export["CATEGORY"].astype(str).str.upper()
    drive_total = category_upper_total.str.contains("DRIVE", na=False)
    carousel_total = category_upper_total.eq("PCAROUSEL")
    has_lpn_total = total_export["NUM LPN"].gt(0)

    total_export["STATUS"] = "AVAILABLE"
    total_export.loc[drive_total, "STATUS"] = (
        total_export.loc[drive_total, "LOC OCCUPATION(%)"]
        .gt(70).map({True: "NOT AVAILABLE", False: "AVAILABLE"})
    )
    total_export.loc[carousel_total, "STATUS"] = (
        total_export.loc[carousel_total, "LOC OCCUPATION(%)"]
        .gt(50).map({True: "NOT AVAILABLE", False: "AVAILABLE"})
    )
    total_export.loc[
        ~drive_total & ~carousel_total & has_lpn_total, "STATUS"
    ] = "NOT AVAILABLE"
    total_export["LOC OCCUPATION(%)"] = (
        total_export["LOC OCCUPATION(%)"]
        .where(total_export["STATUS"].ne("NOT AVAILABLE"), 100).round(2)
    )

    zone_status = total_export[
        ["ZONE", "CAPACITY MODULE", "STATUS"]
    ].copy()
    zone_status["EFFECTIVE OCCUPIED"] = zone_status[
        "CAPACITY MODULE"
    ].where(zone_status["STATUS"].eq("NOT AVAILABLE"), 0)
    zone_export = (
        zone_status.groupby("ZONE", as_index=False)
        .agg(
            **{
                "TOTAL LOCATIONS": ("STATUS", "count"),
                "CAPACITY MODULE": ("CAPACITY MODULE", "sum"),
                "CAPACITY OCCUPIED": ("EFFECTIVE OCCUPIED", "sum")
            }
        )
    )
    zone_export["CAPACITY AVAILABLE"] = (
        zone_export["CAPACITY MODULE"] - zone_export["CAPACITY OCCUPIED"]
    ).clip(lower=0)
    zone_export["ZONE OCCUPATION(%)"] = (
        zone_export["CAPACITY OCCUPIED"]
        .div(zone_export["CAPACITY MODULE"].where(
            zone_export["CAPACITY MODULE"] > 0
        ))
        .fillna(0).mul(100).round(2)
    )

    area_export = area_occup.rename(columns={
        "TOTAL_CAPACITYMODULE": "CAPACITY MODULE",
        "TOTAL_CAPACITYDISP": "CAPACITY AVAILABLE",
        "TOTAL_CAPACITYOCUP": "CAPACITY OCCUPIED",
        "AREA_OCCUPATION(%)": "AREA OCCUPATION(%)"
    })

    owner_export = owner_occup.rename(columns={
        "LOC": "LOCATION",
        "PUTAWAYZONE": "ZONE",
        "LOCATIONCATEGORY": "CATEGORY",
        "NUM LPN OWNER": "TOTAL LPN OWNER",
        "CAPACITYMODULE": "TOTAL CAPACITY MODULE",
        "DRIVEIN STATUS": "STATUS"
    })

    owner_summary_export = owner_occup_summary.drop(
        columns=["OWNER TOTAL OCCUPATION(%)"], errors="ignore"
    ).rename(columns={"OWNERS OCCUPIED(%)": "OCCUPATION(%)"})

    owner_tabs = {}
    for owner, owner_df in owner_export.groupby("OWNER"):
        occupied = owner_df[owner_df["TOTAL LPN OWNER"] > 0].copy()
        if not occupied.empty:
            owner_tabs[str(owner)] = occupied

    return {
        "total": total,
        "total_export": total_export,
        "zone_occup": zone_occup,
        "zone_export": zone_export,
        "zone_lpn": zone_lpn,
        "area_occup": area_occup,
        "area_export": area_export,
        "owner_occup": owner_occup,
        "owner_export": owner_export,
        "owner_summary": owner_occup_summary,
        "owner_summary_export": owner_summary_export,
        "owner_tabs": owner_tabs,
        "inventory": inv.copy(),
        "virtual_inventory": virtual_inventory,
        "location_master": locs.copy(),
    }


def make_excel(data):
    output = BytesIO()
    used = {"LOCATIONS", "ZONES", "LPN ZONE", "AREAS", "OWNER SUMMARY"}
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        data["total_export"].to_excel(
            writer, sheet_name="LOCATIONS", index=False
        )
        data["zone_export"].to_excel(
            writer, sheet_name="ZONES", index=False
        )
        data["zone_lpn"].to_excel(
            writer, sheet_name="LPN ZONE", index=False
        )
        data["area_export"].to_excel(
            writer, sheet_name="AREAS", index=False
        )
        data["owner_summary_export"].to_excel(
            writer, sheet_name="OWNER SUMMARY", index=False
        )
        for owner, owner_df in data["owner_tabs"].items():
            sheet = safe_sheet_name(owner, used)
            owner_df.to_excel(writer, sheet_name=sheet, index=False)
    output.seek(0)
    return output.getvalue()


# ---------------------------------------------------------------------
# FILE UPLOAD - SAME WORKFLOW AS PRODUCTIVITY
# ---------------------------------------------------------------------
st.subheader("ARCHIVOS DE ENTRADA")
file_col1, file_col2, file_col3 = st.columns(3)

with file_col1:
    pack_file = st.file_uploader(
        "Archivo Pack", type=["xlsx"], key="warehouse_pack"
    )
with file_col2:
    location_file = st.file_uploader(
        "Archivo Locations", type=["xlsx"], key="warehouse_locations"
    )
with file_col3:
    balance_file = st.file_uploader(
        "Archivo Balance", type=["xlsx"], key="warehouse_balance"
    )

if st.button("GENERAR DASHBOARD", type="primary", use_container_width=True):
    if not all([pack_file, location_file, balance_file]):
        st.error("Carga los tres archivos necesarios: Pack, Locations y Balance.")
    else:
        progress = st.progress(0)
        status = st.empty()
        try:
            status.info("Procesando archivos y calculando ocupación...")
            result = process_dashboard(
                BytesIO(pack_file.getvalue()),
                BytesIO(location_file.getvalue()),
                BytesIO(balance_file.getvalue())
            )
          
            progress.progress(65)
            status.info("Preparando Excel de resultados...")
            excel_bytes = make_excel(result)

            stamp = datetime.now().strftime("%d-%m-%Y")
            st.session_state["warehouse_data"] = result
            st.session_state["warehouse_excel"] = excel_bytes
            st.session_state["warehouse_filename"] = f"OCCUPATION_{stamp}.xlsx"

            progress.progress(100)
            status.success("Dashboard generado correctamente.")
        except Exception as exc:
            progress.empty()
            status.error("No se pudo generar el dashboard.")
            st.exception(exc)


# ---------------------------------------------------------------------
# DASHBOARD
# ---------------------------------------------------------------------
if st.session_state["warehouse_data"] is not None:
    data = st.session_state["warehouse_data"]
    total = data["total"].copy()
    zone_occup = data["zone_occup"].copy()
    area_occup = data["area_occup"].copy()
    zone_lpn = data["zone_lpn"].copy()
    owner_occup = data["owner_occup"].copy()
    virtual_inventory_available = "virtual_inventory" in data
    virtual_inventory = data.get(
        "virtual_inventory",
        pd.DataFrame(columns=["OWNER", "LOC", "LPN"])
    )

    st.divider()
    st.subheader("FILTROS")

    # Los tres filtros principales del dashboard
    area_map = {"4": "SECO", "3": "CONGELADO", "2": "REFRIGERADO"}
    area_options = sorted(
        total["PUTAWAYZONE"].astype(str).str[0:1].map(area_map)
        .fillna("OTRAS").unique()
    )
    zone_options = sorted(
        set(total["PUTAWAYZONE"].dropna().astype(str))
        | set(zone_lpn["ZONE"].dropna().astype(str))
    )
    client_options = sorted(
        set(data["inventory"]["OWNER"].dropna().astype(str))
        | set(virtual_inventory["OWNER"].dropna().astype(str))
    )

    filter_col1, filter_col2, filter_col3 = st.columns(3)

    with filter_col1:
        selected_areas = st.multiselect(
            "ÁREA", area_options, placeholder="Todas las áreas"
        )

    with filter_col2:
        selected_zones = st.multiselect(
            "ZONA", zone_options, placeholder="Todas las zonas"
        )

    with filter_col3:
        selected_clients = st.multiselect(
            "CLIENTE", client_options, placeholder="Todos los clientes"
        )

    # Aplicar filtros de área y zona a las ubicaciones
    filtered_total = total.copy()
    filtered_total["AREA"] = (
        filtered_total["PUTAWAYZONE"].astype(str).str[0:1]
        .map(area_map).fillna("OTRAS")
    )

    if selected_areas:
        filtered_total = filtered_total[
            filtered_total["AREA"].isin(selected_areas)
        ]

    if selected_zones:
        filtered_total = filtered_total[
            filtered_total["PUTAWAYZONE"].astype(str).isin(selected_zones)
        ]

    # Aplicar el filtro de cliente al inventario
    filtered_inventory = data["inventory"].copy()
    if selected_clients:
        filtered_inventory = filtered_inventory[
            filtered_inventory["OWNER"].astype(str).isin(selected_clients)
        ]

    # Recalcular ocupación para los clientes seleccionados.
    # Si no hay cliente seleccionado, se conserva la ocupación global original.
    if selected_clients:
        client_loc = (
            filtered_inventory.groupby("LOC", as_index=False)
            .agg(
                **{
                    "NUM LPN": ("LPN", "nunique"),
                    "VOLUMEN INV": ("VOLUMENINV", "sum")
                }
            )
        )
        filtered_total = filtered_total.drop(
            columns=["NUM LPN", "VOLUMEN INV", "CAPACITYDISP",
                     "CAPACITYOCUP", "LOC OCCUPATION(%)"],
            errors="ignore"
        ).merge(client_loc, on="LOC", how="left")

        filtered_total["NUM LPN"] = filtered_total["NUM LPN"].fillna(0)
        filtered_total["VOLUMEN INV"] = filtered_total["VOLUMEN INV"].fillna(0)

        pool_mask = filtered_total["LOCATIONCATEGORY"].eq("PCAROUSEL")
        capacity_valid = filtered_total["CAPACITYMODULE"] > 0
        use_normal = (~pool_mask) | (
            pool_mask & capacity_valid &
            (filtered_total["NUM LPN"] <= filtered_total["CAPACITYMODULE"])
        )
        occ_normal = (
            filtered_total["NUM LPN"]
            .div(filtered_total["CAPACITYMODULE"].where(
                filtered_total["CAPACITYMODULE"] > 0
            )).mul(100)
        )
        occ_pool = (
            filtered_total["VOLUMEN INV"]
            .div(filtered_total["CUBICCAPACITY"].where(
                filtered_total["CUBICCAPACITY"] > 0
            )).mul(100)
        )
        filtered_total["LOC OCCUPATION(%)"] = (
            occ_normal.where(use_normal, occ_pool)
            .fillna(0).clip(0, 100).round(2)
        )
        filtered_total["CAPACITYDISP"] = (
            filtered_total["CAPACITYMODULE"] - filtered_total["NUM LPN"]
        ).clip(lower=0)
        filtered_total["CAPACITYOCUP"] = (
            filtered_total["CAPACITYMODULE"] - filtered_total["CAPACITYDISP"]
        )

    filtered_zones = (
        filtered_total.groupby("PUTAWAYZONE", as_index=False)
        .agg(
            TOTAL_UBICACIONES=("LOC", "count"),
            TOTAL_CAPACITYMODULE=("CAPACITYMODULE", "sum"),
            TOTAL_CAPACITYDISP=("CAPACITYDISP", "sum"),
            TOTAL_CAPACITYOCUP=("CAPACITYOCUP", "sum")
        )
    )
    filtered_zones["ZONE_OCCUPATION(%)"] = (
        filtered_zones["TOTAL_CAPACITYOCUP"]
        .div(filtered_zones["TOTAL_CAPACITYMODULE"].where(
            filtered_zones["TOTAL_CAPACITYMODULE"] > 0
        ))
        .fillna(0).mul(100).round(2)
    )

    # Recalcular LPN por zona, incluyendo las ubicaciones virtuales.
    inventory_for_lpn = filtered_inventory.copy()
    zone_map = data["location_master"][
        ["LOC", "PUTAWAYZONE"]
    ].drop_duplicates("LOC")
    inventory_real = inventory_for_lpn.merge(
        zone_map, on="LOC", how="inner"
    ).rename(columns={"PUTAWAYZONE": "ZONE"})
    virtual_inventory_for_lpn = virtual_inventory.copy()
    if selected_clients:
        virtual_inventory_for_lpn = virtual_inventory_for_lpn[
            virtual_inventory_for_lpn["OWNER"].astype(str).isin(
                selected_clients
            )
        ]
    virtual_inventory_for_lpn = virtual_inventory_for_lpn.rename(
        columns={"LOC": "ZONE"}
    )
    inventory_for_zone_lpn = pd.concat([
        inventory_real[["ZONE", "LPN"]],
        virtual_inventory_for_lpn[["ZONE", "LPN"]]
    ], ignore_index=True)

    filtered_zone_lpn = (
        inventory_for_zone_lpn.groupby("ZONE", as_index=False)["LPN"].nunique()
        .rename(columns={"LPN": "NUM LPN"})
    )

    if selected_areas:
        filtered_zone_lpn = filtered_zone_lpn[
            filtered_zone_lpn["ZONE"].astype(str).str[0:1].map(area_map)
            .fillna("OTRAS").isin(selected_areas)
        ]
    if selected_zones:
        filtered_zone_lpn = filtered_zone_lpn[
            filtered_zone_lpn["ZONE"].astype(str).isin(selected_zones)
        ]

    filtered_zone_lpn["LPN(%)"] = (
        filtered_zone_lpn["NUM LPN"]
        .div(filtered_zone_lpn["NUM LPN"].sum() or 1)
        .mul(100).round(2)
    )

    filtered_owner_inventory = filtered_inventory[
        filtered_inventory["LOC"].isin(filtered_total["LOC"])
    ]
    filtered_owner_occup = (
        filtered_owner_inventory.groupby(["OWNER", "LOC"], as_index=False)[
            "LPN"
        ].nunique()
        .rename(columns={"LPN": "NUM LPN OWNER"})
        .groupby("OWNER", as_index=False)
        .agg(
            **{
                "OCCUPIED LOCATIONS": (
                    "NUM LPN OWNER", lambda values: int((values > 0).sum())
                )
            }
        )
    )
    filtered_owner_occup = filtered_owner_occup[
        filtered_owner_occup["OCCUPIED LOCATIONS"] > 0
    ]

    total_locations = len(filtered_total)
    occupied_locations = int((filtered_total["NUM LPN"] > 0).sum())
    total_capacity = filtered_total["CAPACITYMODULE"].sum()
    occupied_capacity = filtered_total["CAPACITYOCUP"].sum()
    available_capacity = max(total_capacity - occupied_capacity, 0)
    occupation_pct = (
        occupied_capacity / total_capacity * 100 if total_capacity else 0
    )

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("CAPACIDAD TOTAL", f"{total_capacity:,.0f}")
    k2.metric("CAPACIDAD OCUPADA", f"{occupied_capacity:,.0f}")
    k3.metric("CAPACIDAD DISPONIBLE", f"{available_capacity:,.0f}")
    k4.metric("OCUPACIÓN", f"{occupation_pct:,.2f}%")

    chart1, chart2 = st.columns(2)
    with chart1:
        chart_df = filtered_zones[
            filtered_zones["ZONE_OCCUPATION(%)"] > 0
        ].sort_values("ZONE_OCCUPATION(%)").copy()
        if not chart_df.empty:
            chart_df["LABEL"] = chart_df["ZONE_OCCUPATION(%)"].apply(
                lambda value: f"{value:.2f}%" if value >= 1 else ""
            )
            fig = px.bar(
                chart_df,
                x="ZONE_OCCUPATION(%)",
                y="PUTAWAYZONE",
                orientation="h",
                color="PUTAWAYZONE",
                text="LABEL",
                color_discrete_sequence=px.colors.qualitative.Safe,
                title="OCUPACIÓN POR PUTAWAY ZONE",
                labels={
                    "ZONE_OCCUPATION(%)": "OCUPACIÓN (%)",
                    "PUTAWAYZONE": "PUTAWAY ZONE"
                }
            )
            fig.update_traces(textposition="outside")
            fig.update_layout(showlegend=False)
            fig.update_yaxes(type="category")
            fig.update_layout(height=420, xaxis_range=[0, 110])
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No hay zonas con ocupación para los filtros seleccionados.")

    with chart2:
        filtered_area = (
            filtered_zones.assign(
                AREA=filtered_zones["PUTAWAYZONE"].astype(str).str[0:1].map({
                    "4": "SECO", "3": "CONGELADO", "2": "REFRIGERADO"
                }).fillna("OTRAS")
            )
            .groupby("AREA", as_index=False)
            .agg(
                CAPACITY_OCCUPIED=("TOTAL_CAPACITYOCUP", "sum"),
                CAPACITY_TOTAL=("TOTAL_CAPACITYMODULE", "sum")
            )
        )
        filtered_area["OCCUPATION(%)"] = (
            filtered_area["CAPACITY_OCCUPIED"]
            .div(filtered_area["CAPACITY_TOTAL"].where(
                filtered_area["CAPACITY_TOTAL"] > 0
            ))
            .fillna(0).mul(100).round(2)
        )
        filtered_area["LABEL"] = filtered_area["OCCUPATION(%)"].apply(
            lambda value: f"{value:.1f}%" if value >= 1 else ""
        )
        filtered_area = filtered_area[
            filtered_area["OCCUPATION(%)"] > 0
        ]
        if not filtered_area.empty:
            fig = px.bar(
                filtered_area,
                x="AREA",
                y="OCCUPATION(%)",
                color="AREA",
                text="LABEL",
                color_discrete_sequence=px.colors.qualitative.Safe,
                title="OCUPACIÓN POR ÁREA",
                labels={"OCCUPATION(%)": "OCUPACIÓN (%)"}
            )
            fig.update_traces(textposition="outside")
            fig.update_layout(
                height=380, yaxis_range=[0, 110], showlegend=False
            )
            st.plotly_chart(fig, use_container_width=True)


    chart3, chart4 = st.columns(2)
    
    with chart3:
        zone_lpn_chart = filtered_zone_lpn[
            filtered_zone_lpn["NUM LPN"] > 0
        ]
        if not virtual_inventory_available:
            st.info(
                "Vuelve a generar el dashboard para incluir LPN de STAGE y R1001."
            )
        elif not zone_lpn_chart.empty:
            fig = px.pie(
                zone_lpn_chart,
                names="ZONE",
                values="NUM LPN",
                hole=0.50,
                title="DISTRIBUCIÓN DE LPN POR ZONA",
                color_discrete_sequence=px.colors.qualitative.Safe
            )
            fig.update_layout(height=380)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No hay LPN por zona para los filtros seleccionados.")
    
    with chart4:
        owner_occup_chart = filtered_owner_occup[
            filtered_owner_occup["OCCUPIED LOCATIONS"] > 0
        ]
        if not owner_occup_chart.empty:
            fig = px.pie(
                owner_occup_chart,
                names="OWNER",
                values="OCCUPIED LOCATIONS",
                #hole=0.45,
                title="OCUPACIÓN POR OWNER",
                color_discrete_sequence=px.colors.qualitative.Safe,
                labels={"OCCUPIED LOCATIONS": "UBICACIONES OCUPADAS"}
            )
            fig.update_traces(
                textinfo="label+percent",
                hovertemplate=(
                    "%{label}<br>Localizaciones: %{value}"
                    "<br>Ocupación: %{percent}<extra></extra>"
                )
            )
            fig.update_layout(height=380)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No hay ocupación por owner para los filtros seleccionados.")

    st.divider()

    st.download_button(
        label="DESCARGAR REPORTE EXCEL",
        data=st.session_state["warehouse_excel"],
        file_name=st.session_state["warehouse_filename"],
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True
    )
