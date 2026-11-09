# ===================================
# Author: Antonio Ramírez
# Company: Havi Spain
# -----------------------------------
# Tool: Process Data
# ===================================

import os
import re
from datetime import datetime
import pandas as pd
from tqdm import tqdm
from engine.structure_builder import script_dir, state_file, subsection_separator, read_root, ask_text, ask_float, write_root

kisoft_rename = {
    "Storage area": "SA", "Aisle": "AI", "Field": "FIELD", "Level": "LEVEL",
    "Width [mm]": "Width_mm", "Depth [mm]": "Depth_mm", "Height [mm]": "Height_mm",
}
kisoft_required = ["SA", "AI", "FIELD", "LEVEL"]
dim_cols = ["Depth_cm", "Height_cm"]
structure_rename = {
    "sa": "SA", "ai": "AI", "field": "FIELD", "bin": "BIN",
    "zone_pick": "ZONE_PICK", "zone_res": "ZONE_RES", "zone_reserve": "ZONE_RES", "zone_alm": "ZONE_ALM", "id_pick": "ID_ESTRUCTURA",
    "footprint": "FOOTPRINT", "stacklimit": "STACKLIMIT", "type": "TYPE",
    "pool": "POOL", "items": "ITEMS", "bbds": "BBDS",
    "loc_base": "LOCATION_BASE", "location_base": "LOCATION_BASE", "location": "LOCATION_BASE",
    "x_bin": "XCOORD", "y_bin": "YCOORD", "width_override": "WIDTH_OVERRIDE", "width_overwrite": "WIDTH_OVERRIDE",
    "width_channel": "WIDTH_CHANNEL", "bins_module": "BINS_MOD", "bins_mod": "BINS_MOD",
    "orientation": "ORIENTATION", "ploc_mode": "PLOC_MODE",
    "add_levels": "ADD_LEVELS", "number_levels": "NUM_LEVELS",
}

# Configura el entorno solicitando al usuario la carpeta raíz del centro, el archivo de KiSoft y la altura de la viga.
def setup_environment():

    default_root = read_root() or ""
    selected_root = ask_text("Introduce la carpeta de los archivos del centro", "ESTRUCTURAS")
    if not selected_root:
        raise ValueError("[WRN] Debes indicar la carpeta del centro.")

    base_user_dir = os.path.join(os.path.dirname(state_file), "USUARIO")
    root = selected_root if os.path.isabs(selected_root) else os.path.abspath(os.path.join(base_user_dir, selected_root))
    
    # Si la ruta no existe, intentamos buscarla directamente dentro de USUARIO
    if not os.path.exists(root):
        potential_root = os.path.join(base_user_dir, selected_root)
        if os.path.exists(potential_root):
            root = potential_root
            
    write_root(root)

    kisoft_input = ask_text("Introduce el archivo de KiSoft", "")
    if not kisoft_input:
        raise ValueError("[WRN] Debes indicar el archivo de KiSoft.")
    if not kisoft_input.lower().endswith(".xlsx"):
        kisoft_input += ".xlsx"
    # El archivo KiSoft relativo se busca en la misma carpeta del script.
    kisoft = kisoft_input if os.path.isabs(kisoft_input) else os.path.join(root, kisoft_input)

    if not os.path.exists(kisoft):
        raise ValueError(f"[ERR] No existe el archivo de KiSoft en la ruta: {kisoft}")

    beam = ask_float("Introduce la altura de la viga (cm)", 13)
    return root, kisoft, beam

# Convierte una serie de medidas en milímetros a centímetros, manejando errores y valores no numéricos.
def mm_to_cm(series):
    values = series.astype(str).str.strip()

    # KiSoft puede mezclar texto como "2,700" con valores numéricos como 2.7,
    # que en el Excel representan 2.700 mm.
    normalized = values.str.replace(r"(?<=\d)[,.](?=\d{3}(?:\D|$))", "", regex=True)
    millimeters = pd.to_numeric(normalized, errors="coerce")
    millimeters = millimeters.where(millimeters.abs() >= 100, millimeters * 1000)

    return (millimeters.fillna(0) / 10).astype(int)
# Convierte una columna de un DataFrame a numérica, manejando errores y valores no numéricos, y rellenando con un valor por defecto.
def num(df, col, default=0.0):
    if col not in df.columns:
        return pd.Series(default, index=df.index, dtype="float64")
    return pd.to_numeric(df[col], errors="coerce").fillna(default)

