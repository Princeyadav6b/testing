"""ForgeBot-OS parametric CAD engine + cross-domain mechanical audit (Day 2).

Pure Python 3 standard library only.  Two halves:

1. **Parametric mesh library** — precision triangle meshes (``vertices``,
   ``faces``, ``normals`` in mm, counter-clockwise outward winding) for
   real robotics hardware: QDD actuators, harmonic-drive actuators,
   hollow structural tubes (circular / rectangular), chamfered chassis
   hulls, and DIN 912 bolt patterns.  Actuators/hulls are built as
   surfaces of revolution / ring lofts, so every primitive is a single
   watertight manifold solid with an exactly computable signed volume.

2. **Cross-domain mechanical audit** — ``audit_mechanical_assembly``
   closes the CAD<->electronics<->structure loop on any ForgeBot-OS
   ``robot_spec.json`` (the Day 1 format: ``parts`` with ``pos_mm``
   centre, ``size_mm``, ``mass_kg``, ``shape``, ``material``,
   ``category``, ``subsystem``, ``dof_info``):

   * connectivity / floating parts (bbox proximity graph),
   * severe solid-to-solid interference (with documented exemptions
     for shell overlays, enclosure containment, internal routing and
     joint-flange seating),
   * PCB / battery enclosure fit (>= 2 mm wall clearance to the parent
     torso/chassis envelope; external backpack-style mounts instead
     checked for a <= 10 mm mounting gap),
   * DFM checks (minimum wall thickness, cable-channel rules),
   * a complete fastener BOM (DIN 912 M3-M6 counts + tightening torques).

All audit output is plain JSON-serialisable data (dicts/lists/numbers).
"""
from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path

__all__ = [
    "BOLT_SPECS",
    "make_mesh",
    "compute_face_normals",
    "mesh_volume",
    "mesh_surface_area",
    "validate_mesh",
    "is_watertight",
    "translate_mesh",
    "transform_mesh",
    "merge_meshes",
    "box_mesh",
    "cylinder_mesh",
    "sphere_mesh",
    "qdd_actuator_mesh",
    "harmonic_actuator_mesh",
    "structural_tube_mesh",
    "beveled_chassis_mesh",
    "bolt_pattern",
    "bolt_mesh",
    "audit_mechanical_assembly",
]

# ---------------------------------------------------------------------------
# DIN 912 socket-head cap screw data (ISO coarse pitch, property class 8.8,
# nominal dry tightening torque).  clearance hole = medium-fit ISO 273.
# ---------------------------------------------------------------------------
BOLT_SPECS = {
    "M3": {"diameter_mm": 3.0, "pitch_mm": 0.5, "head_diameter_mm": 5.5, "head_height_mm": 3.0,
           "socket_size_mm": 2.5, "clearance_hole_mm": 3.4, "torque_nm": 1.29, "default_count": 4},
    "M4": {"diameter_mm": 4.0, "pitch_mm": 0.7, "head_diameter_mm": 7.0, "head_height_mm": 4.0,
           "socket_size_mm": 3.0, "clearance_hole_mm": 4.5, "torque_nm": 2.95, "default_count": 4},
    "M5": {"diameter_mm": 5.0, "pitch_mm": 0.8, "head_diameter_mm": 8.5, "head_height_mm": 5.0,
           "socket_size_mm": 4.0, "clearance_hole_mm": 5.5, "torque_nm": 5.9, "default_count": 6},
    "M6": {"diameter_mm": 6.0, "pitch_mm": 1.0, "head_diameter_mm": 10.0, "head_height_mm": 6.0,
           "socket_size_mm": 5.0, "clearance_hole_mm": 6.6, "torque_nm": 10.1, "default_count": 6},
}

_INTERNAL_CATEGORIES = {"pcb", "electronics", "sensor", "sensors", "cable", "wiring", "battery"}


# ---------------------------------------------------------------------------
# Vector helpers
# ---------------------------------------------------------------------------

def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _length(v):
    return math.sqrt(_dot(v, v))


def _check_positive(name, value):
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(float(value)) or float(value) <= 0:
        raise ValueError(f"{name} must be a finite number > 0, got {value!r}")
    return float(value)


# ---------------------------------------------------------------------------
# Mesh core
# ---------------------------------------------------------------------------

def compute_face_normals(vertices, faces):
    """Unit outward normal per triangular face. Raises on degenerate faces."""
    normals = []
    for face in faces:
        a, b, c = (vertices[face[0]], vertices[face[1]], vertices[face[2]])
        n = _cross(_sub(b, a), _sub(c, a))
        length = _length(n)
        if length == 0.0 or not math.isfinite(length):
            raise ValueError(f"degenerate face cannot be normalised: {face}")
        normals.append([n[0] / length, n[1] / length, n[2] / length])
    return normals


def make_mesh(name, vertices, faces, metadata=None):
    """Build a validated mesh dict: vertices/faces/normals + metadata."""
    verts = [[float(v[0]), float(v[1]), float(v[2])] for v in vertices]
    tris = []
    for face in faces:
        idx = [int(face[0]), int(face[1]), int(face[2])]
        if len(set(idx)) != 3:
            raise ValueError(f"{name}: face with repeated index {face}")
        if any(i < 0 or i >= len(verts) for i in idx):
            raise ValueError(f"{name}: face index out of range {face} (vertex_count={len(verts)})")
        tris.append(idx)
    if not verts or not tris:
        raise ValueError(f"{name}: mesh needs at least one vertex and one face")
    normals = compute_face_normals(verts, tris)
    return {
        "name": str(name),
        "vertices": verts,
        "faces": tris,
        "normals": normals,
        "metadata": dict(metadata or {}),
    }


def mesh_volume(mesh) -> float:
    """Signed volume (mm^3) by the divergence theorem; > 0 for outward winding."""
    verts = mesh["vertices"]
    total = 0.0
    for a, b, c in mesh["faces"]:
        total += _dot(verts[a], _cross(verts[b], verts[c]))
    return total / 6.0


def mesh_surface_area(mesh) -> float:
    verts = mesh["vertices"]
    total = 0.0
    for a, b, c in mesh["faces"]:
        total += 0.5 * _length(_cross(_sub(verts[b], verts[a]), _sub(verts[c], verts[a])))
    return total


