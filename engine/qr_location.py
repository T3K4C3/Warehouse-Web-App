# ===================================
# Author: Antonio Ramírez
# Company: Havi Spain
# -----------------------------------
# Tool: Generator location label
# ===================================

import os
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from io import BytesIO
from pathlib import Path
import pandas as pd
import qrcode
from reportlab.lib import colors
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from tqdm import tqdm
import numpy as np
from .structure_builder import script_dir

label_width_mm = 46.5
label_height_mm = 100
frame_width_mm = 101
frame_h_mm = 47.5
a4_w_mm = 210
a4_h_mm = 297
margin_mm = 3
icon_size_mm = 12
icon_dir = Path(script_dir) / "icons"

columns_req_location = ["LOC", "LOCATIONTYPE", "LOCATIONCATEGORY", "StackLimit", "FootPrint", "LOCLEVEL", "HEIGHT", "LENGTH", "WIDTH", "XCOORD", "YCOORD"]

def mm(value):
    # Se convierte de milimetros a puntos en el PDF
    return value * 72 / 25.4

def clean_loc(value):
    # Limpiamos la LOC de espacios vacíos, posibles decimales y comprobamos el formato
    loc = str(value).strip().replace(".0", "")
    return loc if len(loc) == 10 and loc.isdigit() else None

def color_and_icon(level_int):
    # 00-08 => blanco
    if 0 <= level_int <= 8:
        return colors.white, "BLANCO"
    # 09 => rojo
    if level_int == 9:
        return colors.HexColor("#ffb8b8"), "ROJO"
    # 10-19 => amarillo
    if 10 <= level_int <= 19:
        return colors.HexColor("#fff08a"), "AMARILLO"
    # 20-29 => verde
    if 20 <= level_int <= 29:
        return colors.HexColor("#cfe89a"), "VERDE"
    # 30-39 => azul
    if 30 <= level_int <= 39:
        return colors.HexColor("#b8d1e3"), "AZUL"
    # 40-49 => marron
    if 40 <= level_int <= 49:
        return colors.HexColor("#d2bda6"), "MARRON"
    # 50-59 => morado
    if 50 <= level_int <= 59:
        return colors.HexColor("#dccae8"), "MORADO"
    # Fuera de rango
    return colors.whitesmoke, "NA"

def path_icon (color_name):
    # Recorremos la carpeta en busca de las imágenes, con un formato dado
    if not icon_dir.exists():
        return None
    for ext in (".png", ".jpg", ".jpeg"):
        p = icon_dir / f"{color_name}{ext}"
        if p.exists():
            return p
    return None

def build_qr(text):
    # Generamos el código QR
    qr = qrcode.QRCode(
        box_size=10,
        border=2,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
    )

    # Los datos se guardan en memoria
    qr.add_data(text)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    buf = BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return ImageReader(buf)