# Convierte una serie a formato de dos dígitos, manejando errores y valores no numéricos, y rellenando con ceros a la izquierda.
def two_digit(series):
    return pd.to_numeric(series, errors="coerce").fillna(0).astype(int).astype(str).str.zfill(2)

# Normaliza un nombre de columna eliminando espacios, guiones, puntos y otros caracteres, y convirtiendo a minúsculas.
def normalize_col(name):
    return re.sub(r"_+", "_", re.sub(r"[\s\-./]+", "_", str(name).strip().lower())).strip("_")

# Verifica si están las columnas requeridas en una lista de columnas.
def required_columns(columns):
    normalized = {normalize_col(col) for col in columns}
    return (
        any(col in normalized for col in {"loc_base", "location_base", "location"})
        or {"sa", "ai", "field", "bin"}.issubset(normalized))

# Lee un archivo de Excel y devuelve un DataFrame de la primera hoja que contenga las columnas requeridas, o lanza un error si no se encuentra ninguna.
def read_excel(path):
    with pd.ExcelFile(path) as xls:
        sheet = next(
            (s for s in xls.sheet_names if required_columns(xls.parse(s, nrows=0).columns.tolist())),
            None
        )
        if sheet is None:
            raise ValueError("[ERR] No se encontraron las columnas requeridas.")
        return xls.parse(sheet).copy()

# Verifica si un archivo es un Excel válido para procesar, excluyendo archivos temporales, de salida o el mismo KiSoft, y asegurándose de que contenga las columnas requeridas en alguna hoja.
def is_valid_excel(path, root_path, kisoft_path):
    print(f"[DEBUG] Evaluando archivo: {path}")

    name = os.path.basename(path).lower()
    if (
        not name.endswith(".xlsx")
        or name.startswith("~$")
        or name.endswith(("_wms.xlsx", "_inventario_wms.xlsx"))
        or os.path.abspath(path) == os.path.abspath(kisoft_path)
    ):
        if not name.endswith(".xlsx"):
            print(f"[DEBUG] {path} descartado: no es .xlsx")
        return False
    try:
        top = os.path.relpath(path, root_path).replace("\\", "/").split("/", 1)[0].upper()
        if top in {"WMS", "WMS_OUTPUT", "INVENTARIO", "INFOR_WMS"}:
            print(f"[DEBUG] {path} descartado porque: <motivo>")
            return False
    except ValueError:
        pass
    try:
        with pd.ExcelFile(path) as xls:
            return any(required_columns(xls.parse(s, nrows=0).columns.tolist()) for s in xls.sheet_names)
    except Exception:
        print(f"[DEBUG] {path} descartado porque: <motivo>")
        return False

# Repite los valores de nivel 0 a los niveles 10, 20, etc. para cada combinación de SA/AI/FIELD, tomando la fila con mayor suma de dimensiones como referencia.
def propagate_level10(df):
    for (sa, ai, field), grp in df.groupby(["SA", "AI", "FIELD"]):

        # Si KiSoft trae niveles reales → NO PROPAGAR
        if grp["LEVEL"].nunique() > 1:
            continue

        # Si solo hay nivel 0 → entonces sí propagamos
        lvl0 = grp[grp["LEVEL"] == 0]
        if lvl0.empty:
            continue

        best = lvl0.assign(score=lvl0[dim_cols].sum(axis=1)) \
                   .sort_values("score", ascending=False).iloc[0]

        mask_group = (df["SA"] == sa) & (df["AI"] == ai) & (df["FIELD"] == field)
        mask_missing = mask_group & (df["Height_cm"] == 0)

        df.loc[mask_missing, dim_cols] = best[dim_cols].values

    return df

