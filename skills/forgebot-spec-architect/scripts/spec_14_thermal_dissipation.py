#!/usr/bin/env python3
"""Stage 1.4: Regulator & Driver Thermal Loss and Junction Temperature Estimator."""

def estimate_thermal(load_w, efficiency=0.90, r_theta_ja=35.0, t_ambient_c=30.0):
    loss_w = load_w * (1.0 / max(0.5, efficiency) - 1.0)
    t_j = t_ambient_c + loss_w * r_theta_ja
    return {
        "heat_loss_W": round(loss_w, 2),
        "junction_temp_C": round(t_j, 1),
        "cooling_note": "Add aluminum heatsink / vent slots" if t_j > 75.0 else "Passive PCB copper pour sufficient",
    }
