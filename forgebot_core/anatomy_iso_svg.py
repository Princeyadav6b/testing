"""ForgeBot-OS anatomy isometric SVG generator.

Day 1 deliverable: turn any ForgeBot-OS robot assembly JSON into a single,
self-contained, interactive HTML page (inline SVG + inline CSS + inline JS,
zero external dependencies, works offline).

Coordinate frame (documented contract used by every renderer in this file)
---------------------------------------------------------------------------
* ``pos_mm`` is the *centre* of a part, in millimetres.
* ``+X`` is lateral (robot's left when Y is forward), ``+Y`` is forward
  (toward the robot's front), ``+Z`` is up.  The ground plane is ``z = 0``
  unless a spec overrides it with ``ground_z_mm``.
* ``size_mm`` is the full axis-aligned extent ``[dx, dy, dz]``.

Projection
----------
True isometric 3D -> 2D projection::

    sx = (x - y) * cos(30 deg)
    sy = (x + y) * sin(30 deg) - z

The viewer sits along the view vector ``(1, 1, 1)`` (that vector projects
to exactly ``(0, 0)``), so camera closeness is ``x + y + z``.  Painter's
algorithm therefore draws parts in strictly ascending ``(x + y + z, layer)``
order: farthest first, nearest last.  (This is the camera-distance form of
the brief's ``x + y - z`` heuristic; it is the mathematically correct depth
key for the projection above.)

Shading is a strict 4-tone technical scheme per material:
top face, left (+Y) face, right (+X) face, and the stroke colour.
"""
from __future__ import annotations

import argparse
import html
import json
import math
from pathlib import Path

__all__ = [
    "COS30",
    "SIN30",
    "SHAPES",
    "MATERIALS",
    "project_iso",
    "validate_spec",
    "load_spec",
    "compute_mass_properties",
    "painter_sort_key",
    "sort_parts_for_painting",
    "explode_vector_mm",
    "effective_subsystem",
    "is_shell_part",
    "material_shading",
    "render_svg",
    "render_html",
    "generate_html",
    "main",
]

COS30 = math.cos(math.radians(30.0))
SIN30 = math.sin(math.radians(30.0))

SHAPES = {"box", "cylinder", "sphere", "tube", "wheel", "actuator"}

# 4-tone material palette: top / left (+Y) / right (+X) / stroke.
MATERIALS = {
    "pearl_titanium": {"top": "#f8fafc", "left": "#cbd5e1", "right": "#94a3b8", "stroke": "#334155"},
    "carbon_fiber": {"top": "#64748b", "left": "#334155", "right": "#1e293b", "stroke": "#0f172a"},
    "anodized_orange": {"top": "#fdba74", "left": "#f97316", "right": "#c2410c", "stroke": "#7c2d12"},
    "gunmetal": {"top": "#94a3b8", "left": "#64748b", "right": "#475569", "stroke": "#1e293b"},
    "cyan_sensor": {"top": "#a5f3fc", "left": "#22d3ee", "right": "#0891b2", "stroke": "#155e75"},
    "battery_emerald": {"top": "#6ee7b7", "left": "#10b981", "right": "#059669", "stroke": "#064e3b"},
    "pcb_green": {"top": "#86efac", "left": "#22c55e", "right": "#16a34a", "stroke": "#14532d"},
    # Helpful extras (unknown materials fall back to alloy_grey, never crash).
    "alloy_grey": {"top": "#cbd5e1", "left": "#94a3b8", "right": "#64748b", "stroke": "#334155"},
    "black_rubber": {"top": "#475569", "left": "#1e293b", "right": "#0f172a", "stroke": "#020617"},
    "copper": {"top": "#fbbf24", "left": "#d97706", "right": "#92400e", "stroke": "#451a03"},
}

_MATERIAL_ALIASES = {
    "titanium": "pearl_titanium",
    "pearl": "pearl_titanium",
    "carbon": "carbon_fiber",
    "orange": "anodized_orange",
    "anodised_orange": "anodized_orange",
    "pcb": "pcb_green",
    "battery": "battery_emerald",
    "sensor": "cyan_sensor",
    "steel": "gunmetal",
    "grey": "alloy_grey",
    "gray": "alloy_grey",
    "rubber": "black_rubber",
    "titanium_pearl": "pearl_titanium",
}

_LAYER_RANK = {
    "frame": 0,
    "structure": 0,
    "internal": 1,
    "battery": 1,
    "pcb": 1,
    "electronics": 1,
    "actuator": 2,
    "motor": 2,
    "shell": 3,
    "body": 3,
    "sensor": 4,
    "camera": 4,
    "lidar": 4,
    "cable": 5,
    "wiring": 5,
}

# Static explode directions (mm at 100 %).  Subsystems whose direction
# depends on which side of the centreline the part sits on are handled
# dynamically in explode_vector_mm().
_STATIC_EXPLODE = {
    "head": (0.0, 0.0, 170.0),
    "neck": (0.0, 0.0, 120.0),
    "torso": (0.0, 0.0, 45.0),
    "chest": (0.0, 0.0, 45.0),
    "pelvis": (0.0, 0.0, 10.0),
    "waist": (0.0, 0.0, 25.0),
    "chassis": (0.0, 30.0, -35.0),
    "base": (0.0, 0.0, -50.0),
    "body": (0.0, 30.0, -20.0),
    "electronics": (0.0, -135.0, 55.0),
    "electrical": (0.0, -135.0, 55.0),
    "pcb": (0.0, -135.0, 55.0),
    "battery": (0.0, -90.0, -45.0),
    "power": (0.0, -90.0, -45.0),
    "sensor": (0.0, 70.0, 130.0),
    "sensors": (0.0, 70.0, 130.0),
    "camera": (0.0, 80.0, 120.0),
    "lidar": (0.0, 60.0, 150.0),
    "shell": (0.0, 55.0, 85.0),
    "frame": (0.0, 0.0, 0.0),
    "structure": (0.0, 0.0, 0.0),
    "mast": (0.0, 0.0, 150.0),
}


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------

def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def _fmt(value: float) -> str:
    """Deterministic 2-decimal formatting; never emits '-0.00' or NaN."""
    v = float(value)
    if not math.isfinite(v):
        raise ValueError("non-finite coordinate cannot be rendered")
    if abs(v) < 0.005:
        v = 0.0
    return f"{v:.2f}"


def _vec3(value, field: str, part_name: str) -> tuple:
    if not isinstance(value, (list, tuple)) or len(value) != 3 or not all(_is_number(v) for v in value):
        raise ValueError(f"part {part_name!r}: {field} must be [x, y, z] of finite numbers, got {value!r}")
    return (float(value[0]), float(value[1]), float(value[2]))


