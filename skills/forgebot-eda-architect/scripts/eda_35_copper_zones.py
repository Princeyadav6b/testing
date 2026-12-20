#!/usr/bin/env python3
"""
Stage 3.5: Dual-Layer Copper Pours, Power Planes & Perimeter EMI GND Stitching.
Generates solid B.Cu GND plane + F.Cu GND return pour (giving authentic filled-copper
relief visible under solder mask) plus perimeter EMI ground stitching vias.
"""
from eda_31_architecture import next_uid, fmt

def build_dual_layer_copper_zones(ox, oy, bw, bh, gnd_id):
    """Generates both B.Cu solid GND plane and F.Cu GND copper pour with thermal reliefs."""
    zones = []
    for layer in ("B.Cu", "F.Cu"):
        zones.append(f'''  (zone (net {gnd_id}) (net_name "GND") (layer "{layer}") (uuid "{next_uid()}") (hatch edge 0.5)
    (connect_pads (clearance 0.35))
    (min_thickness 0.25)
    (fill yes (thermal_gap 0.35) (thermal_bridge_width 0.45))
    (polygon
      (pts
        (xy {fmt(ox+1.6)} {fmt(oy+1.6)})
        (xy {fmt(ox+bw-1.6)} {fmt(oy+1.6)})
        (xy {fmt(ox+bw-1.6)} {fmt(oy+bh-1.6)})
        (xy {fmt(ox+1.6)} {fmt(oy+bh-1.6)})
      )
    )
  )''')
    return "\n".join(zones)

def generate_emi_stitching_vias(ox, oy, bw, bh, gnd_id, step=11):
    """Perimeter EMI GND via fence around all 4 edges."""
    if gnd_id <= 0:
        return []
    vias = []
    for sx in range(int(ox + 11), int(ox + bw - 9), step):
        vias.append((sx, oy + 2.8, 0.75, 0.38, gnd_id))
        vias.append((sx, oy + bh - 2.8, 0.75, 0.38, gnd_id))
    for sy in range(int(oy + 11), int(oy + bh - 9), step):
        vias.append((ox + 2.8, sy, 0.75, 0.38, gnd_id))
        vias.append((ox + bw - 2.8, sy, 0.75, 0.38, gnd_id))
    return vias
