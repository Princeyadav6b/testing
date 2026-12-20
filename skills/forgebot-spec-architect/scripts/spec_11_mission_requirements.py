#!/usr/bin/env python3
"""Stage 1.1: Mission Requirements, Safety Factor & Environmental Envelope Analyzer."""

def analyze_mission(spec):
    env = str(spec.get("environment") or "Indoor Desktop / Lab").strip()
    is_outdoor = any(k in env.lower() for k in ("outdoor", "field", "rain", "dust", "off-road"))
    ip_rating = "IP54 / IP65" if is_outdoor else "IP20 / IP40"
    safety_factor = 2.0 if is_outdoor else 1.5
    return {
        "name": spec.get("name", "ForgeBot System"),
        "environment": env,
        "ip_rating": ip_rating,
        "mechanical_safety_factor": safety_factor,
        "target_mass_kg": float(spec.get("target_mass_kg", 1.5)),
    }