def part_center(part: dict) -> tuple:
    return _vec3(part.get("pos_mm"), "pos_mm", str(part.get("name", "?")))


def part_size(part: dict) -> tuple:
    return _vec3(part.get("size_mm"), "size_mm", str(part.get("name", "?")))


def _norm_token(text) -> str:
    return str(text or "").strip().lower().replace(" ", "_").replace("-", "_")


def _side_sign(cx: float) -> float:
    return -1.0 if cx < -1.0 else 1.0


def normalize_material(material) -> str:
    token = _norm_token(material) or "alloy_grey"
    token = _MATERIAL_ALIASES.get(token, token)
    return token if token in MATERIALS else "alloy_grey"


def material_shading(material) -> dict:
    return dict(MATERIALS[normalize_material(material)])


def is_shell_part(part: dict) -> bool:
    category = _norm_token(part.get("category"))
    layer = _norm_token(part.get("layer"))
    name = _norm_token(part.get("name"))
    return category == "shell" or layer == "shell" or "_shell" in name


def layer_rank(part: dict) -> int:
    layer = _norm_token(part.get("layer"))
    if layer in _LAYER_RANK:
        return _LAYER_RANK[layer]
    category = _norm_token(part.get("category"))
    if category in _LAYER_RANK:
        return _LAYER_RANK[category]
    if is_shell_part(part):
        return _LAYER_RANK["shell"]
    return 2


def effective_subsystem(part: dict) -> str:
    raw = _norm_token(part.get("subsystem"))
    if raw:
        return raw
    text = f"{_norm_token(part.get('name'))} {_norm_token(part.get('category'))}"
    checks = [
        ("battery", "battery"),
        ("pcb", "electronics"),
        ("wheel", "wheels"),
        ("tire", "wheels"),
        ("tyre", "wheels"),
        ("lidar", "sensors"),
        ("camera", "sensors"),
        ("imu", "electronics"),
        ("head", "head"),
        ("neck", "head"),
        ("hand", "arms"),
        ("gripper", "arms"),
        ("forearm", "arms"),
        ("upperarm", "arms"),
        ("shoulder", "arms"),
        ("elbow", "arms"),
        ("wrist", "arms"),
        ("arm", "arms"),
        ("foot", "legs"),
        ("ankle", "legs"),
        ("shin", "legs"),
        ("thigh", "legs"),
        ("knee", "legs"),
        ("hip", "legs"),
        ("leg", "legs"),
        ("chassis", "chassis"),
        ("base", "base"),
        ("mast", "sensors"),
        ("torso", "torso"),
        ("chest", "torso"),
        ("pelvis", "torso"),
        ("waist", "torso"),
    ]
    for needle, subsystem in checks:
        if needle in text:
            return subsystem
    return "generic"


# --------------------------------------------------------------------------
# Validation / loading / physics
# --------------------------------------------------------------------------

def validate_spec(spec) -> dict:
    """Validate a robot spec dict; returns it unchanged or raises ValueError."""
    if not isinstance(spec, dict):
        raise ValueError("robot spec must be a JSON object (dict)")
    parts = spec.get("parts")
    if not isinstance(parts, list) or not parts:
        raise ValueError("robot spec must contain a non-empty 'parts' list")
    for idx, part in enumerate(parts):
        if not isinstance(part, dict):
            raise ValueError(f"parts[{idx}] must be an object")
        name = part.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"parts[{idx}] must have a non-empty string 'name'")
        _vec3(part.get("pos_mm"), "pos_mm", name)
        size = _vec3(part.get("size_mm"), "size_mm", name)
        if any(v <= 0 for v in size):
            raise ValueError(f"part {name!r}: size_mm entries must all be > 0, got {size}")
        shape = _norm_token(part.get("shape") or "box")
        if shape not in SHAPES:
            raise ValueError(f"part {name!r}: unsupported shape {part.get('shape')!r}; expected one of {sorted(SHAPES)}")
        mass = part.get("mass_kg", 0.0)
        if not _is_number(mass) or float(mass) < 0:
            raise ValueError(f"part {name!r}: mass_kg must be a finite number >= 0, got {mass!r}")
        dof_info = part.get("dof_info")
        if dof_info is not None:
            if not isinstance(dof_info, dict):
                raise ValueError(f"part {name!r}: dof_info must be an object or null")
            dof = dof_info.get("dof", 0)
            if not _is_number(dof) or float(dof) < 0:
                raise ValueError(f"part {name!r}: dof_info.dof must be a finite number >= 0, got {dof!r}")
    ground = spec.get("ground_z_mm")
    if ground is not None and not _is_number(ground):
        raise ValueError(f"ground_z_mm must be a finite number, got {ground!r}")
    return spec


def load_spec(source) -> dict:
    """Accept a dict spec or a path to a JSON file; return a validated spec."""
    if isinstance(source, dict):
        return validate_spec(source)
    path = Path(source)
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    return validate_spec(data)


def compute_mass_properties(spec) -> dict:
    """Total mass, mass-weighted centre of mass, bbox and DOF totals.

    ``pos_mm`` is the part centre, so CoM is the standard mass-weighted
    average of part centres.  Deterministic and dependency-free.
    """
    spec = validate_spec(spec)
    parts = spec["parts"]
    total_mass = 0.0
    weighted = [0.0, 0.0, 0.0]
    centroid = [0.0, 0.0, 0.0]
    total_dof = 0
    subsystem_mass: dict = {}
    mins = [math.inf, math.inf, math.inf]
    maxs = [-math.inf, -math.inf, -math.inf]
    for part in parts:
        centre = part_center(part)
        size = part_size(part)
        mass = float(part.get("mass_kg", 0.0) or 0.0)
        total_mass += mass
        for axis in range(3):
            weighted[axis] += mass * centre[axis]
            centroid[axis] += centre[axis]
            mins[axis] = min(mins[axis], centre[axis] - size[axis] / 2.0)
            maxs[axis] = max(maxs[axis], centre[axis] + size[axis] / 2.0)
        dof_info = part.get("dof_info") or {}
        total_dof += int(float(dof_info.get("dof", 0) or 0))
        sub = effective_subsystem(part)
        subsystem_mass[sub] = subsystem_mass.get(sub, 0.0) + mass
    n = len(parts)
    if total_mass > 0:
        com = [w / total_mass for w in weighted]
    else:
        com = [c / n for c in centroid]
    return {
        "total_mass_kg": total_mass,
        "com_mm": com,
        "centroid_mm": [c / n for c in centroid],
        "total_dof": total_dof,
        "part_count": n,
        "bbox_min_mm": mins,
        "bbox_max_mm": maxs,
        "overall_size_mm": [maxs[i] - mins[i] for i in range(3)],
        "subsystem_mass_kg": dict(sorted(subsystem_mass.items())),
    }


