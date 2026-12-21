#!/usr/bin/env python3
"""
ForgeBot-OS v9.6 Pro-EDA 10-Stage Master Orchestrator (Stages 3.0 -> 3.9).
Chains:
  3.0 eda_30_pcb_preview_png        - True 1-to-1 KiCad PCB Layout Approval Preview PNG
  3.1 eda_31_architecture           - Compact board outline, rounded corners, M3 mounting holes
  3.1b eda_31b_smart_component_selector - Best-in-class production IC & protection selector
  3.2 eda_32_subcircuit_synthesizer - Collision-free net-wired SMD passives, ESD, shunts, crystals, buck ICs
  3.3 eda_33_footprint_3d_lib       - 30+ verified official KiCad 9/10 3D STEP models (zero missing bodies)
  3.4 eda_34_perimeter_placer       - 4-edge perimeter I/O placement + collision-free functional clustering
  3.5 eda_35_copper_zones           - Dual-layer F.Cu + B.Cu GND copper pours + EMI stitching via fence
  3.6 eda_36_router_45deg           - Staggered SMD fanout + 45-degree chamfered 0-short routing
  3.7 eda_37_schematic_partitioner  - Multi-block bordered A3 schematic (.kicad_sch)
  3.8 eda_38_drc_erc_verifier       - Automated 0-short DRC & balanced S-expression audit gate
  3.9 eda_39_fab_and_docs           - JLCPCB CPL placement CSV + Master Harness CSV + Working Guide PDF
"""
import argparse, json, os, re, sys

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from eda_30_pcb_preview_png import render_step3_pcb_preview_png
from eda_31_architecture import next_uid, fmt, build_rounded_edge_cuts, build_mounting_holes
from eda_31b_smart_component_selector import build_pro_circuit_spec
from eda_32_subcircuit_synthesizer import synthesize_support_subcircuits
from eda_34_perimeter_placer import place_components_industrial
from eda_35_copper_zones import build_dual_layer_copper_zones
from eda_36_router_45deg import route_pcb_45deg
from eda_37_schematic_partitioner import export_partitioned_schematic
from eda_38_drc_erc_verifier import audit_kicad_output
from eda_39_fab_and_docs import export_cpl_csv, export_circuit_working_pdf