def prepare_kisoft(path):
    with pd.ExcelFile(path) as xls:
        df = pd.concat([xls.parse(s) for s in xls.sheet_names], ignore_index=True)
    df.columns = df.columns.str.strip()
    df = df.rename(columns=kisoft_rename)

    missing = [col for col in ["SA", "AI", "FIELD"] if col not in df.columns]
    if missing:
        print(f"[ERR] En archivo {path} faltan columnas: {missing}")
        raise ValueError(f"Faltan las columnas: {missing}")


    df = df.dropna(subset=kisoft_required).copy()
    df["SA"] = two_digit(df["SA"])
    df["AI"] = two_digit(df["AI"])
    df["FIELD"] = two_digit(df["FIELD"])
    df["LEVEL"] = pd.to_numeric(df["LEVEL"], errors="coerce").fillna(0).astype(int)

    for mm_col, cm_col in [("Depth_mm", "Depth_cm"), ("Height_mm", "Height_cm")]:
        src = df[mm_col] if mm_col in df.columns else pd.Series(0, index=df.index)
        df[cm_col] = mm_to_cm(src)

    df = propagate_level10(df)

    df["score"] = df[dim_cols].sum(axis=1)
    return (
        df.sort_values(["SA", "AI", "FIELD", "LEVEL", "score"], ascending=[True, True, True, True, False])
        .drop_duplicates(["SA", "AI", "FIELD", "LEVEL"], keep="first")
        .drop(columns="score")
    )

def prepare_structure(path):
    df = read_excel(path)
    df.columns = df.columns.str.strip()
    lower = {normalize_col(c): c for c in df.columns}

    rename_map = {lower[k]: v for k, v in structure_rename.items() if k in lower}
    df = df.rename(columns=rename_map)
    
    if "LOCATION_BASE" in df.columns:
        base = df["LOCATION_BASE"].astype(str).str.strip().str.zfill(8)
        for col, s, e in [("SA", 0, 2), ("AI", 2, 4), ("FIELD", 4, 6), ("BIN", 6, 8)]:
            if col not in df.columns:
                df[col] = base.str[s:e]

    missing = [col for col in ["SA", "AI", "FIELD", "BIN"] if col not in df.columns]
    if missing:
        raise ValueError(f"Faltan las columnas: {missing}")

    for col in ["SA", "AI", "FIELD", "BIN"]:
        df[col] = two_digit(df[col])

    if "FOOTPRINT" not in df.columns:
        df["FOOTPRINT"] = 0
    if "STACKLIMIT" not in df.columns:
        df["STACKLIMIT"] = 0

    return df


# Se añaden niveles adicionales (10, 20, etc.) solo si el grupo solo tiene nivel 0, según la configuración en la estructura.
def add_levels_kisoft(df_struct, df_kis):
    add_levels = "ADD_LEVELS" in df_struct.columns and str(df_struct["ADD_LEVELS"].iloc[0]).strip().upper() in {"1", "S", "Y"}
    if not add_levels:
        return df_kis
    try:
        n = int(df_struct["NUM_LEVELS"].iloc[0]) if "NUM_LEVELS" in df_struct.columns else 0
    except (TypeError, ValueError):
        n = 0
    if n <= 1:
        return df_kis

    targets = [i * 10 for i in range(n)]
    extra = []
    for _, grp in df_kis.groupby(["SA", "AI", "FIELD"]):
        if sorted(grp["LEVEL"].unique()) == [0]:
            base = grp.iloc[0]
            for lvl in targets:
                if lvl == 0:
                    continue
                row = base.copy()
                row["LEVEL"] = lvl
                extra.append(row)

    if extra:
        return pd.concat([df_kis, pd.DataFrame(extra)], ignore_index=True)
    return df_kis

# Para cada fila de la estructura, se buscan las filas correspondientes en KiSoft por SA/AI/FIELD, y se generan nuevas filas con la información combinada, incluyendo la ubicación y dimensiones.
def expand_levels(df_structure, df_kis):
    rows = []
    for _, srow in df_structure.iterrows():
        subset = df_kis[
            (df_kis["SA"] == srow["SA"]) &
            (df_kis["AI"] == srow["AI"]) &
            (df_kis["FIELD"] == srow["FIELD"])
        ]
        for _, krow in subset.iterrows():
            row = srow.copy()
            level = int(krow["LEVEL"])
            bin_int = int(srow["BIN"])
            loc = "{}{}{}{:02d}{:02d}".format(srow["SA"], srow["AI"], srow["FIELD"], level, bin_int)
            row["LOCATION"] = loc
            row["INTERLEAVINGSEQUENCE"] = loc[:6]
            row["LEVEL"] = level
            row["Height_cm"] = krow["Height_cm"]
            row["Depth_cm"] = krow["Depth_cm"]
            row["Width_cm"] = 0
            rows.append(row)
    return pd.DataFrame(rows)

