#!/usr/bin/env python3
"""
ForgeBot-OS v8.1 Stage 0 Orchestrator (Sub-stages 0.1 -> 0.5).
Resolves user build mode (cots_assemble vs custom_scratch vs hybrid_shield),
adapts specs, and exports COTS plug-and-play module wiring guide when applicable.
"""
import argparse, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from mode_01_intake_classifier import classify_build_mode, get_intake_options
from mode_03_circuit_mode_adapter import export_cots_wiring_guide
from mode_04_cad_mount_adapter import annotate_cad_for_mode
from mode_05_pipeline_router import build_mode_policy


def resolve_and_adapt(design_spec, cad_spec, circuit_spec, explicit_mode=None, user_prompt=""):
    mode = classify_build_mode(
        user_prompt=user_prompt or design_spec.get("mission", ""),
        explicit_mode=explicit_mode or design_spec.get("build_mode"),
    )
    policy = build_mode_policy(mode)
    d2 = dict(design_spec)
    d2["build_mode"] = mode
    d2["build_mode_title"] = policy["title"]
    c2 = annotate_cad_for_mode(cad_spec, mode)
    e2 = dict(circuit_spec)
    e2["build_mode"] = mode
    return mode, policy, d2, c2, e2


def main():
    ap = argparse.ArgumentParser(description="Resolve ForgeBot-OS v8.1 Build Mode")
    ap.add_argument("--mode", default=None, choices=["cots_assemble", "custom_scratch", "hybrid_shield"])
    ap.add_argument("--prompt", default="")
    args = ap.parse_args()
    mode = classify_build_mode(args.prompt, args.mode)
    print(json.dumps({"resolved_mode": mode, "policy": build_mode_policy(mode), "options": get_intake_options()}, indent=2))


if __name__ == "__main__":
    main()
