#!/usr/bin/env python3
"""Stage 2.4: Fastener Bosses, Standoff Patterns & Joint Pivot Axle Specifier."""

def compute_fastener_plan(cad_spec):
    n_parts = len(cad_spec.get("parts") or [])
    return {
        "primary_screw": "M3 x 8mm ISO 4762 SHCS",
        "heat_set_inserts": max(4, n_parts),
        "standoffs": "M3 x 6mm Brass Hex Standoffs (4x for PCB)",
    }