# Se combina la localización si es un pool, sumando el ancho de los bins y tomando la media de las coordenadas, y se asigna al primer nivel del grupo.
def merge_pool(df):
    result = []
    for _, grp in df.groupby(["SA", "AI", "FIELD"]):
        is_pool = (grp.get("POOL", pd.Series(0, index=grp.index)).astype(str) == "1").any()
        if not is_pool:
            result.extend(grp.to_dict("records"))
            continue
        base = grp.iloc[0]
        # El ancho del pool se toma del primer valor disponible entre WIDTH_OVERRIDE, WIDTH_CHANNEL o WIDTH (del bin).
        bin_width = (
            float(base.get("WIDTH_OVERRIDE", 0) or 0)
            or float(base.get("WIDTH_CHANNEL", 0) or 0)
            or float(base.get("WIDTH", 0) or 0)
        )
        num_bins = int(base.get("BINS_MOD", base.get("bins_mod", 1)) or 1)
        pool_width = bin_width * num_bins
        x_center = num(grp, "XCOORD").mean() if "XCOORD" in grp.columns else 0
        y_center = num(grp, "YCOORD").mean() if "YCOORD" in grp.columns else 0
        for _, level_grp in grp.groupby("LEVEL"):
            row = level_grp.iloc[0].copy()
            row["BIN"] = "01"
            row["Width_cm"] = pool_width
            if "XCOORD" in row:
                row["XCOORD"] = x_center
            if "YCOORD" in row:
                row["YCOORD"] = y_center
            result.append(row)
    return pd.DataFrame(result)

# Se aplica el ancho de la estructura, tomando en cuenta las posibles sobrescrituras para ubicaciones normales, canales de drive-in y pools, según la configuración en la estructura.
def apply_structural_width(df):
    df = df.copy()
    # El ancho final se deriva de estructura (override/canal), no de KiSoft.
    width = pd.Series(0.0, index=df.index)
    pool_mask = df.get("POOL", pd.Series("0", index=df.index)).astype(str) == "1"
    type_series = df.get("TYPE", df.get("type", pd.Series("", index=df.index))).astype(str).str.upper()
    drive_in_mask = type_series == "D"

    width_override = num(df, "WIDTH_OVERRIDE", 0)
    bins_per_module = num(df, "BINS_MOD", 1)
    width_channel = num(df, "WIDTH_CHANNEL", 0)
    width_bin = num(df, "WIDTH", 0)

    width.loc[~drive_in_mask & ~pool_mask] = width_override.loc[~drive_in_mask & ~pool_mask]

    drive_width = width_channel.where(width_channel > 0, width_override)
    width.loc[drive_in_mask] = drive_width.loc[drive_in_mask]

    # Para pool, usar el primer valor disponible entre WIDTH_OVERRIDE, WIDTH_CHANNEL o WIDTH (del bin)
    pool_width = width_override.where(width_override > 0, width_channel)
    pool_width = pool_width.where(pool_width > 0, width_bin)
    width.loc[pool_mask] = (pool_width * bins_per_module).loc[pool_mask]

    df["Width_cm"] = width
    df["WIDTH"] = width
    return df

# Ajusta el footprint para ubicaciones pool según nivel:
# - LOCLEVEL < 9  -> footprint 0
# - LOCLEVEL >= 9 -> footprint = número de bins del módulo (BINS_MOD)
def apply_pool(df):
    df = df.copy()
    pool_mask = pd.to_numeric(df.get("POOL", df.get("pool", 0)), errors="coerce").fillna(0).astype(int) == 1
    if not pool_mask.any():
        return df

    loclevel = pd.to_numeric(df.get("LOCLEVEL", 0), errors="coerce").fillna(0).astype(int)
    bins_per_module = pd.to_numeric(df.get("BINS_MOD", df.get("bins_mod", 1)), errors="coerce").fillna(1).astype(int)
    bins_per_module = bins_per_module.clip(lower=1)

    df.loc[pool_mask & (loclevel < 9), "FOOTPRINT"] = 0
    df.loc[pool_mask & (loclevel >= 9), "FOOTPRINT"] = bins_per_module.loc[pool_mask & (loclevel >= 9)]
    df["footprint"] = df.get("FOOTPRINT", 0)
    return df