def validate_mesh(mesh) -> dict:
    """Structural report: counts, signed volume, area, edge-manifold watertightness."""
    verts = mesh["vertices"]
    faces = mesh["faces"]
    edge_counts = Counter()
    degenerate = 0
    for a, b, c in faces:
        for u, v in ((a, b), (b, c), (c, a)):
            edge_counts[(min(u, v), max(u, v))] += 1
        area2 = _length(_cross(_sub(verts[b], verts[a]), _sub(verts[c], verts[a])))
        if area2 <= 1e-12:
            degenerate += 1
    edge_histogram = Counter(edge_counts.values())
    watertight = bool(edge_counts) and all(count == 2 for count in edge_counts.values()) and degenerate == 0
    return {
        "name": mesh.get("name", ""),
        "vertex_count": len(verts),
        "face_count": len(faces),
        "edge_count": len(edge_counts),
        "volume_mm3": mesh_volume(mesh),
        "surface_area_mm2": mesh_surface_area(mesh),
        "degenerate_faces": degenerate,
        "edge_face_histogram": {str(k): v for k, v in sorted(edge_histogram.items())},
        "watertight": watertight,
    }


def is_watertight(mesh) -> bool:
    return validate_mesh(mesh)["watertight"]


def translate_mesh(mesh, offset_mm):
    ox, oy, oz = (float(offset_mm[0]), float(offset_mm[1]), float(offset_mm[2]))
    moved = [[v[0] + ox, v[1] + oy, v[2] + oz] for v in mesh["vertices"]]
    return make_mesh(mesh.get("name", "mesh"), moved, mesh["faces"], mesh.get("metadata"))


def transform_mesh(mesh, matrix, offset_mm=(0.0, 0.0, 0.0)):
    """Apply a 3x3 rotation matrix (rows) + offset; normals are recomputed."""
    rows = [[float(matrix[r][c]) for c in range(3)] for r in range(3)]
    off = [float(offset_mm[0]), float(offset_mm[1]), float(offset_mm[2])]
    moved = []
    for v in mesh["vertices"]:
        moved.append([
            rows[0][0] * v[0] + rows[0][1] * v[1] + rows[0][2] * v[2] + off[0],
            rows[1][0] * v[0] + rows[1][1] * v[1] + rows[1][2] * v[2] + off[1],
            rows[2][0] * v[0] + rows[2][1] * v[1] + rows[2][2] * v[2] + off[2],
        ])
    return make_mesh(mesh.get("name", "mesh"), moved, mesh["faces"], mesh.get("metadata"))


def merge_meshes(meshes, name="merged"):
    """Concatenate disjoint solids into one mesh dict (indices re-based)."""
    vertices = []
    faces = []
    parts_meta = []
    for mesh in meshes:
        base = len(vertices)
        vertices.extend(mesh["vertices"])
        faces.extend([[i + base for i in face] for face in mesh["faces"]])
        parts_meta.append({"name": mesh.get("name", ""), "vertex_offset": base, "face_count": len(mesh["faces"])})
    return make_mesh(name, vertices, faces, {"components": parts_meta})


def _lathe_mesh(name, profile, segments=32, metadata=None):
    """Surface of revolution about +Z from an (r, z) profile.

    Profile points with r == 0 become a single shared axis vertex (clean
    pole fans, no degenerate slivers).  The profile is traversed
    bottom-axis -> outward -> up -> inward -> top-axis, which with the
    quad winding below yields outward normals for convex steps, cup
    cavities and top/bottom caps alike.
    """
    profile = [(float(r), float(z)) for r, z in profile]
    if len(profile) < 3:
        raise ValueError(f"{name}: lathe profile needs >= 3 points")
    if any(r < 0 or not math.isfinite(r) or not math.isfinite(z) for r, z in profile):
        raise ValueError(f"{name}: profile radii must be finite and >= 0")
    segments = int(segments)
    if segments < 8:
        raise ValueError(f"{name}: segments must be >= 8")
    vertices = []
    rings = []
    for r, z in profile:
        if r == 0.0:
            idx = len(vertices)
            vertices.append([0.0, 0.0, z])
            rings.append([idx] * segments)
        else:
            ring = []
            for k in range(segments):
                theta = 2.0 * math.pi * k / segments
                ring.append(len(vertices))
                vertices.append([r * math.cos(theta), r * math.sin(theta), z])
            rings.append(ring)
    faces = []
    for i in range(len(profile) - 1):
        for k in range(segments):
            k2 = (k + 1) % segments
            a, b = rings[i][k], rings[i][k2]
            c, d = rings[i + 1][k2], rings[i + 1][k]
            if a == b and c != d:
                faces.append((a, c, d))
            elif c == d and a != b:
                faces.append((a, b, c))
            elif a != b and c != d:
                faces.append((a, b, c))
                faces.append((a, c, d))
    return make_mesh(name, vertices, faces, metadata)


def _ring_quad_faces(faces, lower, upper):
    """Quads between two equal-length CCW rings (lower z -> upper z)."""
    n = len(lower)
    for k in range(n):
        k2 = (k + 1) % n
        a, b, c, d = lower[k], lower[k2], upper[k2], upper[k]
        faces.append((a, b, c))
        faces.append((a, c, d))


# ---------------------------------------------------------------------------
# Basic primitives (also used by the URDF/OBJ exporter for spec parts)
# ---------------------------------------------------------------------------

def box_mesh(size_mm, centre_mm=(0.0, 0.0, 0.0), name="box"):
    dx, dy, dz = (_check_positive("size_mm[%d]" % i, size_mm[i]) for i in range(3))
    cx, cy, cz = (float(centre_mm[0]), float(centre_mm[1]), float(centre_mm[2]))
    hx, hy, hz = dx / 2.0, dy / 2.0, dz / 2.0
    # CCW seen from +Z: (+,-) -> (+,+) -> (-,+) -> (-,-)
    corners_x_y = [(hx, -hy), (hx, hy), (-hx, hy), (-hx, -hy)]
    vertices = []
    bottom, top = [], []
    for x, y in corners_x_y:
        bottom.append(len(vertices)); vertices.append([cx + x, cy + y, cz - hz])
    for x, y in corners_x_y:
        top.append(len(vertices)); vertices.append([cx + x, cy + y, cz + hz])
    faces = []
    _ring_quad_faces(faces, bottom, top)
    faces.append((top[0], top[1], top[2])); faces.append((top[0], top[2], top[3]))
    faces.append((bottom[0], bottom[2], bottom[1])); faces.append((bottom[0], bottom[3], bottom[2]))
    return make_mesh(name, vertices, faces, {"size_mm": [dx, dy, dz], "centre_mm": [cx, cy, cz]})


