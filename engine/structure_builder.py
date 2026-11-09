# ===================================
# Author: Antonio Ramírez
# Company: Havi Spain
# -----------------------------------
# Tool: Structure Builder
# ===================================

import os
import json
from datetime import datetime
import pandas as pd

import sys

if getattr(sys, "frozen", False):
    script_dir = sys._MEIPASS
    project_root = os.path.dirname(sys.executable)
else:
    script_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(script_dir)

state_file = os.path.join(project_root, "root_state.txt")

subsection_separator = "-" * 60

# Comprueba que la localizacion es valida
def is_valid_location(location):
    if not isinstance(location, str):
        return False

    location = location.strip()

    if len(location) != 8:
        return False

    return location.isdigit()

# Se utiliza para las preguntas con string, y permite darle un valor por defecto
def ask_text(label, default="", allowed=None):
    while True:
        user_input = input(f"{label} [{default}]: ").strip()
        value = default if user_input == "" else user_input
        value = value.upper()

        if allowed and value not in allowed:
            print(f"[WRN] Opciones correctas [{", ".join(allowed)}]")
            continue

        return value

# Se utiliza para las preguntas con enteros, y permite darle un valor por defecto
def ask_integer(label, default=None):
    while True:
        user_input = input(f"{label} [{default}]: ").strip()
        value = default if user_input == "" else user_input

        try:
            return int(value)
        except ValueError:
            print("[ERR] Debe ser un número entero.")

# Se utiliza para las preguntas con decimales, y permite darle un valor por defecto
def ask_float(label, default=None):
    while True:
        user_input = input(f"{label} [{default}]: ").strip()
        value = default if user_input == "" else user_input

        try:
            return float(value)
        except ValueError:
            print("[ERR] Debe ser un número decimal.")

# Se utiliza para las preguntas con booleanas, y permite darle un valor por defecto
def ask_boolean(label, default=False):
    default_str = "S" if default else "N"
    return ask_text(label, default=default_str, allowed=["S", "N"]) == "S"
# Lee el estado guardado del proyecto para recordar la ultima carpeta utilizada, o devuelve el root del proyecto
def read_root():
    if not os.path.exists(state_file):
        return project_root
    
    with open(state_file, "r", encoding="utf-8") as f:
        value = f.read().strip()
    
    return value if value else project_root
# Escribe el archivo del proyecto si esta vacio
def write_root(value):
    with open(state_file, "w", encoding="utf-8") as f:
        f.write(value)
# Se genera un diccionarion con los parametros generales de la estructura

def common_parameters(defutls=None):
    print(f"{subsection_separator}")
    print("PARAMETROS GENERALES")
    print(f"{subsection_separator}")

    d = defutls or {}

    structure_type = ask_text("Tipo de estructura [R:Rack, D:Drive-In]", d.get("structure_type", "R"), allowed=["R", "D"])

    default_location = (
        str(d.get("sa", "00")).zfill(2) +
        str(d.get("ai", "00")).zfill(2) +
        f"{int(d.get("field_base", 0)):02d}" +
        f"{int(d.get("bin_base", 1)):02d}"
    )

    while True:
        loc_base = ask_text("Localización base (sin nivel)", default_location)
        if is_valid_location(loc_base):
            break
        print("[ERR] Ubicación incorrecta. Debe ser un número de 8 dígitos.")
    
    numeric_direction = ask_text("Sentido numérico [A:Ascendente, D:Descendente]", d.get("numeric_direction", "A"), allowed=["A", "D"])
    step = 2 if numeric_direction == "A" else -2

    parameters = {
        "type": structure_type,
        "loc": loc_base,
        "sa": int(loc_base[0:2]),
        "ai": int(loc_base[2:4]),
        "field_base": int(loc_base[4:6]),
        "bin_base": int(loc_base[6:8]),
        "numeric_direction": numeric_direction,
        "step": step,
        "stacklimit": ask_integer("Stacklimit", d.get("stacklimit", 1)),
        "footprint": ask_integer("Footprint", d.get("footprint", 1)),
        "pool": "1" if ask_boolean("¿Es pool? [S/N]", d.get("pool", "0")=="1") else "0",
        "items": "1" if ask_boolean("¿Mezclar items? [S/N]", d.get("items", "0")=="1") else "0",
        "bbds": "1" if ask_boolean("¿Mezclar bbds? [S/N]", d.get("bbds", "0")=="1") else "0",
        "orientation": ask_integer("Orientacion [0,90,180,270]", int(d.get("orientation", 0))),
        "zone_pick": ask_text("ID Zona de picking", d.get("zone_pick", "")),
        "zone_reserve": ask_text("ID Zona de reserva", d.get("zone_reserve", "")),
        "id_pick": ask_text("ID secuencia de picking (3 dígitos)", str(d.get("id_pick", "000").zfill(3))),
        "ploc_mode": ask_text("Dirección secuencia de picking [P:Principio, F:Final]", d.get("ploc_mode", "P"), allowed=["P", "F"]),
        "add_levels": "S" if ask_boolean("¿Agregar niveles adicionales? [S/N]", d.get("add_levels", "N")== "S") else "N",
        "number_levels": int(d.get("number_levels", 0)),
    }

    if parameters["add_levels"] == "S":
        parameters["number_levels"] = ask_integer("Número de niveles adicionales", parameters["number_levels"])
    else:
        parameters["number_levels"] = 0
    
    return parameters

