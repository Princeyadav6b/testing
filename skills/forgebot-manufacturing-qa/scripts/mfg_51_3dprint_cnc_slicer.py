"""Stage 5.1: 3D-Printing (FDM/SLS) & CNC Machining Slicer Plan."""
import math

def build_fab_plan(cad_spec):
    rows = []
    for p in cad_spec.get("parts", []):
        pid = p.get("id", "part")
        style = str(p.get("style", "chassis")).lower()
        shape = str(p.get("shape", "box")).lower()
        dims = p.get("dims", [60, 60, 20])
        if shape == "cylinder" or len(dims) < 3:
            d = float(dims[0]) if len(dims) > 0 else 40.0
            h = float(dims[1]) if len(dims) > 1 else 20.0
            vol_cm3 = max(1.0, (math.pi * (d / 2.0) ** 2 * h) / 1000.0 * 0.35)
        else:
            vol_cm3 = max(1.0, (float(dims[0]) * float(dims[1]) * float(dims[2])) / 1000.0 * 0.35)
        if style in ("chassis", "bracket", "plate") and max(dims) >= 120:
            proc, mat, infill, wall = "CNC / Laser Cut (or PETG-CF)", "Al 6061-T6 / PETG-CF", "40% Gyroid", "4 loops (1.6 mm)"
        elif style in ("wheel", "tire"):
            proc, mat, infill, wall = "FDM Dual-Material", "TPU 95A / PETG Hub", "35% Cubic", "4 loops"
        elif style in ("pcb", "motor", "sensor", "battery"):
            proc, mat, infill, wall = "COTS / PCBA Sub-Assembly", "Off-the-Shelf", "N/A", "N/A"
        else:
            proc, mat, infill, wall = "FDM 3D Print (0.20 mm)", "PETG / ABS+", "25% Gyroid", "3 loops (1.2 mm)"
        grams = round(vol_cm3 * 1.24, 1) if "COTS" not in proc else 0.0
        rows.append({
            "part": pid, "process": proc, "material": mat,
            "infill": infill, "walls": wall, "est_mass_g": grams
        })
    return rows