def cylinder_mesh(radius_mm=None, height_mm=100.0, centre_mm=(0.0, 0.0, 0.0), segments=32,
                  radius_x_mm=None, radius_y_mm=None, name="cylinder"):
    height = _check_positive("height_mm", height_mm)
    rx = _check_positive("radius_x_mm", radius_x_mm if radius_x_mm is not None else radius_mm)
    ry = _check_positive("radius_y_mm", radius_y_mm if radius_y_mm is not None else radius_mm)
    cx, cy, cz = (float(centre_mm[0]), float(centre_mm[1]), float(centre_mm[2]))
    segments = int(segments)
    vertices = [[cx, cy, cz - height / 2.0]]
    bottom = []
    for k in range(segments):
        t = 2.0 * math.pi * k / segments
        bottom.append(len(vertices))
        vertices.append([cx + rx * math.cos(t), cy + ry * math.sin(t), cz - height / 2.0])
    top = []
    for k in range(segments):
        t = 2.0 * math.pi * k / segments
        top.append(len(vertices))
        vertices.append([cx + rx * math.cos(t), cy + ry * math.sin(t), cz + height / 2.0])
    top_centre = len(vertices)
    vertices.append([cx, cy, cz + height / 2.0])
    faces = []
    for k in range(segments):
        k2 = (k + 1) % segments
        faces.append((0, bottom[k2], bottom[k]))                    # bottom fan (-Z)
        faces.append((bottom[k], bottom[k2], top[k2]))               # side quad
        faces.append((bottom[k], top[k2], top[k]))
        faces.append((top_centre, top[k], top[k2]))                  # top fan (+Z)
    return make_mesh(name, vertices, faces,
                     {"radius_x_mm": rx, "radius_y_mm": ry, "height_mm": height, "segments": segments})


def sphere_mesh(radius_mm=50.0, centre_mm=(0.0, 0.0, 0.0), segments=32, rings=16,
                radius_x_mm=None, radius_y_mm=None, radius_z_mm=None, name="sphere"):
    rx = _check_positive("radius_x_mm", radius_x_mm if radius_x_mm is not None else radius_mm)
    ry = _check_positive("radius_y_mm", radius_y_mm if radius_y_mm is not None else radius_mm)
    rz = _check_positive("radius_z_mm", radius_z_mm if radius_z_mm is not None else radius_mm)
    cx, cy, cz = (float(centre_mm[0]), float(centre_mm[1]), float(centre_mm[2]))
    segments, rings = int(segments), int(rings)
    if segments < 8 or rings < 4:
        raise ValueError("sphere_mesh needs segments >= 8 and rings >= 4")
    vertices = [[cx, cy, cz - rz]]  # bottom pole
    ring_ids = []
    for i in range(1, rings):
        phi = math.pi * i / rings  # 0 at bottom pole -> pi at top pole
        ring = []
        for k in range(segments):
            t = 2.0 * math.pi * k / segments
            ring.append(len(vertices))
            vertices.append([
                cx + rx * math.sin(phi) * math.cos(t),
                cy + ry * math.sin(phi) * math.sin(t),
                cz - rz * math.cos(phi),
            ])
        ring_ids.append(ring)
    top_pole = len(vertices)
    vertices.append([cx, cy, cz + rz])
    faces = []
    first = ring_ids[0]
    for k in range(segments):
        k2 = (k + 1) % segments
        faces.append((0, first[k2], first[k]))
    for lower, upper in zip(ring_ids, ring_ids[1:]):
        _ring_quad_faces(faces, lower, upper)
    last = ring_ids[-1]
    for k in range(segments):
        k2 = (k + 1) % segments
        faces.append((last[k], last[k2], top_pole))
    return make_mesh(name, vertices, faces, {"radii_mm": [rx, ry, rz]})


# ---------------------------------------------------------------------------
# Parametric robotics hardware
# ---------------------------------------------------------------------------

def bolt_mesh(bolt_size="M4", thread_engagement_mm=None, grip_mm=12.0, segments=24, name="bolt"):
    """Single DIN 912 bolt (shaft + socket head) as a watertight lathe solid.

    Axis +Z, shaft tip at z=0, head on top.  The hex socket is metadata
    (``socket_size_mm``), not cut geometry.
    """
    spec_bolt = BOLT_SPECS.get(str(bolt_size).upper())
    if spec_bolt is None:
        raise ValueError(f"unsupported bolt size {bolt_size!r}; expected one of {sorted(BOLT_SPECS)}")
    d = spec_bolt["diameter_mm"]
    engagement = _check_positive("thread_engagement_mm",
                                  thread_engagement_mm if thread_engagement_mm is not None else 1.25 * d)
    grip = _check_positive("grip_mm", grip_mm)
    shaft_len = engagement + grip
    head_r = spec_bolt["head_diameter_mm"] / 2.0
    total = shaft_len + spec_bolt["head_height_mm"]
    profile = [
        (0.0, 0.0),
        (d / 2.0, 0.0),
        (d / 2.0, shaft_len),
        (head_r, shaft_len),
        (head_r, total),
        (0.0, total),
    ]
    metadata = dict(spec_bolt)
    metadata.update({"bolt_size": str(bolt_size).upper(), "thread_engagement_mm": engagement,
                     "grip_mm": grip, "shaft_length_mm": shaft_len})
    return _lathe_mesh(name, profile, segments=int(segments), metadata=metadata)


