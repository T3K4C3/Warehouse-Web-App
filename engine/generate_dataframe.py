# ===================================
# Author: Antonio Ramírez
# Company: Havi Spain
# -----------------------------------
# Tool: Generate Dataframe
# ===================================

import pandas as pd

subsection_separator = "-" * 60

def generate_dataframe():
    print(subsection_separator)
    print("                  GENERATE DATAFRAME                   ")
    print(subsection_separator)
    
    data = []
    while True:
        try:
            loc_base = input("\nIntroduce la localización base (sin nivel) o 'exit' para terminar: ").strip()
            print(subsection_separator)
            if loc_base.lower() == "exit":
                break
            
            if len(loc_base) != 8 or not loc_base.isdigit():
                print("[ERR] Debe tener 8 dígitos")
                continue
            
            # Descomponemos la localización
            sa = loc_base[0:2]
            ai = loc_base[2:4]
            field_base = int(loc_base[4:6])
            print(f"Localización base: SA={sa}, AI={ai}, Field={field_base:02d}")
            n_module = int(input("Número de módulos a crear: "))
            print(subsection_separator)
            
            # Valores por defecto
            n_level = None
            width = None
            depth = None
            heights = []
            
            for module in range(n_module):
                current_field = field_base + (module * 2)
                field_str = f"{current_field:02d}"
                print(f"\nConfiguración del módulo {module + 1} / {n_module} (Módulo: {field_str})")
                print(subsection_separator)
                re_config = "n"
                if module > 0:
                    re_config = input(f"Usar la misma configuración para este módulo (s/n): ").strip().lower()
                
                if re_config != "s":
                    n_level = int(input(f"Número de niveles para el módulo {field_str}: "))
                    width = float(input("Ancho del módulo en milímetros: "))
                    depth = float(input("Profundidad del módulo en mílimetros: "))
                    print(subsection_separator)
                    heights = []
                    
                    for i in range(n_level):
                        level = i * 10
                        h = float(input(f"Introduce la altura en milímetros del nivel {level}: "))
                        heights.append((level, h))
                
                # Crear el dataset
                for level, height in heights:
                    data.append({
                        "Storage area": sa,
                        "Aisle": ai,
                        "Field": field_str,
                        "Level": level, 
                        "Width [mm]": width,
                        "Depth [mm]": depth,
                        "Height [mm]": height
                    })
                
        except ValueError:
            print("[ERR] Valor no válido")
    
    if not data:
        print("[ERR] No se han introducido datos")
        return
    
    df = pd.DataFrame(data)
    
    # Mostrar resumen en pantalla
    print("\n[INF] SUMMARY OF THE DATAFRAME")
    print(df)
    print(subsection_separator)
    
    filename = input("\nIntroduce el nombre del archivo: ").strip()
    print(subsection_separator)
    if not filename.endswith(".xlsx"):
        filename += ".xlsx"
    
    df.to_excel(filename, index=False)
    print(f"[OK] Se ha generado el archivo {filename}")

if __name__ == "__main__":
    generate_dataframe()
                        
            
            