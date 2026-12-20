#!/usr/bin/env python3
"""Stage 1.5: Chassis & Enclosure Material Strength-to-Weight and DFM Selector."""

MATERIALS = {
    "PETG": {"density_gcc": 1.27, "yield_mpa": 50, "min_wall_mm": 2.4, "process": "FDM 3D Printing"},
    "ABS": {"density_gcc": 1.04, "yield_mpa": 42, "min_wall_mm": 2.2, "process": "FDM / Injection"},
    "PA12-CF": {"density_gcc": 1.18, "yield_mpa": 78, "min_wall_mm": 2.0, "process": "SLS / High-Temp FDM"},
    "AL6061-T6": {"density_gcc": 2.70, "yield_mpa": 276, "min_wall_mm": 2.0, "process": "CNC / Sheet Bending"},
}

def recommend_material(target_mass_kg, is_structural=False):
    key = "AL6061-T6" if (is_structural or target_mass_kg >= 5.0) else "PETG"
    return {"material": key, **MATERIALS[key]}
