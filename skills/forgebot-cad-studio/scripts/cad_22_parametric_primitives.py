"""Step 2.2: SolidWorks-Grade Industrial Parametric CAD Primitives (B-Rep STEP + Smooth 32-Seg Mesh).
Supports: tapered_tube (exact p1->p2 frustum), accent_ring, strut_link, flanged_base,
suction_cup, propeller (tapered pitched airfoil), motor_bell, octagonal_plate, hex_plate, box, cylinder.
"""
import math


def _norm(v):
    l = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    return (v[0] / l, v[1] / l, v[2] / l) if l > 1e-9 else (0.0, 0.0, 1.0)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _basis_from_z(z_dir):
    z = _norm(z_dir)
    ref = (1.0, 0.0, 0.0) if abs(z[2]) > 0.9 else (0.0, 0.0, 1.0)
    x = _norm(_cross(ref, z))
    y = _cross(z, x)
    return x, y, z


def _rot_euler_xyz(v, rx, ry, rz):
    x, y, z = v
    cx, sx = math.cos(rx), math.sin(rx)
    y, z = y * cx - z * sx, y * sx + z * cx
    cy, sy = math.cos(ry), math.sin(ry)
    x, z = x * cy + z * sy, -x * sy + z * cy
    cz, sz = math.cos(rz), math.sin(rz)
    x, y = x * cz - y * sz, x * sz + y * cz
    return (x, y, z)


def _mesh_frustum_local(r1, r2, h, segs=32, z_offset=0.0):
    z0, z1 = z_offset - h / 2.0, z_offset + h / 2.0
    c0, c1 = (0.0, 0.0, z0), (0.0, 0.0, z1)
    ring0 = [(r1 * math.cos(2 * math.pi * i / segs), r1 * math.sin(2 * math.pi * i / segs), z0) for i in range(segs)]
    ring1 = [(r2 * math.cos(2 * math.pi * i / segs), r2 * math.sin(2 * math.pi * i / segs), z1) for i in range(segs)]
    tris = []
    for i in range(segs):
        j = (i + 1) % segs
        tris.append((c0, ring0[j], ring0[i]))
        tris.append((c1, ring1[i], ring1[j]))
        tris.append((ring0[i], ring0[j], ring1[j]))
        tris.append((ring0[i], ring1[j], ring1[i]))
    return tris


def _mesh_prism(ring_pts, z0, z1):
    n = len(ring_pts)
    tris = []
    c0 = (sum(p[0] for p in ring_pts) / n, sum(p[1] for p in ring_pts) / n, z0)
    c1 = (c0[0], c0[1], z1)
    for i in range(n):
        j = (i + 1) % n
        p0, p1 = ring_pts[i], ring_pts[j]
        a0, b0 = (p0[0], p0[1], z0), (p1[0], p1[1], z0)
        a1, b1 = (p0[0], p0[1], z1), (p1[0], p1[1], z1)
        tris.append((c0, b0, a0))
        tris.append((c1, a1, b1))
        tris.append((a0, b0, b1))
        tris.append((a0, b1, a1))
    return tris


def _mesh_cylinder_local(r, h, segs=32, z_offset=0.0):
    return _mesh_frustum_local(r, r, h, segs=segs, z_offset=z_offset)


def _mesh_box_local(dx, dy, dz, z_offset=0.0):
    hx, hy = dx / 2.0, dy / 2.0
    ring = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
    return _mesh_prism(ring, z_offset - dz / 2.0, z_offset + dz / 2.0)


