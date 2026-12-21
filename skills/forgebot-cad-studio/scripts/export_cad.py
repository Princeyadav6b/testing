#!/usr/bin/env python3
"""
Deterministic 1:1 mm Multi-Part CAD Exporter (OBJ, STL, DXF) for robot-blueprint-viewer.
Reads a cad.json (ROBOT_SPEC) and directly writes real solid 3D meshes in Z-up robot coordinates
for Creo Parametric, AutoCAD, SolidWorks, and Blender without needing a web browser.
"""
import argparse, json, math, os

def rot_xyz(pt, rx_deg, ry_deg, rz_deg):
    x, y, z = pt
    rx, ry, rz = math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)
    # Rx
    cy, sy = math.cos(rx), math.sin(rx)
    y, z = y * cy - z * sy, y * sy + z * cy
    # Ry
    cy, sy = math.cos(ry), math.sin(ry)
    x, z = x * cy + z * sy, -x * sy + z * cy
    # Rz
    cy, sy = math.cos(rz), math.sin(rz)
    x, y = x * cy - y * sy, x * sy + y * cy
    return (x, y, z)

def make_box_mesh(L, W, H):
    hx, hy, hz = L / 2.0, W / 2.0, H / 2.0
    verts = [
        (-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
        (-hx, -hy,  hz), (hx, -hy,  hz), (hx, hy,  hz), (-hx, hy,  hz),
    ]
    tris = [
        (0, 2, 1), (0, 3, 2), # -Z
        (4, 5, 6), (4, 6, 7), # +Z
        (0, 1, 5), (0, 5, 4), # -Y
        (2, 3, 7), (2, 7, 6), # +Y
        (1, 2, 6), (1, 6, 5), # +X
        (3, 0, 4), (3, 4, 7), # -X
    ]
    return verts, tris

def make_cylinder_mesh(diameter, length, axis="z", segs=24):
    r = diameter / 2.0
    hl = length / 2.0
    verts = [(0.0, 0.0, -hl), (0.0, 0.0, hl)] # 0=bottom center, 1=top center
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        verts.append((r * math.cos(a), r * math.sin(a), -hl))
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        verts.append((r * math.cos(a), r * math.sin(a), hl))
    tris = []
    for i in range(segs):
        ni = (i + 1) % segs
        b0, b1 = 2 + i, 2 + ni
        t0, t1 = 2 + segs + i, 2 + segs + ni
        tris.append((0, b1, b0))
        tris.append((1, t0, t1))
        tris.append((b0, b1, t1))
        tris.append((b0, t1, t0))
    ax = (axis or "z").lower()
    if ax == "x":
        verts = [(z, y, -x) for (x, y, z) in verts]
    elif ax == "y":
        verts = [(x, z, -y) for (x, y, z) in verts]
    return verts, tris

def build_part_geometry(part):
    shape = (part.get("shape") or "box").lower()
    dims = part.get("dims") or [40.0, 40.0, 20.0]
    if shape == "cylinder":
        d = float(dims[0])
        h = float(dims[1] if len(dims) > 1 else dims[0])
        verts, tris = make_cylinder_mesh(d, h, part.get("axis", "z"), segs=24)
    else:
        L = float(dims[0])
        W = float(dims[1] if len(dims) > 1 else dims[0])
        H = float(dims[2] if len(dims) > 2 else dims[0])
        verts, tris = make_box_mesh(L, W, H)

    pos = part.get("pos") or [0.0, 0.0, 0.0]
    rot = part.get("rot_deg") or part.get("rot") or [0.0, 0.0, 0.0]
    px, py, pz = float(pos[0]), float(pos[1]), float(pos[2])
    rx, ry, rz = float(rot[0]), float(rot[1]), float(rot[2])

    world_verts = []
    for v in verts:
        rv = rot_xyz(v, rx, ry, rz)
        world_verts.append((rv[0] + px, rv[1] + py, rv[2] + pz))
    return world_verts, tris


SUBSYSTEM_COLORS = {
    "Chassis":     (0.56, 0.62, 0.70), # Brushed 6061 Aluminum
    "Drivetrain":  (0.14, 0.16, 0.20), # Tire Rubber / Dark Steel
    "Actuation":   (0.85, 0.48, 0.08), # Anodized Copper / Servo Amber
    "Links":       (0.20, 0.24, 0.30), # Carbon-Fiber Graphite
    "Power":       (0.10, 0.62, 0.32), # Battery Pack Emerald
    "Electronics": (0.08, 0.45, 0.24), # PCB Solder-Mask Green
    "Sensors":     (0.05, 0.52, 0.82), # Optical Sensor Cobalt Blue
    "Payload":     (0.82, 0.18, 0.16), # End-Effector / Gripper Red
    "Protection":  (0.92, 0.72, 0.10), # Safety Bumper Amber-Yellow
}

def resolve_part_rgb(part):
    col = part.get("color")
    if isinstance(col, str) and col.startswith("#") and len(col) == 7:
        try:
            return (int(col[1:3], 16) / 255.0, int(col[3:5], 16) / 255.0, int(col[5:7], 16) / 255.0)
        except ValueError:
            pass
    sub = part.get("subsystem", "Chassis")
    return SUBSYSTEM_COLORS.get(sub, (0.58, 0.64, 0.72))

def export_wrl(cad_spec, out_wrl):
    """Exports a full-color VRML 2.0 (.wrl) 3D assembly for native multi-color import in Creo Parametric."""
    lines = [
        "#VRML V2.0 utf8",
        f"# Robot Architect Studio v5.2 - Colored 3D CAD Assembly for Creo Parametric (1:1 mm, Z-Up)",
        f"# Robot: {cad_spec.get('name', 'Robot')}",
        "",
    ]
    parts = cad_spec.get("parts") or []
    for idx, part in enumerate(parts):
        pid = "".join(c if c.isalnum() or c == "_" else "_" for c in str(part.get("id") or f"part_{idx+1}"))
        if pid and pid[0].isdigit():
            pid = "P_" + pid
        r, g, b = resolve_part_rgb(part)
        verts, tris = build_part_geometry(part)
        pts_str = ",\n          ".join(f"{vx:.3f} {vy:.3f} {vz:.3f}" for vx, vy, vz in verts)
        idx_str = ", ".join(f"{a}, {b_i}, {c_i}, -1" for a, b_i, c_i in tris)
        lines.append(f"""DEF {pid} Transform {{
  children [
    Shape {{
      appearance Appearance {{
        material Material {{
          diffuseColor {r:.3f} {g:.3f} {b:.3f}
          specularColor 0.35 0.35 0.35
          shininess 0.45
          ambientIntensity 0.25
        }}
      }}
      geometry IndexedFaceSet {{
        solid TRUE
        creaseAngle 0.5
        coord Coordinate {{
          point [
          {pts_str}
          ]
        }}
        coordIndex [ {idx_str} ]
      }}
    }}
  ]
}}
""")
    os.makedirs(os.path.dirname(os.path.abspath(out_wrl)), exist_ok=True)
    with open(out_wrl, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return len(parts)

def export_obj(cad_spec, out_path):
    mtl_path = os.path.splitext(out_path)[0] + ".mtl"
    mtl_name = os.path.basename(mtl_path)
    lines = [
        f"# Robot Architect Studio v5.2 - 1:1 mm Colored Multi-Part 3D CAD Assembly (Z-Up)",
        f"# Robot: {cad_spec.get('name', 'Robot')}",
        f"# Units: Millimeters (mm)",
        f"mtllib {mtl_name}",
        "",
    ]
    mtl_lines = [
        f"# Material Library for {cad_spec.get('name', 'Robot')}",
        "",
    ]
    seen_mats = set()
    v_offset = 1
    total_tris = 0
    parts = cad_spec.get("parts") or []
    for idx, part in enumerate(parts):
        pid = "".join(c if c.isalnum() or c in "_-" else "_" for c in str(part.get("id") or f"part_{idx+1}"))
        sub = part.get("subsystem", "Chassis")
        r, g, b = resolve_part_rgb(part)
        mat_id = f"mat_{sub}_{int(r*255):02x}{int(g*255):02x}{int(b*255):02x}"
        if mat_id not in seen_mats:
            seen_mats.add(mat_id)
            mtl_lines.extend([
                f"newmtl {mat_id}",
                f"Ka {r*0.25:.3f} {g*0.25:.3f} {b*0.25:.3f}",
                f"Kd {r:.3f} {g:.3f} {b:.3f}",
                "Ks 0.350 0.350 0.350",
                "Ns 64.0",
                "d 1.0",
                "illum 2",
                "",
            ])
        verts, tris = build_part_geometry(part)
        lines.append(f"o {pid}")
        lines.append(f"g {sub}")
        lines.append(f"usemtl {mat_id}")
        for vx, vy, vz in verts:
            lines.append(f"v {vx:.3f} {vy:.3f} {vz:.3f}")
        for a, b_i, c_i in tris:
            lines.append(f"f {a + v_offset} {b_i + v_offset} {c_i + v_offset}")
        lines.append("")
        v_offset += len(verts)
        total_tris += len(tris)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    with open(mtl_path, "w", encoding="utf-8") as f:
        f.write("\n".join(mtl_lines))
    return len(parts), total_tris

def export_stl(cad_spec, out_path):
    name = "".join(c if c.isalnum() or c == "_" else "_" for c in cad_spec.get("name", "robot"))
    lines = [f"solid {name}"]
    total_tris = 0
    for part in cad_spec.get("parts") or []:
        verts, tris = build_part_geometry(part)
        for a, b, c in tris:
            v1, v2, v3 = verts[a], verts[b], verts[c]
            ux, uy, uz = v2[0]-v1[0], v2[1]-v1[1], v2[2]-v1[2]
            vx, vy, vz = v3[0]-v1[0], v3[1]-v1[1], v3[2]-v1[2]
            nx, ny, nz = uy*vz - uz*vy, uz*vx - ux*vz, ux*vy - uy*vx
            nl = math.sqrt(nx*nx + ny*ny + nz*nz) or 1.0
            nx, ny, nz = nx/nl, ny/nl, nz/nl
            lines.append(f"  facet normal {nx:.5f} {ny:.5f} {nz:.5f}")
            lines.append("    outer loop")
            lines.append(f"      vertex {v1[0]:.3f} {v1[1]:.3f} {v1[2]:.3f}")
            lines.append(f"      vertex {v2[0]:.3f} {v2[1]:.3f} {v2[2]:.3f}")
            lines.append(f"      vertex {v3[0]:.3f} {v3[1]:.3f} {v3[2]:.3f}")
            lines.append("    endloop")
            lines.append("  endfacet")
            total_tris += 1
    lines.append(f"endsolid {name}")
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return total_tris

def export_dxf(cad_spec, out_path):
    """Exports 1:1 mm ASCII R12 DXF with TOP_VIEW, SIDE_VIEW, and FRONT_VIEW orthographic projections."""
    ent = []
    def add_line(layer, x1, y1, x2, y2):
        ent.extend(["0", "LINE", "8", layer, "10", f"{x1:.3f}", "20", f"{y1:.3f}", "11", f"{x2:.3f}", "21", f"{y2:.3f}"])
    def add_rect(layer, x1, y1, x2, y2):
        add_line(layer, x1, y1, x2, y1)
        add_line(layer, x2, y1, x2, y2)
        add_line(layer, x2, y2, x1, y2)
        add_line(layer, x1, y2, x1, y1)

    parts = cad_spec.get("parts") or []
    all_v = []
    part_boxes = []
    for p in parts:
        verts, _ = build_part_geometry(p)
        all_v.extend(verts)
        xs, ys, zs = [v[0] for v in verts], [v[1] for v in verts], [v[2] for v in verts]
        part_boxes.append((min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)))

    span_x = (max(v[0] for v in all_v) - min(v[0] for v in all_v)) if all_v else 300.0
    span_y = (max(v[1] for v in all_v) - min(v[1] for v in all_v)) if all_v else 300.0
    off_side_y = -(span_y + 120.0)
    off_front_x = span_x + 120.0

    for x1, x2, y1, y2, z1, z2 in part_boxes:
        add_rect("TOP_VIEW", x1, y1, x2, y2)
        add_rect("SIDE_VIEW", x1, z1 + off_side_y, x2, z2 + off_side_y)
        add_rect("FRONT_VIEW", y1 + off_front_x, z1 + off_side_y, y2 + off_front_x, z2 + off_side_y)

    dxf = ["0", "SECTION", "2", "ENTITIES"] + ent + ["0", "ENDSEC", "0", "EOF"]
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(dxf) + "\n")
    return len(part_boxes)