# --------------------------------------------------------------------------
# Projection / painter's algorithm / explode directions
# --------------------------------------------------------------------------

def project_iso(point_mm, scale: float = 1.0, origin=(0.0, 0.0)) -> tuple:
    """Project a 3D point (mm) to 2D isometric screen coordinates."""
    x, y, z = float(point_mm[0]), float(point_mm[1]), float(point_mm[2])
    sx = (x - y) * COS30
    sy = (x + y) * SIN30 - z
    return (sx * float(scale) + float(origin[0]), sy * float(scale) + float(origin[1]))


def painter_sort_key(part: dict) -> tuple:
    """Ascending painter key: farthest parts first.

    Camera closeness for this projection is ``x + y + z`` (view vector
    ``(1, 1, 1)``); the layer rank breaks ties so internal structure is
    always painted before the shell that wraps it.
    """
    cx, cy, cz = part_center(part)
    return (cx + cy + cz, layer_rank(part))


def sort_parts_for_painting(parts) -> list:
    indexed = list(enumerate(parts))
    indexed.sort(key=lambda pair: (painter_sort_key(pair[1]), pair[0]))
    return [part for _, part in indexed]


def explode_vector_mm(part: dict, centroid_mm=None) -> tuple:
    """3D explode direction (mm at 100 % slider) for one part."""
    subsystem = effective_subsystem(part)
    cx, cy, _cz = part_center(part)
    sign = _side_sign(cx)
    if subsystem in ("arms", "arm", "upperarm", "forearm", "shoulder", "elbow", "wrist", "hand", "gripper", "links", "link"):
        return (sign * 170.0, 0.0, 35.0)
    if subsystem in ("legs", "leg", "foot", "feet", "shin", "thigh"):
        return (sign * 80.0, 0.0, -35.0)
    if subsystem in ("wheels", "wheel", "tires", "tyres"):
        return (sign * 130.0, 0.0, -25.0)
    if subsystem in _STATIC_EXPLODE:
        return _STATIC_EXPLODE[subsystem]
    category = _norm_token(part.get("category"))
    if category in ("actuator", "motor"):
        return (sign * 90.0, -40.0, 20.0)
    if is_shell_part(part):
        return _STATIC_EXPLODE["shell"]
    # Generic fallback: radially away from the assembly centroid.
    if centroid_mm is not None:
        delta = (cx - float(centroid_mm[0]), cy - float(centroid_mm[1]), _cz - float(centroid_mm[2]))
        norm = math.sqrt(sum(v * v for v in delta))
        if norm > 1e-9:
            return tuple(v / norm * 110.0 for v in delta)
    return (0.0, 0.0, 110.0)


# --------------------------------------------------------------------------
# Shape renderers (all return SVG fragment strings in screen coordinates)
# --------------------------------------------------------------------------

def _points(points) -> str:
    return " ".join(f"{_fmt(x)},{_fmt(y)}" for x, y in points)


def _polygon(points, fill, stroke, stroke_width=1.4, extra="") -> str:
    return (
        f'<polygon points="{_points(points)}" fill="{fill}" stroke="{stroke}" '
        f'stroke-width="{_fmt(stroke_width)}" stroke-linejoin="round" {extra}/>'
    )


def _box_faces(centre, size, shading, proj):
    cx, cy, cz = centre
    dx, dy, dz = (v / 2.0 for v in size)
    x0, x1, y0, y1, z0, z1 = cx - dx, cx + dx, cy - dy, cy + dy, cz - dz, cz + dz
    top = [proj(x0, y0, z1), proj(x1, y0, z1), proj(x1, y1, z1), proj(x0, y1, z1)]
    left = [proj(x0, y1, z0), proj(x1, y1, z0), proj(x1, y1, z1), proj(x0, y1, z1)]  # +Y face
    right = [proj(x1, y0, z0), proj(x1, y1, z0), proj(x1, y1, z1), proj(x1, y0, z1)]  # +X face
    stroke = shading["stroke"]
    return (
        _polygon(left, shading["left"], stroke)
        + _polygon(right, shading["right"], stroke)
        + _polygon(top, shading["top"], stroke)
    )


def _cylinder_vertical(centre, size, shading, proj, tube=False):
    cx, cy, cz = centre
    rx, ry = size[0] / 2.0, size[1] / 2.0
    z0, z1 = cz - size[2] / 2.0, cz + size[2] / 2.0
    stroke = shading["stroke"]
    fragments = []
    segments = 20
    for i in range(segments):
        a0 = 2.0 * math.pi * i / segments
        a1 = 2.0 * math.pi * (i + 1) / segments
        mid = (a0 + a1) / 2.0
        # Camera horizontal direction is (+X +Y): front faces have normal . (1,1) > 0.
        if math.cos(mid) + math.sin(mid) <= 0:
            continue
        fill = shading["left"] if math.sin(mid) >= math.cos(mid) else shading["right"]
        quad = [
            proj(cx + rx * math.cos(a0), cy + ry * math.sin(a0), z0),
            proj(cx + rx * math.cos(a1), cy + ry * math.sin(a1), z0),
            proj(cx + rx * math.cos(a1), cy + ry * math.sin(a1), z1),
            proj(cx + rx * math.cos(a0), cy + ry * math.sin(a0), z1),
        ]
        fragments.append(_polygon(quad, fill, stroke, stroke_width=0.9))
    top_pts = [
        proj(cx + rx * math.cos(2.0 * math.pi * i / 24), cy + ry * math.sin(2.0 * math.pi * i / 24), z1)
        for i in range(24)
    ]
    fragments.append(_polygon(top_pts, shading["top"], stroke))
    if tube:
        inner = [
            proj(cx + rx * 0.62 * math.cos(2.0 * math.pi * i / 24), cy + ry * 0.62 * math.sin(2.0 * math.pi * i / 24), z1)
            for i in range(24)
        ]
        fragments.append(_polygon(inner, "#0f172a", stroke))
    return "".join(fragments)


def _sphere(centre, size, shading, proj, scale):
    cx, cy, cz = centre
    sx, sy = proj(cx, cy, cz)
    rx_s = max(size[0] / 2.0, 1.0) * float(scale) * 1.12
    ry_s = max(size[2] / 2.0, 1.0) * float(scale) * 1.12
    fragments = [
        f'<ellipse cx="{_fmt(sx)}" cy="{_fmt(sy)}" rx="{_fmt(rx_s)}" ry="{_fmt(ry_s)}" '
        f'fill="{shading["right"]}" stroke="{shading["stroke"]}" stroke-width="1.4"/>',
        f'<ellipse cx="{_fmt(sx - rx_s * 0.22)}" cy="{_fmt(sy - ry_s * 0.28)}" rx="{_fmt(rx_s * 0.62)}" '
        f'ry="{_fmt(ry_s * 0.55)}" fill="{shading["top"]}" opacity="0.55" stroke="none" '
        f'transform="rotate(-25 {_fmt(sx - rx_s * 0.22)} {_fmt(sy - ry_s * 0.28)})"/>',
        f'<circle cx="{_fmt(sx - rx_s * 0.34)}" cy="{_fmt(sy - ry_s * 0.38)}" r="{_fmt(max(2.0, rx_s * 0.10))}" fill="#ffffff" opacity="0.85" stroke="none"/>',
    ]
    return "".join(fragments)


