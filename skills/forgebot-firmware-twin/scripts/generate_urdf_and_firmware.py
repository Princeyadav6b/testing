#!/usr/bin/env python3
"""
Deterministic URDF + Firmware Generator for robot-firmware-and-sim (v4.0).
Converts ROBOT_SPEC (mm) -> valid ROS 2 URDF (meters) with computed box/cylinder inertia.
"""
import argparse, json, math, os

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

def build_urdf(robot_spec):
    rname = "".join(c if c.isalnum() else "_" for c in robot_spec.get("name", "robot").lower()).strip("_")
    lines = [f'<?xml version="1.0"?>', f'<robot name="{rname}">', '  <link name="base_link"/>']
    for p in robot_spec.get("parts", []):
        pid = "".join(c if c.isalnum() else "_" for c in p["id"].lower())
        px, py, pz = [v / 1000.0 for v in p.get("pos", [0, 0, 0])]
        rx, ry, rz = [math.radians(v) for v in p.get("rot", [0, 0, 0])]
        shape = p.get("shape", "box")
        dims = p.get("dims", [50, 50, 50])
        mass = p.get("mass_kg", 0.1)
        ixx, iyy, izz = calc_inertia(shape, dims, mass)
        if shape == "cylinder":
            geom = f'<cylinder radius="{dims[0]/2000.0:.4f}" length="{dims[1]/1000.0:.4f}"/>'
        else:
            geom = f'<box size="{dims[0]/1000.0:.4f} {dims[1]/1000.0:.4f} {dims[2]/1000.0:.4f}"/>'
        jtype = "continuous" if p.get("style") == "wheel" else "fixed"
        lines.append(f'  <link name="{pid}">')
        lines.append(f'    <inertial><mass value="{mass:.3f}"/><inertia ixx="{ixx:.6f}" ixy="0" ixz="0" iyy="{iyy:.6f}" iyz="0" izz="{izz:.6f}"/></inertial>')
        lines.append(f'    <visual><geometry>{geom}</geometry></visual>')
        lines.append(f'    <collision><geometry>{geom}</geometry></collision>')
        lines.append(f'  </link>')
        lines.append(f'  <joint name="joint_{pid}" type="{jtype}">')
        lines.append(f'    <parent link="base_link"/><child link="{pid}"/>')
        lines.append(f'    <origin xyz="{px:.4f} {py:.4f} {pz:.4f}" rpy="{rx:.4f} {ry:.4f} {rz:.4f}"/>')
        if jtype == "continuous":
            lines.append('    <axis xyz="0 0 1"/>')
        lines.append('  </joint>')
    lines.append('</robot>')
    return "\n".join(lines)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cad", required=True, help="Path to ROBOT_SPEC json")
    ap.add_argument("--out", required=True, help="Output .urdf path")
    args = ap.parse_args()
    with open(args.cad, "r", encoding="utf-8") as f:
        cad = json.load(f)
    urdf = build_urdf(cad)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(urdf)
    print(f"Generated URDF ({len(urdf)} bytes) -> {args.out}")

if __name__ == "__main__":
    main()