def bolt_pattern(bolt_size="M4", bolt_circle_diameter_mm=80.0, bolt_count=None,
                 thread_engagement_mm=None, grip_mm=12.0):
    """Bolt-circle generator: hole positions + DIN 912 spec + a bolt mesh.

    Returns a JSON-serialisable dict (plus a ``mesh`` entry holding the
    single-bolt watertight mesh at the origin, head up along +Z).
    """
    size_key = str(bolt_size).upper()
    spec_bolt = BOLT_SPECS.get(size_key)
    if spec_bolt is None:
        raise ValueError(f"unsupported bolt size {bolt_size!r}; expected one of {sorted(BOLT_SPECS)}")
    bcd = _check_positive("bolt_circle_diameter_mm", bolt_circle_diameter_mm)
    count = int(bolt_count) if bolt_count is not None else int(spec_bolt["default_count"])
    if count < 2:
        raise ValueError("bolt_count must be >= 2")
    engagement = _check_positive("thread_engagement_mm",
                                  thread_engagement_mm if thread_engagement_mm is not None else 1.25 * spec_bolt["diameter_mm"])
    radius = bcd / 2.0
    positions = []
    for i in range(count):
        theta = 2.0 * math.pi * i / count
        positions.append([radius * math.cos(theta), radius * math.sin(theta)])
    pattern = {
        "bolt_size": size_key,
        "diameter_mm": spec_bolt["diameter_mm"],
        "pitch_mm": spec_bolt["pitch_mm"],
        "head_diameter_mm": spec_bolt["head_diameter_mm"],
        "head_height_mm": spec_bolt["head_height_mm"],
        "socket_size_mm": spec_bolt["socket_size_mm"],
        "clearance_hole_mm": spec_bolt["clearance_hole_mm"],
        "tightening_torque_nm": spec_bolt["torque_nm"],
        "bolt_count": count,
        "bolt_circle_diameter_mm": bcd,
        "thread_engagement_mm": engagement,
        "positions_mm": positions,
        "mesh": bolt_mesh(size_key, thread_engagement_mm=engagement, grip_mm=grip_mm),
    }
    return pattern


def _flange_bolt_metadata(bolt_size, bolt_count, bolt_circle_diameter_mm, flange_z_mm, flange_thickness_mm):
    pattern = bolt_pattern(bolt_size, bolt_circle_diameter_mm, bolt_count)
    holes = []
    for x, y in pattern["positions_mm"]:
        holes.append({
            "x_mm": x, "y_mm": y, "z_mm": flange_z_mm,
            "hole_diameter_mm": pattern["clearance_hole_mm"],
            "thread_diameter_mm": pattern["diameter_mm"],
            "depth_mm": flange_thickness_mm,
        })
    summary = {k: v for k, v in pattern.items() if k != "mesh"}
    return holes, summary


def qdd_actuator_mesh(flange_diameter_mm=120.0, flange_thickness_mm=12.0,
                      stator_diameter_mm=100.0, stator_height_mm=70.0,
                      boss_diameter_mm=45.0, boss_height_mm=18.0,
                      bolt_size="M5", bolt_count=6, bolt_circle_diameter_mm=None,
                      segments=48, name="qdd_actuator"):
    """Quasi-direct-drive actuator along +Z: bolted flange, stator drum,
    chamfered output boss.  One watertight lathe solid; flange bolt holes
    are returned as drill metadata (positions/diameters/depth)."""
    fd = _check_positive("flange_diameter_mm", flange_diameter_mm)
    ft = _check_positive("flange_thickness_mm", flange_thickness_mm)
    sd = _check_positive("stator_diameter_mm", stator_diameter_mm)
    sh = _check_positive("stator_height_mm", stator_height_mm)
    bd = _check_positive("boss_diameter_mm", boss_diameter_mm)
    bh = _check_positive("boss_height_mm", boss_height_mm)
    rf, rs, rb = fd / 2.0, sd / 2.0, bd / 2.0
    if not (rf > rs > rb):
        raise ValueError("qdd_actuator needs flange_diameter > stator_diameter > boss_diameter")
    chamfer = min(3.0, bh * 0.4, rb * 0.4)
    total = ft + sh + bh
    profile = [
        (0.0, 0.0),
        (rf, 0.0),
        (rf, ft),
        (rs, ft),
        (rs, ft + sh),
        (rb, ft + sh),
        (rb, total - chamfer),
        (rb - chamfer, total),
        (0.0, total),
    ]
    bcd = float(bolt_circle_diameter_mm) if bolt_circle_diameter_mm is not None else (rf + rs)
    holes, bolt_summary = _flange_bolt_metadata(bolt_size, bolt_count, bcd, ft / 2.0, ft)
    metadata = {
        "primitive": "qdd_actuator",
        "flange_diameter_mm": fd, "flange_thickness_mm": ft,
        "stator_diameter_mm": sd, "stator_height_mm": sh,
        "boss_diameter_mm": bd, "boss_height_mm": bh,
        "total_height_mm": total,
        "bolt_holes": holes,
        "bolt_pattern": bolt_summary,
    }
    return _lathe_mesh(name, profile, segments=int(segments), metadata=metadata)


def harmonic_actuator_mesh(flange_diameter_mm=110.0, flange_thickness_mm=10.0,
                           outer_diameter_mm=90.0, cup_wall_mm=8.0,
                           total_height_mm=75.0, cup_depth_mm=45.0,
                           bolt_size="M4", bolt_count=6, bolt_circle_diameter_mm=None,
                           segments=48, name="harmonic_actuator"):
    """Harmonic-drive style stepped cup housing along +Z: outer cup with a
    real internal bore cavity (lathe profile goes up the outside, over the
    rim, down the bore and across the cavity floor) on a bolted flange."""
    fd = _check_positive("flange_diameter_mm", flange_diameter_mm)
    ft = _check_positive("flange_thickness_mm", flange_thickness_mm)
    od = _check_positive("outer_diameter_mm", outer_diameter_mm)
    wall = _check_positive("cup_wall_mm", cup_wall_mm)
    total_h = _check_positive("total_height_mm", total_height_mm)
    cup_depth = _check_positive("cup_depth_mm", cup_depth_mm)
    rf, ro = fd / 2.0, od / 2.0
    ri = ro - wall
    if ri <= 0:
        raise ValueError("cup_wall_mm must be < outer radius")
    if rf <= ro:
        raise ValueError("harmonic_actuator needs flange_diameter > outer_diameter")
    floor_z = total_h - cup_depth
    if floor_z <= ft:
        raise ValueError("cup_depth_mm leaves no floor above the flange; reduce cup_depth_mm")
    profile = [
        (0.0, 0.0),
        (rf, 0.0),
        (rf, ft),
        (ro, ft),
        (ro, total_h),
        (ri, total_h),
        (ri, floor_z),
        (0.0, floor_z),
    ]
    bcd = float(bolt_circle_diameter_mm) if bolt_circle_diameter_mm is not None else (rf + ro)
    holes, bolt_summary = _flange_bolt_metadata(bolt_size, bolt_count, bcd, ft / 2.0, ft)
    metadata = {
        "primitive": "harmonic_actuator",
        "flange_diameter_mm": fd, "flange_thickness_mm": ft,
        "outer_diameter_mm": od, "cup_wall_mm": wall,
        "inner_diameter_mm": 2.0 * ri,
        "total_height_mm": total_h, "cup_depth_mm": cup_depth,
        "bolt_holes": holes, "bolt_pattern": bolt_summary,
    }
    return _lathe_mesh(name, profile, segments=int(segments), metadata=metadata)