# Se genera la route sequence para el picking según el modo configurado (principio o final).
# Las alturas usan el mismo ID de estructura que su ubicación de picking.
def assign_ploc(df, mode):
    df = df.copy()
    mode = "p" if str(mode).strip().lower() in {"p", "principio"} else "f"
    df["LOGICALLOCATION"] = ""
    for (_, _), grp in df.groupby(["SA", "AI"]):
        pick = grp[grp["LOCLEVEL"] < 10].copy()
        pick["_field_num"] = pd.to_numeric(pick["FIELD"], errors="coerce").fillna(0).astype(int)
        pick["_location_num"] = pd.to_numeric(pick["LOCATION"], errors="coerce").fillna(0).astype(int)
        part = pick.sort_values(["_field_num", "_location_num"])
        locs = part["LOCATION"].tolist()
        mapped = locs if mode == "p" else locs[::-1]
        for idx, val in zip(part.index, mapped):
            df.loc[idx, "LOGICALLOCATION"] = val

    if "ID_ESTRUCTURA" in df.columns:
        picking = df[
            (pd.to_numeric(df["LOCLEVEL"], errors="coerce").fillna(0) < 10)
            & df["LOGICALLOCATION"].astype(str).ne("")
        ].copy()
        picking["STRUCTURE_ID"] = (
            picking["ID_ESTRUCTURA"].astype("string").str.strip().replace({"": pd.NA, "nan": pd.NA})
        )
        ids_by_structure = (
            picking.dropna(subset=["STRUCTURE_ID"])
            .drop_duplicates(["SA", "AI", "FIELD"])
            .set_index(["SA", "AI", "FIELD"])["STRUCTURE_ID"]
        )

        is_picking = pd.to_numeric(df["LOCLEVEL"], errors="coerce").fillna(0) < 10
        # Picking: ubicación asignada por P/F (su field es el que ocupa en LOGICALLOCATION).
        # Reserva: su propia ubicación, sin depender de P/F.
        source = df["LOGICALLOCATION"].astype("string").where(is_picking, df["LOCATION"].astype("string"))
        keys = pd.MultiIndex.from_arrays([df["SA"], df["AI"], source.str[4:6]])
        structure_ids = pd.Series(
            ids_by_structure.reindex(keys).to_numpy(), index=df.index, dtype="string"
        )
        has_structure_id = structure_ids.notna() & source.notna() & source.ne("")
        df.loc[has_structure_id, "LOGICALLOCATION"] = (
            df.loc[has_structure_id, "SA"].astype("string")
            + structure_ids.loc[has_structure_id].str.zfill(3)
            + source.loc[has_structure_id].str[2:]
        )

    return df

# Se asigna el share, de la siguiente forma:
# - Si solo hay una ubicación para un bin, se asigna esa misma ubicación como share.
# - Si hay dos ubicaciones para un bin, se asignan mutuamente como share.
# - Si hay más de dos ubicaciones para un bin, se asigna como share la ubicación siguiente en orden de bin, y la primera ubicación se asigna como share de la última.
def assign_share(df):
    df = df.copy()
    df["SHAREWIDTHFROMLOC"] = ""
    df["SHAREWEIGHTCAPACITYFROMLOC"] = ""
    pool_col = pd.to_numeric(df.get("POOL", df.get("pool", 0)), errors="coerce").fillna(0).astype(int)
    racks = df[(df["FOOTPRINT"] == 1) & (pool_col != 1)]
    for (sa, ai, field, lvl), grp in racks.groupby(["SA", "AI", "FIELD", "LOCLEVEL"]):
        g = grp.sort_values("BIN").drop_duplicates("BIN")
        locs = g["LOCATION"].tolist()
        bins = g["BIN"].astype(int).tolist()
        if not locs:
            continue
        share = {}
        if len(locs) == 1:
            share[bins[0]] = locs[0]
        else:
            # Lógica lineal sin circularidad: prioriza vecino izquierdo; si no existe, usa el derecho.
            for i, b in enumerate(bins):
                if i > 0:
                    share[b] = locs[i - 1]
                else:
                    share[b] = locs[i + 1]
        for b, ref in share.items():
            mask = (
                (df["SA"] == sa) & (df["AI"] == ai) &
                (df["FIELD"] == field) & (df["LOCLEVEL"] == lvl) &
                (df["BIN"].astype(int) == b)
            )
            df.loc[mask, ["SHAREWIDTHFROMLOC", "SHAREWEIGHTCAPACITYFROMLOC"]] = ref
    return df

