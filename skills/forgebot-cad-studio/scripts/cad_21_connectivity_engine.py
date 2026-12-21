"""Step 2.1b: Parent-Child Kinematic Snap + Floating-Part Connectivity Validator & Auto-Healer."""
import math
from collections import deque


def _part_aabb(p):
    shape = str(p.get("shape", "box")).lower()
    if shape == "spline_cable" and "points" in p:
        pts = p["points"]
        r = float(p.get("radius_mm", 5.0))
        return ([min(q[0] for q in pts)-r, min(q[1] for q in pts)-r, min(q[2] for q in pts)-r], [max(q[0] for q in pts)+r, max(q[1] for q in pts)+r, max(q[2] for q in pts)+r])
    if shape in ("strut_link", "tapered_tube", "accent_ring", "coil_spring") and "p1" in p and "p2" in p:
        p1, p2 = [float(v) for v in p["p1"]], [float(v) for v in p["p2"]]
        r = float(max(p.get("radius_mm", 8.0), p.get("r1", 8.0), p.get("r2", 8.0)))
        return (
            [min(p1[0], p2[0]) - r, min(p1[1], p2[1]) - r, min(p1[2], p2[2]) - r],
            [max(p1[0], p2[0]) + r, max(p1[1], p2[1]) + r, max(p1[2], p2[2]) + r],
        )
    px, py, pz = [float(v) for v in p.get("pos", [0, 0, 0])]
    dims = [float(v) for v in p.get("dims", [40, 40, 20])]
    if shape in ("cylinder", "wheel", "treaded_wheel", "motor_bell", "octagonal_plate", "hex_plate"):
        r = dims[0] / 2.0
        h = (dims[1] if len(dims) > 1 else 20.0) / 2.0
        return ([px - r, py - r, pz - h], [px + r, py + r, pz + h])
    if shape == "propeller":
        r = dims[0] / 2.0
        h = (dims[2] if len(dims) > 2 else 16.0) / 2.0
        return ([px - r, py - r, pz - h], [px + r, py + r, pz + h])
    hx = dims[0] / 2.0
    hy = (dims[1] if len(dims) > 1 else dims[0]) / 2.0
    hz = (dims[2] if len(dims) > 2 else 20.0) / 2.0
    return ([px - hx, py - hy, pz - hz], [px + hx, py + hy, pz + hz])


def _aabb_gap(a, b):
    # Returns 0.0 if overlapping/touching, otherwise Euclidean surface gap in mm
    dx = max(0.0, max(a[0][0] - b[1][0], b[0][0] - a[1][0]))
    dy = max(0.0, max(a[0][1] - b[1][1], b[0][1] - a[1][1]))
    dz = max(0.0, max(a[0][2] - b[1][2], b[0][2] - a[1][2]))
    return math.sqrt(dx * dx + dy * dy + dz * dz)


def _aabb_center(a):
    return [(a[0][i] + a[1][i]) / 2.0 for i in range(3)]


def resolve_parent_attachments(parts):
    by_id = {str(p.get("id", f"p{i}")): p for i, p in enumerate(parts)}
    for p in parts:
        att = p.get("attach_to")
        if not isinstance(att, dict):
            continue
        parent = by_id.get(str(att.get("parent", "")))
        if not parent:
            continue
        pa = _part_aabb(parent)
        pc = _aabb_center(pa)
        face = str(att.get("face", "top")).lower()
        off = [float(v) for v in att.get("offset", [0, 0, 0])]
        dims = [float(v) for v in p.get("dims", [30, 30, 15])]
        ph = (dims[1] if str(p.get("shape", "")).lower() in ("cylinder", "motor_bell", "octagonal_plate", "hex_plate") else (dims[2] if len(dims) > 2 else 15.0))
        if face == "top":
            p["pos"] = [pc[0] + off[0], pc[1] + off[1], pa[1][2] + ph / 2.0 - 0.5 + off[2]]
        elif face == "bottom":
            p["pos"] = [pc[0] + off[0], pc[1] + off[1], pa[0][2] - ph / 2.0 + 0.5 + off[2]]
        elif face == "radial":
            ang = math.radians(float(att.get("angle_deg", 0.0)))
            rad = float(att.get("radius_mm", (pa[1][0] - pa[0][0]) / 2.0))
            p["pos"] = [pc[0] + rad * math.cos(ang) + off[0], pc[1] + rad * math.sin(ang) + off[1], pc[2] + off[2]]
    return parts


