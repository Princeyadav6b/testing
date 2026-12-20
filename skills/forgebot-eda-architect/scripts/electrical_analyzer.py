#!/usr/bin/env python3
"""Deterministic electrical power, thermal loss, fuse, and AWG wire-gauge analyzer for robots."""

import argparse
import json
import math
import sys


AWG_TABLE = [
    ("26 AWG", 0.13, 0.13390, 2.0),
    ("24 AWG", 0.20, 0.08422, 3.0),
    ("22 AWG", 0.33, 0.05296, 5.0),
    ("20 AWG", 0.52, 0.03331, 9.0),
    ("18 AWG", 0.82, 0.02095, 14.0),
    ("16 AWG", 1.31, 0.01317, 20.0),
    ("14 AWG", 2.08, 0.00829, 30.0),
    ("12 AWG", 3.31, 0.00521, 40.0),
    ("10 AWG", 5.26, 0.00328, 55.0),
]


def recommend_awg(current_a, length_m, voltage_v, max_drop_pct=3.0):
    if current_a <= 0 or voltage_v <= 0:
        return {"awg": "24 AWG", "v_drop_v": 0.0, "v_drop_pct": 0.0}
    for awg, area, r_m, max_a in AWG_TABLE:
        v_drop = 2.0 * length_m * current_a * r_m
        drop_pct = (v_drop / voltage_v) * 100.0
        if max_a >= current_a * 1.25 and drop_pct <= max_drop_pct:
            return {"awg": awg, "area_mm2": area, "v_drop_v": round(v_drop, 3), "v_drop_pct": round(drop_pct, 2)}
    awg, area, r_m, _ = AWG_TABLE[-1]
    v_drop = 2.0 * length_m * current_a * r_m
    return {"awg": awg, "area_mm2": area, "v_drop_v": round(v_drop, 3), "v_drop_pct": round((v_drop / voltage_v) * 100.0, 2)}


