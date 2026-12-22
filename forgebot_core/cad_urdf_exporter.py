"""ForgeBot-OS CAD -> OBJ / STL / URDF exporter (Day 2).

Turns any Day-1 ``robot_spec.json`` (parts with centre ``pos_mm`` in mm,
``size_mm``, ``mass_kg``, ``shape``, ``material``, ``dof_info``) into:

* a multi-part **1:1 mm Wavefront OBJ** — one ``g <part_name>`` group per
  part with a ``usemtl <material>`` tag, globally indexed faces;
* a **solid STL** (ASCII or binary) — one watertight mesh per part,
  facet normals recomputed from the geometry;
* a **SI-metre ROS 2 / Gazebo / MuJoCo URDF** — proper link/joint tree,
  visual + collision primitives, and *analytical* inertia tensors from
  the part mass and bounding-solid dimensions (box, elliptical cylinder,
  ellipsoid, hollow tube, wheel, actuator formulas in
  :func:`analytical_inertia`).  Every principal product of inertia is
  strictly positive and satisfies the physical triangle inequality
  ``ixx + iyy > izz`` (and permutations) by construction.

Multi-DOF actuators from ``dof_info.axes`` (e.g. a 3-axis hip) are
decomposed into a chain of single-axis revolute joints through tiny
inertial dummy links, so the exported URDF carries exactly
``sum(dof)`` revolute joints — 31 for the flagship humanoid.

Conventions: each URDF link frame sits at its part centre; joint origins
are expressed in the parent link frame, in metres (``mm / 1000``).
Massless spec parts (``mass_kg == 0``) get a documented 1e-3 kg
placeholder mass so their inertia tensor stays positive-definite.
Pure Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

try:  # package import (repo layout)
    from forgebot_core.parametric_cad_engine import (
        box_mesh,
        cylinder_mesh,
        merge_meshes,
        qdd_actuator_mesh,
        sphere_mesh,
        structural_tube_mesh,
        transform_mesh,
        translate_mesh,
    )
except Exception:  # pragma: no cover - direct-module fallback
    from parametric_cad_engine import (  # type: ignore
        box_mesh,
        cylinder_mesh,
        merge_meshes,
        qdd_actuator_mesh,
        sphere_mesh,
        structural_tube_mesh,
        transform_mesh,
        translate_mesh,
    )

__all__ = [
    "part_mesh",
    "analytical_inertia",
    "inertia_is_physical",
    "export_obj",
    "export_stl_ascii",
    "export_stl_binary",
    "export_stl",
    "export_urdf",
    "export_all",
    "sanitize_name",
    "main",
]

SHAPES = {"box", "cylinder", "sphere", "tube", "wheel", "actuator"}
PLACEHOLDER_MASS_KG = 1e-3

# Day-1 material palette top tones -> URDF colours (kept local so this
# module also works stand-alone; values mirror anatomy_iso_svg.MATERIALS).
_MATERIAL_TOP_HEX = {
    "pearl_titanium": "#f8fafc",
    "carbon_fiber": "#64748b",
    "anodized_orange": "#fdba74",
    "gunmetal": "#94a3b8",
    "cyan_sensor": "#a5f3fc",
    "battery_emerald": "#6ee7b7",
    "pcb_green": "#86efac",
    "alloy_grey": "#cbd5e1",
    "black_rubber": "#475569",
    "copper": "#fbbf24",
}

# Spec convention: +X right/lateral, +Y forward, +Z up (right-handed).
# pitch rotates about the lateral X axis, roll about forward Y, yaw about Z.
# (Fix Sprint 1: pitch was previously mapped to Y, bending knees sideways.)
_AXIS_VECTORS = {"pitch": (1.0, 0.0, 0.0), "roll": (0.0, 1.0, 0.0), "yaw": (0.0, 0.0, 1.0),
                 "x": (1.0, 0.0, 0.0), "y": (0.0, 1.0, 0.0), "z": (0.0, 0.0, 1.0)}


def _is_wheel_part(part) -> bool:
    return "wheel" in _token(part.get("name")) or _token(part.get("shape")) == "wheel"


def _token(value):
    return str(value or "").strip().lower().replace(" ", "_").replace("-", "_")


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def sanitize_name(name, fallback="part"):
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", str(name or "")).strip("_")
    if not cleaned:
        cleaned = fallback
    if cleaned[0].isdigit():
        cleaned = "p_" + cleaned
    return cleaned


def _validate_spec(spec):
    if isinstance(spec, (str, Path)):
        with Path(spec).open("r", encoding="utf-8") as fh:
            spec = json.load(fh)
    if not isinstance(spec, dict) or not isinstance(spec.get("parts"), list) or not spec["parts"]:
        raise ValueError("robot spec must be a dict (or JSON path) with a non-empty 'parts' list")
    for idx, part in enumerate(spec["parts"]):
        if not isinstance(part, dict):
            raise ValueError(f"parts[{idx}] must be an object")
        name = part.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"parts[{idx}] must have a non-empty 'name'")
        for field in ("pos_mm", "size_mm"):
            vec = part.get(field)
            if (not isinstance(vec, (list, tuple)) or len(vec) != 3
                    or any(not _is_number(v) for v in vec)):
                raise ValueError(f"part {name!r}: {field} must be 3 finite numbers")
        if any(float(v) <= 0 for v in part["size_mm"]):
            raise ValueError(f"part {name!r}: size_mm entries must be > 0")
        shape = _token(part.get("shape") or "box")
        if shape not in SHAPES:
            raise ValueError(f"part {name!r}: unsupported shape {part.get('shape')!r}; expected one of {sorted(SHAPES)}")
        mass = part.get("mass_kg", 0.0)
        if not _is_number(mass) or float(mass) < 0:
            raise ValueError(f"part {name!r}: mass_kg must be finite and >= 0")
    return spec


def _load_spec(spec):
    return _validate_spec(spec)


def _is_shell_part(part):
    return (_token(part.get("category")) == "shell" or _token(part.get("layer")) == "shell"
            or "_shell" in _token(part.get("name")))


def _centre(part):
    return tuple(float(v) for v in part["pos_mm"])


def _size(part):
    return tuple(float(v) for v in part["size_mm"])


def _effective_mass(part):
    mass = float(part.get("mass_kg", 0.0) or 0.0)
    return mass if mass > 0 else PLACEHOLDER_MASS_KG


# ---------------------------------------------------------------------------
# Per-part meshes (mm, centred on the part centre)
# ---------------------------------------------------------------------------

def part_mesh(part):
    """Watertight triangle mesh for one spec part, in its assembly position."""
    centre = _centre(part)
    dx, dy, dz = _size(part)
    shape = _token(part.get("shape") or "box")
    name = str(part.get("name"))
    if shape == "box":
        return box_mesh([dx, dy, dz], centre, name=name)
    if shape == "cylinder":
        return cylinder_mesh(height_mm=dz, centre_mm=centre, segments=36,
                             radius_x_mm=dx / 2.0, radius_y_mm=dy / 2.0, name=name)
    if shape == "sphere":
        return sphere_mesh(centre_mm=centre, segments=28, rings=14,
                           radius_x_mm=dx / 2.0, radius_y_mm=dy / 2.0, radius_z_mm=dz / 2.0, name=name)
    if shape == "tube":
        outer_d = min(dx, dy)
        wall = 0.19 * outer_d  # inner bore = 62% of outer diameter (Day-1 convention)
        mesh = structural_tube_mesh(length_mm=dz, wall_thickness_mm=wall,
                                    cross_section="circular", outer_diameter_mm=outer_d,
                                    segments=36, name=name)
        return translate_mesh(mesh, (centre[0], centre[1], centre[2] - dz / 2.0))
    if shape == "wheel":
        # Tyre: cylinder along +Z rotated about X by +90 deg -> axis along Y.
        radius = max((dx + dz) / 4.0, 1.0)
        tyre = cylinder_mesh(radius_mm=radius, height_mm=dy, segments=36, name=name + "_tyre")
        hub = cylinder_mesh(radius_mm=radius * 0.38, height_mm=dy * 1.18, segments=24, name=name + "_hub")
        rot_x90 = [[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]]
        tyre = transform_mesh(tyre, rot_x90, centre)
        hub = transform_mesh(hub, rot_x90, centre)
        return merge_meshes([tyre, hub], name=name)
    if shape == "actuator":
        # QDD-style stepped drum, axis along X (lateral pitch/roll axis),
        # built along +Z then rotated: (x,y,z) -> (z,y,-x).
        height = dx
        flange_d = min(dy, dz) * 1.15
        mesh = qdd_actuator_mesh(
            flange_diameter_mm=flange_d,
            flange_thickness_mm=max(height * 0.18, 1.0),
            stator_diameter_mm=flange_d * 0.82,
            stator_height_mm=max(height * 0.62, 1.0),
            boss_diameter_mm=flange_d * 0.45,
            boss_height_mm=max(height * 0.20, 1.0),
            segments=36, name=name)
        total = mesh["metadata"]["total_height_mm"]
        rot_y90 = [[0.0, 0.0, 1.0], [0.0, 1.0, 0.0], [-1.0, 0.0, 0.0]]
        return transform_mesh(mesh, rot_y90, (centre[0] - total / 2.0, centre[1], centre[2]))
    raise ValueError(f"unsupported shape {shape!r} for part {name!r}")  # unreachable after validation


# ---------------------------------------------------------------------------
# Analytical inertia (SI: kg, m -> kg*m^2), about the part centre
# ---------------------------------------------------------------------------

def analytical_inertia(part):
    """Return ``(mass_kg, (ixx, iyy, izz))`` with exact solid-primitive formulas.

    Principal axes align with the part axes (X lateral, Y forward, Z up):
    box / elliptical cylinder (axis Z) / ellipsoid / hollow elliptical
    tube (axis Z) / wheel (axis Y) / actuator (axis X, per :func:`part_mesh`).
    """
    mass = _effective_mass(part)
    dx, dy, dz = (v / 1000.0 for v in _size(part))
    shape = _token(part.get("shape") or "box")
    if shape == "box":
        ixx = mass * (dy * dy + dz * dz) / 12.0
        iyy = mass * (dx * dx + dz * dz) / 12.0
        izz = mass * (dx * dx + dy * dy) / 12.0
    elif shape == "cylinder":
        rx, ry, h = dx / 2.0, dy / 2.0, dz
        ixx = mass * (ry * ry / 4.0 + h * h / 12.0)
        iyy = mass * (rx * rx / 4.0 + h * h / 12.0)
        izz = mass * (rx * rx + ry * ry) / 4.0
    elif shape == "sphere":
        a, b, c = dx / 2.0, dy / 2.0, dz / 2.0
        ixx = mass * (b * b + c * c) / 5.0
        iyy = mass * (a * a + c * c) / 5.0
        izz = mass * (a * a + b * b) / 5.0
    elif shape == "tube":
        rx_o, ry_o, h = min(dx, dy) / 2.0, min(dx, dy) / 2.0, dz
        rx_i, ry_i = 0.62 * rx_o, 0.62 * ry_o
        ixx = mass * (((ry_o * ry_o + ry_i * ry_i) / 4.0) + h * h / 12.0)
        iyy = mass * (((rx_o * rx_o + rx_i * rx_i) / 4.0) + h * h / 12.0)
        izz = mass * ((rx_o * rx_o + rx_i * rx_i) + (ry_o * ry_o + ry_i * ry_i)) / 4.0
    elif shape == "wheel":
        rx, rz, thick = dx / 2.0, dz / 2.0, dy
        iyy = mass * (rx * rx + rz * rz) / 4.0               # axial (Y)
        ixx = mass * (rz * rz / 4.0 + thick * thick / 12.0)
        izz = mass * (rx * rx / 4.0 + thick * thick / 12.0)
    elif shape == "actuator":
        length, ry, rz = dx, dy / 2.0, dz / 2.0
        ixx = mass * (ry * ry + rz * rz) / 4.0               # axial (X)
        iyy = mass * (rz * rz / 4.0 + length * length / 12.0)
        izz = mass * (ry * ry / 4.0 + length * length / 12.0)
    else:  # pragma: no cover - validated earlier
        raise ValueError(f"unsupported shape {shape!r}")
    return mass, (float(ixx), float(iyy), float(izz))


def inertia_is_physical(ixx, iyy, izz) -> bool:
    """Positive-definite diagonal tensor + physical triangle inequalities."""
    return (ixx > 0 and iyy > 0 and izz > 0
            and ixx + iyy > izz and ixx + izz > iyy and iyy + izz > ixx)


# ---------------------------------------------------------------------------
# OBJ export (1:1 mm, grouped by part, material tags)
# ---------------------------------------------------------------------------

def _fmt(value):
    text = f"{float(value):.4f}"
    return "0.0000" if text == "-0.0000" else text


def export_obj(spec, path=None) -> str:
    spec = _load_spec(spec)
    lines = [
        "# ForgeBot-OS CAD export (Day 2)",
        f"# robot: {spec.get('name', 'robot')}",
        "# units: millimetres (1:1 with the source spec)",
        "# groups: one per part; usemtl = spec material",
    ]
    offset = 0
    for part in spec["parts"]:
        mesh = part_mesh(part)
        group = sanitize_name(part.get("name"), "part")
        material = sanitize_name(_token(part.get("material")) or "alloy_grey", "alloy_grey")
        lines.append(f"g {group}")
        lines.append(f"usemtl {material}")
        for v in mesh["vertices"]:
            lines.append(f"v {_fmt(v[0])} {_fmt(v[1])} {_fmt(v[2])}")
        for a, b, c in mesh["faces"]:
            lines.append(f"f {a + 1 + offset} {b + 1 + offset} {c + 1 + offset}")
        offset += len(mesh["vertices"])
    text = "\n".join(lines) + "\n"
    if path is not None:
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    return text


# ---------------------------------------------------------------------------
# STL export (ASCII / binary)
# ---------------------------------------------------------------------------

def _all_facets(spec):
    facets = []
    for part in spec["parts"]:
        mesh = part_mesh(part)
        verts = mesh["vertices"]
        for (a, b, c), normal in zip(mesh["faces"], mesh["normals"]):
            facets.append((normal, verts[a], verts[b], verts[c]))
    return facets


def export_stl_ascii(spec, path=None) -> str:
    spec = _load_spec(spec)
    robot_name = sanitize_name(spec.get("name") or "forgebot_robot", "forgebot_robot")
    lines = [f"solid {robot_name}"]
    for normal, va, vb, vc in _all_facets(spec):
        lines.append(f"  facet normal {_fmt(normal[0])} {_fmt(normal[1])} {_fmt(normal[2])}")
        lines.append("    outer loop")
        for v in (va, vb, vc):
            lines.append(f"      vertex {_fmt(v[0])} {_fmt(v[1])} {_fmt(v[2])}")
        lines.append("    endloop")
        lines.append("  endfacet")
    lines.append(f"endsolid {robot_name}")
    text = "\n".join(lines) + "\n"
    if path is not None:
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    return text


def export_stl_binary(spec, path=None) -> bytes:
    spec = _load_spec(spec)
    facets = _all_facets(spec)
    header = b"ForgeBot-OS solid STL (binary)"
    header = header + b" " * (80 - len(header))
    chunks = [header, struct.pack("<I", len(facets))]
    for normal, va, vb, vc in facets:
        chunks.append(struct.pack(
            "<12fH",
            normal[0], normal[1], normal[2],
            va[0], va[1], va[2], vb[0], vb[1], vb[2], vc[0], vc[1], vc[2],
            0,
        ))
    data = b"".join(chunks)
    if path is not None:
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
    return data


def export_stl(spec, path=None, binary=False):
    """Export STL; returns str (ASCII, default) or bytes (binary=True)."""
    if binary:
        return export_stl_binary(spec, path)
    return export_stl_ascii(spec, path)


# ---------------------------------------------------------------------------
# URDF export
# ---------------------------------------------------------------------------

def _unique_names(parts):
    used = {}
    names = []
    for part in parts:
        base = sanitize_name(part.get("name"), "part")
        if base not in used:
            used[base] = 0
            names.append(base)
        else:
            used[base] += 1
            names.append(f"{base}_{used[base]}")
    return names


def _side_token(part):
    name = _token(part.get("name"))
    if name.startswith("left") or "_left" in name:
        return "left"
    if name.startswith("right") or "_right" in name:
        return "right"
    return ""


def _chain_slot(part):
    """(chain_id, order) for kinematic-chain parts, else None. Shells excluded."""
    if _is_shell_part(part):
        return None
    name = _token(part.get("name"))
    side = _side_token(part)
    # Legs: hip(0) -> thigh(1) -> knee(2) -> shin(3) -> ankle(4) -> foot(5)
    if side and any(t in name for t in ("hip", "thigh", "knee", "shin", "ankle", "foot")):
        for token, order in (("hip", 0), ("thigh", 1), ("knee", 2), ("shin", 3), ("ankle", 4), ("foot", 5)):
            if token in name:
                return (f"leg_{side}", order)
    # Arms: shoulder(0) -> upperarm(1) -> elbow(2) -> forearm(3) -> wrist(4) -> hand(5)
    if any(t in name for t in ("shoulder", "upperarm", "forearm", "elbow", "wrist", "hand", "gripper")):
        if "forearm" in name:
            order = 3
        elif "upperarm" in name:
            order = 1
        elif "shoulder" in name:
            order = 0
        elif "elbow" in name:
            order = 2
        elif "wrist" in name:
            order = 4
        else:
            order = 5
        return (f"arm_{side}" if side else "arm", order)
    if "neck" in name:
        return ("head", 0)
    if "head" in name:
        return ("head", 1)
    if name == "pelvis_frame" or name.startswith("pelvis"):
        return ("torso", 0)
    if "waist" in name:
        return ("torso", 1)
    if name == "torso_frame":
        return ("torso", 2)
    return None


def _root_index(parts):
    for wanted in ("pelvis", "chassis", "base"):
        for i, part in enumerate(parts):
            if wanted in _token(part.get("name")) and _token(part.get("category")) in ("frame", "structure", ""):
                return i
    frames = [i for i, p in enumerate(parts) if _token(p.get("category")) == "frame"]
    candidates = frames or list(range(len(parts)))
    return max(candidates, key=lambda i: float(parts[i].get("mass_kg", 0.0) or 0.0))


def _distance(a, b):
    return math.sqrt(sum((float(a[i]) - float(b[i])) ** 2 for i in range(3)))


def _parent_map(spec):
    parts = spec["parts"]
    root = _root_index(parts)
    by_name_token_score = []
    parents = [None] * len(parts)
    for idx, part in enumerate(parts):
        if idx == root:
            continue
        name = _token(part.get("name"))
        side = _side_token(part)
        parent = None
        if _is_shell_part(part):
            # Attach a shell panel to the structural part it covers:
            # same side, best name-token overlap, structural categories first.
            my_tokens = set(name.split("_")) - {"shell", "front", "back"}
            best, best_key = None, None
            for j, cand in enumerate(parts):
                if j == idx or _is_shell_part(cand):
                    continue
                if _token(cand.get("category")) not in ("frame", "actuator", "end_effector", "structure"):
                    continue
                if side and _side_token(cand) not in ("", side):
                    continue
                score = len(my_tokens & set(_token(cand.get("name")).split("_")))
                key = (-score, _distance(_centre(part), _centre(cand)))
                if best_key is None or key < best_key:
                    best, best_key = j, key
            if best is not None and best_key[0] < 0:  # at least one shared token
                parent = best
        slot = _chain_slot(part)
        if parent is None and slot is not None:
            chain, order = slot
            lname = name
            if chain == "head" and any(t in lname for t in ("sensor", "lidar", "camera")):
                heads = [j for j, p in enumerate(parts) if _token(p.get("name")) == "head_shell"]
                if heads:
                    parent = heads[0]
            if parent is None and order > 0:
                prev = [j for j, p in enumerate(parts)
                        if j != idx and not _is_shell_part(p) and _chain_slot(p) == (chain, order - 1)]
                if prev:
                    parent = min(prev, key=lambda j: _distance(_centre(part), _centre(parts[j])))
            if parent is None and order == 0:
                if chain.startswith("leg_"):
                    pelvis = [j for j, p in enumerate(parts) if "pelvis" in _token(p.get("name"))]
                    parent = pelvis[0] if pelvis else root
                elif chain.startswith("arm"):
                    torso = [j for j, p in enumerate(parts) if _token(p.get("name")) == "torso_frame"]
                    parent = torso[0] if torso else root
                elif chain == "head":
                    torso = [j for j, p in enumerate(parts) if _token(p.get("name")) == "torso_frame"]
                    parent = torso[0] if torso else root
                else:
                    parent = root
        if parent is None:
            category = _token(part.get("category"))
            if category in ("battery", "electronics", "sensor", "sensors", "cable", "pcb") or _token(part.get("layer")) == "internal":
                frames = [j for j, p in enumerate(parts) if _token(p.get("category")) == "frame" and j != idx]
                if frames:
                    parent = min(frames, key=lambda j: _distance(_centre(part), _centre(parts[j])))
        parents[idx] = parent if parent is not None else root
    parents[root] = None
    return root, parents


def _joint_limits(part, axis_name):
    dof_info = part.get("dof_info") or {}
    lower = upper = None
    limits = dof_info.get("limits") or dof_info.get("limits_rad")
    if isinstance(limits, (list, tuple)) and len(limits) >= 2 and _is_number(limits[0]) and _is_number(limits[1]):
        lower, upper = float(limits[0]), float(limits[1])
    elif _is_number(dof_info.get("lower_rad")) and _is_number(dof_info.get("upper_rad")):
        lower, upper = float(dof_info["lower_rad"]), float(dof_info["upper_rad"])
    name = _token(part.get("name"))
    if lower is None:
        if axis_name == "pitch" and ("knee" in name or "elbow" in name):
            lower, upper = 0.0, 2.4
        elif axis_name == "pitch":
            lower, upper = -2.6, 2.6
        elif axis_name == "roll":
            lower, upper = -1.57, 1.57
        else:  # yaw
            lower, upper = -3.0, 3.0
    effort = dof_info.get("torque_nm_peak") or dof_info.get("torque_nm_rated") or 50.0
    velocity = dof_info.get("velocity_rad_s") or 2.5
    return lower, upper, float(effort), float(velocity)


def _part_axes(part):
    dof_info = part.get("dof_info") or {}
    dof = int(float(dof_info.get("dof", 0) or 0)) if _is_number(dof_info.get("dof", 0)) else 0
    if dof <= 0:
        return []
    axes = dof_info.get("axes")
    if not isinstance(axes, list) or not axes:
        axes = ["pitch"] * dof
    axes = [_token(a) if _token(a) in ("roll", "pitch", "yaw") else "pitch" for a in axes]
    if len(axes) < dof:
        axes = axes + ["pitch"] * (dof - len(axes))
    return axes[:dof]


def _rgba_from_hex(hex_colour):
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return f"{r:.4f} {g:.4f} {b:.4f} 1"


def _geometry_element(part, tag):
    shape = _token(part.get("shape") or "box")
    dx, dy, dz = (v / 1000.0 for v in _size(part))
    geom = ET.SubElement(tag, "geometry")
    if shape == "box":
        ET.SubElement(geom, "box", {"size": f"{dx:.6f} {dy:.6f} {dz:.6f}"})
    elif shape == "sphere":
        ET.SubElement(geom, "sphere", {"radius": f"{(dx + dy + dz) / 6.0:.6f}"})
    elif shape == "wheel" or _is_wheel_part(part):
        # Wheel: axle along +X, so thickness is the X size and the
        # diameter is max(Y, Z) size (rover: 110 mm wide, 300 mm dia).
        ET.SubElement(geom, "cylinder", {"radius": f"{max(dy, dz) / 2.0:.6f}", "length": f"{dx:.6f}"})
    elif shape == "actuator":
        ET.SubElement(geom, "cylinder", {"radius": f"{(dy + dz) / 4.0:.6f}", "length": f"{dx:.6f}"})
    else:  # cylinder, tube (vertical, axis Z in URDF convention)
        ET.SubElement(geom, "cylinder", {"radius": f"{(dx + dy) / 4.0:.6f}", "length": f"{dz:.6f}"})
    return geom


def _visual_origin_rpy(part):
    shape = _token(part.get("shape") or "box")
    if shape == "wheel" or _is_wheel_part(part):
        return "0 1.570796 0"      # cylinder Z axis -> X (wheel axle, +Y forward)
    if shape == "actuator":
        return "0 1.570796 0"      # cylinder Z axis -> X (lateral joint axis)
    return "0 0 0"


def export_urdf(spec, path=None) -> str:
    spec = _load_spec(spec)
    parts = spec["parts"]
    link_names = _unique_names(parts)
    root_name = sanitize_name(spec.get("name") or "forgebot_robot", "forgebot_robot")
    root, parents = _parent_map(spec)

    robot = ET.Element("robot", {"name": root_name})

    # Material definitions (Day-1 palette top tones).
    materials_seen = []
    for part in parts:
        mat = _token(part.get("material")) or "alloy_grey"
        if mat not in materials_seen:
            materials_seen.append(mat)
    for mat in materials_seen:
        mat_el = ET.SubElement(robot, "material", {"name": sanitize_name(mat, "alloy_grey")})
        ET.SubElement(mat_el, "color", {"rgba": _rgba_from_hex(_MATERIAL_TOP_HEX.get(mat, _MATERIAL_TOP_HEX["alloy_grey"]))})

    # Links (real parts first; dummy axis links are appended for multi-DOF joints).
    dummy_links = []  # (name, parent_link, joint_element_to_fill_later) handled inline below
    link_elements = {}
    for idx, part in enumerate(parts):
        link = ET.SubElement(robot, "link", {"name": link_names[idx]})
        link_elements[idx] = link
        mass, (ixx, iyy, izz) = analytical_inertia(part)
        inertial = ET.SubElement(link, "inertial")
        ET.SubElement(inertial, "origin", {"xyz": "0 0 0", "rpy": "0 0 0"})
        ET.SubElement(inertial, "mass", {"value": f"{mass:.6f}"})
        ET.SubElement(inertial, "inertia", {
            "ixx": f"{ixx:.10g}", "ixy": "0", "ixz": "0",
            "iyy": f"{iyy:.10g}", "iyz": "0", "izz": f"{izz:.10g}",
        })
        visual = ET.SubElement(link, "visual")
        ET.SubElement(visual, "origin", {"xyz": "0 0 0", "rpy": _visual_origin_rpy(part)})
        _geometry_element(part, visual)
        ET.SubElement(visual, "material", {"name": sanitize_name(_token(part.get("material")) or "alloy_grey", "alloy_grey")})
        collision = ET.SubElement(link, "collision")
        ET.SubElement(collision, "origin", {"xyz": "0 0 0", "rpy": _visual_origin_rpy(part)})
        _geometry_element(part, collision)

    used_joint_names = set()
    dummy_counter = [0]

    def _joint_name(base):
        candidate = base
        suffix = 1
        while candidate in used_joint_names:
            suffix += 1
            candidate = f"{base}_{suffix}"
        used_joint_names.add(candidate)
        return candidate

    def _make_dummy_link():
        dummy_counter[0] += 1
        dname = f"axis_dummy_{dummy_counter[0]}"
        link = ET.SubElement(robot, "link", {"name": dname})
        inertial = ET.SubElement(link, "inertial")
        ET.SubElement(inertial, "origin", {"xyz": "0 0 0", "rpy": "0 0 0"})
        ET.SubElement(inertial, "mass", {"value": "0.000001"})
        ET.SubElement(inertial, "inertia", {"ixx": "1e-09", "ixy": "0", "ixz": "0",
                                             "iyy": "1e-09", "iyz": "0", "izz": "1e-09"})
        return dname

    # Joints.
    for idx, part in enumerate(parts):
        if idx == root:
            continue
        parent_idx = parents[idx]
        parent_link = link_names[parent_idx]
        child_link = link_names[idx]
        delta_m = tuple((float(_centre(part)[axis]) - float(_centre(parts[parent_idx])[axis])) / 1000.0
                        for axis in range(3))
        axes = _part_axes(part)
        if not axes:
            joint = ET.SubElement(robot, "joint", {
                "name": _joint_name(f"{child_link}_joint"), "type": "fixed"})
            ET.SubElement(joint, "origin", {"xyz": f"{delta_m[0]:.6f} {delta_m[1]:.6f} {delta_m[2]:.6f}", "rpy": "0 0 0"})
            ET.SubElement(joint, "parent", {"link": parent_link})
            ET.SubElement(joint, "child", {"link": child_link})
            continue
        current_parent = parent_link
        for axis_pos, axis_name in enumerate(axes):
            is_last = axis_pos == len(axes) - 1
            child_here = child_link if is_last else _make_dummy_link()
            # Wheels spin continuously about their axle (no position lock).
            joint_type = "continuous" if _is_wheel_part(part) else "revolute"
            joint = ET.SubElement(robot, "joint", {
                "name": _joint_name(f"{child_link}_joint_{axis_name}"), "type": joint_type})
            origin_xyz = delta_m if axis_pos == 0 else (0.0, 0.0, 0.0)
            ET.SubElement(joint, "origin", {
                "xyz": f"{origin_xyz[0]:.6f} {origin_xyz[1]:.6f} {origin_xyz[2]:.6f}", "rpy": "0 0 0"})
            ET.SubElement(joint, "parent", {"link": current_parent})
            ET.SubElement(joint, "child", {"link": child_here})
            ax, ay, az = _AXIS_VECTORS.get(axis_name, (1.0, 0.0, 0.0))
            ET.SubElement(joint, "axis", {"xyz": f"{ax:.1f} {ay:.1f} {az:.1f}"})
            lower, upper, effort, velocity = _joint_limits(part, axis_name)
            if joint_type == "continuous":
                # Continuous joints have no position limits (±2.6 rad lock
                # would stop a wheel rolling); keep effort/velocity only.
                ET.SubElement(joint, "limit", {
                    "effort": f"{effort:.6f}", "velocity": f"{velocity:.6f}"})
            else:
                ET.SubElement(joint, "limit", {
                    "lower": f"{lower:.6f}", "upper": f"{upper:.6f}",
                    "effort": f"{effort:.6f}", "velocity": f"{velocity:.6f}"})
            current_parent = child_here

    ET.indent(robot, space="  ")
    text = '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(robot, encoding="unicode") + "\n"
    if path is not None:
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    return text


# ---------------------------------------------------------------------------
# Convenience: all three formats + CLI
# ---------------------------------------------------------------------------

def export_all(spec, output_dir) -> dict:
    spec = _load_spec(spec)
    base = sanitize_name(spec.get("name") or "forgebot_robot", "forgebot_robot")
    folder = Path(output_dir)
    folder.mkdir(parents=True, exist_ok=True)
    paths = {
        "obj": folder / f"{base}.obj",
        "stl": folder / f"{base}.stl",
        "urdf": folder / f"{base}.urdf",
    }
    export_obj(spec, paths["obj"])
    export_stl_ascii(spec, paths["stl"])
    export_urdf(spec, paths["urdf"])
    return paths


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="ForgeBot-OS: export a robot spec JSON to OBJ + STL + URDF (SI metres for URDF).")
    parser.add_argument("input", help="Path to a robot assembly JSON spec.")
    parser.add_argument("-o", "--output-dir", default=".",
                        help="Output directory (default: current directory).")
    args = parser.parse_args(argv)
    spec = _load_spec(Path(args.input))
    paths = export_all(spec, args.output_dir)
    dof_total = sum(len(_part_axes(p)) for p in spec["parts"])
    for key in ("obj", "stl", "urdf"):
        print(f"wrote {paths[key]}")
    print(f"parts={len(spec['parts'])} revolute_dofs={dof_total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