# Se asigna los commingle según el tipo de ubicación:
# - Las ubicaciones de tipo R se asignan como PALLETFLOW, sin commingle.
# - Las ubicaciones de tipo D se asignan como DRIVEI
# - Las ubicaciones pool (footprint 0) se asignan como PCAROUSEL, con commingle en SKU y todos los lottables
def apply_commingle(df):
    df = df.copy()
    cols = [
        "COMMINGLESKU", "COMMINGLELOTTABLE1", "COMMINGLELOTTABLE2", "COMMINGLELOTTABLE3",
        "COMMINGLELOTTABLE6", "COMMINGLELOTTABLE7", "COMMINGLELOTTABLE8",
        "COMMINGLELOTTABLE9", "COMMINGLELOTTABLE10",
    ]
    for c in cols:
        if c not in df.columns:
            df[c] = 0
    df["footprint"] = pd.to_numeric(df.get("footprint", df.get("FOOTPRINT", 0)), errors="coerce").fillna(0).astype(int)
    pool_col = pd.to_numeric(df.get("POOL", df.get("pool", 0)), errors="coerce").fillna(0).astype(int)
    type_rack = df.get("type", df.get("TYPE", "")) == "R"
    type_drivein = df.get("type", df.get("TYPE", "")) == "D"
    type_pool = (df["footprint"] == 0) | (pool_col == 1)
    df.loc[type_rack, "LOCATIONCATEGORY"] = "PALLETFLOW"
    df.loc[type_rack, cols] = 0
    df.loc[type_drivein, "LOCATIONCATEGORY"] = "DRIVEIN"
    df.loc[type_drivein, cols] = 1
    df.loc[type_pool, "LOCATIONCATEGORY"] = "PCAROUSEL"
    df.loc[type_pool, cols] = 1
    return df

# Calcula la coordenada Z de cada ubicación de la siguiente forma:
# - Se ordenan las filas por SA/AI/FIELD/BIN y LOCLEVEL.
# - Level 0 se asigna Z=0
# - Para cada nivel siguiente, se suma la altura del nivel anterior más la altura del bin.
# - Si la ubicación tiene footprint 0 o 1, se suma además la altura de la viga.
# - Footprint > 1 es un Drive-in y no se suma la viga
def calculate_zcoords(df, beam_height_cm):
    output = []
    for _, grp in df.groupby(["SA", "AI", "FIELD", "BIN"], as_index=False):
        g = grp.sort_values("LOCLEVEL").copy()
        heights = pd.to_numeric(g["Height_cm"], errors="coerce").fillna(0)
        levels = pd.to_numeric(g["LOCLEVEL"], errors="coerce").fillna(0).astype(int).tolist()
        use_beam = int(pd.to_numeric(g.get("FOOTPRINT", 0), errors="coerce").fillna(0).iloc[0]) in [0, 1]
        zmap = {}
        z = 0.0
        for lvl, h in zip(levels, heights):
            zmap[lvl] = z
            z += float(h) + (beam_height_cm if use_beam else 0)
        g["ZCOORD"] = pd.to_numeric(g["LOCLEVEL"], errors="coerce").fillna(0).astype(int).map(zmap)
        output.append(g)
    return pd.concat(output, ignore_index=True) if output else df

def to_wms_output(df, template_path):
    template = pd.read_excel(template_path, nrows=0)
    output = pd.DataFrame(columns=template.columns.tolist())
    for col in output.columns:
        if col == "LOGICALLOCATION":
            output[col] = df.get("LOGICALLOCATION", "")
        elif col == "WIDTH":
            output[col] = df["WIDTH"]
        elif col == "LENGTH":
            output[col] = df["Depth_cm"]
        elif col == "HEIGHT":
            output[col] = df["Height_cm"]
        elif col == "CUBICCAPACITY":
            output[col] = num(df, "WIDTH", 0) * num(df, "Depth_cm", 0) * num(df, "Height_cm", 0)
        elif col == "WEIGHTCAPACITY":
            output[col] = df.apply(
                lambda r: 9999 if int(r["LOCLEVEL"]) < 10 else int(r["STACKLIMIT"]) * max(1, int(r["FOOTPRINT"])) * 1000,
                axis=1
            )
        elif col == "LOC":
            output[col] = df["LOCATION"]
        elif col == "PUTAWAYZONE":
            pick = df.get("ZONE_PICK", pd.Series("", index=df.index))
            reserve = df.get("ZONE_ALM", df.get("ZONE_RES", pd.Series("", index=df.index)))
            is_pick = pd.to_numeric(df["LOCLEVEL"], errors="coerce").fillna(0).astype(int) < 10
            output[col] = reserve.where(~is_pick, pick).fillna("")
        elif col == "LOCATIONTYPE":
            output[col] = df["LOCLEVEL"].apply(lambda x: "CASE" if int(x) < 10 else "OTHER")
        elif col == "LOCATIONCATEGORY":
            output[col] = df.get("LOCATIONCATEGORY", df["LOCLEVEL"].apply(lambda x: "PALLETFLOW" if int(x) < 10 else "OTHER"))
        elif col in ["SHAREWIDTHFROMLOC", "SHAREWEIGHTCAPACITYFROMLOC"]:
            output[col] = df.get(col, "")
        elif col == "LOSEID":
            output[col] = "0"
        elif col == "LOCATIONFLAG":
            output[col] = "NONE"
        elif col == "COMMINGLELOT":
            output[col] = "1"
        elif col == "LOCATIONHANDLING":
            output[col] = "1"
        elif col == "ALLOCATIONZONE":
            output[col] = "PICKABLE"
        elif col == "SECTIONKEY":
            output[col] = "FACILITY"
        elif col == "ORIENTATION":
            output[col] = df.get("ORIENTATION", 0)
        elif col == "FootPrint":
            output[col] = df["FOOTPRINT"]
        elif col == "StackLimit":
            output[col] = df["STACKLIMIT"]
        elif col in df.columns:
            output[col] = df[col]
        else:
            output[col] = ""
    return output


