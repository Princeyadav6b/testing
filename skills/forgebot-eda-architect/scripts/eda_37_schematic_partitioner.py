#!/usr/bin/env python3
"""
Stage 3.7: Multi-Block Partitioned A3 Schematic Engine.
Generates clean solid-bordered functional subsystem blocks (Power Input, 5V/3.3V Supplies,
Processor Core, Connectivity/I/O, Sensors & Actuators) with bidirectional global net labels.
"""
import math, os, re
from eda_31_architecture import next_uid, fmt

def _snap254(v):
    return round(float(v) / 2.54) * 2.54

def export_partitioned_schematic(circuit_spec, out_sch):
    comps = circuit_spec.get("components") or []
    wires = circuit_spec.get("wires") or []

    zone_map = {"Power": 1, "Protection": 1, "Control": 2, "Actuation": 3, "Sensors": 4}
    zone_titles = {
        1: "POWER INPUT & VOLTAGE SUPPLIES",
        2: "PROCESSOR & CONNECTIVITY CORE",
        3: "ACTUATION / AUDIO / DRIVERS",
        4: "SENSORS & STORAGE I/O",
        5: "EXPANSION & MECHANICAL",
    }
    buckets = {}
    for c in comps:
        z = int(c.get("zone") or zone_map.get(c.get("category", ""), 2))
        buckets.setdefault(z, []).append(c)

    lib_syms, sym_insts, zone_boxes = [], [], []
    pin_world = {}
    zones_sorted = sorted(buckets.keys())
    col_step = min(86.36, _snap254(355.6 / max(1, len(zones_sorted))))

    for zi, z in enumerate(zones_sorted):
        items = buckets[z]
        cx = _snap254(48.26 + zi * col_step)
        cy = 48.26
        z_min_y = cy
        for c in items:
            pins = c.get("pins") or ["1", "2"]
            n_left = max(1, math.ceil(len(pins) / 2))
            n_right = len(pins) - n_left
            rows = max(n_left, n_right, 2)
            box_h = _snap254((rows + 1) * 2.54)
            box_w = 22.86
            lib_name = re.sub(r"[^A-Za-z0-9_]", "_", str(c.get("id", "COMP")))

            pin_defs = []
            for pi, pname in enumerate(pins):
                is_left = pi < n_left
                idx_side = pi if is_left else (pi - n_left)
                px = -box_w / 2.0 - 2.54 if is_left else box_w / 2.0 + 2.54
                py = _snap254((rows / 2.0 - 0.5 - idx_side) * 2.54)
                rot = 0 if is_left else 180
                pin_defs.append(f'        (pin passive line (at {fmt(px)} {fmt(py)} {rot}) (length 2.54) (name "{pname}" (effects (font (size 1.0 1.0)))) (number "{pi+1}" (effects (font (size 1.0 1.0)))))')
                pin_world[f"{c['id']}.{pname}"] = (cx + px, cy - py, is_left)

            lib_syms.append(f"""    (symbol "ForgeBot:{lib_name}" (in_bom yes) (on_board yes)
      (property "Reference" "{c.get('ref','U')}" (at 0 {fmt(box_h/2+2.54)} 0) (effects (font (size 1.27 1.27))))
      (property "Value" "{c.get('name', c['id'])}" (at 0 {fmt(-box_h/2-2.54)} 0) (effects (font (size 1.27 1.27))))
      (symbol "{lib_name}_0_1"
        (rectangle (start {fmt(-box_w/2)} {fmt(box_h/2)}) (end {fmt(box_w/2)} {fmt(-box_h/2)}) (stroke (width 0.254) (type default)) (fill (type background)))
      )
      (symbol "{lib_name}_1_1"
{chr(10).join(pin_defs)}
      )
    )""")

            sym_insts.append(f"""  (symbol (lib_id "ForgeBot:{lib_name}") (at {fmt(cx)} {fmt(cy)} 0) (unit 1) (in_bom yes) (on_board yes) (uuid "{next_uid()}")
    (property "Reference" "{c.get('ref', c['id'])}" (at {fmt(cx)} {fmt(cy - box_h/2 - 2.54)} 0) (effects (font (size 1.27 1.27))))
    (property "Value" "{c.get('name', c['id'])}" (at {fmt(cx)} {fmt(cy + box_h/2 + 2.54)} 0) (effects (font (size 1.27 1.27))))
  )""")
            cy = _snap254(cy + box_h + 20.32)

        z_max_y = max(cy - 10.16, z_min_y + 40.64)
        zx1, zx2 = _snap254(cx - 33.02), _snap254(cx + 33.02)
        z_title = zone_titles.get(z, str(items[0].get("category", "SUBSYSTEM")).upper())
        zone_boxes.append(f'  (rectangle (start {fmt(zx1)} {fmt(z_min_y - 15.24)}) (end {fmt(zx2)} {fmt(z_max_y)}) (stroke (width 0.30) (type solid) (color 40 70 110 1)) (fill (type none)) (uuid "{next_uid()}"))')
        zone_boxes.append(f'  (text "{z_title}" (at {fmt(zx1 + 2.54)} {fmt(z_min_y - 17.78)} 0) (effects (font (size 1.9 1.9) bold) (justify left)) (uuid "{next_uid()}"))')

    wire_lines, labels = [], []
    labeled_pins = set()
    for w in wires:
        nn = w.get("net") or "NET"
        for ep in (w.get("from", ""), w.get("to", "")):
            if ep in labeled_pins or ep not in pin_world:
                continue
            labeled_pins.add(ep)
            px, py, is_left = pin_world[ep]
            ex = px - 7.62 if is_left else px + 7.62
            wire_lines.append(f'  (wire (pts (xy {fmt(px)} {fmt(py)}) (xy {fmt(ex)} {fmt(py)})) (stroke (width 0) (type default)) (uuid "{next_uid()}"))')
            rot = 180 if is_left else 0
            just = "right" if is_left else "left"
            labels.append(f'  (global_label "{nn}" (shape bidirectional) (at {fmt(ex)} {fmt(py)} {rot}) (effects (font (size 1.15 1.15)) (justify {just})) (uuid "{next_uid()}"))')

    sch = f"""(kicad_sch (version 20231120) (generator "forgebot_eda_v7") (generator_version "7.0")
  (uuid "{next_uid()}")
  (paper "A3")
  (title_block
    (title "{circuit_spec.get('name', 'Robot Schematic')}")
    (comment 1 "Generated by ForgeBot-OS v7.0 - 9-Stage Pro-EDA Engine")
  )
  (lib_symbols
{chr(10).join(lib_syms)}
  )
{chr(10).join(zone_boxes)}
{chr(10).join(sym_insts)}
{chr(10).join(wire_lines)}
{chr(10).join(labels)}
)
"""
    os.makedirs(os.path.dirname(os.path.abspath(out_sch)), exist_ok=True)
    with open(out_sch, "w", encoding="utf-8") as f:
        f.write(sch)
    return len(sym_insts), len(wire_lines)