# Se genera un diccionario con los parametros especificos para el rack
def rack_parameters(defaults=None):
    print(f"{subsection_separator}")
    print("PARAMETROS RACK")
    print(f"{subsection_separator}")

    d = defaults or {}

    rack = {
        "x_start": ask_float("Coordenada X inicial", float(d.get("x_start", 0.0))),
        "y_start": ask_float("Coordenada Y inicial", float(d.get("y_start", 0.0))),
        "width_bin": ask_float("Ancho del bin (cm)", float(d.get("width_bin", 90.0))),
        "bins_base": ask_integer("Número de bins por módulo", int(d.get("bins_base", 1))),
        "width_beam": ask_float("Ancho viga entre módulos (cm)", float(d.get("width_beam", 10.0))),
        "n_modules": ask_integer("Número de módulos", int(d.get("n_modules", 1))),
        "coord_dir": ask_text("Dirección de la estructura [X+/X-/Y+/Y-]", d.get("coord_dir", "X+"), {"X+", "X-", "Y+", "Y-"}),
    }

    rack["custom_bins"] = {}
    if ask_boolean("¿Hay módulos diferentes? [S/N]", False):
        quantity = ask_integer("¿Cuántos módulos diferentes?", 1)

        for _ in range(max(0, quantity)):
            index = ask_integer("Número de módulo a modificar (desde 1)", 1) - 1
            bins_mod = ask_integer("Número de bins para ese módulo", rack["bins_base"])

            if 0 <= index < rack["n_modules"]:
                rack["custom_bins"][index] = bins_mod

    return rack

# Se genera un diccionario con los parametros especificos del drive in
def drive_in_parameters(defaults=None):
    print(f"{subsection_separator}")
    print("PARAMETROS DRIVE-IN")
    print(f"{subsection_separator}")

    d = defaults or {}

    drive_in = {
        "x_start": ask_float("Coordenada X inicial", float(d.get("x_start", 0.0))),
        "y_start": ask_float("Coordenada Y inicial", float(d.get("y_start", 0.0))),
        "n_channels": ask_integer("Número de canales", int(d.get("n_channels", 1))),
        "width_channel": ask_float("Ancho del canal (cm)", float(d.get("width_channel", 125.0))),
        "separation_channels": ask_float("Separación entre canales (cm)", float(d.get("separation_channels", 10.0))),
        "coord_dir": ask_text("Dirección de la estructura [X+/X-/Y+/Y-]", d.get("coord_dir", "X+"), {"X+", "X-", "Y+", "Y-"}),
    }

    return drive_in

