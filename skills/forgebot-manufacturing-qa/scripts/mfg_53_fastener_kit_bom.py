"""Stage 5.3: Fasteners, Heat-Set Inserts & Wire Harness Kit BOM."""

def build_fastener_kit(cad_spec, circuit_spec):
    n_parts = max(4, len(cad_spec.get("parts", [])))
    return [
        {"item": "M3 x 8 mm Socket Head Cap Screw (SS304)", "qty": n_parts * 2, "use": "PCB standoffs & sensor mounts"},
        {"item": "M3 x 5.7 mm Brass Heat-Set Insert", "qty": n_parts * 2, "use": "3D-printed enclosure bosses (install at 210 C)"},
        {"item": "M3 x 10 mm Brass Hex Standoff (F-F)", "qty": 4, "use": "Main PCB corner mounting"},
        {"item": "M4 x 12 mm Button Head Screw + Nyloc Nut", "qty": 8, "use": "Structural frame & motor brackets"},
        {"item": "Silicone Stranded Wire (14 AWG Red/Black + 22 AWG Signal)", "qty": 1, "use": "Power bus & I2C/UART harness"},
        {"item": "JST-XH 2.54 mm + XT60 Connector Assortment", "qty": 1, "use": "Keyed polarized harnesses"},
        {"item": "Medium-Strength Blue Threadlocker (242/243)", "qty": 1, "use": "Motor & frame vibration retention"},
    ]