def _mesh_beveled_base_local(dx, dy, dz):
    # Folded sheet-metal industrial pallet base: thin top deck + 4 corner gusset legs + recessed side forklift slots
    t_plate = max(6.0, dz * 0.22)
    z_top = dz / 2.0
    z_deck_bot = z_top - t_plate
    z_bot = -dz / 2.0
    tris = _mesh_box_local(dx * 0.90, dy * 0.90, t_plate, z_offset=z_top - t_plate / 2.0)
    # 4 corner folded mounting ears / feet leaving clean open forklift slots on all 4 sides
    ear_w, ear_d = dx * 0.24, dy * 0.24
    leg_h = dz - t_plate
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            cx, cy = sx * (dx * 0.36), sy * (dy * 0.36)
            for t in _mesh_box_local(ear_w, ear_d, leg_h, z_offset=z_bot + leg_h / 2.0):
                tris.append(tuple((p[0] + cx, p[1] + cy, p[2]) for p in t))
            # Lower outward mounting tab flange
            fx, fy = sx * (dx * 0.44), sy * (dy * 0.44)
            for t in _mesh_box_local(ear_w * 0.85, ear_d * 0.85, t_plate * 0.8, z_offset=z_bot + t_plate * 0.4):
                tris.append(tuple((p[0] + fx, p[1] + fy, p[2]) for p in t))
    return tris


def _mesh_spline_cable_local(points, radius_mm=4.5):
    tris = []
    for i in range(len(points) - 1):
        p1, p2 = points[i], points[i + 1]
        dv = (p2[0] - p1[0], p2[1] - p1[1], p2[2] - p1[2])
        length = math.sqrt(dv[0] ** 2 + dv[1] ** 2 + dv[2] ** 2)
        if length < 0.2:
            continue
        local = _mesh_frustum_local(radius_mm, radius_mm, length + radius_mm * 0.5, segs=14)
        tris.extend(_place_p1_p2_local(local, p1, p2))
    return tris


def _mesh_propeller_local(diam, blades=2):
    r_hub = max(5.0, diam * 0.055)
    h_hub = max(7.0, diam * 0.045)
    tris = _mesh_cylinder_local(r_hub, h_hub, segs=20)
    r_tip = diam / 2.0
    stations = [0.14, 0.35, 0.62, 0.85, 1.00]
    chords = [r_hub * 0.9, diam * 0.075, diam * 0.088, diam * 0.068, diam * 0.032]
    pitches_deg = [22.0, 18.0, 14.0, 10.0, 6.0]
    thicks = [3.2, 2.6, 2.1, 1.5, 0.9]
    for b in range(blades):
        az = 2.0 * math.pi * b / blades
        ca, sa = math.cos(az), math.sin(az)
        rings = []
        for frac, ch, pd, th in zip(stations, chords, pitches_deg, thicks):
            rr = r_tip * frac
            pr = math.radians(pd)
            cp, sp = math.cos(pr), math.sin(pr)
            prof = [(-ch * 0.45, 0.0), (0.0, th * 0.5), (ch * 0.55, 0.0), (0.0, -th * 0.5)]
            ring3 = []
            for ly, lz in prof:
                ry = ly * cp - lz * sp
                rz = ly * sp + lz * cp
                ring3.append((rr * ca - ry * sa, rr * sa + ry * ca, rz))
            rings.append(ring3)
        for s in range(len(rings) - 1):
            rA, rB = rings[s], rings[s + 1]
            for k in range(4):
                kn = (k + 1) % 4
                tris.append((rA[k], rB[k], rB[kn]))
                tris.append((rA[k], rB[kn], rA[kn]))
        rt = rings[-1]
        tris.append((rt[0], rt[1], rt[2]))
        tris.append((rt[0], rt[2], rt[3]))
    return tris