def draw_label(pdf, loc, rotate_level=False):
    # Generamos la etiqueta
    width = mm(label_width_mm)
    height = mm(label_height_mm)
    level_txt = loc[6:8]
    level_int = int(level_txt) if level_txt.isdigit() else -1
    bg_color, icon_name = color_and_icon(level_int)
    icon_path = path_icon(icon_name)

    pdf.setFillColor(bg_color)
    pdf.rect(0, 0, width, height, stroke=0, fill=1)

    level_text = f"{level_int:02d}" if level_int >= 0 else level_txt
    level_font = 40
    level_x = mm(6)
    level_y = height - mm(6) - level_font

    # Rotación del texto del nivel si es necesario
    if rotate_level:
        text_w = pdf.stringWidth(level_text, "Helvetica-Bold", level_font)
        text_h = level_font
        cx = level_x + text_w / 2
        cy = level_y + text_h / 2
        pdf.saveState()
        pdf.setFillColor(colors.black)
        pdf.setFont("Helvetica-Bold", level_font)
        pdf.translate(cx, cy)
        pdf.rotate(270)
        pdf.drawString(-text_w / 2, -text_h / 2, level_text)
        pdf.restoreState()
    else:
        pdf.setFillColor(colors.black)
        pdf.setFont("Helvetica-Bold", level_font)
        pdf.drawString(level_x, level_y, level_text)

    loc_text = f"{loc[0:2]}-{loc[2:4]}-{loc[4:6]}-{loc[8:10]}"

    pdf.saveState()
    pdf.setFillColor(colors.black)
    pdf.setFont("Helvetica-Bold", 26)
    pdf.translate(width - mm(14), height - mm(4))
    pdf.rotate(-90)
    pdf.drawString(0, 0, loc_text)
    pdf.restoreState()

    icon_x = mm(8)
    icon_y = mm(48)

    # Rotación del icono si es necesario
    if rotate_level:
        icon_s = mm(icon_size_mm)
        cx = icon_x + icon_s / 2
        cy = icon_y + icon_s / 2
        pdf.saveState()
        pdf.translate(cx, cy)
        pdf.rotate(270)

        if icon_path:
            pdf.drawImage(
                ImageReader(str(icon_path)),
                -icon_s / 2,
                -icon_s / 2,
                width=icon_s,
                height=icon_s,
                preserveAspectRatio=False,
                mask="auto",
            )
        else:
            pdf.setFillColor(colors.black)
            pdf.rect(-icon_s / 2, -icon_s / 2, icon_s, icon_s, stroke=0, fill=1)
        pdf.restoreState()

    else:
        if icon_path:
            pdf.drawImage(
                ImageReader(str(icon_path)),
                icon_x,
                icon_y,
                width=mm(icon_size_mm),
                height=mm(icon_size_mm),
                preserveAspectRatio=False,
                mask="auto",
            )
        else:
            pdf.setFillColor(colors.black)
            pdf.rect(icon_x, icon_y, mm(icon_size_mm), mm(icon_size_mm), stroke=0, fill=1)

    qr_size = mm(39)
    qr_box_pad = mm(0.4)
    qr_x = (width - qr_size) / 2
    qr_y = mm(5)
    pdf.setFillColor(colors.white)
    pdf.rect(
        qr_x - qr_box_pad,
        qr_y - qr_box_pad,
        qr_size + 2 * qr_box_pad,
        qr_size + 2 * qr_box_pad,
        stroke=0,
        fill=1,
    )

    pdf.drawImage(build_qr(loc), qr_x, qr_y, width=qr_size, height=qr_size, mask="auto")

def draw_frame(pdf, loc, frame_x, frame_y, frame_w, frame_h, rotate_level=False, rotate_label=False):
    # Se crea la página del PDF con el marco y se llama a la función de dibujo de la etiqueta
    pdf.saveState()
    pdf.setStrokeColor(colors.black)
    pdf.setLineWidth(0.5)
    pdf.rect(frame_x, frame_y, frame_w, frame_h, stroke=1, fill=0)
    pdf.restoreState()

    label_w = mm(label_width_mm)
    label_h = mm(label_height_mm)
    if rotate_label:
        rotated_w = label_h
        rotated_h = label_w
        label_x = frame_x + (frame_w - rotated_w) / 2
        label_y = frame_y + (frame_h - rotated_h) / 2

        pdf.saveState()
        pdf.translate(label_x + rotated_w, label_y)
        pdf.rotate(90)
        draw_label(pdf, loc, rotate_level=rotate_level)
        pdf.restoreState()
    else:
        label_x = frame_x + (frame_w - label_w) / 2
        label_y = frame_y + (frame_h - label_h) / 2

        pdf.saveState()
        pdf.translate(label_x, label_y)
        draw_label(pdf, loc, rotate_level=rotate_level)
        pdf.restoreState()

def load_loc(excel_path):
    df = pd.read_excel(excel_path)
    
    df = df[~df["XCOORD"].astype(str).str.contains("X", case=False, na=False)]
    df = df[~df["YCOORD"].astype(str).str.contains("Y", case=False, na=False)]

    df["XCOORD"] = (
        df["XCOORD"]
        .astype(str)
        .str.replace(".", "", regex=False)
        .str.replace(",", "", regex=False)
        .astype(float))

    df["YCOORD"] = (
        df["YCOORD"]
        .astype(str)
        .str.replace(".", "", regex=False)
        .str.replace(",", "", regex=False)
        .astype(float))

    df = df[(df["XCOORD"] > 0) & (df["YCOORD"] > 0)]

    if "LOC" not in df.columns:
        raise ValueError("El Excel debe incluir la columna 'LOC'.")

    category_col = None
    # Se verifica si es Drive-In por la columna LOCATIONCATEGORY
    for col in df.columns:
        if str(col).strip().upper() == "LOCATIONCATEGORY":
            category_col = col
            break

    # Se agrupan los Drive-In por los 6 primeros digitos de la LOC
    field_is_drivein = {}
    for _, row in df.iterrows():
        loc = clean_loc(row["LOC"])
        if not loc:
            continue
        group = loc[0:6]
        category = ""
        if category_col is not None:
            category = str(row[category_col]).strip().upper()
        is_drivein = category == "DRIVEIN"
        field_is_drivein[group] = field_is_drivein.get(group, False) or is_drivein

    locs = []
    rotate_by_loc = {}
    seen = set()
    for _, row in df.iterrows():
        loc = clean_loc(row["LOC"])

        if not loc or loc in seen:
            continue
        seen.add(loc)
        locs.append(loc)
        group = loc[0:6]

        rotate_by_loc[loc] = not field_is_drivein.get(group, False)

    return locs, rotate_by_loc

