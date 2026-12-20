#!/usr/bin/env python3
"""Stage 1 Master Orchestrator (Chains Stages 1.1 -> 1.9)."""
import argparse, json, os, sys
_DIR = os.path.dirname(os.path.abspath(__file__))
if _DIR not in sys.path:
    sys.path.insert(0, _DIR)
from spec_19_dossier_pdf_compiler import compile_dossier_pdf

def export_design_pdf(spec, out_pdf):
    return compile_dossier_pdf(spec, out_pdf)

def main():
    ap = argparse.ArgumentParser(description="ForgeBot-OS v8.0 Stage 1 (1.1 -> 1.9) Engineering Spec PDF Exporter.")
    ap.add_argument("--spec", required=True)
    ap.add_argument("--pdf", required=True)
    args = ap.parse_args()
    spec = json.loads(open(args.spec, "r", encoding="utf-8").read())
    sz = export_design_pdf(spec, args.pdf)
    print(f"[PASS] Stage 1 (1.1->1.9) Spec PDF: {args.pdf} ({sz:,} B)")

if __name__ == "__main__":
    main()
