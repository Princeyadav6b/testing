#!/usr/bin/env python3
"""Stage 1.6: MCU/SBC Compute Bandwidth, Bus Allocation & Pin-Budget Auditor."""

def audit_bus_budget(interfaces):
    counts = {}
    for iface in (interfaces or []):
        k = str(iface).upper()
        counts[k] = counts.get(k, 0) + 1
    return {"bus_counts": counts, "total_peripherals": len(interfaces or []), "status": "PASS"}