def _mesh_beveled_hull_local(dx, dy, dz):
    """Sculpted aerodynamic chamfered armored chassis hull (tapered belly -> wide armored waist -> chamfered top)."""
    cx, cy = dx * 0.5, dy * 0.5
    c_nose = min(dx, dy) * 0.16
    def _oct(sx, sy, ch):
        return [
            (sx - ch, sy), (sx, sy - ch), (sx, -sy + ch), (sx - ch, -sy),
            (-sx + ch, -sy), (-sx, -sy + ch), (-sx, sy - ch), (-sx + ch, sy),
        ]
    z0, z1, z2, z3 = -dz * 0.5, -dz * 0.16, dz * 0.22, dz * 0.5
    r0 = _oct(cx * 0.80, cy * 0.82, c_nose * 0.85)
    r1 = _oct(cx, cy, c_nose)
    r2 = _oct(cx * 0.98, cy * 0.98, c_nose * 1.05)
    r3 = _oct(cx * 0.84, cy * 0.86, c_nose * 1.10)
    tris = []
    # Loft rings
    for ra, za, rb, zb in ((r0, z0, r1, z1), (r1, z1, r2, z2), (r2, z2, r3, z3)):
        n = len(ra)
        for i in range(n):
            j = (i + 1) % n
            a0, b0 = (ra[i][0], ra[i][1], za), (ra[j][0], ra[j][1], za)
            a1, b1 = (rb[i][0], rb[i][1], zb), (rb[j][0], rb[j][1], zb)
            tris.append((a0, b0, b1))
            tris.append((a0, b1, a1))
    # Caps
    c_bot, c_top = (0.0, 0.0, z0), (0.0, 0.0, z3)
    for i in range(len(r0)):
        j = (i + 1) % len(r0)
        tris.append((c_bot, (r0[j][0], r0[j][1], z0), (r0[i][0], r0[i][1], z0)))
        tris.append((c_top, (r3[i][0], r3[i][1], z3), (r3[j][0], r3[j][1], z3)))
    return tris


def _mesh_treaded_wheel_local(diam, width, lugs=16):
    """Rugged off-road tire with 16 circumferential knobby rubber tread blocks."""
    r_core = diam * 0.46
    lug_h = diam * 0.055
    lug_w = (2.0 * math.pi * r_core / lugs) * 0.48
    tris = _mesh_cylinder_local(r_core, width, segs=32)
    for i in range(lugs):
        ang = 2.0 * math.pi * i / lugs
        ca, sa = math.cos(ang), math.sin(ang)
        lug_box = _mesh_box_local(lug_h * 1.4, lug_w, width * 0.94)
        for t in lug_box:
            tris.append(tuple(
                ((p[0] + r_core) * ca - p[1] * sa, (p[0] + r_core) * sa + p[1] * ca, p[2])
                for p in t
            ))
    return tris


def _mesh_finned_heatsink_local(dx, dy, dz, fins=7):
    """CNC machined multi-fin cooling heatsink / radiator block."""
    tris = _mesh_box_local(dx, dy, dz * 0.28, z_offset=-dz * 0.36)
    fin_t = max(1.6, (dx / max(1, fins)) * 0.38)
    step = dx / max(1, fins)
    for i in range(fins):
        fx = -dx * 0.5 + step * (i + 0.5)
        fbox = _mesh_box_local(fin_t, dy * 0.96, dz * 0.72, z_offset=dz * 0.14)
        for t in fbox:
            tris.append(tuple((p[0] + fx, p[1], p[2]) for p in t))
    return tris


def _mesh_coil_spring_local(r_coil, length, coils=5):
    """Stacked multi-coil anodized suspension spring along local +Z."""
    tris = []
    ring_h = max(2.2, (length / max(1, coils)) * 0.52)
    for i in range(coils):
        zc = (i + 0.5) * (length / coils)
        tris.extend(_mesh_cylinder_local(r_coil, ring_h, segs=22, z_offset=zc))
    return tris

def _place_p1_p2_local(local_tris, p1, p2):
    dv = (p2[0] - p1[0], p2[1] - p1[1], p2[2] - p1[2])
    mid = ((p1[0] + p2[0]) / 2.0, (p1[1] + p2[1]) / 2.0, (p1[2] + p2[2]) / 2.0)
    bx, by, bz = _basis_from_z(dv)
    out = []
    for t in local_tris:
        out.append(tuple(
            (mid[0] + p[0] * bx[0] + p[1] * by[0] + p[2] * bz[0],
             mid[1] + p[0] * bx[1] + p[1] * by[1] + p[2] * bz[1],
             mid[2] + p[0] * bx[2] + p[1] * by[2] + p[2] * bz[2])
            for p in t
        ))
    return out