def export_kicad_pcb(circuit_spec, out_path, cpl_path=None, preview_path=None):
    layout = place_components_industrial(circuit_spec)
    bw, bh, placed = layout["bw"], layout["bh"], layout["placed"]
    ox, oy = 40.0, 40.0

    net_names, pin_net = [], {}
    for w in circuit_spec.get("wires") or []:
        nn = w.get("net") or "NET"
        if nn not in net_names:
            net_names.append(nn)
        pin_net[w.get("from", "")] = nn
        pin_net[w.get("to", "")] = nn
    for req_net in ("GND", "3V3", "5V", "VBAT"):
        if req_net not in net_names:
            net_names.append(req_net)
    net_id_map = {nn: i + 1 for i, nn in enumerate(net_names)}
    gnd_id = net_id_map["GND"]

    net_defs = ['  (net 0 "")'] + [f'  (net {nid} "{nn}")' for nn, nid in net_id_map.items()]
    edge_lines = build_rounded_edge_cuts(ox, oy, bw, bh, r=3.0)
    holes = build_mounting_holes(ox, oy, bw, bh, gnd_id)

    fp_blocks = []
    cpl_rows = []
    for item in placed.values():
        comp, spec = item["comp"], item["spec"]
        fx, fy = ox + item["fx"], oy + item["fy"]
        at_str = f"{fmt(fx)} {fmt(fy)} {spec['rot']}" if spec["rot"] else f"{fmt(fx)} {fmt(fy)}"
        attr_str = "(attr smd)" if spec["smd"] else "(attr through_hole)"
        cpl_rows.append((comp.get("ref", comp["id"]), comp.get("name", comp["id"])[:24], spec["kind"], round(item["cx"], 2), round(item["cy"], 2), spec["rot"], "Top"))

        pads = []
        comp_pins = comp.get("pins") or []
        for pi, lp in enumerate(spec["localPads"]):
            pin_name = comp_pins[pi] if pi < len(comp_pins) else None
            nn = pin_net.get(f"{comp['id']}.{pin_name}", "") if pin_name else ""
            nid = net_id_map.get(nn, 0)
            if spec["smd"]:
                pads.append(f'    (pad "{lp["num"]}" smd roundrect (at {fmt(lp["x"])} {fmt(lp["y"])}) (size {fmt(spec["padSize"][0])} {fmt(spec["padSize"][1])}) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15) (net {nid} "{nn}") (uuid "{next_uid()}"))')
            else:
                shape = "rect" if pi == 0 else "oval"
                pads.append(f'    (pad "{lp["num"]}" thru_hole {shape} (at {fmt(lp["x"])} {fmt(lp["y"])}) (size {fmt(spec["padSize"][0])} {fmt(spec["padSize"][1])}) (drill {fmt(spec["drill"])}) (layers "*.Cu" "*.Mask") (net {nid} "{nn}") (uuid "{next_uid()}"))')

        hw, hh = spec["width"] / 2.0, spec["height"] / 2.0
        if spec["kind"] in ("cap_radial", "buzzer"):
            rad = 5.2 if spec["kind"] == "cap_radial" else 6.0
            cx_c = 2.50 if spec["kind"] == "cap_radial" else 3.80
            silk = f'    (fp_circle (center {fmt(cx_c)} 0.00) (end {fmt(cx_c + rad)} 0.00) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{next_uid()}"))'
            ref_pos, val_pos = f"(at {fmt(cx_c)} -{fmt(rad+1.3)} 0)", f"(at {fmt(cx_c)} {fmt(rad+1.3)} 0)"
        elif spec["kind"] in ("terminal_508", "jst_xh"):
            n_p = len(spec["localPads"])
            pitch = 5.08 if spec["kind"] == "terminal_508" else 2.50
            x2 = (n_p - 1) * pitch + (2.6 if spec["kind"] == "terminal_508" else 2.4)
            y_hi = 4.6 if spec["kind"] == "terminal_508" else 3.2
            silk = f'    (fp_rect (start -2.50 -{fmt(y_hi)}) (end {fmt(x2)} {fmt(y_hi)}) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{next_uid()}"))'
            mid_x = ((n_p - 1) * pitch) / 2.0
            ref_pos, val_pos = f"(at {fmt(mid_x)} -{fmt(y_hi+1.5)} 0)", f"(at {fmt(mid_x)} {fmt(y_hi+1.5)} 0)"
        else:
            silk = f'    (fp_rect (start {fmt(-hw)} {fmt(-hh)}) (end {fmt(hw)} {fmt(hh)}) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{next_uid()}"))'
            ref_pos, val_pos = f"(at 0.00 {fmt(-hh-1.4)} 0)", f"(at 0.00 {fmt(hh+1.4)} 0)"

        fp_blocks.append(f'''  (footprint "{spec["fp"]}" (layer "F.Cu") (uuid "{next_uid()}") (at {at_str})
    (property "Reference" "{comp.get("ref", comp["id"])}" {ref_pos} (layer "F.SilkS") (uuid "{next_uid()}") (effects (font (size 0.85 0.85) (thickness 0.14))))
    (property "Value" "{comp.get("name", comp["id"])[:24]}" {val_pos} (layer "F.Fab") (uuid "{next_uid()}") (effects (font (size 0.8 0.8) (thickness 0.13))))
    {attr_str}
{silk}
{chr(10).join(pads)}
    (model "{spec["model"]}" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))
  )''')

    # Stage 3.2: Collision-free net-wired SMD support sub-circuits
    sup_blocks, sup_cpl = synthesize_support_subcircuits(placed, ox, oy, bw, bh, gnd_id, net_id_map=net_id_map)
    fp_blocks.extend(sup_blocks)
    cpl_rows.extend(sup_cpl)

    # Stage 3.6: 45-degree chamfered zero-short routing + EMI stitching vias
    segs, vias = route_pcb_45deg(circuit_spec, layout, ox, oy, net_id_map)
    tracks = [f'  (segment (start {fmt(x1)} {fmt(y1)}) (end {fmt(x2)} {fmt(y2)}) (width {w}) (layer "{ly}") (net {nid}) (uuid "{next_uid()}"))' for (x1, y1, x2, y2, w, ly, nid) in segs]
    tracks += [f'  (via (at {fmt(vx)} {fmt(vy)}) (size {vs}) (drill {vd}) (layers "F.Cu" "B.Cu") (net {nid}) (uuid "{next_uid()}"))' for (vx, vy, vs, vd, nid) in vias]

    board_title = str(circuit_spec.get("name", "FORGEBOT CONTROLLER")).upper()[:36]
    board_silk = [
        f'  (gr_text "{board_title} | FORGEBOT v9.6" (at {fmt(ox + bw/2.0)} {fmt(oy + 4.8)} 0) (layer "F.SilkS") (uuid "{next_uid()}") (effects (font (size 1.4 1.4) (thickness 0.25) bold)))',
        f'  (gr_text "FORGEBOT-OS v9.6 PRO-EDA | 0-SHORT DRC | {bw:.0f}x{bh:.0f}mm" (at {fmt(ox + bw/2.0 + 4.0)} {fmt(oy + bh - 3.6)} 0) (layer "F.SilkS") (uuid "{next_uid()}") (effects (font (size 0.9 0.9) (thickness 0.16))))',
    ]

    # Stage 3.5: Dual-layer copper pours (B.Cu + F.Cu GND)
    gnd_zones = build_dual_layer_copper_zones(ox, oy, bw, bh, gnd_id)

    pcb = f'''(kicad_pcb (version 20241229) (generator "forgebot_pro_eda_v96") (generator_version "9.6")
  (general (thickness 1.6) (legacy_teardrops no))
  (paper "A4")
  (layers
    (0 "F.Cu" signal)
    (31 "B.Cu" signal)
    (34 "B.Paste" user)
    (35 "F.Paste" user)
    (36 "B.SilkS" user "B.Silkscreen")
    (37 "F.SilkS" user "F.Silkscreen")
    (38 "B.Mask" user)
    (39 "F.Mask" user)
    (44 "Edge.Cuts" user)
    (46 "B.CrtYd" user "B.Courtyard")
    (47 "F.CrtYd" user "F.Courtyard")
    (48 "B.Fab" user)
    (49 "F.Fab" user)
  )
  (setup
    (stackup
      (layer "F.SilkS" (type "Top Silk Screen") (color "White"))
      (layer "F.Paste" (type "Top Solder Paste"))
      (layer "F.Mask" (type "Top Solder Mask") (color "Green") (thickness 0.01))
      (layer "F.Cu" (type "copper") (thickness 0.035))
      (layer "dielectric 1" (type "core") (thickness 1.51) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))
      (layer "B.Cu" (type "copper") (thickness 0.035))
      (layer "B.Mask" (type "Bottom Solder Mask") (color "Green") (thickness 0.01))
      (layer "B.Paste" (type "Bottom Solder Paste"))
      (layer "B.SilkS" (type "Bottom Silk Screen") (color "White"))
      (copper_finish "ENIG")
      (dielectric_constraints no)
    )
    (pad_to_mask_clearance 0.05)
  )
{chr(10).join(net_defs)}
{chr(10).join(edge_lines)}
{chr(10).join(board_silk)}
{chr(10).join(holes)}
{chr(10).join(fp_blocks)}
{chr(10).join(tracks)}
{gnd_zones}
)
'''
    # Stage 3.8: Automated DRC & S-expression audit gate
    audit = audit_kicad_output(pcb, segs)
    if not audit["passed"]:
        raise RuntimeError(f"Stage 3.8 DRC Audit FAILED: {audit}")

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(pcb)
    if cpl_path:
        export_cpl_csv(cpl_rows, cpl_path)
    if preview_path:
        render_step3_pcb_preview_png(circuit_spec, [{"comps": len(fp_blocks), "segs": len(segs), "vias": len(vias), "shorts": audit["shorts"]}], preview_path, layout=layout, segs=segs, cpl_rows=cpl_rows, ox=ox, oy=oy)
    return len(fp_blocks), len(segs), len(vias), audit["shorts"]


