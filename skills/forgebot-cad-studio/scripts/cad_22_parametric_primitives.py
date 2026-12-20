#!/usr/bin/env python3
"""Stage 2.2: Parametric OpenCASCADE/CadQuery B-Rep Solid Primitive Builder."""

def build_cq_solid(cq, part, apply_fillet=True):
    shape = str(part.get("shape") or "box").lower()
    sx, sy, sz = [max(0.5, float(v)) for v in (part.get("size") or [20, 20, 20])]
    if shape in ("cylinder", "wheel", "motor", "tube"):
        r = max(0.5, sx / 2.0)
        solid = cq.Workplane("XY").cylinder(sz, r)
    else:
        solid = cq.Workplane("XY").box(sx, sy, sz)
        if apply_fillet and min(sx, sy, sz) >= 8.0:
            try:
                solid = solid.edges("|Z").fillet(min(2.0, min(sx, sy) * 0.12))
            except Exception:
                pass
    return solid
