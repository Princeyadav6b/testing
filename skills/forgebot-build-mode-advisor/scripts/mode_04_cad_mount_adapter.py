"""Stage 0.4: 3D-Printable COTS Module Mount & Standoff Adapter."""

def annotate_cad_for_mode(cad_spec, build_mode):
    spec = dict(cad_spec)
    spec["build_mode"] = build_mode
    if build_mode == "cots_assemble":
        spec["enclosure_strategy"] = "3D-Printable Snap-Fit / M3 Standoff Tray for Off-the-Shelf Online Modules"
    elif build_mode == "hybrid_shield":
        spec["enclosure_strategy"] = "3D-Printable Frame with M3 Standoffs for Header-Only Carrier Shield"
    else:
        spec["enclosure_strategy"] = "Custom Production Enclosure / CNC Frame for Bare-IC Custom PCB"
    return spec