def analyze_spec(spec):
    batt = spec["battery"]
    v_batt = float(batt["nominal_v"])
    cap_ah = float(batt["capacity_ah"])
    pack_wh = v_batt * cap_ah
    dod = float(batt.get("dod", 0.80))

    conv_by_rail = {c["out_rail"]: c for c in spec.get("converters", [])}

    comp_rows = []
    rail_totals = {}
    direct_cont_w = 0.0
    direct_peak_w = 0.0

    for c in spec.get("components", []):
        if c.get("is_source") or c.get("is_passive"):
            continue
        v = float(c.get("voltage_v", v_batt))
        ia = float(c.get("cont_a", 0.0))
        ip = float(c.get("peak_a", ia))
        pw = v * ia
        ppw = v * ip
        rail = c.get("rail", "VBATT")

        comp_rows.append({
            "id": c["id"],
            "name": c["name"],
            "category": c.get("category", "Other"),
            "rail": rail,
            "voltage_v": v,
            "cont_a": round(ia, 3),
            "peak_a": round(ip, 3),
            "cont_w": round(pw, 2),
            "peak_w": round(ppw, 2),
        })

        rt = rail_totals.setdefault(rail, {"cont_w": 0.0, "peak_w": 0.0, "cont_a": 0.0, "peak_a": 0.0, "voltage_v": v})
        rt["cont_w"] += pw
        rt["peak_w"] += ppw
        rt["cont_a"] += ia
        rt["peak_a"] += ip

        if rail not in conv_by_rail:
            direct_cont_w += pw
            direct_peak_w += ppw

    conv_rows = []
    conv_in_cont_w = 0.0
    conv_in_peak_w = 0.0
    total_conv_heat_w = 0.0

    for conv in spec.get("converters", []):
        out_rail = conv["out_rail"]
        eff = float(conv.get("efficiency", 0.88))
        rt = rail_totals.get(out_rail, {"cont_w": 0.0, "peak_w": 0.0, "cont_a": 0.0, "peak_a": 0.0})
        p_in_cont = rt["cont_w"] / eff
        p_in_peak = rt["peak_w"] / eff
        heat_cont = p_in_cont - rt["cont_w"]
        heat_peak = p_in_peak - rt["peak_w"]
        conv_in_cont_w += p_in_cont
        conv_in_peak_w += p_in_peak
        total_conv_heat_w += heat_cont
        conv_rows.append({
            "id": conv["id"],
            "name": conv["name"],
            "out_rail": out_rail,
            "out_v": conv["out_v"],
            "load_cont_a": round(rt["cont_a"], 2),
            "load_peak_a": round(rt["peak_a"], 2),
            "rated_max_a": conv["max_a"],
            "load_ok": rt["peak_a"] <= conv["max_a"],
            "out_cont_w": round(rt["cont_w"], 2),
            "in_cont_w": round(p_in_cont, 2),
            "heat_loss_cont_w": round(heat_cont, 2),
            "heat_loss_peak_w": round(heat_peak, 2),
            "heatsink_recommended": heat_cont > 2.5,
        })

    total_cont_w = direct_cont_w + conv_in_cont_w
    total_peak_w = direct_peak_w + conv_in_peak_w
    batt_cont_a = total_cont_w / v_batt if v_batt > 0 else 0.0
    batt_peak_a = total_peak_w / v_batt if v_batt > 0 else 0.0
    usable_wh = pack_wh * dod
    est_runtime_h = usable_wh / total_cont_w if total_cont_w > 0 else 0.0

    for row in comp_rows:
        row["share_pct"] = round((row["cont_w"] / total_cont_w) * 100.0, 1) if total_cont_w > 0 else 0.0

    wire_checks = []
    for w in spec.get("wires", []):
        if w.get("type") == "sig":
            continue
        max_drop = 1.5 if w.get("type") in ("v5", "v3") else 3.0
        rec = recommend_awg(float(w.get("max_a", 1.0)), float(w.get("length_m", 0.3)), float(w.get("voltage_v", v_batt)), max_drop)
        wire_checks.append({
            "net": w["net"],
            "from": w["from"],
            "to": w["to"],
            "max_a": w.get("max_a", 0),
            "length_m": w.get("length_m", 0.3),
            "specified_awg": w.get("awg", "unspecified"),
            "recommended_awg": rec["awg"],
            "est_v_drop_v": rec["v_drop_v"],
            "est_v_drop_pct": rec["v_drop_pct"],
        })

    main_fuse_a = math.ceil(batt_cont_a * 1.35)
    c_cont = batt_cont_a / cap_ah if cap_ah > 0 else 0.0
    c_peak = batt_peak_a / cap_ah if cap_ah > 0 else 0.0

    return {
        "system_power_rating": {
            "total_continuous_power_W": round(total_cont_w, 2),
            "total_peak_surge_power_W": round(total_peak_w, 2),
            "battery_continuous_current_A": round(batt_cont_a, 2),
            "battery_peak_current_A": round(batt_peak_a, 2),
            "converter_heat_loss_W": round(total_conv_heat_w, 2),
            "battery_pack_Wh": round(pack_wh, 2),
            "usable_energy_Wh": round(usable_wh, 2),
            "estimated_runtime_hours": round(est_runtime_h, 2),
            "continuous_C_rate": round(c_cont, 2),
            "peak_C_rate": round(c_peak, 2),
            "recommended_main_fuse_A": main_fuse_a,
            "recommended_main_wire": recommend_awg(batt_peak_a, 0.35, v_batt, 2.0)["awg"],
        },
        "components": sorted(comp_rows, key=lambda r: r["cont_w"], reverse=True),
        "converters": conv_rows,
        "power_wire_checks": wire_checks,
    }


def main():
    parser = argparse.ArgumentParser(description="Analyze robot electrical power, thermal losses, fuses, and AWG wiring.")
    parser.add_argument("--spec-file", type=str, required=True, help="Path to CIRCUIT_SPEC JSON file.")
    args = parser.parse_args()
    with open(args.spec_file, "r", encoding="utf-8") as f:
        spec = json.load(f)
    print(json.dumps(analyze_spec(spec), indent=2))


if __name__ == "__main__":
    sys.exit(main())