def export_kicad_sch(circuit_spec, out_sch):
    return export_partitioned_schematic(circuit_spec, out_sch)


def export_harness_csv(circuit_spec, out_path):
    rows = ["From,To,Net,Type,AWG,Length_m,Max_Current_A"]
    for w in circuit_spec.get("wires") or []:
        rows.append(f'"{w.get("from","")}","{w.get("to","")}","{w.get("net","")}","{w.get("type","")}",{w.get("awg",22)},{w.get("length_m",0.2)},{w.get("max_a",1.0)}')
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(rows) + "\n")


def export_all_boards(circuit_spec, out_dir):
    """Exports 1 or more KiCad 9/10 PCBs + Partitioned Schematics + CPL + True Preview PNG + Harness CSV + Working PDF."""
    os.makedirs(out_dir, exist_ok=True)
    boards = circuit_spec.get("boards")
    if not boards:
        boards = [{
            "slug": "01_mainboard",
            "name": circuit_spec.get("name", "Main Controller PCB"),
            "role": "Unified Single-Board Controller",
            "components": circuit_spec.get("components") or [],
            "wires": circuit_spec.get("wires") or [],
        }]

    summary = []
    all_csv_rows = ["Board,From,To,Net,Type,AWG,Length_m,Max_Current_A"]
    for idx, b in enumerate(boards, 1):
        slug = re.sub(r"[^a-z0-9]+", "_", str(b.get("slug") or b.get("name") or f"board_{idx}").lower()).strip("_")
        pcb_path = os.path.join(out_dir, f"03_Board_{idx:02d}_{slug}.kicad_pcb")
        sch_path = os.path.join(out_dir, f"03_Board_{idx:02d}_{slug}.kicad_sch")
        cpl_path = os.path.join(out_dir, f"03_Board_{idx:02d}_{slug}_JLCPCB_CPL.csv")
        prev_path = os.path.join(out_dir, "03_Step3_PCB_Layout_Preview.png") if idx == 1 else os.path.join(out_dir, f"03_Board_{idx:02d}_{slug}_Preview.png")
        n_fp, n_seg, n_via, shorts = export_kicad_pcb(b, pcb_path, cpl_path=cpl_path, preview_path=prev_path)
        n_sym, n_w = export_kicad_sch(b, sch_path)
        summary.append({"slug": slug, "pcb": pcb_path, "sch": sch_path, "cpl": cpl_path, "preview": prev_path, "comps": n_fp, "segs": n_seg, "vias": n_via, "shorts": shorts, "syms": n_sym})
        for w in b.get("wires") or []:
            all_csv_rows.append(f'"{b.get("name",slug)}","{w.get("from","")}","{w.get("to","")}","{w.get("net","")}","{w.get("type","")}",{w.get("awg",22)},{w.get("length_m",0.2)},{w.get("max_a",1.0)}')

    csv_path = os.path.join(out_dir, "03_Master_Wiring_Harness.csv")
    with open(csv_path, "w", encoding="utf-8") as f:
        f.write("\n".join(all_csv_rows) + "\n")

    pdf_path = os.path.join(out_dir, "03_Electrical_Architecture_and_Working.pdf")
    pdf_sz = export_circuit_working_pdf(circuit_spec, boards, pdf_path)
    return summary, csv_path, pdf_path, pdf_sz


