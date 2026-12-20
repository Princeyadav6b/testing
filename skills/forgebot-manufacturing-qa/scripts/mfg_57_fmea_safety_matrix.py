"""Stage 5.7: Failure Modes & Effects Analysis (FMEA) Safety Matrix."""

def build_fmea_matrix():
    rows = [
        {"mode": "Reverse Battery Polarity", "effect": "Buck & MCU destruction", "sev": 9, "occ": 3, "det": 2, "mitigation": "Keyed XT60 + input TVS/P-MOSFET polarity guard"},
        {"mode": "Host Comms Disconnect", "effect": "Runaway actuator motion", "sev": 8, "occ": 4, "det": 2, "mitigation": "300 ms firmware watchdog auto-zeros PWM"},
        {"mode": "Motor Stall Overcurrent", "effect": "MOSFET/trace thermal damage", "sev": 7, "occ": 4, "det": 3, "mitigation": "INA226 current monitoring + inline fuse + 2 oz copper"},
        {"mode": "LiPo Over-Discharge", "effect": "Permanent cell swelling/hazard", "sev": 8, "occ": 3, "det": 2, "mitigation": "Hardware BMS + firmware undervoltage cutoff"},
        {"mode": "I2C Bus Lockup (EMI)", "effect": "Frozen sensor telemetry", "sev": 6, "occ": 4, "det": 3, "mitigation": "Dual-layer GND pour, 4.7k pull-ups, 9-clock bus recovery"},
    ]
    for r in rows:
        r["rpn"] = r["sev"] * r["occ"] * r["det"]
    return rows