def generate_rack(parameters, rack_params):
    x, y = rack_params["x_start"], rack_params["y_start"]
    width_bin = rack_params["width_bin"]
    width_beam = rack_params["width_beam"]
    n_modules = rack_params["n_modules"]
    bins_base = rack_params["bins_base"]
    custom_bins = rack_params["custom_bins"]
    coord_dir = rack_params["coord_dir"]

    dx, dy = 0, 0
    # Las coordenadas se mueven segun la direccion elegida, siempre se mueve el ancho del bin
    if coord_dir == "X+":
        dx = width_bin
    elif coord_dir == "X-":
        dx = -width_bin
    elif coord_dir == "Y+":
        dy = width_bin
    else:  # Y-
        dy = -width_bin
    
    rows: list[dict] = []
    field = parameters["field_base"]

    for module_index in range(n_modules):
        bins_in_module = custom_bins.get(module_index, bins_base)
        field_start = f"{field:02d}"

        bin_range = range(bins_in_module, 0, -1) if parameters["numeric_direction"] == "D" else range(1, bins_in_module + 1)
        for bin_index in bin_range:
            bin_start = f"{bin_index:02d}"
            rows.append({
                "location": f"{parameters["sa"]:02d}{parameters["ai"]:02d}{field_start}{bin_start}",
                "sa": parameters["sa"],
                "ai": parameters["ai"],
                "field": field_start,
                "bin": bin_start,
                "id_pick": parameters["id_pick"],
                "zone_pick": parameters["zone_pick"],
                "zone_reserve": parameters["zone_reserve"],
                "x_bin": x,
                "y_bin": y,
                "orientation": parameters["orientation"],
                "direction": parameters["numeric_direction"],
                "stacklimit": parameters["stacklimit"],
                "footprint": parameters["footprint"],
                "bins_module": bins_in_module,
                "pool": parameters["pool"],
                "items": parameters["items"],
                "bbds": parameters["bbds"],
                "type": "R",
                "ploc_mode": parameters["ploc_mode"],
                "add_levels": parameters["add_levels"],
                "number_levels": parameters["number_levels"],
                "width_overwrite": width_bin,
            })

            x += dx
            y += dy
            
        # Cuando llega al numero maximo de bin dentro del modulo, suma la viga segun la direccion seleccionada
        if module_index < n_modules - 1:
            if coord_dir.startswith("X"):
                x += width_beam if coord_dir.endswith("+") else -width_beam
            else:
                y += width_beam if coord_dir.endswith("+") else -width_beam
        field += parameters["step"]
    
    return pd.DataFrame(rows)

def generate_drive_in(parameters, drive_in_params):
    x, y = drive_in_params["x_start"], drive_in_params["y_start"]
    n_channels = drive_in_params["n_channels"]
    width_channel = drive_in_params["width_channel"]
    move = drive_in_params["width_channel"] + drive_in_params["separation_channels"]
    coord_dir = drive_in_params["coord_dir"]

    dx, dy = 0, 0
    # Aqui el movimiento se hace por la suma del ancho del canal y la viga, porque a diferencia del rack siempre tendrá 1 bin
    if coord_dir == "X+":
        dx = move
    elif coord_dir == "X-":
        dx = -move
    elif coord_dir == "Y+":
        dy = move
    else:  # Y-
        dy = -move
    
    rows: list[dict] = []
    field = parameters["field_base"]

    for channel_index in range(n_channels):
        field_start = f"{field:02d}"
        bin_start = "01"
        rows.append({
            "location": f"{parameters["sa"]:02d}{parameters["ai"]:02d}{field_start}{bin_start}",
            "sa": parameters["sa"],
            "ai": parameters["ai"],
            "field": field_start,
            "bin": bin_start,
            "id_pick": parameters["id_pick"],
            "zone_pick": parameters["zone_pick"],
            "zone_reserve": parameters["zone_reserve"],
            "x_bin": x,
            "y_bin": y,
            "orientation": parameters["orientation"],
            "direction": parameters["numeric_direction"],
            "stacklimit": parameters["stacklimit"],
            "footprint": parameters["footprint"],
            "channel": n_channels,
            "width_channel": width_channel,
            "pool": parameters["pool"],
            "items": parameters["items"],
            "bbds": parameters["bbds"],
            "type": "D",
            "ploc_mode": parameters["ploc_mode"],
            "add_levels": parameters["add_levels"],
            "number_levels": parameters["number_levels"],
        })

        x += dx
        y += dy

        field += parameters["step"]
    return pd.DataFrame(rows)

# Genera una lista de los archivos en la carpeta
def list_structures_file(area_path):
    return sorted([f for f in os.listdir(area_path) if f.lower().endswith(".xlsx") and not f.startswith("~$")])

def pick_file(area_path, action_label):
    files = list_structures_file(area_path)

    if not files:
        print("[ERR] No hay archivos disponibles.")
        return None
    print(f"[INF] Archivos disponibles en {area_path}:")

    for idx, filename in enumerate(files, start=1):
        print(f"{idx}. {filename}")
    
    index = ask_integer("Elige el ID del archivo", 1)
    if not 1 <= index <= len(files):
        print("[WRN] ID incorrecto.")
        return None
    return os.path.join(area_path, files[index - 1])