def tessellate_part_triangles(part):
    shape = str(part.get("shape", "box")).lower()
    if shape == "spline_cable" and "points" in part:
        return _mesh_spline_cable_local([[float(v) for v in pt] for pt in part["points"]], float(part.get("radius_mm", 4.5)))
    if shape in ("strut_link", "tapered_tube", "accent_ring", "coil_spring") and "p1" in part and "p2" in part:
        p1 = [float(v) for v in part["p1"]]
        p2 = [float(v) for v in part["p2"]]
        dv = (p2[0] - p1[0], p2[1] - p1[1], p2[2] - p1[2])
        length = math.sqrt(dv[0] ** 2 + dv[1] ** 2 + dv[2] ** 2)
        if length < 0.2:
            return []
        r1 = max(1.0, float(part.get("r1", part.get("radius_mm", 8.0))))
        r2 = max(1.0, float(part.get("r2", r1)))
        segs = 32 if shape in ("tapered_tube", "accent_ring") else 22
        local = _mesh_coil_spring_local(r1, length, coils=int(part.get("coils", 5))) if shape == "coil_spring" else _mesh_frustum_local(r1, r2, length, segs=segs)
        return _place_p1_p2_local(local, p1, p2)

    dims = [max(0.5, float(v)) for v in part.get("dims", [40, 40, 20])]
    px, py, pz = [float(v) for v in part.get("pos", [0, 0, 0])]
    rx, ry, rz = [math.radians(float(v)) for v in part.get("rot", [0, 0, 0])]

    if shape == "propeller":
        local = _mesh_propeller_local(dims[0], blades=int(part.get("blades", 2)))
    elif shape == "motor_bell":
        r = dims[0] / 2.0
        h = dims[1] if len(dims) > 1 else 26.0
        local = (
            _mesh_cylinder_local(r * 1.05, h * 0.25, segs=28, z_offset=-h * 0.375)
            + _mesh_cylinder_local(r, h * 0.65, segs=28, z_offset=h * 0.05)
            + _mesh_cylinder_local(r * 0.22, h * 0.45, segs=16, z_offset=h * 0.55)
        )
    elif shape == "flanged_base":
        dx = dims[0]
        dy = dims[1] if len(dims) > 1 else dims[0]
        dz = dims[2] if len(dims) > 2 else 36.0
        local = _mesh_beveled_base_local(dx, dy, dz)
    elif shape == "suction_cup":
        r = dims[0] / 2.0
        h = dims[1] if len(dims) > 1 else 18.0
        local = (
            _mesh_frustum_local(r * 1.05, r * 0.48, h * 0.55, segs=20, z_offset=-h * 0.22)
            + _mesh_cylinder_local(r * 0.42, h * 0.45, segs=16, z_offset=h * 0.27)
        )
    elif shape in ("octagonal_plate", "hex_plate"):
        sides = 8 if shape == "octagonal_plate" else 6
        r = dims[0] / 2.0
        h = dims[1] if len(dims) > 1 else 4.0
        ring = [(r * math.cos(2 * math.pi * i / sides + math.pi / sides),
                 r * math.sin(2 * math.pi * i / sides + math.pi / sides)) for i in range(sides)]
        local = _mesh_prism(ring, -h / 2.0, h / 2.0)
    elif shape == "beveled_hull":
        local = _mesh_beveled_hull_local(dims[0], dims[1] if len(dims) > 1 else dims[0], dims[2] if len(dims) > 2 else 60.0)
    elif shape == "treaded_wheel":
        local = _mesh_treaded_wheel_local(dims[0], dims[1] if len(dims) > 1 else 52.0, lugs=int(part.get("lugs", 16)))
    elif shape == "finned_heatsink":
        local = _mesh_finned_heatsink_local(dims[0], dims[1] if len(dims) > 1 else 60.0, dims[2] if len(dims) > 2 else 16.0, fins=int(part.get("fins", 7)))
    elif shape == "beveled_hull":
        dx, dy, dz = dims[0], (dims[1] if len(dims) > 1 else dims[0]), (dims[2] if len(dims) > 2 else 60.0)
        try:
            ch = min(dx, dy) * 0.15
            w_bot = cq.Workplane("XY").rect(dx * 0.80, dy * 0.82).extrude(dz * 0.34).translate((0, 0, -dz * 0.5)).edges("|Z").chamfer(ch * 0.8)
            w_mid = cq.Workplane("XY").rect(dx, dy).extrude(dz * 0.38).translate((0, 0, -dz * 0.16)).edges("|Z").chamfer(ch)
            w_top = cq.Workplane("XY").rect(dx * 0.86, dy * 0.88).extrude(dz * 0.28).translate((0, 0, dz * 0.22)).edges("|Z").chamfer(ch)
            solid = w_bot.union(w_mid).union(w_top)
        except Exception:
            solid = cq.Workplane("XY").box(dx, dy, dz)
    elif shape == "treaded_wheel":
        diam, wid = dims[0], (dims[1] if len(dims) > 1 else 52.0)
        lugs = int(part.get("lugs", 16))
        r_core = diam * 0.46
        lug_h = diam * 0.055
        lug_w = (2.0 * math.pi * r_core / lugs) * 0.48
        solid = cq.Workplane("XY").cylinder(wid, r_core)
        for i in range(lugs):
            az = 360.0 * i / lugs
            lug = cq.Workplane("XY").box(lug_h * 1.4, lug_w, wid * 0.94).translate((r_core, 0, 0)).rotate((0, 0, 0), (0, 0, 1), az)
            solid = solid.union(lug)
    elif shape == "finned_heatsink":
        dx, dy, dz = dims[0], (dims[1] if len(dims) > 1 else 60.0), (dims[2] if len(dims) > 2 else 16.0)
        fins = int(part.get("fins", 7))
        solid = cq.Workplane("XY").box(dx, dy, dz * 0.28).translate((0, 0, -dz * 0.36))
        fin_t = max(1.6, (dx / max(1, fins)) * 0.38)
        step = dx / max(1, fins)
        for i in range(fins):
            fx = -dx * 0.5 + step * (i + 0.5)
            solid = solid.union(cq.Workplane("XY").box(fin_t, dy * 0.96, dz * 0.72).translate((fx, 0, dz * 0.14)))
    elif shape in ("cylinder", "wheel"):
        local = _mesh_cylinder_local(dims[0] / 2.0, dims[1] if len(dims) > 1 else 20.0, segs=32)
    else:
        dx = dims[0]
        dy = dims[1] if len(dims) > 1 else dims[0]
        dz = dims[2] if len(dims) > 2 else 20.0
        local = _mesh_box_local(dx, dy, dz)

    out = []
    for t in local:
        out.append(tuple(
            (q[0] + px, q[1] + py, q[2] + pz)
            for q in (_rot_euler_xyz(p, rx, ry, rz) for p in t)
        ))
    return out


