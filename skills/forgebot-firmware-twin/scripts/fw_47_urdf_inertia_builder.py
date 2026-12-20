"""Stage 4.7: SI-Meter ROS 2 URDF Geometry & Inertia Tensor Builder."""
import math

STYLE_RGBA = {
    "chassis": "0.18 0.22 0.28 1.0",
    "wheel": "0.10 0.10 0.12 1.0",
    "motor": "0.75 0.45 0.12 1.0",
    "sensor": "0.10 0.52 0.85 1.0",
    "pcb": "0.08 0.35 0.18 1.0",
    "battery": "0.80 0.18 0.18 1.0",
}

def calc_inertia(shape, dims_mm, mass):
    m = max(0.01, float(mass))
    if shape == "cylinder":
        r = (dims_mm[0] / 2.0) / 1000.0
        h = dims_mm[1] / 1000.0
        ixx = m * (3 * r * r + h * h) / 12.0
        izz = 0.5 * m * r * r
        return ixx, ixx, izz
    x, y, z = [d / 1000.0 for d in dims_mm[:3]]
    ixx = m * (y * y + z * z) / 12.0
    iyy = m * (x * x + z * z) / 12.0
    izz = m * (x * x + y * y) / 12.0
    return ixx, iyy, izz

def build_urdf_links(robot_spec):
    rname = "".join(c if c.isalnum() else "_" for c in robot_spec.get("name", "robot").lower()).strip("_") or "forgebot"
    lines = ['<?xml version="1.0"?>', f'<robot name="{rname}">', '  <link name="base_link"/>']
    for p in robot_spec.get("parts", []):
        pid = "".join(c if c.isalnum() else "_" for c in str(p.get("id", "part")).lower())
        px, py, pz = [v / 1000.0 for v in p.get("pos", [0, 0, 0])]
        rx, ry, rz = [math.radians(v) for v in p.get("rot", [0, 0, 0])]
        shape = p.get("shape", "box")
        dims = p.get("dims", [50, 50, 50])
        mass = p.get("mass_kg", 0.1)
        style = str(p.get("style", "chassis")).lower()
        rgba = STYLE_RGBA.get(style, "0.45 0.50 0.58 1.0")
        ixx, iyy, izz = calc_inertia(shape, dims, mass)
        if shape == "cylinder":
            geom = f'<cylinder radius="{dims[0]/2000.0:.4f}" length="{dims[1]/1000.0:.4f}"/>'
        else:
            geom = f'<box size="{dims[0]/1000.0:.4f} {dims[1]/1000.0:.4f} {dims[2]/1000.0:.4f}"/>'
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
