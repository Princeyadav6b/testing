#!/usr/bin/env python3
"""Stage 2.1: ISO Z-Up Coordinate Datum Normalizer & Bounding-Box Envelope Calculator."""

def normalize_cad_parts(cad_spec):
    parts = cad_spec.get("parts") or []
    xs, ys, zs = [], [], []
    for p in parts:
        cx, cy, cz = [float(v) for v in (p.get("pos") or [0, 0, 0])]
        sx, sy, sz = [float(v) for v in (p.get("size") or [20, 20, 20])]
        xs.extend([cx - sx / 2.0, cx + sx / 2.0])
        ys.extend([cy - sy / 2.0, cy + sy / 2.0])
        zs.extend([cz - sz / 2.0, cz + sz / 2.0])
    if not xs:
        return {"parts": parts, "envelope_mm": (100.0, 100.0, 100.0), "min_z": 0.0}
    return {
        "parts": parts,
        "envelope_mm": (round(max(xs) - min(xs), 2), round(max(ys) - min(ys), 2), round(max(zs) - min(zs), 2)),
        "min_z": round(min(zs), 2),
    }
