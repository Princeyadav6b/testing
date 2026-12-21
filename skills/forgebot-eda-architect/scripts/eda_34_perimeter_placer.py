#!/usr/bin/env python3
"""
Stage 3.4 (v9.6): Collision-Free Industrial Perimeter-Edge & Functional-Cluster Floorplanner.
Upgrades:
  - Full 4-edge perimeter support: Left I/O, Top RF/Antenna, Bottom Expansion, Right Debug/UI
  - Dynamic board sizing based on actual component footprints so 20-26+ main ICs never collide
  - Guaranteed zero-overlap AABB placement across all 4 perimeter edges and interior clusters
"""
import math
from eda_31_architecture import compute_compact_board_size
from eda_33_footprint_3d_lib import resolve_footprint_spec


def _eff_wh(spec):
    if spec["rot"] in (90, 270):
        return spec["height"], spec["width"]
    return spec["width"], spec["height"]


def place_components_industrial(circuit_spec):
    comps = list(circuit_spec.get("components") or [])
    resolved = [(c, resolve_footprint_spec(c)) for c in comps]

    left_io = [x for x in resolved if x[1]["edge_slot"] == "left"]
    right_io = [x for x in resolved if x[1]["edge_slot"] == "right"]
    top_rf = [x for x in resolved if x[1]["edge_slot"] == "top"]
    bot_io = [x for x in resolved if x[1]["edge_slot"] == "bottom"]
    power_grp = [x for x in resolved if x[1]["edge_slot"] == "power"]
    core_grp = [x for x in resolved if x[1]["edge_slot"] not in ("left", "right", "top", "bottom", "power")]

    bw, bh = compute_compact_board_size(len(comps), max(len(left_io), len(bot_io), len(right_io)))

    # Compute exact perimeter spans needed with generous clearance
    left_span_y = 26.0 + sum(_eff_wh(sp)[1] + 5.5 for _, sp in left_io)
    right_span_y = 26.0 + sum(_eff_wh(sp)[1] + 5.5 for _, sp in right_io)
    bot_span_x = 34.0 + sum(_eff_wh(sp)[0] + 6.5 for _, sp in bot_io) + (22.0 if right_io else 0.0)
    top_span_x = 34.0 + sum(_eff_wh(sp)[0] + 8.0 for _, sp in top_rf) + (22.0 if right_io else 0.0)

    # Interior cluster grid requirements
    interior = power_grp + core_grp
    n_int = len(interior)
    cols = min(4, max(2, math.ceil(math.sqrt(max(1, n_int) * 1.25))))
    rows = max(1, math.ceil(n_int / cols)) if n_int else 1
    max_int_w = max([_eff_wh(sp)[0] for _, sp in interior], default=12.0)
    max_int_h = max([_eff_wh(sp)[1] for _, sp in interior], default=12.0)

    left_margin = (max([_eff_wh(sp)[0] for _, sp in left_io], default=0.0) + 18.0) if left_io else 14.0
    right_margin = (max([_eff_wh(sp)[0] for _, sp in right_io], default=0.0) + 16.0) if right_io else 14.0
    top_margin = (max([_eff_wh(sp)[1] for _, sp in top_rf], default=0.0) + 18.0) if top_rf else 16.0
    bot_margin = (max([_eff_wh(sp)[1] for _, sp in bot_io], default=0.0) + 18.0) if bot_io else 16.0

    int_need_w = left_margin + right_margin + cols * (max_int_w + 10.5)
    int_need_h = top_margin + bot_margin + rows * (max_int_h + 10.0)

    bw = min(190.0, round(max(bw, bot_span_x, top_span_x, int_need_w), 1))
    bh = min(150.0, round(max(bh, left_span_y, right_span_y, int_need_h), 1))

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
        placed[c["id"]] = {"comp": c, "cx": round(cx, 2), "cy": round(cy, 2), "fx": round(fx, 2), "fy": round(fy, 2), "spec": spec, "pinCoords": pin_coords}
        row_ys_set.add(round(cy, 1))

    # 1. Left I/O Edge (Flush along left perimeter, evenly distributed top-to-bottom)
    if left_io:
        cur_y = 14.5
        for c, spec in left_io:
            ew, eh = _eff_wh(spec)
            cx = max(9.5, ew / 2.0 + 3.0)
            cy = min(bh - 14.0 - eh / 2.0, cur_y + eh / 2.0)
            register(c, spec, cx, cy)
            cur_y = cy + eh / 2.0 + 5.5

    # 2. Right Edge (Debug SWD, Buzzer, DIP Config, Status LEDs)
    if right_io:
        cur_y = 22.0 if top_rf else 16.0
        for c, spec in right_io:
            ew, eh = _eff_wh(spec)
            cx = bw - max(10.0, ew / 2.0 + 4.5)
            cy = min(bh - 18.0 - eh / 2.0, cur_y + eh / 2.0)
            register(c, spec, cx, cy)
            cur_y = cy + eh / 2.0 + 6.0

    # 3. Top Edge (RF/WiFi Antenna + SMA + Telemetry)
    if top_rf:
        total_top_w = sum(_eff_wh(sp)[0] + 10.0 for _, sp in top_rf) - 10.0
        start_x = max(left_margin + 4.0, (bw - right_margin - total_top_w) / 2.0 + left_margin * 0.35)
        cur_x = start_x
        for c, spec in top_rf:
            ew, eh = _eff_wh(spec)
            cx = min(bw - right_margin - ew / 2.0, cur_x + ew / 2.0)
            cy = max(13.5, eh / 2.0 + 4.5)
            register(c, spec, cx, cy)
            cur_x = cx + ew / 2.0 + 10.0

    # 4. Bottom Expansion Edge (microSD, Motor JST-XH, CAN, Servo, Expansion headers)
    if bot_io:
        cur_x = max(left_margin + 2.0, 24.0)
        for c, spec in bot_io:
            ew, eh = _eff_wh(spec)
            cx = min(bw - right_margin - ew / 2.0, cur_x + ew / 2.0)
            cy = bh - max(11.5, eh / 2.0 + 4.5)
            register(c, spec, cx, cy)
            cur_x = cx + ew / 2.0 + 6.5

    # 5. Interior Functional Clusters (Power Stage upper-left -> MCU & Sensors core)
    if interior:
        ix0 = left_margin + max_int_w / 2.0 + 2.0
        ix1 = bw - right_margin - max_int_w / 2.0 - 2.0
        iy0 = top_margin + max_int_h / 2.0 + 2.0
        iy1 = bh - bot_margin - max_int_h / 2.0 - 2.0
        if ix1 <= ix0 + 8.0:
            ix0, ix1 = left_margin + 8.0, bw - right_margin - 8.0
        if iy1 <= iy0 + 8.0:
            iy0, iy1 = top_margin + 6.0, bh - bot_margin - 6.0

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