def next_count(area_path, area, structrure_type):
    # Genera el nombre del archivo, con el area y el tipo de estructura, ej: SECO_R o CONGELADO_D
    base = f"{area}_{structrure_type}"

    values = []
    for filename in os.listdir(area_path):
        if not (filename.startswith(base) and filename.lower().endswith(".xlsx")):
            continue
        # Extrae el numero del nombre del archivo, que va despues del tipo de estructura, ej: SECO_R3 -> 3
        parts = filename.removesuffix(".xlsx").split("_")
        if len(parts) < 2 or not parts[1].startswith(structrure_type):
            continue
        try:
            count = int(parts[1][len(structrure_type):])
            values.append(count)
        except ValueError:
            continue
    # Si no hay archivos empieza en 1, sino el numero maximo + 1
    return max(values, default=0) + 1

def save_excel(df, area_path, area, structure_type, count, parameters=None):
    base = f"{area}_{structure_type}{count}"
    version = []

    for filename in os.listdir(area_path):
        if not filename.startswith(base) or not filename.lower().endswith(".xlsx"):
            continue
        parts = filename.removesuffix(".xlsx").split("_")
        for part in parts:
            if part.startswith("v"):
                try:
                    version.append(int(part[1:]))
                except ValueError:
                    pass
    # Le pone una marca de tiempo al excel, para que quede constancia de cuando se realizo
    stamp = datetime.now().strftime("%d%m%y_%H%M")
    current_version = max(version, default=0) + 1
    file_name = f"{base}_v{current_version}_{stamp}.xlsx"
    file_path = os.path.join(area_path, file_name)
    df.to_excel(file_path, index=False)

    # Guardar parámetros en JSON
    if parameters:
        json_name = f"{base}_v{current_version}_{stamp}.json"
        json_path = os.path.join(area_path, json_name)
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(parameters, f, indent=4, ensure_ascii=False)

    return file_path

def structure_id_file(path):
    parts = os.path.basename(path).removesuffix(".xlsx").split("_")
    if len(parts) < 2:
        return None
    # Se diferencian las estructuras por R: Rack o D: Drivein
    token = parts[1].upper()
    if len(token) < 2 or token[0] not in {"R", "D"}:
        return None
    try:
        return token[0], int(token[1:])
    except ValueError:
        return None

def generate_structure(area, area_path, common=None, specific=None):
    interactive = common is None
    if interactive:
        print(f"\n{subsection_separator}")
        print("GENERAR ESTRUCTURA")
        print(f"{subsection_separator}")
        common = common_parameters()
    
    if common["type"] == "R":
        if specific is None:
            specific = rack_parameters()
        df = generate_rack(common, specific)
    else:
        if specific is None:
            specific = drive_in_parameters()
        df = generate_drive_in(common, specific)
    
    count = next_count(area_path, area, common["type"])
    
    # Combinar parámetros para el JSON
    all_params = {**common, **(specific if specific else {})}
    output_path = save_excel(df, area_path, area, common["type"], count, parameters=all_params)
    
    if interactive:
        print(f"[OK] Archivo generado: {os.path.basename(output_path)}")
    
    return {
        "df": df,
        "name": os.path.basename(output_path),
        "count": count,
        "version": 1
    }


