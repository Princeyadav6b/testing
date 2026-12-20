#!/usr/bin/env python3
"""
Stage 3.4: Industrial Perimeter-Edge & Functional-Cluster Floorplanner.
Replaces naive uniform grid placement with real commercial PCB floorplanning:
  - Left I/O Edge: USB-C, USB-A, RJ45 Ethernet, Power Terminals aligned flush on the edge
  - Top Antenna Edge: ESP32-S3-WROOM-1 / RF modules placed cleanly at the top perimeter
  - Bottom Expansion Edge: microSD slot, JST-XH servo/speaker headers aligned on bottom edge
  - Tight Interior Clusters: Power stage clustered next to power entry; MCU/Sensors in core
"""
import math
from eda_31_architecture import compute_compact_board_size
from eda_33_footprint_3d_lib import resolve_footprint_spec

def place_components_industrial(circuit_spec):
    comps = list(circuit_spec.get("components") or [])
    resolved = [(c, resolve_footprint_spec(c)) for c in comps]

    left_io = [x for x in resolved if x[1]["edge_slot"] == "left"]
    top_rf = [x for x in resolved if x[1]["edge_slot"] == "top"]
    bot_io = [x for x in resolved if x[1]["edge_slot"] == "bottom"]
    power_grp = [x for x in resolved if x[1]["edge_slot"] == "power"]
    core_grp = [x for x in resolved if x[1]["edge_slot"] == "core"]

    bw, bh = compute_compact_board_size(len(comps), max(len(left_io), len(bot_io)))
    # Ensure left I/O edge and bottom I/O edge have comfortable clearance
    needed_h = max(bh, 22.0 + sum(max(sp["width"], sp["height"]) + 3.5 for _, sp in left_io))
    needed_w = max(bw, 48.0 + sum(sp["width"] + 5.0 for _, sp in bot_io))
    bw = min(155.0, round(max(bw, needed_w), 1))
    bh = min(122.0, round(max(bh, needed_h), 1))

    placed = {}
    row_ys_set = set()

    def register(c, spec, cx, cy):
        fx = cx - spec["pinOffsetX"]
        fy = cy
        rad = math.radians(spec["rot"])
        pin_coords = {}
        for pi, pin in enumerate(c.get("pins") or []):
            lp = spec["localPads"][pi] if pi < len(spec["localPads"]) else {"x": (pi % 4) * 2.54, "y": (pi // 4) * 2.54, "num": pi + 1}
            bx = fx + lp["x"] * math.cos(rad) + lp["y"] * math.sin(rad)
            by = fy - lp["x"] * math.sin(rad) + lp["y"] * math.cos(rad)
            pin_coords[pin] = {"num": lp["num"], "x": bx, "y": by, "lx": lp["x"], "ly": lp["y"]}
        placed[c["id"]] = {"comp": c, "cx": cx, "cy": cy, "fx": fx, "fy": fy, "spec": spec, "pinCoords": pin_coords}
        row_ys_set.add(round(cy, 1))

    # 1. Left I/O Edge (Flush along X = 10..12 mm, stacked cleanly top-to-bottom)
    cur_y = 14.5
    for c, spec in left_io:
        span_y = max(spec["width"], spec["height"]) if spec["rot"] in (90, 270) else spec["height"]
        cx = 11.5 if spec["kind"] == "rj45_eth" else 9.0
        cy = min(bh - 14.0, cur_y + span_y / 2.0)
        register(c, spec, cx, cy)
        cur_y = cy + span_y / 2.0 + 4.0

    # 2. Top Antenna Edge (ESP32-S3-WROOM-1 / RF modules centered-right along top edge)
    rf_x = bw * 0.62
    for idx, (c, spec) in enumerate(top_rf):
        cx = min(bw - 24.0, rf_x + idx * 24.0)
        cy = 16.5
        register(c, spec, cx, cy)

    # 3. Bottom Expansion Edge (microSD + JST-XH headers aligned cleanly along bottom)
    cur_x = 24.0 if left_io else 16.0
    for c, spec in bot_io:
        w_s = spec["width"]
        cx = min(bw - 40.0, cur_x + w_s / 2.0)
        cy = bh - 12.5
        register(c, spec, cx, cy)
        cur_x = cx + w_s / 2.0 + 6.5

    # 4. Tight Interior Functional Clusters (Power Stage upper-left/mid; Core & Sensors center)
    interior = power_grp + core_grp
    if interior:
        ix0 = 28.0 if left_io else 16.0
        ix1 = bw - 22.0
        iy0 = 20.0 if not top_rf else 38.0
        iy1 = bh - 25.0
        if iy1 <= iy0 + 8.0:
            iy0 = 22.0
            iy1 = bh - 22.0
        n_int = len(interior)
        cols = min(4, max(2, math.ceil(math.sqrt(n_int * 1.4))))
        rows = max(1, math.ceil(n_int / cols))
        sx = (ix1 - ix0) / max(1, cols - 1) if cols > 1 else 0.0
        sy = (iy1 - iy0) / max(1, rows - 1) if rows > 1 else 0.0
        for idx, (c, spec) in enumerate(interior):
            col = idx % cols
            row = idx // cols
            cx = (ix0 + ix1) / 2.0 if cols == 1 else ix0 + col * sx
            cy = (iy0 + iy1) / 2.0 if rows == 1 else iy0 + row * sy
            register(c, spec, cx, cy)

    row_ys = sorted(row_ys_set) or [bh / 2.0]
    step_y = (row_ys[-1] - row_ys[0]) / max(1, len(row_ys) - 1) if len(row_ys) > 1 else 20.0
    return {"bw": bw, "bh": bh, "rowYs": row_ys, "stepY": max(14.0, step_y), "placed": placed}