def main():
    ap = argparse.ArgumentParser(description="ForgeBot-OS v9.6 Pro-EDA KiCad 9/10 Exporter.")
    ap.add_argument("--circuit", default=None, help="Path to circuit JSON spec")
    ap.add_argument("--archetype", default=None, choices=["rover", "cobot_arm"], help="Built-in Pro-EDA archetype if --circuit omitted")
    ap.add_argument("--name", default="ForgeBot Pro Controller", help="Robot name when using --archetype")
    ap.add_argument("--pcb", required=True)
    ap.add_argument("--csv", default=None)
    ap.add_argument("--sch", default=None)
    ap.add_argument("--cpl", default=None)
    ap.add_argument("--preview", default=None, help="Output path for true 1-to-1 PCB Layout Preview PNG")
    args = ap.parse_args()

    if args.circuit:
        spec = json.loads(open(args.circuit, "r", encoding="utf-8").read())
    elif args.archetype:
        spec = build_pro_circuit_spec(args.name, args.archetype)
    else:
        raise SystemExit("Provide either --circuit <json> or --archetype <rover|cobot_arm>")

    n_fp, n_seg, n_via, shorts = export_kicad_pcb(spec, args.pcb, cpl_path=args.cpl, preview_path=args.preview)
    print(f"[PASS] ForgeBot-OS v9.6 PCB: {args.pcb} ({n_fp} 3D footprints, {n_seg} 45-deg segs, {n_via} vias, {shorts} shorts)")
    if args.sch:
        ns, nw = export_kicad_sch(spec, args.sch)
        print(f"[PASS] Partitioned Schematic: {args.sch} ({ns} symbols, {nw} net labels)")
    if args.csv:
        export_harness_csv(spec, args.csv)
    if args.preview:
        print(f"[PASS] True 1-to-1 PCB Preview PNG: {args.preview}")


if __name__ == "__main__":
    main()