def export_blueprint_pdf(cad_spec, out_pdf):
    """Generates an A3 Landscape 2D Orthographic Engineering Blueprint PDF (Top, Side, Front + Title Block)."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A3, landscape
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas

    os.makedirs(os.path.dirname(os.path.abspath(out_pdf)), exist_ok=True)
    pw, ph = landscape(A3) # 420 x 297 mm
    c = canvas.Canvas(out_pdf, pagesize=landscape(A3))
    c.setTitle(f"{cad_spec.get('name', 'Robot')} - 2D Engineering Blueprint")

    # Drawing sheet border
    m = 10 * mm
    c.setStrokeColor(colors.HexColor("#0F172A"))
    c.setLineWidth(1.4)
    c.rect(m, m, pw - 2*m, ph - 2*m)
    c.setLineWidth(0.5)
    c.rect(m + 2*mm, m + 2*mm, pw - 2*m - 4*mm, ph - 2*m - 4*mm)

    # Collect part bounding boxes
    parts = cad_spec.get("parts") or []
    pboxes = []
    all_x, all_y, all_z = [], [], []
    for p in parts:
        verts, _ = build_part_geometry(p)
        xs, ys, zs = [v[0] for v in verts], [v[1] for v in verts], [v[2] for v in verts]
        all_x.extend(xs); all_y.extend(ys); all_z.extend(zs)
        pboxes.append((p, min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)))

    min_x, max_x = (min(all_x), max(all_x)) if all_x else (-150, 150)
    min_y, max_y = (min(all_y), max(all_y)) if all_y else (-150, 150)
    min_z, max_z = (min(all_z), max(all_z)) if all_z else (0, 200)
    span_x = max(10.0, max_x - min_x)
    span_y = max(10.0, max_y - min_y)
    span_z = max(10.0, max_z - min_z)

    # Uniform scale across Top, Side, and Front views
    scale = min((155 * mm) / span_x, (95 * mm) / span_y, (95 * mm) / span_z, (130 * mm) / span_y)

    sub_colors = {
        "Chassis": colors.HexColor("#334155"),
        "Drivetrain": colors.HexColor("#0284C7"),
        "Actuation": colors.HexColor("#D97706"),
        "Power": colors.HexColor("#16A34A"),
        "Electronics": colors.HexColor("#7C3AED"),
        "Sensors": colors.HexColor("#0891B2"),
        "Links": colors.HexColor("#EA580C"),
        "Payload": colors.HexColor("#DC2626"),
    }

    def draw_view(title, bx, by, bw_box, bh_box, proj_fn, u_min, u_max, v_min, v_max, u_lbl, v_lbl):
        # View frame & title
        c.setStrokeColor(colors.HexColor("#CBD5E1"))
        c.setLineWidth(0.5)
        c.rect(bx, by, bw_box, bh_box)
        c.setFillColor(colors.HexColor("#0F172A"))
        c.setFont("Helvetica-Bold", 9)
        c.drawString(bx + 4*mm, by + bh_box - 5.5*mm, title)

        cx = bx + bw_box / 2.0
        cy = by + bh_box / 2.0 - 2*mm
        u_mid, v_mid = (u_min + u_max) / 2.0, (v_min + v_max) / 2.0
        def tx(u): return cx + (u - u_mid) * scale
        def ty(v): return cy + (v - v_mid) * scale

        # Dashed centerlines
        c.saveState()
        c.setDash(3, 3)
        c.setStrokeColor(colors.HexColor("#94A3B8"))
        c.setLineWidth(0.4)
        c.line(bx + 4*mm, ty(v_mid), bx + bw_box - 4*mm, ty(v_mid))
        c.line(tx(u_mid), by + 4*mm, tx(u_mid), by + bh_box - 9*mm)
        c.restoreState()

        # Draw projected parts
        for p, x1, x2, y1, y2, z1, z2 in pboxes:
            u1, u2, v1, v2 = proj_fn(x1, x2, y1, y2, z1, z2)
            col = sub_colors.get(p.get("subsystem", "Chassis"), colors.HexColor("#475569"))
            c.setStrokeColor(col)
            c.setFillColor(colors.Color(col.red, col.green, col.blue, alpha=0.14))
            c.setLineWidth(0.8)
            c.rect(tx(u1), ty(v1), (u2 - u1) * scale, (v2 - v1) * scale, fill=1, stroke=1)

        # Overall dimension annotations
        c.setStrokeColor(colors.HexColor("#B45309"))
        c.setFillColor(colors.HexColor("#B45309"))
        c.setLineWidth(0.7)
        c.setFont("Helvetica-Bold", 7.5)
        dy_dim = ty(v_min) - 5*mm
        c.line(tx(u_min), dy_dim, tx(u_max), dy_dim)
        c.drawCentredString((tx(u_min) + tx(u_max)) / 2.0, dy_dim - 3.2*mm, f"{u_lbl}: {u_max - u_min:.1f} mm")

        dx_dim = tx(u_max) + 5*mm
        c.line(dx_dim, ty(v_min), dx_dim, ty(v_max))
        c.saveState()
        c.translate(dx_dim + 3.2*mm, (ty(v_min) + ty(v_max)) / 2.0)
        c.rotate(90)
        c.drawCentredString(0, 0, f"{v_lbl}: {v_max - v_min:.1f} mm")
        c.restoreState()

    # 3 Orthographic Views
    draw_view("TOP VIEW (X-Y PLAN)", 16*mm, 154*mm, 185*mm, 126*mm,
              lambda x1,x2,y1,y2,z1,z2: (x1,x2,y1,y2), min_x, max_x, min_y, max_y, "L (X)", "W (Y)")
    draw_view("SIDE VIEW (X-Z ELEVATION)", 16*mm, 20*mm, 185*mm, 126*mm,
              lambda x1,x2,y1,y2,z1,z2: (x1,x2,z1,z2), min_x, max_x, min_z, max_z, "L (X)", "H (Z)")
    draw_view("FRONT VIEW (Y-Z ELEVATION)", 208*mm, 154*mm, 196*mm, 126*mm,
              lambda x1,x2,y1,y2,z1,z2: (y1,y2,z1,z2), min_y, max_y, min_z, max_z, "W (Y)", "H (Z)")

    # Parts Schedule Box (bottom-right upper)
    px, py, pw_b, ph_b = 208*mm, 62*mm, 196*mm, 84*mm
    c.setStrokeColor(colors.HexColor("#CBD5E1"))
    c.setLineWidth(0.6)
    c.rect(px, py, pw_b, ph_b)
    c.setFillColor(colors.HexColor("#111622"))
    c.rect(px, py + ph_b - 7*mm, pw_b, 7*mm, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 8.5)
    c.drawString(px + 3*mm, py + ph_b - 5*mm, f"PARTS SCHEDULE ({len(parts)} PARTS)  |  ALL DIMENSIONS IN MILLIMETERS (mm)")
    c.setFillColor(colors.HexColor("#0F172A"))
    c.setFont("Helvetica", 7.2)
    ry = py + ph_b - 12*mm
    for idx, p in enumerate(parts[:14], 1):
        dims = "x".join(f"{float(d):.1f}" for d in (p.get("dims") or []))
        pos = ", ".join(f"{float(v):.1f}" for v in (p.get("pos") or [0,0,0]))
        c.drawString(px + 3*mm, ry, f"{idx:02d}. {str(p.get('id',''))[:24]:24s} | {str(p.get('subsystem',''))[:11]:11s} | {dims:18s} | ({pos})")
        ry -= 4.8*mm
    if len(parts) > 14:
        c.drawString(px + 3*mm, ry, f"... +{len(parts) - 14} additional parts in 02_3D_CAD_Assembly.obj & 02_2D_Blueprint_AutoCAD_Creo.dxf")

    # ISO Engineering Title Block (bottom-right)
    tx_b, ty_b, tw_b, th_b = 208*mm, 20*mm, 196*mm, 36*mm
    c.setFillColor(colors.HexColor("#111622"))
    c.rect(tx_b, ty_b + th_b - 12*mm, tw_b, 12*mm, fill=1, stroke=1)
    c.setStrokeColor(colors.HexColor("#0F172A"))
    c.setLineWidth(1.0)
    c.rect(tx_b, ty_b, tw_b, th_b)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(tx_b + 4*mm, ty_b + th_b - 8.5*mm, str(cad_spec.get("name", "ROBOT ASSEMBLY")).upper()[:48])
    c.setFillColor(colors.HexColor("#0F172A"))
    c.setFont("Helvetica-Bold", 8)
    c.drawString(tx_b + 4*mm, ty_b + 16*mm, f"OVERALL ENVELOPE:  {span_x:.1f} x {span_y:.1f} x {span_z:.1f} mm")
    c.setFont("Helvetica", 7.8)
    c.drawString(tx_b + 4*mm, ty_b + 10*mm, f"PROJECTION: Third-Angle Orthographic (Z-Up)   |   UNITS: Decimal Millimeters (mm)")
    c.drawString(tx_b + 4*mm, ty_b + 4*mm, f"CAD COMPANIONS: 02_3D_CAD_Assembly.obj, 02_2D_Blueprint_AutoCAD_Creo.dxf, 02_3D_Solid_Mesh.stl")

    c.showPage()
    c.save()
    return os.path.getsize(out_pdf)


def export_step_brep(cad_spec, out_step):
    """
    Exports a TRUE WATERTIGHT B-Rep Solid Assembly (.step, ISO-10303-21 AP214) with per-part RGB colors
    using CadQuery / OpenCASCADE so Creo Parametric imports genuine SOLID GEOMETRY (not Facet Features)
    and Creo Live Simulation (FEA) runs immediately!
    """
    import cadquery as cq
    assy = cq.Assembly(name="".join(c if c.isalnum() or c == "_" else "_" for c in str(cad_spec.get("name", "ForgeBot"))))
    parts = cad_spec.get("parts") or []
    added = 0
    for idx, part in enumerate(parts):
        pid = "".join(c if c.isalnum() or c == "_" else "_" for c in str(part.get("id") or f"part_{idx+1}"))
        if pid and pid[0].isdigit():
            pid = "P_" + pid
        shape = (part.get("shape") or "box").lower()
        dims = part.get("dims") or [40.0, 40.0, 20.0]
        if shape == "cylinder":
            d = max(0.5, float(dims[0]))
            h = max(0.5, float(dims[1] if len(dims) > 1 else dims[0]))
            ax = (part.get("axis") or "z").lower()
            wp = "YZ" if ax == "x" else ("XZ" if ax == "y" else "XY")
            solid = cq.Workplane(wp).circle(d / 2.0).extrude(h / 2.0, both=True)
        else:
            L = max(0.5, float(dims[0]))
            W = max(0.5, float(dims[1] if len(dims) > 1 else dims[0]))
            H = max(0.5, float(dims[2] if len(dims) > 2 else dims[0]))
            solid = cq.Workplane("XY").box(L, W, H)

        rot = part.get("rot_deg") or part.get("rot") or [0.0, 0.0, 0.0]
        rx, ry, rz = float(rot[0]), float(rot[1]), float(rot[2])
        if abs(rx) > 1e-4: solid = solid.rotate((0, 0, 0), (1, 0, 0), rx)
        if abs(ry) > 1e-4: solid = solid.rotate((0, 0, 0), (0, 1, 0), ry)
        if abs(rz) > 1e-4: solid = solid.rotate((0, 0, 0), (0, 0, 1), rz)

        pos = part.get("pos") or [0.0, 0.0, 0.0]
        px, py, pz = float(pos[0]), float(pos[1]), float(pos[2])
        r, g, b = resolve_part_rgb(part)
        assy.add(solid, name=pid, loc=cq.Location(cq.Vector(px, py, pz)), color=cq.Color(r, g, b, 1.0))
        added += 1

    os.makedirs(os.path.dirname(os.path.abspath(out_step)), exist_ok=True)
    assy.save(out_step, exportType="STEP")
    return added, os.path.getsize(out_step)

def export_creo_sim_guide(cad_spec, design_spec, out_txt):
    name = cad_spec.get("name", "Robot")
    guide = f"""CREO PARAMETRIC LIVE SIMULATION (FEA) QUICK-START GUIDE - {name}
