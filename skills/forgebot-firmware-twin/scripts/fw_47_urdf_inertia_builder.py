"""Stage 4.7 (v10.0.0): SI-Meter ROS 2 URDF Geometry & Inertia Tensor Builder."""
import math

STYLE_RGBA = {
    "chassis": "0.18 0.22 0.28 1.0",
    "wheel": "0.10 0.10 0.12 1.0",
    "motor": "0.75 0.45 0.12 1.0",
    "sensor": "0.10 0.52 0.85 1.0",
    "pcb": "0.08 0.35 0.18 1.0",
    "battery": "0.80 0.18 0.18 1.0",
}

CYL_SHAPES = {
    "cylinder", "treaded_wheel", "coil_spring", "tapered_tube",
    "accent_ring", "motor_bell", "suction_cup", "propeller",
}


def _safe_dims3(dims_mm):
    vals = [max(1.0, float(d)) for d in (dims_mm or [40.0, 40.0, 40.0])]
    if len(vals) == 1:
        return vals[0], vals[0], vals[0]
    if len(vals) == 2:
        return vals[0], vals[0], vals[1]
    return vals[0], vals[1], vals[2]


def calc_inertia(shape, dims_mm, mass):
    m = max(0.01, float(mass))
    if shape in CYL_SHAPES:
        d0 = max(1.0, float(dims_mm[0])) if dims_mm else 40.0
        h0 = max(1.0, float(dims_mm[-1])) if len(dims_mm) >= 2 else d0
        r = (d0 / 2.0) / 1000.0
        h = h0 / 1000.0
        ixx = m * (3.0 * r * r + h * h) / 12.0
        izz = 0.5 * m * r * r
        return ixx, ixx, izz
    x, y, z = [v / 1000.0 for v in _safe_dims3(dims_mm)]
    ixx = m * (y * y + z * z) / 12.0
    iyy = m * (x * x + z * z) / 12.0
    izz = m * (x * x + y * y) / 12.0
    return ixx, iyy, izz


def build_urdf_links(robot_spec):
    rname = "".join(c if c.isalnum() else "_" for c in robot_spec.get("name", "robot").lower()).strip("_") or "forgebot"
    lines = ['<?xml version="1.0"?>', f'<robot name="{rname}">', '  <link name="base_link"/>']
    for idx, p in enumerate(robot_spec.get("parts", [])):
        raw_id = str(p.get("id", f"part_{idx}")).lower()
        pid = "".join(c if c.isalnum() else "_" for c in raw_id).strip("_") or f"part_{idx}"
        px, py, pz = [float(v) / 1000.0 for v in p.get("pos", [0, 0, 0])]
        rx, ry, rz = [math.radians(float(v)) for v in p.get("rot", [0, 0, 0])]
        shape = str(p.get("shape", "box")).lower()
        dims = p.get("dims", [50, 50, 50])
        mass = max(0.01, float(p.get("mass_kg", 0.1)))
        style = str(p.get("style", "chassis")).lower()
        rgba = STYLE_RGBA.get(style, "0.45 0.50 0.58 1.0")
        ixx, iyy, izz = calc_inertia(shape, dims, mass)
        if shape in CYL_SHAPES:
            d0 = max(1.0, float(dims[0])) if dims else 40.0
            h0 = max(1.0, float(dims[-1])) if len(dims) >= 2 else d0
            geom = f'<cylinder radius="{d0/2000.0:.4f}" length="{h0/1000.0:.4f}"/>'
        else:
            dx, dy, dz = _safe_dims3(dims)
            geom = f'<box size="{dx/1000.0:.4f} {dy/1000.0:.4f} {dz/1000.0:.4f}"/>'
        jtype = "continuous" if style == "wheel" else "fixed"
        lines.append(f'  <link name="{pid}">')
        lines.append(f'    <inertial><mass value="{mass:.3f}"/><inertia ixx="{ixx:.6f}" ixy="0" ixz="0" iyy="{iyy:.6f}" iyz="0" izz="{izz:.6f}"/></inertial>')
        lines.append(f'    <visual><geometry>{geom}</geometry><material name="mat_{pid}"><color rgba="{rgba}"/></material></visual>')
        lines.append(f'    <collision><geometry>{geom}</geometry></collision>')
        lines.append('  </link>')
        lines.append(f'  <joint name="joint_{pid}" type="{jtype}">')
        lines.append(f'    <parent link="base_link"/><child link="{pid}"/>')
        lines.append(f'    <origin xyz="{px:.4f} {py:.4f} {pz:.4f}" rpy="{rx:.4f} {ry:.4f} {rz:.4f}"/>')
        if jtype == "continuous":
            lines.append('    <axis xyz="0 0 1"/>')
        lines.append('  </joint>')
    return rname, lines
