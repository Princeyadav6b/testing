#!/usr/bin/env python3
"""Stage 2.5: Creo Live Simulation FEA-Ready AP214 RGB B-Rep Solid STEP Exporter."""
import os
from cad_22_parametric_primitives import build_cq_solid

def _hex_to_rgb(h):
    h = str(h or "#64748B").lstrip("#")
    if len(h) != 6:
        return (0.4, 0.45, 0.55)
    return tuple(int(h[i:i+2], 16) / 255.0 for i in (0, 2, 4))

def export_step_ap214(cad_spec, out_step):
    import cadquery as cq
    assy = cq.Assembly(name=str(cad_spec.get("name", "ForgeBot_Assembly")).replace(" ", "_"))
    for idx, p in enumerate(cad_spec.get("parts") or []):
        solid = build_cq_solid(cq, p, apply_fillet=True)
        cx, cy, cz = [float(v) for v in (p.get("pos") or [0, 0, 0])]
        r, g, b = _hex_to_rgb(p.get("color", "#64748B"))
        pname = f"{idx+1:02d}_{str(p.get('name', 'part')).replace(' ', '_')}"
        assy.add(solid, name=pname, loc=cq.Location(cq.Vector(cx, cy, cz)), color=cq.Color(r, g, b, 1.0))
    os.makedirs(os.path.dirname(os.path.abspath(out_step)), exist_ok=True)
    assy.save(out_step, exportType="STEP")
    return os.path.getsize(out_step)