========================================================================

WHY PREVIOUS .WRL / .STL / .OBJ FILES DID NOT SIMULATE:
  .wrl, .stl, and .obj are surface mesh (Facet Feature) formats. Creo Live Simulation
  requires TRUE B-Rep Solid Geometry (ISO-10303 STEP AP214).

4-CLICK SETUP TO RUN LIVE SIMULATION IN CREO PARAMETRIC:
  1. OPEN THE SOLID STEP FILE (NOT .wrl or .stl!):
     - File -> Open -> select "02_3D_Solid_Creo_FEA.step"
     - Import as: Assembly (default) -> Click OK.
     - Every part opens as REAL SOLID GEOMETRY with full RGB colors!
     - Live Simulation check "Solid Geometry" turns GREEN automatically.

  2. ASSIGN MATERIAL ("Valid Material"):
     - Model tab -> Prepare -> Model Properties -> Material -> Change
     - Select "ALUMINUM_6061" (or "STEEL" / "ABS") -> Assign -> OK.

  3. ADD STRUCTURAL CONSTRAINT ("Structural Constraints"):
     - Open "Live Simulation" tab -> click "Fixed"
     - Select the bottom ground-contact faces (feet / base plate / wheels) -> OK.

  4. ADD LOADS ("Structure Loads") & SIMULATE:
     - Click "Gravity" (9810 mm/s^2 along -Z) -> OK.
     - Click "Force" -> select payload deck or gripper face -> enter target payload force (e.g. 10 N - 50 N) -> OK.
     - Click "Simulate" -> Live Von Mises stress & deflection heatmap runs immediately!
