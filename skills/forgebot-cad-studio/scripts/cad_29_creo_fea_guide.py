#!/usr/bin/env python3
"""Stage 2.9: Creo Live Simulation FEA Setup Guide & Mass/CG Report Generator."""
import os
from cad_21_coordinate_datum import normalize_cad_parts
from cad_23_enclosure_shell_dfm import audit_enclosure_dfm
from cad_24_fasteners_bosses import compute_fastener_plan

def write_creo_fea_guide(cad_spec, out_txt):
    norm = normalize_cad_parts(cad_spec)
    dfm = audit_enclosure_dfm(norm["parts"])
    fast = compute_fastener_plan(cad_spec)
    ew, ed, eh = norm["envelope_mm"]
    text = f"""FORGEBOT-OS v8.0 - CREO LIVE SIMULATION FEA & CAD DFM GUIDE
================================================================
Model: {cad_spec.get("name", "Robot Assembly")}
Envelope (X x Y x Z): {ew} x {ed} x {eh} mm | Parts: {len(norm["parts"])} | DFM Audit: {dfm["status"]}
Recommended Fasteners: {fast["primary_screw"]} + {fast["heat_set_inserts"]}x Heat-Set Inserts

4-STEP CREO LIVE SIMULATION CHECKLIST:
1. Open 02_3D_Solid_Creo_FEA.step in Creo Parametric (AP214 RGB B-Rep Solid -> Solid Geometry = GREEN).
2. Assign Material: Model -> Prepare -> Model Properties -> Material -> Change -> ALUMINUM_6061 or PETG/ABS.
3. Apply Structural Constraint: Live Simulation -> Fixed -> select ground-contact feet or enclosure base faces.
4. Apply Loads: Live Simulation -> Gravity (-Z = 9.81 m/s^2) + payload Force -> click Simulate.
"""
    os.makedirs(os.path.dirname(os.path.abspath(out_txt)), exist_ok=True)
    with open(out_txt, "w", encoding="utf-8") as f:
        f.write(text)
    return os.path.getsize(out_txt)