def structural_tube_mesh(length_mm=500.0, wall_thickness_mm=3.0, cross_section="circular",
                         outer_diameter_mm=60.0, outer_width_mm=60.0, outer_depth_mm=40.0,
                         segments=48, name="structural_tube"):
    """Hollow beam along +Z with true wall thickness and annular end caps
    (genus-1 watertight manifold).  ``cross_section`` is 'circular' or
    'rectangular'."""
    length = _check_positive("length_mm", length_mm)
    wall = _check_positive("wall_thickness_mm", wall_thickness_mm)
    kind = str(cross_section).lower()
    segments = int(segments)
    vertices, faces = [], []

    def add_ring(points):
        ids = []
        for x, y, z in points:
            ids.append(len(vertices))
            vertices.append([x, y, z])
        return ids

    if kind == "circular":
        ro = _check_positive("outer_diameter_mm", outer_diameter_mm) / 2.0
        ri = ro - wall
        if ri <= 0:
            raise ValueError("wall_thickness_mm must be < outer radius")
        if segments < 8:
            raise ValueError("segments must be >= 8")

        def ring(radius, z):
            return add_ring([(radius * math.cos(2.0 * math.pi * k / segments),
                              radius * math.sin(2.0 * math.pi * k / segments), z) for k in range(segments)])

        outer_bottom, outer_top = ring(ro, 0.0), ring(ro, length)
        inner_bottom, inner_top = ring(ri, 0.0), ring(ri, length)
        _ring_quad_faces(faces, outer_bottom, outer_top)          # outer wall
        _ring_quad_faces(faces, outer_top, inner_top)             # top annulus
        _ring_quad_faces(faces, inner_top, inner_bottom)          # inner wall (down = into void)
        _ring_quad_faces(faces, inner_bottom, outer_bottom)       # bottom annulus
        metadata = {"primitive": "structural_tube", "cross_section": "circular",
                    "length_mm": length, "wall_thickness_mm": wall,
                    "outer_diameter_mm": 2.0 * ro, "inner_diameter_mm": 2.0 * ri}
    elif kind == "rectangular":
        w = _check_positive("outer_width_mm", outer_width_mm)
        d = _check_positive("outer_depth_mm", outer_depth_mm)
        if 2.0 * wall >= min(w, d):
            raise ValueError("wall_thickness_mm must be < half the smaller outer dimension")
        # CCW from +Z: (+,-) -> (+,+) -> (-,+) -> (-,-)
        def rect(hx, hy, z):
            pts = [(hx, -hy, z), (hx, hy, z), (-hx, hy, z), (-hx, -hy, z)]
            return add_ring(pts)

        ob, ot = rect(w / 2.0, d / 2.0, 0.0), rect(w / 2.0, d / 2.0, length)
        ib, it = rect(w / 2.0 - wall, d / 2.0 - wall, 0.0), rect(w / 2.0 - wall, d / 2.0 - wall, length)
        _ring_quad_faces(faces, ob, ot)
        _ring_quad_faces(faces, ot, it)
        _ring_quad_faces(faces, it, ib)
        _ring_quad_faces(faces, ib, ob)
        metadata = {"primitive": "structural_tube", "cross_section": "rectangular",
                    "length_mm": length, "wall_thickness_mm": wall,
                    "outer_width_mm": w, "outer_depth_mm": d,
                    "inner_width_mm": w - 2.0 * wall, "inner_depth_mm": d - 2.0 * wall}
    else:
        raise ValueError(f"unsupported cross_section {cross_section!r}; expected 'circular' or 'rectangular'")
    return make_mesh(name, vertices, faces, metadata)


def _octagon_footprint(hx, hy, cut):
    """CCW octagon (rectangle with corners cut), starting at the south-east cut."""
    c = max(0.0, min(float(cut), hx, hy))
    return [
        (hx - c, -hy), (hx, -hy + c), (hx, hy - c), (hx - c, hy),
        (-hx + c, hy), (-hx, hy - c), (-hx, -hy + c), (-hx + c, -hy),
    ]


def beveled_chassis_mesh(length_mm=600.0, width_mm=400.0, height_mm=180.0,
                         chamfer_mm=40.0, edge_chamfer_mm=15.0, name="beveled_chassis"):
    """Chamfered armored hull: corner-cut octagonal footprint with a
    bevelled top/bottom edge (inset rings + centre fans).  Watertight."""
    length = _check_positive("length_mm", length_mm)
    width = _check_positive("width_mm", width_mm)
    height = _check_positive("height_mm", height_mm)
    chamfer = _check_positive("chamfer_mm", chamfer_mm)
    edge = _check_positive("edge_chamfer_mm", edge_chamfer_mm)
    hx, hy = length / 2.0, width / 2.0
    if chamfer >= min(hx, hy):
        raise ValueError("chamfer_mm must be < half the smaller footprint dimension")
    if edge >= min(hx, hy) or 2.0 * edge >= height:
        raise ValueError("edge_chamfer_mm must be < half width/depth and < half height")
    full = _octagon_footprint(hx, hy, chamfer)
    inset = _octagon_footprint(hx - edge, hy - edge, max(chamfer - edge, 1.0))
    rings_spec = [(0.0, inset), (edge, full), (height - edge, full), (height, inset)]
    vertices, faces, rings = [], [], []
    for z, footprint in rings_spec:
        ring = []
        for x, y in footprint:
            ring.append(len(vertices))
            vertices.append([x, y, z])
        rings.append(ring)
    for lower, upper in zip(rings, rings[1:]):
        _ring_quad_faces(faces, lower, upper)
    bottom_centre = len(vertices); vertices.append([0.0, 0.0, 0.0])
    top_centre = len(vertices); vertices.append([0.0, 0.0, height])
    bottom_ring, top_ring = rings[0], rings[-1]
    for k in range(8):
        k2 = (k + 1) % 8
        faces.append((bottom_centre, bottom_ring[k2], bottom_ring[k]))
        faces.append((top_centre, top_ring[k], top_ring[k2]))
    return make_mesh(name, vertices, faces, {
        "primitive": "beveled_chassis",
        "length_mm": length, "width_mm": width, "height_mm": height,
        "chamfer_mm": chamfer, "edge_chamfer_mm": edge,
    })