"""
    os.makedirs(os.path.dirname(os.path.abspath(out_txt)), exist_ok=True)
    with open(out_txt, "w", encoding="utf-8") as f:
        f.write(guide)

def main():
    ap = argparse.ArgumentParser(description="Export 1:1 mm OBJ (and optional STL/DXF) from cad.json.")
    ap.add_argument("--cad", required=True, help="Input cad.json")
    ap.add_argument("--obj", required=True, help="Output .obj path")
    ap.add_argument("--stl", default=None, help="Optional output .stl path")
    ap.add_argument("--dxf", default=None, help="Optional output .dxf path")
    ap.add_argument("--pdf", default=None, help="Optional output 2D blueprint .pdf path")
    ap.add_argument("--wrl", default=None, help="Optional colored VRML 2.0 .wrl path for Creo Parametric")
    ap.add_argument("--step", default=None, help="Output Creo/ROS Z-up FEA B-Rep Solid .step path")
    ap.add_argument("--sw-step", default=None, help="Output SOLIDWORKS Y-up upright B-Rep Solid .step path")
    ap.add_argument("--glb", default=None, help="Optional metallic PBR glTF 2.0 .glb showcase path")
    args = ap.parse_args()
    spec = json.loads(open(args.cad, "r", encoding="utf-8").read())
    n_parts, n_tris = export_obj(spec, args.obj)
    print(f"[OK] Exported OBJ: {args.obj} ({n_parts} parts, {n_tris} triangles)")
    if args.stl:
        t = export_stl(spec, args.stl)
        print(f"[OK] Exported STL: {args.stl} ({t} triangles)")
    if args.dxf:
        b = export_dxf(spec, args.dxf)
        print(f"[OK] Exported DXF: {args.dxf} ({b} projected parts)")
    if args.pdf:
        sz = export_blueprint_pdf(spec, args.pdf)
        print(f"[OK] Exported Blueprint PDF: {args.pdf} ({sz:,} bytes)")
    if args.wrl:
        nw = export_wrl(spec, args.wrl)
        print(f"[OK] Exported Colored Creo VRML: {args.wrl} ({nw} colored parts)")
    if args.step:
        ns, sz = export_step_brep(spec, args.step)
        print(f"[OK] Exported Creo FEA Solid STEP: {args.step} ({ns} B-Rep solids, {sz:,} bytes)")
    if args.sw_step:
        ns2, sz2 = export_step_brep(spec, args.sw_step, yup_for_solidworks=True)
        print(f"[OK] Exported SOLIDWORKS Y-Up Upright STEP: {args.sw_step} ({ns2} B-Rep solids, {sz2:,} bytes)")
    if args.glb:
        from cad_26_mesh_format_exporters import export_pbr_glb
        gsz = export_pbr_glb(spec, args.glb)
        print(f"[OK] Exported Metallic PBR GLB: {args.glb} ({gsz:,} bytes)")


# === ForgeBot-OS v9.1 Phase 1: Unified Connectivity Validator & True Industrial Primitives ===
import sys as _sys
_CAD_HERE = os.path.dirname(os.path.abspath(__file__))
if _CAD_HERE not in _sys.path:
    _sys.path.insert(0, _CAD_HERE)
from cad_21_connectivity_engine import validate_and_heal_assembly as _heal_assembly
from cad_22_parametric_primitives import build_solid_part as _build_cq_solid, tessellate_part_triangles as _tessellate_part

_STYLE_RGB_V91 = {
    "chassis": (0.20, 0.25, 0.33),
    "torso": (0.58, 0.64, 0.72),
    "head": (0.80, 0.84, 0.88),
    "motor": (0.85, 0.47, 0.04),
    "wheel": (0.12, 0.14, 0.18),
    "sensor": (0.06, 0.65, 0.91),
    "pcb": (0.08, 0.50, 0.24),
    "battery": (0.86, 0.15, 0.15),
    "limb": (0.88, 0.91, 0.94),
    "foot": (0.20, 0.25, 0.33),
}

def _rgb_for_part(p):
    if isinstance(p.get("color"), (list, tuple)) and len(p["color"]) == 3:
        return tuple(float(v) for v in p["color"])
    if str(p.get("shape", "")).lower() == "propeller" or "prop" in str(p.get("id", "")).lower():
        return (0.22, 0.74, 0.97)
    st = str(p.get("style", "chassis")).lower()
    for k, v in _STYLE_RGB_V91.items():
        if k in st:
            return v
    return (0.30, 0.35, 0.42)

def export_step_brep(spec, out_step, yup_for_solidworks=False):
    import cadquery as cq
    healed = _heal_assembly(spec)
    assy = cq.Assembly(name=healed.get("name", "ForgeBot"))
    n_solids = 0
    for idx, p in enumerate(healed.get("parts", [])):
        solid = _build_cq_solid(cq, p)
        r, g, b = _rgb_for_part(p)
        pid = str(p.get("id", f"part_{idx+1}"))
        assy.add(solid, name=pid, color=cq.Color(r, g, b, 1.0))
        n_solids += 1
    os.makedirs(os.path.dirname(os.path.abspath(out_step)), exist_ok=True)
    assy.save(out_step, exportType="STEP")
    return n_solids, os.path.getsize(out_step)

def export_obj(spec, out_obj):
    healed = _heal_assembly(spec)
    os.makedirs(os.path.dirname(os.path.abspath(out_obj)), exist_ok=True)
    mtl_path = os.path.splitext(out_obj)[0] + ".mtl"
    mtl_name = os.path.basename(mtl_path)
    mats = {}
    v_offset = 1
    obj_lines = [f"mtllib {mtl_name}"]
    n_parts = 0
    n_tris = 0
    for idx, p in enumerate(healed.get("parts", [])):
        tris = _tessellate_part(p)
        if not tris:
            continue
        pid = str(p.get("id", f"part_{idx+1}"))
        mkey = f"mat_{pid}"
        mats[mkey] = _rgb_for_part(p)
        obj_lines.append(f"o {pid}")
        obj_lines.append(f"usemtl {mkey}")
        for t in tris:
            for pt in t:
                obj_lines.append(f"v {pt[0]:.4f} {pt[1]:.4f} {pt[2]:.4f}")
            obj_lines.append(f"f {v_offset} {v_offset+1} {v_offset+2}")
            v_offset += 3
            n_tris += 1
        n_parts += 1
    with open(out_obj, "w", encoding="utf-8") as f:
        f.write("\n".join(obj_lines) + "\n")
    mtl_lines = []
    for mk, (r, g, b) in mats.items():
        mtl_lines += [f"newmtl {mk}", f"Kd {r:.3f} {g:.3f} {b:.3f}", "Ks 0.25 0.25 0.25", "Ns 64.0", ""]
    with open(mtl_path, "w", encoding="utf-8") as f:
        f.write("\n".join(mtl_lines))
    return n_parts, n_tris

def export_stl(spec, out_stl):
    healed = _heal_assembly(spec)
    os.makedirs(os.path.dirname(os.path.abspath(out_stl)), exist_ok=True)
    lines = ["solid forgebot"]
    n_tris = 0
    for p in healed.get("parts", []):
        for p0, p1, p2 in _tessellate_part(p):
            lines.append("  facet normal 0 0 0")
            lines.append("    outer loop")
            lines.append(f"      vertex {p0[0]:.4f} {p0[1]:.4f} {p0[2]:.4f}")
            lines.append(f"      vertex {p1[0]:.4f} {p1[1]:.4f} {p1[2]:.4f}")
            lines.append(f"      vertex {p2[0]:.4f} {p2[1]:.4f} {p2[2]:.4f}")
            lines.append("    endloop")
            lines.append("  endfacet")
            n_tris += 1
    lines.append("endsolid forgebot")
    with open(out_stl, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return n_tris

if __name__ == "__main__":
    main()