def build_solid_part(cq, part):
    """Builds a true OpenCASCADE/CadQuery B-Rep Solid in world mm coordinates for SolidWorks/Creo STEP."""
    shape = str(part.get("shape", "box")).lower()
    style = str(part.get("style", "chassis")).lower()

    if shape in ("strut_link", "tapered_tube", "accent_ring", "coil_spring") and "p1" in part and "p2" in part:
        p1 = [float(v) for v in part["p1"]]
        p2 = [float(v) for v in part["p2"]]
        dv = (p2[0] - p1[0], p2[1] - p1[1], p2[2] - p1[2])
        length = math.sqrt(dv[0] ** 2 + dv[1] ** 2 + dv[2] ** 2)
        r1 = max(1.0, float(part.get("r1", part.get("radius_mm", 8.0))))
        r2 = max(1.0, float(part.get("r2", r1)))
        if length < 0.2:
            return cq.Workplane("XY").cylinder(1.0, r1)
        bx, by, bz = _basis_from_z(dv)
        if shape == "coil_spring":
            coils = int(part.get("coils", 5))
            ring_h = max(2.2, (length / max(1, coils)) * 0.52)
            sol = None
            for i in range(coils):
                frac = (i + 0.5) / coils
                pt = (p1[0] + dv[0] * frac, p1[1] + dv[1] * frac, p1[2] + dv[2] * frac)
                c = cq.Workplane(cq.Plane(origin=pt, xDir=bx, normal=bz)).cylinder(ring_h, r1)
                sol = c if sol is None else sol.union(c)
            return sol
        if abs(r1 - r2) > 0.2:
            plane = cq.Plane(origin=tuple(p1), xDir=bx, normal=bz)
            try:
                return cq.Workplane(plane).circle(r1).workplane(offset=length).circle(r2).loft(combine=True)
            except Exception:
                pass
        mid = ((p1[0] + p2[0]) / 2.0, (p1[1] + p2[1]) / 2.0, (p1[2] + p2[2]) / 2.0)
        plane = cq.Plane(origin=mid, xDir=bx, normal=bz)
        return cq.Workplane(plane).cylinder(length, (r1 + r2) / 2.0)

    dims = [max(0.5, float(v)) for v in part.get("dims", [40, 40, 20])]
    px, py, pz = [float(v) for v in part.get("pos", [0, 0, 0])]
    rx, ry, rz = [float(v) for v in part.get("rot", [0, 0, 0])]

    if shape == "spline_cable" and "points" in part:
        pts = [tuple(float(v) for v in pt) for pt in part["points"]]
        r = max(1.5, float(part.get("radius_mm", 4.5)))
        try:
            wire = cq.Wire.assembleEdges([cq.Edge.makeSpline([cq.Vector(*p) for p in pts])])
            p0, p1 = pts[0], pts[1]
            bx, by, bz = _basis_from_z((p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]))
            return cq.Workplane(cq.Plane(origin=p0, xDir=bx, normal=bz)).circle(r).sweep(wire, isFrenet=True)
        except Exception:
            # Fallback connected tubular segments
            sol = None
            for i in range(len(pts) - 1):
                seg = build_solid_part(cq, {"shape": "strut_link", "p1": pts[i], "p2": pts[i + 1], "radius_mm": r})
                sol = seg if sol is None else sol.union(seg)
            return sol

    if shape == "flanged_base":
        dx, dy, dz = dims[0], (dims[1] if len(dims) > 1 else dims[0]), (dims[2] if len(dims) > 2 else 36.0)
        try:
            t_p = max(7.0, dz * 0.22)
            # 1. Precision beveled top steel deck with chamfered corners & drilled M10 bolt holes
            deck = (
                cq.Workplane("XY")
                .rect(dx * 0.92, dy * 0.92)
                .extrude(t_p)
                .translate((0, 0, dz / 2.0 - t_p))
                .edges("|Z").chamfer(18.0)
            )
            # 2. Folded side skirts with real open forklift/cable tunnel cutouts on X & Y sides
            skirt = (
                cq.Workplane("XY")
                .rect(dx * 0.90, dy * 0.90)
                .rect(dx * 0.80, dy * 0.80)
                .extrude(dz - t_p)
                .translate((0, 0, -dz / 2.0))
            )
            # Cut forklift slots through side skirts
            slot_x = cq.Workplane("XY").box(dx * 1.1, dy * 0.42, (dz - t_p) * 0.78).translate((0, 0, -dz / 2.0 + (dz - t_p) * 0.39))
            slot_y = cq.Workplane("XY").box(dx * 0.42, dy * 1.1, (dz - t_p) * 0.78).translate((0, 0, -dz / 2.0 + (dz - t_p) * 0.39))
            skirt = skirt.cut(slot_x).cut(slot_y)
            # 3. Four bolted corner mounting ears at floor level
            ears = (
                cq.Workplane("XY")
                .rect(dx * 0.98, dy * 0.98)
                .extrude(t_p * 0.85)
                .translate((0, 0, -dz / 2.0))
                .edges("|Z").chamfer(20.0)
                .cut(cq.Workplane("XY").box(dx * 0.78, dy * 1.1, t_p * 2.0).translate((0, 0, -dz / 2.0)))
                .cut(cq.Workplane("XY").box(dx * 1.1, dy * 0.78, t_p * 2.0).translate((0, 0, -dz / 2.0)))
            )
            solid = deck.union(skirt).union(ears)
            # Drill 8 real M10 mounting bolt holes around perimeter & corners!
            hole_pts = [
                (dx * 0.40, dy * 0.40), (-dx * 0.40, dy * 0.40), (dx * 0.40, -dy * 0.40), (-dx * 0.40, -dy * 0.40),
                (dx * 0.36, 0), (-dx * 0.36, 0), (0, dy * 0.36), (0, -dy * 0.36),
            ]
            for hx, hy in hole_pts:
                solid = solid.cut(cq.Workplane("XY").cylinder(dz * 2.0, 5.5).translate((hx, hy, 0)))
        except Exception:
            solid = cq.Workplane("XY").box(dx, dy, dz)
    elif shape == "suction_cup":
        r = dims[0] / 2.0
        h = dims[1] if len(dims) > 1 else 18.0
        try:
            cup = cq.Workplane("XY").circle(r * 1.05).workplane(offset=h * 0.55).circle(r * 0.48).loft(combine=True).translate((0, 0, -h * 0.5))
            stem = cq.Workplane("XY").cylinder(h * 0.45, r * 0.42).translate((0, 0, h * 0.27))
            solid = cup.union(stem)
        except Exception:
            solid = cq.Workplane("XY").cylinder(h, r)
    elif shape == "propeller":
        diam = dims[0]
        blades = int(part.get("blades", 2))
        r_hub = max(5.0, diam * 0.055)
        h_hub = max(7.0, diam * 0.045)
        solid = cq.Workplane("XY").cylinder(h_hub, r_hub)
        bl_len = diam / 2.0 - r_hub * 0.5
        chord = max(8.0, diam * 0.075)
        for b in range(blades):
            az = 360.0 * b / blades
            blade = (
                cq.Workplane("XY").box(bl_len, chord, 2.4)
                .edges("|Z").fillet(min(chord * 0.35, 4.0))
                .rotate((0, 0, 0), (1, 0, 0), 14.0)
                .translate((r_hub * 0.5 + bl_len / 2.0, 0, 0))
                .rotate((0, 0, 0), (0, 0, 1), az)
            )
            solid = solid.union(blade)
    elif shape == "motor_bell":
        r = dims[0] / 2.0
        h = dims[1] if len(dims) > 1 else 26.0
        solid = (
            cq.Workplane("XY").cylinder(h * 0.25, r * 1.05).translate((0, 0, -h * 0.375))
            .union(cq.Workplane("XY").cylinder(h * 0.65, r).translate((0, 0, h * 0.05)))
            .union(cq.Workplane("XY").cylinder(h * 0.45, r * 0.22).translate((0, 0, h * 0.55)))
        )
    elif shape in ("octagonal_plate", "hex_plate"):
        sides = 8 if shape == "octagonal_plate" else 6
        r = dims[0] / 2.0
        h = dims[1] if len(dims) > 1 else 4.0
        solid = cq.Workplane("XY").polygon(sides, r * 2.0).extrude(h).translate((0, 0, -h / 2.0))
    elif shape == "beveled_hull":
        dx, dy, dz = dims[0], (dims[1] if len(dims) > 1 else dims[0]), (dims[2] if len(dims) > 2 else 60.0)
        try:
            ch = min(dx, dy) * 0.15
            w_bot = cq.Workplane("XY").rect(dx * 0.80, dy * 0.82).extrude(dz * 0.34).translate((0, 0, -dz * 0.5)).edges("|Z").chamfer(ch * 0.8)
            w_mid = cq.Workplane("XY").rect(dx, dy).extrude(dz * 0.38).translate((0, 0, -dz * 0.16)).edges("|Z").chamfer(ch)
            w_top = cq.Workplane("XY").rect(dx * 0.86, dy * 0.88).extrude(dz * 0.28).translate((0, 0, dz * 0.22)).edges("|Z").chamfer(ch)
            solid = w_bot.union(w_mid).union(w_top)
        except Exception:
            solid = cq.Workplane("XY").box(dx, dy, dz)
    elif shape == "treaded_wheel":
        diam, wid = dims[0], (dims[1] if len(dims) > 1 else 52.0)
        lugs = int(part.get("lugs", 16))
        r_core = diam * 0.46
        lug_h = diam * 0.055
        lug_w = (2.0 * math.pi * r_core / lugs) * 0.48
        solid = cq.Workplane("XY").cylinder(wid, r_core)
        for i in range(lugs):
            az = 360.0 * i / lugs
            lug = cq.Workplane("XY").box(lug_h * 1.4, lug_w, wid * 0.94).translate((r_core, 0, 0)).rotate((0, 0, 0), (0, 0, 1), az)
            solid = solid.union(lug)
    elif shape == "finned_heatsink":
        dx, dy, dz = dims[0], (dims[1] if len(dims) > 1 else 60.0), (dims[2] if len(dims) > 2 else 16.0)
        fins = int(part.get("fins", 7))
        solid = cq.Workplane("XY").box(dx, dy, dz * 0.28).translate((0, 0, -dz * 0.36))
        fin_t = max(1.6, (dx / max(1, fins)) * 0.38)
        step = dx / max(1, fins)
        for i in range(fins):
            fx = -dx * 0.5 + step * (i + 0.5)
            solid = solid.union(cq.Workplane("XY").box(fin_t, dy * 0.96, dz * 0.72).translate((fx, 0, dz * 0.14)))
    elif shape in ("cylinder", "wheel"):
        r = dims[0] / 2.0
        h = dims[1] if len(dims) > 1 else 20.0
        solid = cq.Workplane("XY").cylinder(h, r)
        ch = min(r * 0.12, h * 0.12, 2.2)
        if ch >= 0.4:
            try:
                solid = solid.edges().chamfer(ch)
            except Exception:
                pass
    else:
        x, y, z = dims[0], (dims[1] if len(dims) > 1 else dims[0]), (dims[2] if len(dims) > 2 else 20.0)
        solid = cq.Workplane("XY").box(x, y, z)
        r_vert = min(x, y) * (0.20 if style in ("chassis", "head", "torso", "limb", "sensor") else 0.12)
        r_vert = min(r_vert, 8.0)
        if r_vert >= 0.6:
            try:
                solid = solid.edges("|Z").fillet(r_vert)
            except Exception:
                pass
        r_top = min(x, y, z) * 0.07
        if r_top >= 0.5:
            try:
                solid = solid.edges("#Z").chamfer(min(r_top, 2.0))
            except Exception:
                pass

    if rx:
        solid = solid.rotate((0, 0, 0), (1, 0, 0), rx)
    if ry:
        solid = solid.rotate((0, 0, 0), (0, 1, 0), ry)
    if rz:
        solid = solid.rotate((0, 0, 0), (0, 0, 1), rz)
    return solid.translate((px, py, pz))
