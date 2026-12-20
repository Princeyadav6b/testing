"""Step 2.2: Sculpted Industrial Parametric Primitives (Rounded Fillets & Chamfers - Zero Blocky Look)."""

def build_solid_part(cq, part):
    shape = str(part.get("shape", "box")).lower()
    style = str(part.get("style", "chassis")).lower()
    dims = [max(0.5, float(v)) for v in part.get("dims", [40, 40, 20])]
    if shape == "cylinder":
        r = dims[0] / 2.0
        h = dims[1] if len(dims) > 1 else 20.0
        solid = cq.Workplane("XY").cylinder(h, r)
        # Subtle industrial edge chamfer on cylinders/wheels/joints
        ch = min(r * 0.12, h * 0.12, 2.5)
        if ch >= 0.4:
            try:
                solid = solid.edges().chamfer(ch)
            except Exception:
                pass
        return solid

    x, y, z = dims[0], (dims[1] if len(dims) > 1 else dims[0]), (dims[2] if len(dims) > 2 else 20.0)
    solid = cq.Workplane("XY").box(x, y, z)
    # Apply sculpted vertical fillets + top/bottom edge chamfer so parts look industrial, not boxy
    r_vert = min(x, y) * (0.22 if style in ("chassis", "head", "torso", "limb", "sensor") else 0.14)
    r_vert = min(r_vert, 10.0)
    if r_vert >= 0.6:
        try:
            solid = solid.edges("|Z").fillet(r_vert)
        except Exception:
            pass
    r_top = min(x, y, z) * 0.08
    if r_top >= 0.5:
        try:
            solid = solid.edges("#Z").chamfer(min(r_top, 2.5))
        except Exception:
            pass
    return solid