def _wheel(centre, size, shading, proj, scale):
    cx, cy, cz = centre
    rx, rz = size[0] / 2.0, size[2] / 2.0
    y0, y1 = cy - size[1] / 2.0, cy + size[1] / 2.0
    stroke = shading["stroke"]
    segments = 24

    def ring(yy, frac=1.0):
        return [
            proj(cx + rx * frac * math.cos(2.0 * math.pi * i / segments),
                 yy,
                 cz + rz * frac * math.sin(2.0 * math.pi * i / segments))
            for i in range(segments)
        ]

    fragments = [_polygon(ring(y0), shading["stroke"], stroke)]  # back face (dark)
    back, front = ring(y0), ring(y1)
    for i in range(segments):
        j = (i + 1) % segments
        fragments.append(_polygon([back[i], back[j], front[j], front[i]], shading["left"], stroke, stroke_width=0.9))
    fragments.append(_polygon(front, shading["right"], stroke))  # front (+Y) face
    # Spokes + hub on the front face.
    hub_c = proj(cx, y1 + max(1.0, size[1] * 0.02), cz)
    for k in range(6):
        ang = 2.0 * math.pi * k / 6.0 + 0.26
        tip = proj(cx + rx * 0.72 * math.cos(ang), y1 + max(1.0, size[1] * 0.02), cz + rz * 0.72 * math.sin(ang))
        fragments.append(
            f'<line x1="{_fmt(hub_c[0])}" y1="{_fmt(hub_c[1])}" x2="{_fmt(tip[0])}" y2="{_fmt(tip[1])}" '
            f'stroke="{shading["top"]}" stroke-width="{_fmt(max(1.2, scale * 4.0))}" stroke-linecap="round"/>'
        )
    hub = ring(y1 + max(1.0, size[1] * 0.02), frac=0.30)
    fragments.append(_polygon(hub, shading["top"], stroke))
    return "".join(fragments)


def _actuator(centre, size, shading, proj, scale, part):
    fragments = [_box_faces(centre, size, shading, proj)]
    cx, cy, cz = centre
    dx, dy, dz = size
    stroke = shading["stroke"]
    # Drum disc on the +X face (visible right face in this projection).
    x_face = cx + dx / 2.0 + max(1.0, dx * 0.02)
    drum = [
        proj(x_face, cy + (dy / 2.0) * 0.92 * math.cos(2.0 * math.pi * i / 24),
             cz + (dz / 2.0) * 0.92 * math.sin(2.0 * math.pi * i / 24))
        for i in range(24)
    ]
    fragments.append(_polygon(drum, shading["top"], stroke))
    hub = [
        proj(x_face + max(1.0, dx * 0.02), cy + (dy / 2.0) * 0.36 * math.cos(2.0 * math.pi * i / 20),
             cz + (dz / 2.0) * 0.36 * math.sin(2.0 * math.pi * i / 20))
        for i in range(20)
    ]
    fragments.append(_polygon(hub, shading["left"], stroke))
    # Bolt circle on the drum.
    bolt_r = max(1.6, float(scale) * 3.0)
    for k in range(6):
        ang = 2.0 * math.pi * k / 6.0
        bx, by = proj(x_face + max(2.0, dx * 0.03),
                      cy + (dy / 2.0) * 0.68 * math.cos(ang),
                      cz + (dz / 2.0) * 0.68 * math.sin(ang))
        fragments.append(f'<circle cx="{_fmt(bx)}" cy="{_fmt(by)}" r="{_fmt(bolt_r)}" fill="{shading["stroke"]}" stroke="none"/>')
    # Multi-axis units (e.g. waist) also get a smaller front drum on +Y.
    dof_info = part.get("dof_info") or {}
    axes = dof_info.get("axes") or []
    if isinstance(axes, list) and len(axes) > 1:
        y_face = cy + dy / 2.0 + max(1.0, dy * 0.02)
        front_drum = [
            proj(cx + (dx / 2.0) * 0.62 * math.cos(2.0 * math.pi * i / 24), y_face,
                 cz + (dz / 2.0) * 0.62 * math.sin(2.0 * math.pi * i / 24))
            for i in range(24)
        ]
        fragments.append(_polygon(front_drum, shading["top"], stroke))
    return "".join(fragments)


def _render_part_shape(part, proj, scale):
    centre = part_center(part)
    size = part_size(part)
    shading = material_shading(part.get("material"))
    shape = _norm_token(part.get("shape") or "box")
    if shape == "box":
        return _box_faces(centre, size, shading, proj)
    if shape == "cylinder":
        return _cylinder_vertical(centre, size, shading, proj, tube=False)
    if shape == "tube":
        return _cylinder_vertical(centre, size, shading, proj, tube=True)
    if shape == "sphere":
        return _sphere(centre, size, shading, proj, scale)
    if shape == "wheel":
        return _wheel(centre, size, shading, proj, scale)
    if shape == "actuator":
        return _actuator(centre, size, shading, proj, scale, part)
    return _box_faces(centre, size, shading, proj)  # unreachable after validation


# --------------------------------------------------------------------------
# SVG assembly
# --------------------------------------------------------------------------

def _ground_z(spec, props) -> float:
    if _is_number(spec.get("ground_z_mm")):
        return float(spec["ground_z_mm"])
    return float(props["bbox_min_mm"][2])