# Aliases matching the brief's primitive names.
qdd_actuator = qdd_actuator_mesh
harmonic_actuator = harmonic_actuator_mesh
structural_tube = structural_tube_mesh
beveled_chassis = beveled_chassis_mesh


# ---------------------------------------------------------------------------
# Spec helpers (local copies of the Day-1 semantics: pos = centre, mm)
# ---------------------------------------------------------------------------

def _token(value):
    return str(value or "").strip().lower().replace(" ", "_").replace("-", "_")


def _is_shell_part(part):
    return (_token(part.get("category")) == "shell" or _token(part.get("layer")) == "shell"
            or "_shell" in _token(part.get("name")))


def _part_bbox(part):
    name = str(part.get("name", "?"))
    pos, size = part.get("pos_mm"), part.get("size_mm")
    if (not isinstance(pos, (list, tuple)) or len(pos) != 3
            or not isinstance(size, (list, tuple)) or len(size) != 3
            or any(not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(float(v)) for v in (*pos, *size))):
        raise ValueError(f"part {name!r}: pos_mm/size_mm must be 3 finite numbers")
    if any(float(v) <= 0 for v in size):
        raise ValueError(f"part {name!r}: size_mm entries must be > 0")
    mins = [float(pos[i]) - float(size[i]) / 2.0 for i in range(3)]
    maxs = [float(pos[i]) + float(size[i]) / 2.0 for i in range(3)]
    return mins, maxs


def _bbox_volume(mins, maxs):
    return max(0.0, (maxs[0] - mins[0]) * (maxs[1] - mins[1]) * (maxs[2] - mins[2]))


def _bbox_gap(a_min, a_max, b_min, b_max):
    gaps = [max(0.0, max(a_min[i] - b_max[i], b_min[i] - a_max[i])) for i in range(3)]
    return math.sqrt(sum(g * g for g in gaps)), gaps


def _bbox_overlap(a_min, a_max, b_min, b_max):
    axes = [min(a_max[i], b_max[i]) - max(a_min[i], b_min[i]) for i in range(3)]
    if min(axes) <= 0:
        return 0.0, 0.0, axes
    volume = axes[0] * axes[1] * axes[2]
    return volume, min(axes), axes


def _load_spec_parts(spec):
    if isinstance(spec, (str, Path)):
        with Path(spec).open("r", encoding="utf-8") as fh:
            spec = json.load(fh)
    if not isinstance(spec, dict) or not isinstance(spec.get("parts"), list) or not spec["parts"]:
        raise ValueError("robot spec must be a dict (or JSON path) with a non-empty 'parts' list")
    return spec


def _is_pcb_part(part):
    name = _token(part.get("name"))
    return ("pcb" in name or _token(part.get("category")) == "pcb"
            or _token(part.get("material")) == "pcb_green")


def _is_battery_part(part):
    return _token(part.get("category")) == "battery" or "battery" in _token(part.get("name"))


# ---------------------------------------------------------------------------
# Cross-domain mechanical audit
# ---------------------------------------------------------------------------

def _connectivity(parts, bboxes, tolerance_mm):
    n = len(parts)
    adjacency = [[] for _ in range(n)]
    edge_count = 0
    for i in range(n):
        for j in range(i + 1, n):
            gap, _gaps = _bbox_gap(bboxes[i][0], bboxes[i][1], bboxes[j][0], bboxes[j][1])
            if gap <= tolerance_mm:
                adjacency[i].append(j)
                adjacency[j].append(i)
                edge_count += 1
    seen = [False] * n
    components = []
    for i in range(n):
        if seen[i]:
            continue
        stack, component = [i], []
        while stack:
            u = stack.pop()
            if seen[u]:
                continue
            seen[u] = True
            component.append(u)
            stack.extend(adjacency[u])
        components.append(component)
    components.sort(key=len, reverse=True)
    main = set(components[0]) if components else set()
    floating = [str(parts[i].get("name")) for i in range(n) if i not in main]
    return {
        "tolerance_mm": float(tolerance_mm),
        "passed": not floating,
        "component_count": len(components),
        "edge_count": edge_count,
        "main_component_size": len(main),
        "components": [[str(parts[i].get("name")) for i in comp] for comp in components],
        "floating_parts": floating,
    }


def _interference(parts, bboxes, severe_fraction):
    severe = []
    checked_pairs = 0
    overlapping_pairs = 0
    exemptions = Counter()
    for i in range(len(parts)):
        for j in range(i + 1, len(parts)):
            checked_pairs += 1
            volume, penetration, axes = _bbox_overlap(bboxes[i][0], bboxes[i][1], bboxes[j][0], bboxes[j][1])
            if volume <= 0:
                continue
            overlapping_pairs += 1
            vol_i = _bbox_volume(*bboxes[i])
            vol_j = _bbox_volume(*bboxes[j])
            fraction = volume / max(min(vol_i, vol_j), 1e-12)
            a, b = parts[i], parts[j]
            exemption = None
            if _is_shell_part(a) or _is_shell_part(b):
                exemption = "shell_overlay_or_encloses"
            elif fraction >= 0.85 and min(vol_i, vol_j) <= 0.65 * max(vol_i, vol_j):
                # True containment: a distinctly smaller solid sitting
                # inside a larger enclosure.  Equal-size blocks that
                # merely overlap 90% are a collision, not containment.
                exemption = "containment_internal_inside_enclosure"
            elif ((_token(a.get("category")) in _INTERNAL_CATEGORIES and _token(b.get("category")) in ("frame", "actuator", "end_effector"))
                  or (_token(b.get("category")) in _INTERNAL_CATEGORIES and _token(a.get("category")) in ("frame", "actuator", "end_effector"))):
                exemption = "internal_routing_or_mounted_unit"
            elif (("actuator" in (_token(a.get("category")), _token(a.get("shape")))
                   and _token(b.get("category")) in ("frame", "end_effector"))
                  or ("actuator" in (_token(b.get("category")), _token(b.get("shape")))
                      and _token(a.get("category")) in ("frame", "end_effector"))):
                exemption = "joint_flange_seating"
            if exemption:
                exemptions[exemption] += 1
                continue
            if fraction >= severe_fraction and penetration > 2.0:
                severe.append({
                    "parts": [str(a.get("name")), str(b.get("name"))],
                    "overlap_volume_mm3": round(volume, 3),
                    "fraction_of_smaller": round(fraction, 4),
                    "penetration_mm": round(penetration, 3),
                    "overlap_axes_mm": [round(v, 3) for v in axes],
                })
    severe.sort(key=lambda row: -row["fraction_of_smaller"])
    return {
        "passed": not severe,
        "severe_fraction_threshold": float(severe_fraction),
        "checked_pairs": checked_pairs,
        "overlapping_pairs": overlapping_pairs,
        "severe": severe,
        "exemption_counts": dict(sorted(exemptions.items())),
        "exemptions": [
            "shell_overlay_or_encloses: any pair involving a shell part",
            "containment_internal_inside_enclosure: >=85% of the smaller bbox inside the larger",
            "internal_routing_or_mounted_unit: pcb/battery/electronics/sensor/cable inside frame/actuator structure",
            "joint_flange_seating: actuator seated into frame/end-effector",
        ],
    }