def process_structure_file(structure_path, kisoft_path, beam_height_cm, template_path):
    df_structure = prepare_structure(structure_path)
    df_kis = add_levels_kisoft(df_structure, prepare_kisoft(kisoft_path))
    df_kis = df_kis.merge(df_structure[["SA", "AI", "FIELD"]].drop_duplicates(), on=["SA", "AI", "FIELD"], how="inner")
    if df_kis.empty:
        return None

    df = expand_levels(df_structure, df_kis)
    if df.empty:
        return None

    df = merge_pool(df)
    df = df.rename(columns={"LEVEL": "LOCLEVEL"})
    df["LOCLEVEL"] = pd.to_numeric(df["LOCLEVEL"], errors="coerce").fillna(0).astype(int)

    df = apply_structural_width(df)
    df = apply_pool(df)

    df = assign_ploc(df, df["PLOC_MODE"].iloc[0] if "PLOC_MODE" in df.columns else "p")

    df = assign_share(df)
    df = calculate_zcoords(df, beam_height_cm)
    df["WIDTH"] = df.get("WIDTH", df.get("Width_cm", 0))
    df["STACKLIMIT"] = num(df, "STACKLIMIT", 0)
    df["FOOTPRINT"] = num(df, "FOOTPRINT", 0)
    df["type"] = df.get("type", df.get("TYPE", ""))
    df["footprint"] = df.get("footprint", df["FOOTPRINT"])
    df = apply_commingle(df)

    out = to_wms_output(df, template_path)
    output_name = f"{os.path.splitext(os.path.basename(structure_path))[0]}_WMS.xlsx"
    out.to_excel(output_name, index=False)
    return output_name

def generate_inventory_data(wms_path, root_path):
    df = pd.read_excel(wms_path)
    if df.empty:
        return None

    loclevel = num(df, "LOCLEVEL", 0).astype(int)
    loc = df["LOC"].astype(str).str.zfill(10) if "LOC" in df.columns else pd.Series("0000000000", index=df.index)
    total = len(df)
    picking = int((loclevel < 10).sum())
    reserve = int((loclevel >= 10).sum())
    modules = int(loc.str[4:6].nunique()) if total else 0
    levels = int(loclevel.nunique()) if total else 0
    z_coordinate = num(df, "ZCOORD", 0)
    storage_height = num(df, "HEIGHT", 0)
    storage_width = num(df, "WIDTH", 0)
    storage_length = num(df, "LENGTH", 0)
    weight_capacity_kg = num(df, "WEIGHTCAPACITY", 0)
    max_storage_height = float((z_coordinate + storage_height).max()) if total else 0.0
    volume = float((storage_width * storage_length * storage_height).sum())
    total_kg = float(weight_capacity_kg.sum())
    height_per_level = max_storage_height / levels if levels else 0
    loc_per_module = picking / modules if modules else 0
    vol_per_module = volume / modules if modules else 0
    status = "REVISAR" if (height_per_level < 110 or height_per_level > 280 or loc_per_module > 5) else "OK"
    first = str(loc.iloc[0]).zfill(10)
    structure_type = "RACK" if "_R" in os.path.basename(wms_path).upper() else "DRIVE-IN"

    return {
        "ARCHIVO": os.path.relpath(wms_path, root_path),
        "ZONA": first[:2],
        "PASILLO": first[2:4],
        "TIPO ESTRUCTURA": structure_type,
        "NUMERO MODULOS": modules,
        "UBICACIONES TOTALES": total,
        "UBICACIONES PICKING": picking,
        "UBICACIONES RESERVA": reserve,
        "NUMERO NIVELES": levels,
        "ALTURA MAXIMA (CM)": max_storage_height,
        "VOLUMEN TOTAL (CM3)": volume,
        "PESO TOTAL (KG)": total_kg,
        "ALTURA POR NIVEL (CM)": height_per_level,
        "UBICACIONES POR MODULO": loc_per_module,
        "VOLUMEN POR MODULO (CM3)": vol_per_module,
        "ESTADO ESTRUCTURA": status,
        "FECHA CREACION": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }

