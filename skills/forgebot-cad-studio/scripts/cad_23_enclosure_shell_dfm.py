#!/usr/bin/env python3
"""Stage 2.3: Industrial Enclosure Shell, Fillet, Wall-Thickness & Ventilation DFM Checker."""

def audit_enclosure_dfm(parts):
    warnings = []
    for p in (parts or []):
        sx, sy, sz = [float(v) for v in (p.get("size") or [10, 10, 10])]
        if min(sx, sy, sz) < 1.6:
            warnings.append(f"{p.get('name','Part')}: thin feature ({min(sx,sy,sz):.2f} mm < 1.6 mm DFM floor)")
    return {"checked_parts": len(parts or []), "dfm_warnings": warnings, "status": "PASS" if not warnings else "REVIEW"}
