#!/usr/bin/env python3
"""
ForgeBot-OS v8.0 Stage 5 Orchestrator (Sub-stages 5.1 -> 5.9).
Generates 05_Manufacturing_and_Bringup_Playbook.pdf + 05_Smoke_Test_Checklist.md.
"""
import argparse, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from mfg_51_3dprint_cnc_slicer import build_fab_plan
from mfg_52_pcba_fab_spec import build_pcba_spec
from mfg_53_fastener_kit_bom import build_fastener_kit
from mfg_54_assembly_sop_builder import build_assembly_sop
from mfg_55_smoke_test_protocol import build_smoke_test_steps
from mfg_56_sensor_calibration import build_calibration_plan
from mfg_57_fmea_safety_matrix import build_fmea_matrix
from mfg_58_qa_signoff_checklist import write_qa_checklist_md
from mfg_59_manufacturing_pdf_exporter import compile_manufacturing_pdf


def export_manufacturing_pack(design_spec, cad_spec, circuit_spec, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    robot_name = design_spec.get("robot_name", cad_spec.get("name", "ForgeBot"))
    fab_rows = build_fab_plan(cad_spec)
    pcba_spec = build_pcba_spec(circuit_spec)
    fasteners = build_fastener_kit(cad_spec, circuit_spec)
    sop_steps = build_assembly_sop(design_spec)
    smoke_steps = build_smoke_test_steps()
    calib_steps = build_calibration_plan()
    fmea_rows = build_fmea_matrix()

    p_md = os.path.join(out_dir, "05_Smoke_Test_Checklist.md")
    p_pdf = os.path.join(out_dir, "05_Manufacturing_and_Bringup_Playbook.pdf")
    write_qa_checklist_md(robot_name, smoke_steps, p_md)
    sz_pdf = compile_manufacturing_pdf(
        robot_name, fab_rows, pcba_spec, fasteners, sop_steps, smoke_steps, calib_steps, fmea_rows, p_pdf
    )
    return {"pdf": p_pdf, "pdf_bytes": sz_pdf, "checklist_md": p_md}


def main():
    ap = argparse.ArgumentParser(description="Export Stage 5 Manufacturing & Bring-Up QA Pack")
    ap.add_argument("--design", required=True)
    ap.add_argument("--cad", required=True)
    ap.add_argument("--circuit", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()
    d = json.load(open(args.design, "r", encoding="utf-8"))
    c = json.load(open(args.cad, "r", encoding="utf-8"))
    e = json.load(open(args.circuit, "r", encoding="utf-8"))
    res = export_manufacturing_pack(d, c, e, args.out_dir)
    print(f"[OK] Stage 5 Manufacturing Pack: {res['pdf']} ({res['pdf_bytes']:,} B) + {res['checklist_md']}")


if __name__ == "__main__":
    main()