def process_data_files(root_path, kisoft_path, beam_height_cm, template_path=None, progress_callback=None):
    template_file = template_path or os.path.join(script_dir, "template_data.xlsx")

    files = [
        os.path.join(root, name)
        for root, _, names in os.walk(root_path)
        for name in names
        if is_valid_excel(os.path.join(root, name), root_path, kisoft_path)
    ]
    if not files:
        raise ValueError("No hay archivos de estructura válidos.")

    wms_root = os.path.join(os.path.dirname(state_file), "USUARIO", "INFOR_WMS")
    os.makedirs(wms_root, exist_ok=True)

    generated = []
    errors = []
    total_files = len(files)
    for i, structure_file in enumerate(tqdm(files, desc="Procesando", unit="archivo", bar_format="{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}] {postfix}")):
        try:
            output_name = process_structure_file(structure_file, kisoft_path, beam_height_cm, template_file)
        except Exception as e:
            errors.append((structure_file, str(e)))
            if progress_callback:
                progress_callback(int((i + 1) / total_files * 100))
            continue

        if not output_name or not os.path.exists(output_name):
            errors.append((structure_file, "No se generó archivo de salida."))
            if progress_callback:
                progress_callback(int((i + 1) / total_files * 100))
            continue

        generated.append((structure_file, output_name))

        if progress_callback:
            progress_callback(int((i + 1) / total_files * 100))

    # Modo transaccional: si hay cualquier error, se aborta todo y se eliminan salidas parciales.
    if errors:
        for _, output_name in generated:
            try:
                if output_name and os.path.exists(output_name):
                    os.remove(output_name)
            except Exception as cleanup_exc:
                print(f"[WARN] No se pudo limpiar salida temporal '{output_name}': {cleanup_exc}")

        print("[ERR] Se detectaron errores durante la validación/procesado:")
        for path, err in errors:
            print(f"  - {path}: {err}")

        raise ValueError(
            "Proceso abortado: se encontraron errores en archivos de estructura. "
            "Revisa la consola para el detalle técnico."
        )

    moved_outputs = []
    for structure_file, output_name in generated:
        rel = os.path.relpath(structure_file, root_path)
        # Se guarda dentro de INFOR_WMS manteniendo la estructura de carpetas relativa al root de origen
        dest_folder = os.path.join(wms_root, os.path.dirname(rel))
        os.makedirs(dest_folder, exist_ok=True)
        dest = os.path.join(dest_folder, output_name)
        os.replace(output_name, dest)
        moved_outputs.append(dest)
    
    print(f"\n[INFO] Archivos procesados correctamente: {len(moved_outputs)}")
    
    inv_rows = [row for row in (generate_inventory_data(p, wms_root) for p in moved_outputs) if row is not None]
    inv_df = pd.DataFrame(inv_rows)
    if not inv_df.empty:
        inv_name = f"{os.path.basename(root_path).upper()}_INVENTARIO_WMS.xlsx"
        inv_df.to_excel(os.path.join(wms_root, inv_name), index=False)
    return inv_df

def main():
    print(subsection_separator)
    print("DATA ENGINE")
    print(subsection_separator)

    try:
        root, kisoft, beam = setup_environment()
        df_inv = process_data_files(root, kisoft, beam)
        print(f"[OK] Proceso finalizado. Filas inventario: {len(df_inv)}")
    except Exception as exc:
        print(f"[ERR] {exc}")


if __name__ == "__main__":
    main()
