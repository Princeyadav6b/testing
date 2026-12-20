#!/usr/bin/env python3
"""Stage 1.3: Peak/RMS Power Budget, Battery Wh/C-Rate & Supply Sizing Engine."""

def compute_power_budget(rails):
    """rails: list of dicts {name, voltage_v, rms_a, peak_a}."""
    rms_w = sum(float(r.get("voltage_v", 5)) * float(r.get("rms_a", 0.5)) for r in (rails or []))
    peak_w = sum(float(r.get("voltage_v", 5)) * float(r.get("peak_a", 1.0)) for r in (rails or []))
    return {
        "rms_power_W": round(rms_w, 2),
        "peak_power_W": round(peak_w, 2),
        "recommended_supply_W": round(peak_w * 1.25, 2),
    }