def _enclosure_envelopes(parts, bboxes):
    envelopes = {}
    for subsystem in ("torso", "chassis"):
        members = [i for i, p in enumerate(parts)
                   if _token(p.get("subsystem")) == subsystem
                   and (_token(p.get("category")) in ("frame", "shell") or _is_shell_part(p))
                   # The pelvis is its own hip enclosure, below the waist
                   # actuator; including it would inflate the chest
                   # envelope with empty waist space and fake clearances.
                   and not (subsystem == "torso" and "pelvis" in _token(p.get("name")))]
        if members:
            mins = [min(bboxes[i][0][axis] for i in members) for axis in range(3)]
            maxs = [max(bboxes[i][1][axis] for i in members) for axis in range(3)]
            envelopes[subsystem] = {
                "members": [str(parts[i].get("name")) for i in members],
                "min_mm": mins, "max_mm": maxs,
                "centre_mm": [(mins[axis] + maxs[axis]) / 2.0 for axis in range(3)],
            }
    if not envelopes:
        members = [i for i, p in enumerate(parts) if _token(p.get("category")) == "frame" or _is_shell_part(p)]
        if members:
            mins = [min(bboxes[i][0][axis] for i in members) for axis in range(3)]
            maxs = [max(bboxes[i][1][axis] for i in members) for axis in range(3)]
            envelopes["main_enclosure"] = {
                "members": [str(parts[i].get("name")) for i in members],
                "min_mm": mins, "max_mm": maxs,
                "centre_mm": [(mins[axis] + maxs[axis]) / 2.0 for axis in range(3)],
            }
    return envelopes


def _enclosure_fit(parts, bboxes, required_clearance_mm):
    envelopes = _enclosure_envelopes(parts, bboxes)
    checks = []
    for idx, part in enumerate(parts):
        is_pcb = _is_pcb_part(part)
        is_battery = _is_battery_part(part)
        if not (is_pcb or is_battery):
            continue
        kind = "pcb" if is_pcb and not is_battery else "battery"
        name = str(part.get("name"))
        p_min, p_max = bboxes[idx]
        centre = [(p_min[axis] + p_max[axis]) / 2.0 for axis in range(3)]
        if not envelopes:
            checks.append({"part": name, "kind": kind, "passed": False, "mode": "no_enclosure_found",
                           "parent_enclosure": [], "required_clearance_mm": float(required_clearance_mm),
                           "warnings": ["no torso/chassis enclosure envelope found in spec"]})
            continue
        # Parent selection: name/subsystem hints first, then nearest envelope centre.
        env_name = None
        lname = _token(part.get("name"))
        if "torso" in envelopes and ("chest" in lname or "torso" in lname or is_battery):
            env_name = "torso"
        if env_name is None:
            env_name = min(envelopes, key=lambda key: sum(
                (envelopes[key]["centre_mm"][axis] - centre[axis]) ** 2 for axis in range(3)))
        env = envelopes[env_name]
        e_min, e_max = env["min_mm"], env["max_mm"]
        centre_inside = all(e_min[axis] <= centre[axis] <= e_max[axis] for axis in range(3))
        gap, axis_gaps = _bbox_gap(p_min, p_max, e_min, e_max)
        protruding_axes = [axis for axis in range(3) if axis_gaps[axis] > 0]
        if centre_inside:
            clearances = {
                "x_min_mm": p_min[0] - e_min[0], "x_max_mm": e_max[0] - p_max[0],
                "y_min_mm": p_min[1] - e_min[1], "y_max_mm": e_max[1] - p_max[1],
                "z_min_mm": p_min[2] - e_min[2], "z_max_mm": e_max[2] - p_max[2],
            }
            min_clearance = min(clearances.values())
            checks.append({
                "part": name, "kind": kind, "mode": "internal",
                "parent_enclosure": env["members"], "envelope": env_name,
                "envelope_min_mm": e_min, "envelope_max_mm": e_max,
                "clearances_mm": {k: round(v, 3) for k, v in clearances.items()},
                "min_clearance_mm": round(min_clearance, 3),
                "required_clearance_mm": float(required_clearance_mm),
                "passed": min_clearance >= required_clearance_mm - 1e-9,
                "warnings": [] if min_clearance >= required_clearance_mm else
                            [f"clearance {min_clearance:.2f} mm < required {required_clearance_mm:.2f} mm"],
            })
        elif len(protruding_axes) == 1 and gap <= 10.0:
            checks.append({
                "part": name, "kind": kind, "mode": "external_mount",
                "parent_enclosure": env["members"], "envelope": env_name,
                "envelope_min_mm": e_min, "envelope_max_mm": e_max,
                "mount_gap_mm": round(gap, 3),
                "protruding_axis": "xyz"[protruding_axes[0]],
                "required_clearance_mm": float(required_clearance_mm),
                "passed": True,
                "warnings": [f"mounted proud of the {env_name} envelope on one axis; "
                             f"bolt standoff gap {gap:.2f} mm (<= 10 mm)"],
            })
        else:
            checks.append({
                "part": name, "kind": kind, "mode": "unmounted_or_oversized",
                "parent_enclosure": env["members"], "envelope": env_name,
                "envelope_min_mm": e_min, "envelope_max_mm": e_max,
                "mount_gap_mm": round(gap, 3),
                "required_clearance_mm": float(required_clearance_mm),
                "passed": False,
                "warnings": ["part centre is outside the enclosure and not within a 10 mm external-mount gap"],
            })
    return {
        "passed": all(c["passed"] for c in checks),
        "required_clearance_mm": float(required_clearance_mm),
        "checks": checks,
        "check_count": len(checks),
    }