def _fit_transform(spec, props, width, height):
    """Return (scale, origin_x, origin_y, footprint_bounds, ground_z)."""
    ground_z = _ground_z(spec, props)
    parts = spec["parts"]
    centroid = props["centroid_mm"]
    xs0 = [part_center(p)[0] - part_size(p)[0] / 2 for p in parts]
    xs1 = [part_center(p)[0] + part_size(p)[0] / 2 for p in parts]
    ys0 = [part_center(p)[1] - part_size(p)[1] / 2 for p in parts]
    ys1 = [part_center(p)[1] + part_size(p)[1] / 2 for p in parts]
    span_x, span_y = max(xs1) - min(xs0), max(ys1) - min(ys0)
    margin = max(110.0, 0.16 * max(span_x, span_y))
    fx0, fx1 = min(xs0) - margin, max(xs1) + margin
    fy0, fy1 = min(ys0) - margin, max(ys1) + margin

    raw_points = []
    for part in parts:
        centre = part_center(part)
        size = part_size(part)
        explode = explode_vector_mm(part, centroid)
        for factor in (0.0, 1.0):
            ox, oy, oz = (centre[0] + explode[0] * factor, centre[1] + explode[1] * factor, centre[2] + explode[2] * factor)
            for sx_ in (-1, 1):
                for sy_ in (-1, 1):
                    for sz_ in (-1, 1):
                        raw_points.append(project_iso((ox + sx_ * size[0] / 2, oy + sy_ * size[1] / 2, oz + sz_ * size[2] / 2)))
    for gx, gy in ((fx0, fy0), (fx1, fy0), (fx1, fy1), (fx0, fy1)):
        raw_points.append(project_iso((gx, gy, ground_z)))
    min_sx = min(p[0] for p in raw_points)
    max_sx = max(p[0] for p in raw_points)
    min_sy = min(p[1] for p in raw_points)
    max_sy = max(p[1] for p in raw_points)
    range_x = max(max_sx - min_sx, 1.0)
    range_y = max(max_sy - min_sy, 1.0)
    pad_x, pad_y = 44.0, 56.0
    scale = min((float(width) - 2 * pad_x) / range_x, (float(height) - 2 * pad_y) / range_y)
    if not math.isfinite(scale) or scale <= 0:
        scale = 0.5
    mid_x, mid_y = (min_sx + max_sx) / 2.0, (min_sy + max_sy) / 2.0
    origin_x = float(width) / 2.0 - mid_x * scale
    origin_y = float(height) / 2.0 - mid_y * scale
    return scale, origin_x, origin_y, (fx0, fx1, fy0, fy1), ground_z


def _build_svg(spec, props, width, height):
    """Build (svg_string, meta_dict, parts_data) for a validated spec."""
    scale, origin_x, origin_y, footprint, ground_z = _fit_transform(spec, props, width, height)
    fx0, fx1, fy0, fy1 = footprint
    centroid = props["centroid_mm"]

    def proj(x, y, z):
        return project_iso((x, y, z), scale=scale, origin=(origin_x, origin_y))

    indexed_parts = list(enumerate(spec["parts"]))
    ordered = sorted(indexed_parts, key=lambda pair: (painter_sort_key(pair[1]), pair[0]))

    # --- ground plane + grid ---------------------------------------------
    ground_corners = [proj(fx0, fy0, ground_z), proj(fx1, fy0, ground_z), proj(fx1, fy1, ground_z), proj(fx0, fy1, ground_z)]
    fragments = [
        f'<polygon points="{_points(ground_corners)}" fill="#e2e8f0" fill-opacity="0.65" '
        f'stroke="#94a3b8" stroke-width="1.5" stroke-linejoin="round"/>'
    ]
    span = max(fx1 - fx0, fy1 - fy0)
    step = 1000.0
    for candidate in (50.0, 100.0, 200.0, 250.0, 500.0, 1000.0):
        step = candidate
        if span / candidate <= 24:
            break

    def _grid_values(lo, hi):
        start = math.ceil(lo / step) * step
        values = []
        v = start
        while v <= hi + 1e-9:
            values.append(v)
            v += step
        return values

    for gx in _grid_values(fx0, fx1):
        a, b = proj(gx, fy0, ground_z), proj(gx, fy1, ground_z)
        fragments.append(f'<line x1="{_fmt(a[0])}" y1="{_fmt(a[1])}" x2="{_fmt(b[0])}" y2="{_fmt(b[1])}" stroke="#94a3b8" stroke-opacity="0.35" stroke-width="1"/>')
    for gy in _grid_values(fy0, fy1):
        a, b = proj(fx0, gy, ground_z), proj(fx1, gy, ground_z)
        fragments.append(f'<line x1="{_fmt(a[0])}" y1="{_fmt(a[1])}" x2="{_fmt(b[0])}" y2="{_fmt(b[1])}" stroke="#94a3b8" stroke-opacity="0.35" stroke-width="1"/>')

    # --- axis triad at the front ground corner ---------------------------
    ax0, ay0 = fx0 + (fx1 - fx0) * 0.02, fy0 + (fy1 - fy0) * 0.02
    axis_len = max(60.0, 0.07 * span)
    axis_origin = proj(ax0, ay0, ground_z)
    for label, tip3, colour in (
        ("X", (ax0 + axis_len, ay0, ground_z), "#ea580c"),
        ("Y", (ax0, ay0 + axis_len, ground_z), "#0891b2"),
        ("Z", (ax0, ay0, ground_z + axis_len), "#16a34a"),
    ):
        tip = proj(*tip3)
        fragments.append(f'<line x1="{_fmt(axis_origin[0])}" y1="{_fmt(axis_origin[1])}" x2="{_fmt(tip[0])}" y2="{_fmt(tip[1])}" stroke="{colour}" stroke-width="2.5" stroke-linecap="round"/>')
        fragments.append(f'<text x="{_fmt(tip[0] + 5)}" y="{_fmt(tip[1] - 5)}" font-size="15" font-weight="700" fill="{colour}">{label}</text>')

    # --- parts, painter order ---------------------------------------------
    parts_data = []
    data_by_original_index = {}
    for original_index, part in enumerate(spec["parts"]):
        centre = part_center(part)
        size = part_size(part)
        explode = explode_vector_mm(part, centroid)
        explode_screen = project_iso(explode, scale=scale, origin=(0.0, 0.0))
        dof_info = part.get("dof_info")
        record = {
            "id": original_index,
            "name": str(part.get("name")),
            "category": str(part.get("category", "")),
            "subsystem": effective_subsystem(part),
            "layer": str(part.get("layer", "")),
            "is_shell": bool(is_shell_part(part)),
            "shape": _norm_token(part.get("shape") or "box"),
            "material": normalize_material(part.get("material")),
            "pos_mm": [centre[0], centre[1], centre[2]],
            "size_mm": [size[0], size[1], size[2]],
            "mass_kg": float(part.get("mass_kg", 0.0) or 0.0),
            "dof_info": dof_info if isinstance(dof_info, dict) else None,
            "description": str(part.get("description", "")),
            "explode_vec_mm": [explode[0], explode[1], explode[2]],
            "explode_dx": explode_screen[0],
            "explode_dy": explode_screen[1],
        }
        parts_data.append(record)
        data_by_original_index[original_index] = record

    for original_index, part in ordered:
        record = data_by_original_index[original_index]
        name_attr = html.escape(record["name"], quote=True)
        shape_svg = _render_part_shape(part, proj, scale)
        fragments.append(
            f'<g class="part" data-part-index="{original_index}" data-name="{name_attr}" '
            f'data-subsystem="{html.escape(record["subsystem"], quote=True)}" '
            f'data-is-shell="{"1" if record["is_shell"] else "0"}" '
            f'data-explode-dx="{_fmt(record["explode_dx"])}" data-explode-dy="{_fmt(record["explode_dy"])}" '
            f'tabindex="0" role="button" aria-label="{name_attr}">{shape_svg}</g>'
        )

    # --- centre of mass + plumb line (above parts, pointer-transparent) ---
    com = props["com_mm"]
    com_screen = proj(com[0], com[1], com[2])
    ground_screen = proj(com[0], com[1], ground_z)
    marker_r = 14.0
    fragments.append(
        f'<line id="com-plumb-line" x1="{_fmt(com_screen[0])}" y1="{_fmt(com_screen[1])}" '
        f'x2="{_fmt(ground_screen[0])}" y2="{_fmt(ground_screen[1])}" stroke="#dc2626" '
        f'stroke-width="3.5" stroke-dasharray="8 5" pointer-events="none"/>'
    )
    fragments.append(
        f'<g id="com-ground-marker" pointer-events="none">'
        f'<circle cx="{_fmt(ground_screen[0])}" cy="{_fmt(ground_screen[1])}" r="8" fill="none" stroke="#dc2626" stroke-width="3"/>'
        f'<line x1="{_fmt(ground_screen[0] - 13)}" y1="{_fmt(ground_screen[1])}" x2="{_fmt(ground_screen[0] + 13)}" y2="{_fmt(ground_screen[1])}" stroke="#dc2626" stroke-width="2.5"/>'
        f'<line x1="{_fmt(ground_screen[0])}" y1="{_fmt(ground_screen[1] - 13)}" x2="{_fmt(ground_screen[0])}" y2="{_fmt(ground_screen[1] + 13)}" stroke="#dc2626" stroke-width="2.5"/>'
        f"</g>"
    )
    fragments.append(
        f'<g id="com-marker" pointer-events="none">'
        f'<polygon points="{_fmt(com_screen[0])},{_fmt(com_screen[1] - marker_r)} {_fmt(com_screen[0] + marker_r)},{_fmt(com_screen[1])} '
        f'{_fmt(com_screen[0])},{_fmt(com_screen[1] + marker_r)} {_fmt(com_screen[0] - marker_r)},{_fmt(com_screen[1])}" '
        f'fill="#dc2626" stroke="#ffffff" stroke-width="2"/>'
        f'<circle cx="{_fmt(com_screen[0])}" cy="{_fmt(com_screen[1])}" r="3.5" fill="#ffffff"/>'
        f'<text x="{_fmt(com_screen[0] + 20)}" y="{_fmt(com_screen[1] - 14)}" font-size="16" font-weight="700" fill="#991b1b" '
        f'style="paint-order:stroke" stroke="#ffffff" stroke-width="4">CoM · {_fmt(props["total_mass_kg"])} kg</text>'
        f"</g>"
    )

    svg = (
        f'<svg id="anatomy-svg" viewBox="0 0 {int(width)} {int(height)}" width="100%" style="height:auto;display:block" '
        f'role="img" aria-label="Interactive isometric anatomy cutaway" preserveAspectRatio="xMidYMid meet">'
        + "".join(fragments)
        + "</svg>"
    )
    meta = {
        "scale": scale,
        "origin_x": origin_x,
        "origin_y": origin_y,
        "cos30": COS30,
        "sin30": SIN30,
        "ground_z_mm": ground_z,
        "total_mass_kg": props["total_mass_kg"],
        "com_mm": [com[0], com[1], com[2]],
        "com_screen": [com_screen[0], com_screen[1]],
        "ground_com_screen": [ground_screen[0], ground_screen[1]],
        "total_dof": props["total_dof"],
        "part_count": props["part_count"],
        "overall_size_mm": props["overall_size_mm"],
        "bbox_min_mm": props["bbox_min_mm"],
        "bbox_max_mm": props["bbox_max_mm"],
    }
    if "NaN" in svg or "Infinity" in svg:
        raise ValueError("rendered SVG contains a non-finite value")
    return svg, meta, parts_data