def extract_parameters(path):
    json_path = path.rsplit('.', 1)[0] + '.json'
    if os.path.exists(json_path):
        try:
            with open(json_path, 'r', encoding='utf-8') as f:
                params = json.load(f)
            
            # Separar en common y specific
            common_keys = {
                "structure_type", "loc", "type", "sa", "ai", "field_base", "bin_base",
                "numeric_direction", "stacklimit", "footprint", "pool", "items", 
                "bbds", "orientation", "zone_pick", "zone_reserve", "id_pick", 
                "ploc_mode", "add_levels", "number_levels", "step"
            }
            
            common = {}
            specific = {}
            
            for k, v in params.items():
                if k in common_keys:
                    common[k] = v
                else:
                    specific[k] = v
            
            # Normalizar nombres de llaves si es necesario
            if "structure_type" not in common and "type" in common:
                common["structure_type"] = common["type"]
            
            return common, specific
        except Exception as e:
            print(f"[WRN] Error al leer JSON, reintentando con Excel: {e}")

    old = pd.read_excel(path)
    if old.empty:
        raise ValueError("[WRN] El archivo no contiene datos.")

    row = old.iloc[0]

    def to_int(key, default):
        val = row.get(key, default)
        try:
            return int(float(val))
        except:
            return default

    def to_float(key, default):
        val = row.get(key, default)
        try:
            return float(val)
        except:
            return default

    def to_str(key, default):
        val = row.get(key, default)
        if pd.isna(val):
            return default
        return str(val).strip()


    if "location" in old.columns:
        loc = str(row["location"]).strip()
        sa = loc[0:2]
        ai = loc[2:4]
        field_base = int(loc[4:6])
        bin_base = int(loc[6:8])
    else:
        sa = to_str("sa", "00").zfill(2)
        ai = to_str("ai", "00").zfill(2)
        field_base = to_int("field", 0)
        bin_base = to_int("bin", 1)

    def safe_int_str(key, default):
        val = row.get(key, default)
        try:
            return str(int(float(val)))
        except:
            return str(default)

    zone_pick = safe_int_str("zone_pick", "")
    zone_reserve = safe_int_str("zone_reserve", "")
    id_pick = safe_int_str("id_pick", "000").zfill(3)
    coord_candidates = ["coord_dir", "coord", "direction_coord"]
    coord_dir = None
    for c in coord_candidates:
        if c in old.columns:
            coord_dir = to_str(c, None)
            break
    if coord_dir is None:
        coord_dir = "X+" if to_str("direction", "A") == "A" else "X-"

    custom_bins = {}
    if "bins_module" in old.columns:
        # Agrupar por módulo (field)
        grouped = old.groupby("field")["bins_module"].first()
        for idx, val in enumerate(grouped):
            custom_bins[idx] = int(val)

        bins_base = int(grouped.iloc[0])
        n_modules = len(grouped)
    else:
        bins_base = to_int("bins_module", 1)
        n_modules = old["field"].astype(str).nunique() if "field" in old.columns else 1

    parameters = {
        "structure_type": to_str("type", "R").upper(),
        "loc": loc,
        "sa": sa,
        "ai": ai,
        "field_base": field_base,
        "bin_base": bin_base,
        "numeric_direction": to_str("direction", "A").upper(),
        "stacklimit": to_int("stacklimit", 1),
        "footprint": to_int("footprint", 1),
        "pool": to_str("pool", "0"),
        "items": to_str("items", "0"),
        "bbds": to_str("bbds", "0"),
        "orientation": to_int("orientation", 0),
        "zone_pick": zone_pick,
        "zone_reserve": zone_reserve,
        "id_pick": id_pick,
        "ploc_mode": to_str("ploc_mode", "P").upper(),
        "add_levels": to_str("add_levels", "N").upper(),
        "number_levels": to_int("number_levels", 0),
    }

    if parameters["structure_type"] == "R":
        specific_parameters = {
            "x_start": to_float("x_bin", 0.0),
            "y_start": to_float("y_bin", 0.0),
            "width_bin": to_float("width_overwrite", 90.0),
            "bins_base": bins_base,
            "width_beam": 10.0,
            "n_modules": n_modules,
            "coord_dir": coord_dir,
            "custom_bins": custom_bins,
        }
    else:
        specific_parameters = {
            "x_start": to_float("x_bin", 0.0),
            "y_start": to_float("y_bin", 0.0),
            "n_channels": to_int("channel", 1),
            "width_channel": to_float("width_channel", 125.0),
            "separation_channels": to_float("separation_channels", 10.0),
            "coord_dir": coord_dir,
        }

    return parameters, specific_parameters


def edit_structure(area, area_path, selected_file=None, common=None, specific=None):
    interactive = selected_file is None and common is None

    if interactive:
        print(f"\n{subsection_separator}")
        print("MODIFICAR ESTRUCTURA")
        print(f"{subsection_separator}")
        selected_file = pick_file(area_path, "modificar")
    
    if not selected_file:
        return
    
    full_selected_path = os.path.join(area_path, selected_file) if not os.path.isabs(selected_file) else selected_file

    if interactive:
        try:
            common_params, specific_params = extract_parameters(full_selected_path)
        except Exception as e:
            print(f"[ERR] Al leer el archivo: {e}")
            return

        print(f"[INF] Modificando: {full_selected_path}")

        # Segun el tipo de estructura, llama a una u otra funcion para cambiar los parametros
        common = common_parameters(common_params)
        if common["type"] == "R":
            rack_p = rack_parameters(specific_params)
            df = generate_rack(common, rack_p)
            all_params = {**common, **rack_p}
        else:
            drive_p = drive_in_parameters(specific_params)
            df = generate_drive_in(common, drive_p)
            all_params = {**common, **drive_p}
    else:
        # Si no es interactivo, usamos los parámetros pasados
        if common["type"] == "R":
            df = generate_rack(common, specific)
        else:
            df = generate_drive_in(common, specific)
        all_params = {**common, **(specific if specific else {})}
    
    identifier = structure_id_file(full_selected_path)
    if identifier and identifier[0] == common["type"]:
        structure_type, count = identifier
    else:
        structure_type, count = common["type"], next_count(area_path, area, common["type"])
    
    new_path = save_excel(df, area_path, area, structure_type, count, parameters=all_params)
    
    if interactive:
        print(f"[INF] Archivo nuevo: {os.path.basename(new_path)}")
    
    return {
        "df": df,
        "name": os.path.basename(new_path),
        "count": count,
        "version": 1
    }