def _wall_thickness_mm(part):
    size = [float(v) for v in part["size_mm"]]
    if _token(part.get("shape")) == "tube":
        # Standard conduit proxy used by the Day-1 tube renderer: inner
        # bore is 62% of outer diameter, i.e. wall = 19% of outer width.
        return 0.19 * min(size[0], size[1])
    return min(size)


def _dfm(parts, bboxes, connectivity, interference, min_wall_mm):
    violations = []
    for part in parts:
        wall = _wall_thickness_mm(part)
        if wall < min_wall_mm - 1e-9:
            violations.append({
                "part": str(part.get("name")),
                "wall_thickness_mm": round(wall, 3),
                "required_min_mm": float(min_wall_mm),
                "reason": "thinnest dimension / inferred wall below DFM minimum",
            })
    main_component = set(connectivity["components"][0]) if connectivity["components"] else set()
    severe_parts = {name for row in interference["severe"] for name in row["parts"]}
    cable_checks = []
    for part in parts:
        if _token(part.get("category")) == "cable" or _token(part.get("shape")) == "tube":
            size = [float(v) for v in part["size_mm"]]
            cross = min(size[0], size[1])
            name = str(part.get("name"))
            passed = cross >= 8.0 and name in main_component and name not in severe_parts
            cable_checks.append({
                "part": name, "cross_section_mm": round(cross, 3),
                "in_main_component": name in main_component,
                "in_severe_interference": name in severe_parts,
                "passed": passed,
                "warnings": [] if passed else ["cable channel needs >= 8 mm cross-section, main-component routing and no severe interference"],
            })
    return {
        "passed": not violations and all(c["passed"] for c in cable_checks),
        "min_wall_thickness_mm": float(min_wall_mm),
        "wall_violations": violations,
        "cable_channel_checks": cable_checks,
    }


def _actuator_bolt_size(part):
    dof_info = part.get("dof_info") or {}
    torque = dof_info.get("torque_nm_peak") or dof_info.get("torque_nm_rated") or 0
    try:
        torque = float(torque)
    except (TypeError, ValueError):
        torque = 0.0
    if torque >= 150:
        return "M6"
    if torque >= 70:
        return "M5"
    if torque >= 25:
        return "M4"
    return "M3"


def _fastener_bom(parts):
    patterns = []
    by_size = {}
    for part in parts:
        name = str(part.get("name"))
        size = [float(v) for v in part["size_mm"]]
        bolt_size = None
        count = None
        bcd = None
        role = None
        if _token(part.get("category")) == "actuator" or _token(part.get("shape")) == "actuator":
            bolt_size = _actuator_bolt_size(part)
            count = BOLT_SPECS[bolt_size]["default_count"]
            bcd = round(min(size) * 0.72, 2)
            role = "actuator_flange"
        elif _is_shell_part(part):
            bolt_size = "M3"
            count = 4
            face = sorted(size, reverse=True)[:2]
            bcd = round(min(face) * 0.7, 2)
            role = "shell_panel_screws"
        elif _is_battery_part(part):
            bolt_size = "M4"
            count = 4
            bcd = round(min(size[0], size[2]) * 0.7, 2)
            role = "battery_tray_bolts"
        elif _is_pcb_part(part):
            bolt_size = "M3"
            count = 6
            bcd = round(min(size[0], size[2]) * 0.75, 2)
            role = "pcb_standoffs"
        if bolt_size is None:
            continue
        spec_b = BOLT_SPECS[bolt_size]
        engagement = round(1.25 * spec_b["diameter_mm"], 2)
        patterns.append({
            "part": name, "role": role, "bolt_size": bolt_size,
            "bolt_count": count, "bolt_circle_diameter_mm": bcd,
            "pitch_mm": spec_b["pitch_mm"],
            "thread_engagement_mm": engagement,
            "tightening_torque_nm": spec_b["torque_nm"],
        })
        entry = by_size.setdefault(bolt_size, {
            "count": 0, "tightening_torque_nm": spec_b["torque_nm"],
            "pitch_mm": spec_b["pitch_mm"], "diameter_mm": spec_b["diameter_mm"],
            "patterns": 0,
        })
        entry["count"] += count
        entry["patterns"] += 1
    return {
        "passed": True,
        "by_size": {k: by_size[k] for k in sorted(by_size)},
        "total_bolts": sum(v["count"] for v in by_size.values()),
        "pattern_count": len(patterns),
        "patterns": patterns,
    }


def audit_mechanical_assembly(spec, tolerance_mm=2.0, min_clearance_mm=2.0,
                              min_wall_thickness_mm=2.0, severe_overlap_fraction=0.35):
    """Run the full cross-domain CAD audit on a robot spec.

    ``spec`` is a Day-1 robot spec dict (or a path to its JSON file).
    Returns a JSON-serialisable report; ``report["passed"]`` is True only
    when connectivity, interference, enclosure-fit and DFM all pass.
    """
    spec = _load_spec_parts(spec)
    parts = spec["parts"]
    bboxes = [_part_bbox(part) for part in parts]
    connectivity = _connectivity(parts, bboxes, float(tolerance_mm))
    interference = _interference(parts, bboxes, float(severe_overlap_fraction))
    enclosure_fit = _enclosure_fit(parts, bboxes, float(min_clearance_mm))
    dfm = _dfm(parts, bboxes, connectivity, interference, float(min_wall_thickness_mm))
    fastener_bom = _fastener_bom(parts)
    passed = bool(connectivity["passed"] and interference["passed"]
                  and enclosure_fit["passed"] and dfm["passed"])
    return {
        "passed": passed,
        "spec_name": str(spec.get("name", "")),
        "part_count": len(parts),
        "parameters": {
            "tolerance_mm": float(tolerance_mm),
            "min_clearance_mm": float(min_clearance_mm),
            "min_wall_thickness_mm": float(min_wall_thickness_mm),
            "severe_overlap_fraction": float(severe_overlap_fraction),
        },
        "connectivity": connectivity,
        "interference": interference,
        "enclosure_fit": enclosure_fit,
        "dfm": dfm,
        "fastener_bom": fastener_bom,
        "summary": {
            "floating_parts": connectivity["floating_parts"],
            "severe_interference_count": len(interference["severe"]),
            "enclosure_fit_failures": [c["part"] for c in enclosure_fit["checks"] if not c["passed"]],
            "dfm_violations": [v["part"] for v in dfm["wall_violations"]],
            "total_fasteners": fastener_bom["total_bolts"],
        },
    }