def generate_pdf(excel_path, output_pdf="location_labels.pdf", progress_callback=None):

    locs, rotate_by_loc = load_loc(excel_path)
    page_w = mm(a4_w_mm)
    page_h = mm(a4_h_mm)
    frame_w = mm(frame_width_mm)
    frame_h = mm(frame_h_mm)

    cols = 2
    rows = 6
    if cols == 0 or rows == 0:
        raise ValueError("No hay espacio en la actual hoja")

    if cols * frame_w > page_w or rows * frame_h > page_h:
        raise ValueError("No hay espacio en la actual hoja")

    labels_per_page = cols * rows
    grid_w = cols * frame_w
    grid_h = rows * frame_h

    grid_x0 = (page_w - grid_w) / 2
    grid_y0 = (page_h - grid_h) / 2

    pdf = canvas.Canvas(output_pdf, pagesize=(page_w, page_h))

    if not locs:
        pdf.save()
        return

    total_locs = len(locs)
    for i, loc in enumerate(
            tqdm(
                locs,
                desc="Generando etiquetas",
                unit="etiqueta",
                bar_format="{l_bar}{bar}| {n_fmt}/{total_fmt}",
            )
    ):
        slot = i % labels_per_page
        col = slot % cols
        row = slot // cols

        frame_x = grid_x0 + col * frame_w
        frame_y = page_h - grid_y0 - (row + 1) * frame_h

        draw_frame(
            pdf,
            loc,
            frame_x,
            frame_y,
            frame_w,
            frame_h,
            rotate_level=rotate_by_loc.get(loc, False),
            rotate_label=True,
        )

        if slot == labels_per_page - 1 and i < len(locs) - 1:
            pdf.showPage()

        if progress_callback:
            progress_callback(i + 1, total_locs)

    pdf.save()


