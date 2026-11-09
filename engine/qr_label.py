# ===================================
# Author: Antonio Ramírez
# Company: Havi Spain
# -----------------------------------
# Tool: Generator label
# ===================================

import pandas as pd
import qrcode
import os
from io import BytesIO
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader

# Columnas necesarias del archivo
column_required_data = "DATA"
column_required_subdata = "TEXT"

# Dimensiones de la pagina
page_w, page_height = A4

# Reduce el tamaño de la fuente para encajar en la etiqueta
def font_size_calc(canvs, text, max_width, max_height, max_font, min_font=8):
    size = int(max_font)
    while size >= min_font:
        if canvs.stringWidth(text, "Helvetica", size) <= max_width and size <= max_height:
            return size
        size -= 1
    return min_font


def draw_labels(canvs, position_x, position_y, label_width, label_height, title_text, qr_text):
    # Marco de las etiquetas
    canvs.setLineWidth(1)
    canvs.rect(position_x, position_y, label_width, label_height, fill=False)
    # Calcula los margenes internos de la etiqueta, el espacio entre el texto y el QR, y el tamaño del area del QR
    min_dim = min(label_width, label_height)
    side_padding = max(2 * mm, 0.04 * min_dim)
    top_padding = max(2 * mm, 0.03 * label_height)
    bottom_padding = max(2 * mm, 0.03 * label_height)
    text_qr_gap = max(1.2 * mm, 0.01 * label_height)

    # Se reserva un area para introducir el texto
    text_box_h = min(max(0.16 * label_height, 8 * mm), 0.28 * label_height)
    text_max_w = max(label_width - 2 * side_padding, 8 * mm)
    text_max_h = max(text_box_h - 1 * mm, 8)

    font_upper = max(12, int(min(label_width * 0.22, label_height * 0.16)))
    font_size = font_size_calc(
        canvs=canvs,
        text=title_text,
        max_width=text_max_w,
        max_height=text_max_h,
        max_font=font_upper,
        min_font=8,
    )
    # Se pone el texto centrado en la etiqueta
    canvs.setFont("Helvetica", font_size)
    text_y = position_y + label_height - top_padding - font_size
    canvs.drawCentredString(position_x + label_width / 2, text_y, title_text)

    # Se calcula el area disponible para crear el qr
    qr_top = text_y - text_qr_gap
    qr_area_h = qr_top - (position_y + bottom_padding)
    qr_size = min(label_width - 2 * side_padding, qr_area_h)
    qr_size = max(qr_size, 6 * mm)

    qr = qrcode.QRCode(
        box_size=10,
        border=2,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        version=None,
    )

    qr.add_data(qr_text)
    qr.make(fit=True)

    qr_image = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    png_buffer = BytesIO()
    qr_image.save(png_buffer, format="PNG")
    png_buffer.seek(0)
    qr_reader = ImageReader(png_buffer)
    # Posiciona el QR centrado en la parte inferior de la etiqueta, debajo del texto
    qr_x = position_x + (label_width - qr_size) / 2
    qr_y = position_y + bottom_padding
    canvs.drawImage(qr_reader, qr_x, qr_y, width=qr_size, height=qr_size, mask="auto")


def draw_page_title(canvs, title_text, page_width, page_height, margin_top=12*mm):
    if not title_text:
        return

    font_size = 26
    canvs.setFont("Helvetica-Bold", font_size)
    title_y = page_height - margin_top
    canvs.drawCentredString(page_width / 2, title_y, title_text)


def generate_qr_pdf(qr_data_path, pdf_path, columns, rows, page_title="", progress_callback=None):
    if columns <= 0:
        raise ValueError("El numero de columnas debe ser mayor que cero.")
    if rows <= 0:
        raise ValueError("El numero de filas debe ser mayor que cero.")

    labels_per_page = columns * rows

    # Margenes y separacion de las etiquetas
    margin_x = 10 * mm
    margin_y = 10 * mm
    gap_x = 6 * mm
    gap_y = 6 * mm

    # Ajustar el margen superior si hay titulo de pagina
    if page_title:
        margin_y_top = 15 * mm  # Espacio para el titulo
    else:
        margin_y_top = margin_y

    # Calculo del tamaño de la etiqueta, segun numero de columnas y filas
    qr_label_width = (page_w - 2 * margin_x - (columns - 1) * gap_x) / columns
    qr_label_height = (page_height - margin_y_top - margin_y - (rows - 1) * gap_y) / rows

    df = pd.read_excel(qr_data_path)
    df.columns = [str(c).strip() for c in df.columns]
    # Mapea las columnas necesarias
    col_map = {str(c).casefold(): c for c in df.columns}
    key_data = column_required_data.strip().casefold()
    key_subdata = column_required_subdata.strip().casefold()

    if key_data not in col_map:
        raise KeyError(f"[WRN] ({column_required_data}) no encontrada. Disponibles: {', '.join(df.columns)}")

    if key_subdata not in col_map:
        raise KeyError(f"[WRN] ({column_required_subdata}) no encontrada. Disponibles: {', '.join(df.columns)}")

    column_data = col_map[key_data]
    column_subdata = col_map[key_subdata]

    # Crea una lista de tuplas con los datos necesarios para generar las etiquetas, omitiendo filas con datos vacios o nulos en la columna de datos
    rows_data = []
    for _, row_data in df[[column_data, column_subdata]].iterrows():
        if pd.isna(row_data[column_data]):
            continue

        qr_value = str(row_data[column_data]).strip()
        if not qr_value:
            continue

        title_value = "" if pd.isna(row_data[column_subdata]) else str(row_data[column_subdata]).strip()
        rows_data.append((title_value, qr_value))

    pdf_canvas = canvas.Canvas(pdf_path, pagesize=A4)

    total_labels = len(rows_data)
    for i, (title_text, qr_text) in enumerate(rows_data):
        if progress_callback:
            progress_callback((i + 1) / total_labels * 100)

        position_page = i % labels_per_page
        # Crea una pagina si no caben todos los qr en una
        if i > 0 and position_page == 0:
            pdf_canvas.showPage()

        # Dibuja el titulo de la pagina al inicio de cada nueva pagina
        if position_page == 0:
            draw_page_title(pdf_canvas, page_title, page_w, page_height)

        row = position_page // columns
        col = position_page % columns

        x = margin_x + col * (qr_label_width + gap_x)
        y = page_height - margin_y_top - (row + 1) * qr_label_height - row * gap_y

        draw_labels(
            canvs=pdf_canvas,
            position_x=x,
            position_y=y,
            label_width=qr_label_width,
            label_height=qr_label_height,
            title_text=title_text,
            qr_text=qr_text,
        )

    pdf_canvas.save()
    return pdf_path

if __name__ == "__main__":
    # Se pide los archivos al usuario
    qr_data_path = input("Introduce el nombre del archivo con los datos: ").strip()
    if not qr_data_path.lower().endswith(".xlsx"):
        qr_data_path += ".xlsx"
    pdf_path = input("Introduce el nombre del archivo PDF de salida: ").strip()
    if not pdf_path.lower().endswith(".pdf"):
        pdf_path += ".pdf"

    columns_in = input("Introduce el numero de columnas por pagina: ").strip()
    columns = int(columns_in) if columns_in else 1
    
    rows_in = input("Introduce el numero de filas por pagina: ").strip()
    rows = int(rows_in) if rows_in else 1
    
    page_title = input("Introduce el titulo de las paginas (dejar en blanco para omitir): ").strip()

    generate_qr_pdf(qr_data_path, pdf_path, columns, rows, page_title)
    print(f"Se ha generado el PDF: {pdf_path}")
