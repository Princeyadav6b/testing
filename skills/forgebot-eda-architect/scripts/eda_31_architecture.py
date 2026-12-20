#!/usr/bin/env python3
"""
Stage 3.1: Adaptive PCB Architecture & Compact Board Outline Planner.
Computes optimal board count (1 vs 2 vs 3+), tight commercial board dimensions
(eliminating sparse empty voids), smooth rounded Edge.Cuts corners, and M3 mounting holes.
"""
import math

_UID = 1
def next_uid():
    global _UID
    n = _UID
    _UID += 1
    return f"{n:08x}-4000-8000-a000-{n:012x}"

def fmt(v):
    return f"{float(v):.2f}"

def compute_compact_board_size(n_primary, n_edge_io):
    """Computes a tight, commercial-density PCB outline (e.g. 96x82 mm for a Smart Hub)."""
    min_w_from_io = max(92.0, n_edge_io * 18.0 + 28.0)
    est_w = max(min_w_from_io, min(145.0, 76.0 + math.sqrt(max(1, n_primary)) * 12.5))
    est_h = max(78.0, min(115.0, 62.0 + math.sqrt(max(1, n_primary)) * 9.5))
    return round(est_w, 1), round(est_h, 1)

def build_rounded_edge_cuts(ox, oy, bw, bh, r=3.0):
    """Smooth 3mm rounded-corner Edge.Cuts outline (4 lines + 4 arcs)."""
    c45 = r * (1.0 - math.sqrt(0.5))
    return [
        f'  (gr_line (start {fmt(ox+r)} {fmt(oy)}) (end {fmt(ox+bw-r)} {fmt(oy)}) (stroke (width 0.15) (type default)) (layer "Edge.Cuts") (uuid "{next_uid()}"))',
        f'  (gr_arc (start {fmt(ox+bw-r)} {fmt(oy)}) (mid {fmt(ox+bw-c45)} {fmt(oy+c45)}) (end {fmt(ox+bw)} {fmt(oy+r)}) (stroke (width 0.15) (type default)) (layer "Edge.Cuts") (uuid "{next_uid()}"))',
        f'  (gr_line (start {fmt(ox+bw)} {fmt(oy+r)}) (end {fmt(ox+bw)} {fmt(oy+bh-r)}) (stroke (width 0.15) (type default)) (layer "Edge.Cuts") (uuid "{next_uid()}"))',
        f'  (gr_arc (start {fmt(ox+bw)} {fmt(oy+bh-r)}) (mid {fmt(ox+bw-c45)} {fmt(oy+bh-c45)}) (end {fmt(ox+bw-r)} {fmt(oy+bh)}) (stroke (width 0.15) (type default)) (layer "Edge.Cuts") (uuid "{next_uid()}"))',
        f'  (gr_line (start {fmt(ox+bw-r)} {fmt(oy+bh)}) (end {fmt(ox+r)} {fmt(oy+bh)}) (stroke (width 0.15) (type default)) (layer "Edge.Cuts") (uuid "{next_uid()}"))',
        f'  (gr_arc (start {fmt(ox+r)} {fmt(oy+bh)}) (mid {fmt(ox+c45)} {fmt(oy+bh-c45)}) (end {fmt(ox)} {fmt(oy+bh-r)}) (stroke (width 0.15) (type default)) (layer "Edge.Cuts") (uuid "{next_uid()}"))',
        f'  (gr_line (start {fmt(ox)} {fmt(oy+bh-r)}) (end {fmt(ox)} {fmt(oy+r)}) (stroke (width 0.15) (type default)) (layer "Edge.Cuts") (uuid "{next_uid()}"))',
        f'  (gr_arc (start {fmt(ox)} {fmt(oy+r)}) (mid {fmt(ox+c45)} {fmt(oy+c45)}) (end {fmt(ox+r)} {fmt(oy)}) (stroke (width 0.15) (type default)) (layer "Edge.Cuts") (uuid "{next_uid()}"))',
    ]

def build_mounting_holes(ox, oy, bw, bh, gnd_id):
    """4x grounded M3 mounting holes tucked neatly in the 4 corners."""
    holes = []
    for i, (mx, my) in enumerate([(4.5, 4.5), (bw - 4.5, 4.5), (4.5, bh - 4.5), (bw - 4.5, bh - 4.5)], 1):
        holes.append(f'''  (footprint "MountingHole:MountingHole_3.2mm_M3_Pad_Via" (layer "F.Cu") (uuid "{next_uid()}") (at {fmt(ox+mx)} {fmt(oy+my)})
    (property "Reference" "H{i}" (at 0 -3.8 0) (layer "F.SilkS") (uuid "{next_uid()}") (effects (font (size 0.85 0.85) (thickness 0.14))))
    (property "Value" "M3_GND" (at 0 3.8 0) (layer "F.Fab") (uuid "{next_uid()}") (effects (font (size 0.85 0.85) (thickness 0.14))))
    (attr exclude_from_pos_files exclude_from_bom)
    (pad "1" thru_hole circle (at 0 0) (size 5.6 5.6) (drill 3.2) (layers "*.Cu" "*.Mask") (net {gnd_id} "GND") (uuid "{next_uid()}"))
  )''')
    return holes