def render_svg(spec, width=1240, height=920) -> str:
    """Render just the inline SVG fragment (no HTML page) for a spec."""
    spec = validate_spec(spec)
    props = compute_mass_properties(spec)
    svg, _meta, _data = _build_svg(spec, props, int(width), int(height))
    return svg


# --------------------------------------------------------------------------
# Standalone HTML page
# --------------------------------------------------------------------------

_PAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
:root{--ink:#0f172a;--muted:#64748b;--accent:#ea580c;--cyan:#0891b2;--panel:#ffffff;--bg:#eef2f6;--line:#cbd5e1}
*{box-sizing:border-box}
body{margin:0;font-family:system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;background:var(--bg);color:var(--ink)}
header{background:var(--panel);border-bottom:3px solid var(--accent);padding:16px 22px}
header h1{margin:0;font-size:22px;letter-spacing:.2px}
header p{margin:5px 0 0;color:var(--muted);font-size:13.5px}
main{display:flex;gap:16px;padding:16px;align-items:flex-start;max-width:1500px;margin:0 auto}
.stage{flex:1 1 auto;min-width:0;background:linear-gradient(180deg,#f8fafc,#e8eef4);border:1px solid var(--line);border-radius:14px;padding:10px}
aside{flex:0 0 330px;width:330px;background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:16px;position:sticky;top:16px}
.controls{display:flex;flex-wrap:wrap;gap:14px;align-items:center;background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:12px 16px;margin-bottom:12px;font-size:14px}
.controls input[type=range]{accent-color:var(--accent);width:210px}
.controls button{background:var(--accent);color:#fff;border:0;border-radius:8px;padding:7px 13px;font-weight:600;cursor:pointer}
.controls button:hover{background:#c2410c}
.controls label{display:inline-flex;gap:7px;align-items:center;cursor:pointer}
output{font-weight:700;color:var(--accent);min-width:44px}
aside h2{margin:2px 0 4px;font-size:18px}
aside h3{margin:16px 0 6px;font-size:13px;text-transform:uppercase;letter-spacing:.8px;color:var(--cyan)}
.kicker{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.8px}
dl{display:grid;grid-template-columns:118px 1fr;gap:5px 10px;margin:8px 0;font-size:13.5px}
dt{color:var(--muted)}dd{margin:0;font-weight:600;word-break:break-word}
.summary-grid{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:10px 0}
.stat{background:#f1f5f9;border:1px solid var(--line);border-radius:10px;padding:9px}
.stat .v{font-size:17px;font-weight:800}
.stat .k{font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.6px}
ul.subs{margin:6px 0;padding-left:18px;font-size:13.5px}
ul.subs li{margin:3px 0}
select{width:100%;padding:8px;border:1px solid var(--line);border-radius:8px;font-size:14px;background:#fff}
.part{cursor:pointer;transition:opacity .25s ease}
.part:hover{filter:brightness(1.07)}
.part:focus{outline:none}
body.xray-on .part[data-is-shell="1"]{opacity:.15}
.part.selected polygon,.part.selected circle,.part.selected ellipse,.part.selected line{stroke:#dc2626!important;stroke-width:3.2}
footer{max-width:1500px;margin:0 auto;padding:0 16px 22px;color:var(--muted);font-size:12.5px}
@media (max-width:900px){main{flex-direction:column}aside{width:100%;flex:none;position:static}}
</style>
</head>
<body>
<header>
<h1>__TITLE__</h1>
<p>__SUBTITLE__</p>
</header>
<main>
<section class="stage">
<div class="controls">
<label for="explode-slider">Explode <input type="range" id="explode-slider" min="0" max="100" step="1" value="0"></label>
<output id="explode-value">0%</output>
<label><input type="checkbox" id="xray-toggle"> X-Ray Cutaway (shell 15%)</label>
<button type="button" id="reset-view">Reset view</button>
</div>
__SVG__
</section>
<aside id="inspector-panel">
<div class="kicker">Assembly Inspector</div>
<h2 id="insp-name">Assembly summary</h2>
<div class="summary-grid">
<div class="stat"><div class="v" id="stat-mass">__TOTAL_MASS__ kg</div><div class="k">Total mass</div></div>
<div class="stat"><div class="v" id="stat-dof">__TOTAL_DOF__</div><div class="k">DOF</div></div>
<div class="stat"><div class="v" id="stat-parts">__PART_COUNT__</div><div class="k">Parts</div></div>
<div class="stat"><div class="v" id="stat-height" style="font-size:13px;padding-top:3px">__OVERALL_DIM__</div><div class="k">Overall X×Y×Z mm</div></div>
</div>
<label for="part-picker" class="kicker">Select part</label>
<select id="part-picker"><option value="-1">Assembly summary</option>__PART_OPTIONS__</select>
<dl>
<dt>Subsystem</dt><dd id="insp-subsystem">—</dd>
<dt>Category</dt><dd id="insp-category">—</dd>
<dt>Shape</dt><dd id="insp-shape">—</dd>
<dt>Material</dt><dd id="insp-material">—</dd>
<dt>Dimensions</dt><dd id="insp-dims">—</dd>
<dt>Mass</dt><dd id="insp-mass">—</dd>
<dt>Position (centre)</dt><dd id="insp-pos">—</dd>
<dt>Actuation / DOF</dt><dd id="insp-dof">—</dd>
<dt>Centre of mass</dt><dd id="sum-com">__COM_TEXT__</dd>
</dl>
<p id="insp-desc" style="color:#475569;font-size:13.5px;line-height:1.45"></p>
<h3>Mass by subsystem</h3>
<ul class="subs" id="subsystem-breakdown">__SUBSYSTEM_ROWS__</ul>
</aside>
</main>
<footer>ForgeBot-OS anatomy renderer · True isometric projection (cos30° / sin30°) · Painter's-algorithm depth sort · Frame: +X lateral, +Y forward, +Z up · Positions are part centres in mm. Click any part (or use the picker) to inspect it; drag Explode to separate subsystems; enable X-Ray to fade shell parts to 15%.</footer>
<script type="application/json" id="parts-data">__PARTS_JSON__</script>
<script type="application/json" id="assembly-meta">__META_JSON__</script>
<script>
(function(){
"use strict";
var PARTS=JSON.parse(document.getElementById("parts-data").textContent);
var META=JSON.parse(document.getElementById("assembly-meta").textContent);
var ASSEMBLY_NAME=__ASSEMBLY_NAME_JSON__;
var slider=document.getElementById("explode-slider");
var sliderOut=document.getElementById("explode-value");
var xray=document.getElementById("xray-toggle");
var picker=document.getElementById("part-picker");
var groups=Array.prototype.slice.call(document.querySelectorAll(".part"));
function fmt(n,d){return Number(n).toFixed(d===undefined?2:d);}
function project(p){return [META.origin_x+(p[0]-p[1])*META.cos30*META.scale, META.origin_y+((p[0]+p[1])*META.sin30-p[2])*META.scale];}
function setText(id,v){document.getElementById(id).textContent=v;}
function dofText(p){
  var d=p.dof_info;
  if(!d||!d.dof){return "0 DOF - fixed link";}
  var s=d.dof+" DOF";
  if(d.axes&&d.axes.length){s+=" ("+d.axes.join(", ")+")";}
  if(d.torque_nm_peak!==undefined){s+=" - peak "+fmt(d.torque_nm_peak,1)+" Nm";}
  if(d.torque_nm_rated!==undefined){s+=" / rated "+fmt(d.torque_nm_rated,1)+" Nm";}
  return s;
}
function selectPart(idx){
  groups.forEach(function(g){g.classList.toggle("selected", idx>=0 && Number(g.getAttribute("data-part-index"))===idx);});
  picker.value=String(idx);
  if(idx<0){
    setText("insp-name",ASSEMBLY_NAME);
    setText("insp-subsystem","all subsystems");
    setText("insp-category","assembly");
    setText("insp-shape","-");
    setText("insp-material","-");
    setText("insp-dims",META.overall_size_mm.map(function(v){return fmt(v,1);}).join(" x ")+" mm");
    setText("insp-mass",fmt(META.total_mass_kg,2)+" kg");
    setText("insp-pos","CoM "+META.com_mm.map(function(v){return fmt(v,1);}).join(", ")+" mm (plumb line on model)");
    setText("insp-dof",META.total_dof+" DOF total");
    setText("insp-desc","Click a part on the model (or use the picker) to inspect its dimensions, mass, material and actuation.");
    return;
  }
  var p=PARTS[idx];
  var share=META.total_mass_kg>0?(100*p.mass_kg/META.total_mass_kg):0;
  setText("insp-name",p.name);
  setText("insp-subsystem",p.subsystem||"-");
  setText("insp-category",p.category||"-");
  setText("insp-shape",p.shape||"-");
  setText("insp-material",p.material||"-");
  setText("insp-dims",p.size_mm.map(function(v){return fmt(v,1);}).join(" x ")+" mm");
  setText("insp-mass",fmt(p.mass_kg,2)+" kg ("+fmt(share,1)+"%)");
  setText("insp-pos",p.pos_mm.map(function(v){return fmt(v,1);}).join(", ")+" mm");
  setText("insp-dof",dofText(p));
  setText("insp-desc",p.description||"");
}
function updateExplode(){
  var f=Number(slider.value)/100;
  sliderOut.textContent=slider.value+"%";
  groups.forEach(function(g){
    var dx=Number(g.getAttribute("data-explode-dx"))*f;
    var dy=Number(g.getAttribute("data-explode-dy"))*f;
    g.setAttribute("transform","translate("+fmt(dx,2)+" "+fmt(dy,2)+")");
  });
  var total=0,sx=0,sy=0,sz=0;
  PARTS.forEach(function(p){
    total+=p.mass_kg;
    sx+=p.mass_kg*(p.pos_mm[0]+p.explode_vec_mm[0]*f);
    sy+=p.mass_kg*(p.pos_mm[1]+p.explode_vec_mm[1]*f);
    sz+=p.mass_kg*(p.pos_mm[2]+p.explode_vec_mm[2]*f);
  });
  if(total>0){
    var com=[sx/total,sy/total,sz/total];
    var cs=project(com);
    var gs=project([com[0],com[1],META.ground_z_mm]);
    var mdx=cs[0]-META.com_screen[0], mdy=cs[1]-META.com_screen[1];
    var gdx=gs[0]-META.ground_com_screen[0], gdy=gs[1]-META.ground_com_screen[1];
    document.getElementById("com-marker").setAttribute("transform","translate("+fmt(mdx,2)+" "+fmt(mdy,2)+")");
    document.getElementById("com-ground-marker").setAttribute("transform","translate("+fmt(gdx,2)+" "+fmt(gdy,2)+")");
    var line=document.getElementById("com-plumb-line");
    line.setAttribute("x1",fmt(cs[0],2));line.setAttribute("y1",fmt(cs[1],2));
    line.setAttribute("x2",fmt(gs[0],2));line.setAttribute("y2",fmt(gs[1],2));
  }
}
groups.forEach(function(g){
  var idx=Number(g.getAttribute("data-part-index"));
  g.addEventListener("click",function(){selectPart(idx);});
  g.addEventListener("keydown",function(ev){
    if(ev.key==="Enter"||ev.key===" "){ev.preventDefault();selectPart(idx);}
  });
});
picker.addEventListener("change",function(){selectPart(Number(picker.value));});
slider.addEventListener("input",updateExplode);
xray.addEventListener("change",function(){document.body.classList.toggle("xray-on",xray.checked);});
document.getElementById("reset-view").addEventListener("click",function(){
  slider.value="0";xray.checked=false;document.body.classList.remove("xray-on");
  updateExplode();selectPart(-1);
});
updateExplode();
selectPart(-1);
})();
</script>
</body>
</html>
"""


def _safe_json_for_script(data) -> str:
    text = json.dumps(data, ensure_ascii=False, sort_keys=True)
    return text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def render_html(spec, title=None, width=1240, height=920) -> str:
    """Render a complete standalone interactive HTML page for a spec dict."""
    spec = validate_spec(spec)
    props = compute_mass_properties(spec)
    svg, meta, parts_data = _build_svg(spec, props, int(width), int(height))
    assembly_name = str(spec.get("name") or "ForgeBot-OS assembly")
    page_title = str(title) if title else str(spec.get("title") or f"{assembly_name} — isometric anatomy cutaway")
    archetype = str(spec.get("archetype") or "generic")
    subtitle = (
        f"{html.escape(assembly_name)} · archetype: {html.escape(archetype)} · "
        f"{props['part_count']} parts · {fmt_mass(props['total_mass_kg'])} kg · "
        f"CoM ({', '.join(_fmt(v) for v in props['com_mm'])} mm)"
    )
    overall = " × ".join(_fmt(v).rstrip("0").rstrip(".") for v in props["overall_size_mm"])
    subsystem_rows = "".join(
        f"<li><strong>{html.escape(name)}</strong> — {_fmt(mass)} kg"
        + (f" ({_fmt(100.0 * mass / props['total_mass_kg'])}%)" if props["total_mass_kg"] > 0 else "")
        + "</li>"
        for name, mass in props["subsystem_mass_kg"].items()
    )
    part_options = "".join(
        f'<option value="{record["id"]}">{html.escape(record["name"])}</option>' for record in parts_data
    )
    page = _PAGE_TEMPLATE
    replacements = {
        "__TITLE__": html.escape(page_title),
        "__SUBTITLE__": subtitle,
        "__SVG__": svg,
        "__TOTAL_MASS__": _fmt(props["total_mass_kg"]),
        "__TOTAL_DOF__": str(props["total_dof"]),
        "__PART_COUNT__": str(props["part_count"]),
        "__OVERALL_DIM__": html.escape(overall),
        "__COM_TEXT__": html.escape(", ".join(_fmt(v) for v in props["com_mm"]) + " mm"),
        "__PART_OPTIONS__": part_options,
        "__SUBSYSTEM_ROWS__": subsystem_rows,
        "__PARTS_JSON__": _safe_json_for_script(parts_data),
        "__META_JSON__": _safe_json_for_script(meta),
        "__ASSEMBLY_NAME_JSON__": _safe_json_for_script(assembly_name),
    }
    for token, value in replacements.items():
        page = page.replace(token, value)
    if "NaN" in page or "Infinity" in page:
        raise ValueError("rendered HTML contains a non-finite value")
    return page


def fmt_mass(value: float) -> str:
    return _fmt(float(value))


def generate_html(source, output_path, title=None, width=1240, height=920) -> Path:
    """Load a spec (dict or JSON path), render HTML and write it to disk."""
    spec = load_spec(source)
    page = render_html(spec, title=title, width=width, height=height)
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="ForgeBot-OS: render an interactive isometric anatomy cutaway from a robot JSON spec."
    )
    parser.add_argument("input", help="Path to a robot assembly JSON spec (with a 'parts' list).")
    parser.add_argument("-o", "--output", default=None, help="Output HTML path (default: <input-stem>_anatomy.html).")
    parser.add_argument("--title", default=None, help="Optional page title override.")
    parser.add_argument("--width", type=int, default=1240, help="SVG viewBox width (default 1240).")
    parser.add_argument("--height", type=int, default=920, help="SVG viewBox height (default 920).")
    args = parser.parse_args(argv)
    spec_path = Path(args.input)
    output = Path(args.output) if args.output else spec_path.with_name(spec_path.stem + "_anatomy.html")
    spec = load_spec(spec_path)
    props = compute_mass_properties(spec)
    out_path = generate_html(spec, output, title=args.title, width=args.width, height=args.height)
    print(f"wrote {out_path}")
    print(f"parts={props['part_count']} total_mass_kg={props['total_mass_kg']:.2f} "
          f"com_mm={[round(v, 2) for v in props['com_mm']]} total_dof={props['total_dof']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