def validate_and_heal_assembly(cad_spec, max_gap_mm=1.0, auto_heal=True):
    spec = dict(cad_spec)
    parts = [dict(p) for p in spec.get("parts", [])]
    if len(parts) <= 1:
        spec["parts"] = parts
        spec["connectivity_report"] = {"total_parts": len(parts), "floating_before": 0, "healed": 0, "floating_after": 0, "status": "PASS"}
        return spec

    parts = resolve_parent_attachments(parts)
    aabbs = [_part_aabb(p) for p in parts]

    # Pick largest chassis/hub/torso part as structural root
    root_idx = 0
    best_score = -1.0
    for i, p in enumerate(parts):
        st = str(p.get("style", "")).lower()
        pid = str(p.get("id", "")).lower()
        vol = max(1.0, (aabbs[i][1][0] - aabbs[i][0][0]) * (aabbs[i][1][1] - aabbs[i][0][1]) * (aabbs[i][1][2] - aabbs[i][0][2]))
        bonus = 10.0 if any(k in st or k in pid for k in ("chassis", "center", "hub", "torso", "base")) else 1.0
        if vol * bonus > best_score:
            best_score = vol * bonus
            root_idx = i

    def find_connected(cur_aabbs):
        vis = {root_idx}
        q = deque([root_idx])
        while q:
            u = q.popleft()
            for v in range(len(parts)):
                if v not in vis and _aabb_gap(cur_aabbs[u], cur_aabbs[v]) <= max_gap_mm:
                    vis.add(v)
                    q.append(v)
        return vis

    connected = find_connected(aabbs)
    floating_before = len(parts) - len(connected)
    healed = 0

    if auto_heal and floating_before > 0:
        for _ in range(len(parts)):
            connected = find_connected(aabbs)
            unconn = [i for i in range(len(parts)) if i not in connected]
            if not unconn:
                break
            # Pick closest unconnected part to any connected part and snap it flush (1.0 mm engagement)
            best_pair = None
            for u in unconn:
                for c in connected:
                    g = _aabb_gap(aabbs[u], aabbs[c])
                    if best_pair is None or g < best_pair[0]:
                        best_pair = (g, u, c)
            gap, u, c = best_pair
            if gap > max_gap_mm:
                cu = _aabb_center(aabbs[u])
                cc = _aabb_center(aabbs[c])
                vec = [cc[k] - cu[k] for k in range(3)]
                dist = math.sqrt(sum(v * v for v in vec)) or 1.0
                shift = (gap + 1.0)
                dx, dy, dz = [vec[k] / dist * shift for k in range(3)]
                if str(parts[u].get("shape", "")).lower() in ("strut_link", "tapered_tube", "accent_ring") and "p1" in parts[u]:
                    parts[u]["p1"] = [round(parts[u]["p1"][k] + [dx, dy, dz][k], 2) for k in range(3)]
                    parts[u]["p2"] = [round(parts[u]["p2"][k] + [dx, dy, dz][k], 2) for k in range(3)]
                else:
                    pos = [float(v) for v in parts[u].get("pos", [0, 0, 0])]
                    parts[u]["pos"] = [round(pos[k] + [dx, dy, dz][k], 2) for k in range(3)]
                aabbs[u] = _part_aabb(parts[u])
                healed += 1

    final_conn = find_connected(aabbs)
    floating_after = len(parts) - len(final_conn)
    spec["parts"] = parts
    spec["connectivity_report"] = {
        "total_parts": len(parts),
        "root_part": parts[root_idx].get("id", "root"),
        "floating_before": floating_before,
        "healed": healed,
        "floating_after": floating_after,
        "status": "PASS" if floating_after == 0 else "WARN",
    }
    return spec