def delete_structure(area_path, selected_file=None):
    if selected_file is None:
        print(f"\n{subsection_separator}")
        print("ELIMINAR ESTRUCTURA")
        print(f"{subsection_separator}")
        # Selecciona el archivo a eliminar de la lista de archivos disponibles en la carpeta
        selected_file = pick_file(area_path, "eliminar")
    
    if not selected_file:
        return
    
    full_path = os.path.join(area_path, selected_file) if not os.path.isabs(selected_file) else selected_file

    try:
        # Se elimina el archivo a traves del sistema
        os.remove(full_path)
        print(f"[OK] Archivo eliminado: {os.path.basename(full_path)}")
    except Exception as e:
        print(f"[ERR] Al eliminar el archivo: {e}")

# Esta funcion lee los archivos dentro de la carpeta del area
def list_structures(area_path):
    print(f"\n{subsection_separator}")
    print("LISTA DE ESTRUCTURAS")
    print(f"{subsection_separator}")

    files = list_structures_file(area_path)

    if not files:
        print("[WRN] No hay archivos disponibles.")
        return

    print("Archivos disponibles:")

    for index, filename in enumerate(files, start=1):
        mtime = datetime.fromtimestamp(os.path.getmtime(os.path.join(area_path, filename))).strftime("%Y-%m-%d %H:%M")
        print(f"{index}. {filename} [{mtime}]")

# Configura el entorno, para crear la carpeta del centro y la primera subcarpeta del area
def setup_environment():
    print(f"{subsection_separator}")
    print("                  STRUCTURE BUILDER                   ")
    print(f"{subsection_separator}")
    print("CONFIGURACION INICIAL")
    center = ask_text("Centro", "")
    area = ask_text("Área", "")
    center_path = os.path.abspath(center if os.path.isabs(center) else os.path.join(project_root, center))
    area_path = os.path.join(center_path, area)

    os.makedirs(area_path, exist_ok=True)
    write_root(os.path.dirname(center_path))
    return center_path, area_path, area

# Te permite cambiar el area, y si la carpeta no esta creada se crea nueva
def change_area(center_path):
    print(f"\n{subsection_separator}")
    print("CAMBIAR ÁREA")
    print(f"{subsection_separator}")

    area = ask_text("Nueva área", "")
    area_path = os.path.join(center_path, area)
    os.makedirs(area_path, exist_ok=True)
    print(f"[INF] Área cambiada a: {area}")
    return area_path, area

def menu():
    center_path, area_path, area = setup_environment()

    while True:
        print(f"{subsection_separator}")
        print(f"CENTRO: {os.path.basename(center_path)} | ÁREA: {area}")
        print(f"{subsection_separator}")
        print("\nOPCIONES")
        print(f"{subsection_separator}")
        print("[1] Generar estructura")
        print("[2] Modificar estructura")
        print("[3] Eliminar estructura")
        print("[4] Listar estructuras")
        print("[5] Cambiar área")
        print("[6] Salir")
        print(f"{subsection_separator}")

        choice = ask_integer("Elige una opcion [1-6]", 0)

        if choice == 1:
            generate_structure(area, area_path)
        elif choice == 2:
            edit_structure(area, area_path)
        elif choice == 3:
            delete_structure(area_path)
        elif choice == 4:
            list_structures(area_path)
        elif choice == 5:
            area_path, area = change_area(center_path)
        elif choice == 6:
            print("[OK] Saliendo del programa.")
            break
        else:
            print("[ERR] Opcion incorrecta. Intenta de nuevo.")

if __name__ == "__main__":
    menu()