def dashboard(excel_path, output_dir):

    df = pd.read_excel(excel_path)
    df_loc = df[columns_req_location].copy()
    df_loc.columns = df_loc.columns.str.strip().str.lower()
    df_loc["locationtype"] = df_loc["locationtype"].astype(str).str.strip().str.upper()
    df_loc = df_loc[~df_loc["locationtype"].isin(["NONE", "PICKTO"])]

    # Mismo criterio de validez que load_loc para alinear conteos con etiquetas.
    df_loc = df_loc[~df_loc["xcoord"].astype(str).str.contains("X", case=False, na=False)]
    df_loc = df_loc[~df_loc["ycoord"].astype(str).str.contains("Y", case=False, na=False)]

    df_loc["xcoord"] = (
        df_loc["xcoord"]
        .astype(str)
        .str.replace(".", "", regex=False)
        .str.replace(",", "", regex=False)
        .astype(float)
    )

    df_loc["ycoord"] = (
        df_loc["ycoord"]
        .astype(str)
        .str.replace(".", "", regex=False)
        .str.replace(",", "", regex=False)
        .astype(float)
    )

    df_loc = df_loc[(df_loc["xcoord"] > 0) & (df_loc["ycoord"] > 0)]
    df_loc["loc"] = df_loc["loc"].apply(clean_loc)
    df_loc = df_loc.dropna(subset=["loc"])
    df_loc = df_loc.drop_duplicates(subset=["loc"], keep="first")

    palette = [
        "powderblue",
        "rosybrown",
        "tan",
        "mediumseagreen",
        "slategray",
    ]

    area_color_map = {
        "CONGELADO": palette[0],
        "REFRIGERADO": palette[1],
        "SECO": palette[2],
    }
    pick_color = palette[3]
    reserve_color = palette[4]

    # Conversión a datos numéricos
    numeric_cols = ["footprint", "stacklimit", "loclevel", "height", "length", "width"]
    for col in numeric_cols:
        df_loc[col] = pd.to_numeric(df_loc[col], errors="coerce")

    # Cálculos necesarios
    df_loc["volumen"] = df_loc["height"] * df_loc["length"] * df_loc["width"]
    df_loc["volumen"] = df_loc["volumen"].div(1000000)
    df_loc["capacidad"] = df_loc["stacklimit"] * df_loc["footprint"]
    df_loc["picking"] = df_loc["loclevel"] < 9
    df_loc["reserve"] = df_loc["loclevel"] >= 9

    # Mapeo del DataFrame
    df_loc["area"] = df_loc["loc"].str[:1].map({
        "2": "REFRIGERADO",
        "3": "CONGELADO",
        "4": "SECO"
    })

    df_loc["structure_type"] = df_loc["locationcategory"].map({
        "PCAROUSEL": "POOL",
        "PALLETFLOW": "RACK",
        "DRIVEIN": "DRIVE-IN",
        "PICKTO": "PICKTO",
        "OTHER": "OTHER"
    })

    df_loc = df_loc.dropna(subset=["area"])

    # Agrupaciones para gráficos
    df_struct_area = df_loc.groupby("area", as_index=False).agg(
        picking=("picking", "sum"),
        reserve=("reserve", "sum")
    )
    df_struct_area["total"] = df_struct_area["picking"] + df_struct_area["reserve"]

    df_cap_area = df_loc.groupby("area", as_index=False).agg(
        picking=("capacidad", lambda x: x[df_loc.loc[x.index, "picking"]].sum()),
        reserve=("capacidad", lambda x: x[df_loc.loc[x.index, "reserve"]].sum())
    )
    df_cap_area["total"] = df_cap_area["picking"] + df_cap_area["reserve"]

    df_cap_structure = df_loc.groupby("structure_type", as_index=False).agg(
        picking=("capacidad", lambda x: x[df_loc.loc[x.index, "picking"]].sum()),
        reserve=("capacidad", lambda x: x[df_loc.loc[x.index, "reserve"]].sum())
    )
    df_cap_structure["total"] = df_cap_structure["picking"] + df_cap_structure["reserve"]

    df_vol_area = df_loc.groupby("area", as_index=False).agg(
        volumen_total=("volumen", "sum")
    )

    area_order = ["SECO", "REFRIGERADO", "CONGELADO"]
    df_cap_area["area"] = pd.Categorical(df_cap_area["area"], categories=area_order, ordered=True)
    df_vol_area["area"] = pd.Categorical(df_vol_area["area"], categories=area_order, ordered=True)
    df_struct_area["area"] = pd.Categorical(df_struct_area["area"], categories=area_order, ordered=True)
    df_cap_area = df_cap_area.sort_values("area")
    df_struct_area = df_struct_area.sort_values("area")
    df_vol_area = df_vol_area.sort_values("area")

    # KPIs
    locs, _ = load_loc(excel_path)
    total_estructuras = int(len(locs))
    capacidad_pick = int(df_loc.loc[df_loc["picking"], "capacidad"].sum())
    capacidad_reserv = int(df_loc.loc[df_loc["reserve"], "capacidad"].sum())
    volumen_total = int(df_loc["volumen"].sum())
    pct_pick = (capacidad_pick / (capacidad_pick + capacidad_reserv) * 100) if (capacidad_pick + capacidad_reserv) else 0
    pct_reserv = (capacidad_reserv / (capacidad_pick + capacidad_reserv) * 100) if (capacidad_pick + capacidad_reserv) else 0

    kpi_text = (
        f"Estructuras totales: {total_estructuras}"
        f"\nCapacidad picking: {capacidad_pick} ( {pct_pick:.2f}% )"
        f"\nCapacidad reserva: {capacidad_reserv} ( {pct_reserv:.2f}% )"
        f"\nVolumen total: {volumen_total} (m3)"
    )

    pdf_path = os.path.join(output_dir, "DASHBOARD_UBICACIONES.pdf")

    # Gráficos
    with PdfPages(pdf_path) as pdf:
        fig, axes = plt.subplots(2, 2, figsize=(11, 14))
        fig.suptitle("RESUMEN UBICACIONES ALMACÉN", fontsize=16, fontweight="bold", y=0.97)

        fig.text(
            x=0.5, y=0.92, s=kpi_text,
            fontsize=11, va="top", ha="center", fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.5", facecolor="white", edgecolor="black")
        )

        # Estructuras por área
        ax = axes[0][0]
        x = np.arange(len(df_struct_area))
        width = 0.35
        bars_pick = ax.bar(x - width / 2, df_struct_area["picking"], width, label="Picking", color=pick_color)
        bars_res = ax.bar(x + width / 2, df_struct_area["reserve"], width, label="Reserva", color=reserve_color)
        ax.bar_label(bars_pick, fmt="%.0f", padding=2, fontsize=8, fontweight="bold")
        ax.bar_label(bars_res, fmt="%.0f", padding=2, fontsize=8, fontweight="bold")

        ax.set_xticks(x)
        ax.set_xticklabels(df_struct_area["area"])
        ax.set_title("Estructuras por área", fontsize=12, fontweight="bold")
        ax.legend()
        ax.margins(y=0.20)

        # Capacidad por área
        ax = axes[0][1]
        x = np.arange(len(df_cap_area))
        bars_pick = ax.bar(x - width / 2, df_cap_area["picking"], width, label="Picking", color=pick_color)
        bars_res = ax.bar(x + width / 2, df_cap_area["reserve"], width, label="Reserva", color=reserve_color)
        ax.bar_label(bars_pick, fmt="%.0f", padding=2, fontsize=8, fontweight="bold")
        ax.bar_label(bars_res, fmt="%.0f", padding=2, fontsize=8, fontweight="bold")
        ax.set_xticks(x)
        ax.set_xticklabels(df_cap_area["area"])
        ax.set_title("Capacidad por área (stacklimit * footprint)", fontsize=12, fontweight="bold")
        ax.legend()
        ax.margins(y=0.20)

        # Capacidad por estructura
        ax = axes[1][0]
        x = np.arange(len(df_cap_structure))
        bars_pick = ax.bar(x - width / 2, df_cap_structure["picking"], width, label="Picking", color=pick_color)
        bars_res = ax.bar(x + width / 2, df_cap_structure["reserve"], width, label="Reserva", color=reserve_color)

        ax.bar_label(bars_pick, fmt="%.0f", padding=2, fontsize=8, fontweight="bold")
        ax.bar_label(bars_res, fmt="%.0f", padding=2, fontsize=8, fontweight="bold")
        ax.set_xticks(x)
        ax.set_xticklabels(df_cap_structure["structure_type"])

        ax.set_title("Capacidad por estructura (stacklimit * footprint)", fontsize=12, fontweight="bold")
        ax.legend()
        ax.margins(y=0.20)
        
        # Volumen por área
        ax = axes[1][1]
        area_colors = [area_color_map.get(area, "lightgray") for area in df_vol_area["area"]]
        bars = ax.bar(df_vol_area["area"], df_vol_area["volumen_total"], color=area_colors)
        ax.bar_label(bars, fmt="%.0f", padding=2, fontsize=8, fontweight="bold")
        ax.set_title("Volumen por área (m3)", fontsize=12, fontweight="bold")
        ax.margins(y=0.20)

        plt.tight_layout(rect=[0, 0, 1, 0.88])
        pdf.savefig(fig)
        plt.close(fig)


def main():
    excel_path = input("Nombre del archivo de las localizaciones: ").strip()
    if not excel_path.lower().endswith(".xlsx"):
        excel_path += ".xlsx"

    output_pdf = input("Nombre del PDF de salida: ").strip()

    if output_pdf and not output_pdf.lower().endswith(".pdf"):
        output_pdf += ".pdf"

    if not output_pdf:
        output_pdf = "location_labels.pdf"

    output_dir = os.path.dirname(os.path.abspath(output_pdf)) or "."

    generate_pdf(excel_path, output_pdf)
    print(f"[OK] PDF generado: {output_pdf}")

    try:
        dashboard(excel_path, output_dir)
        print(f"[OK] Dashboard generado")
    except ModuleNotFoundError as exc:
        print(f"[ERR] Dashboard omitido: {exc}")

if __name__ == "__main__":
    main()
