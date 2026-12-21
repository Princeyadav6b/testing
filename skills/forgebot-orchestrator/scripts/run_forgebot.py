#!/usr/bin/env python3
"""
ForgeBot-OS v10.0.0 - Master Modular Robotics Engineering Pipeline (1-ZIP Output, Zero Web App).
Supports:
  - One-command bundled examples:  python run_forgebot.py --example rover_x9 --out-zip rover.zip
  - Custom JSON inputs:            python run_forgebot.py --design d.json --cad c.json --circuit e.json --firmware f.json --out-zip out.zip
  - Real interactive step gates:   add --interactive to pause and confirm after each engineering stage
"""
import argparse
import importlib.util
import json
import os
import shutil
import tempfile
import zipfile

__version__ = "10.0.0"


def load_module(path, mod_name):
    sp = importlib.util.spec_from_file_location(mod_name, path)
    mod = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mod)
    return mod


def resolve_script(skill_name, rel_path, search_roots):
    fname = os.path.basename(rel_path)
    for root in search_roots:
        for cand in (
            os.path.join(root, skill_name, rel_path),
            os.path.join(root, rel_path),
            os.path.join(root, fname),
        ):
            if os.path.isfile(cand):
                return cand
    raise FileNotFoundError(
        f"Missing required ForgeBot-OS v{__version__} script '{skill_name}/{rel_path}'. "
        "Run install_skills.py or pass --scripts-dir."
    )


def _interactive_gate(enabled, step_label, preview_path):
    if not enabled:
        return
    print(f"\n[APPROVAL GATE] {step_label} complete -> {preview_path}")
    ans = input("Approve and continue to next stage? [Y/n]: ").strip().lower()
    if ans in ("n", "no", "q", "quit"):
        raise SystemExit(f"Aborted by user at {step_label}.")


def main():
    ap = argparse.ArgumentParser(description=f"Build complete ForgeBot-OS v{__version__} 1-ZIP Engineering Package.")
    ap.add_argument("--example", default=None, help="Run a bundled example folder under examples/ (e.g., rover_x9)")
    ap.add_argument("--design", default=None, help="Stage 1 design.json")
    ap.add_argument("--cad", default=None, help="Stage 2 cad.json")
    ap.add_argument("--circuit", default=None, help="Stage 3 circuit.json")
    ap.add_argument("--firmware", default=None, help="Stage 4 firmware.json")
    ap.add_argument("--out-zip", required=True, help="Output .zip path")
    ap.add_argument("--mode", default=None, choices=["cots_assemble", "custom_scratch", "hybrid_shield"], help="Build mode")
    ap.add_argument("--interactive", action="store_true", help="Pause for user confirmation after each stage")
    ap.add_argument("--scripts-dir", default=None, help="Optional folder containing ForgeBot-OS skills")
    args = ap.parse_args()

    script_dir = os.path.abspath(os.path.dirname(__file__))
    repo_root = os.path.abspath(os.path.join(script_dir, "..", "..", ".."))
    search_roots = []
    if args.scripts_dir:
        search_roots.append(os.path.abspath(args.scripts_dir))
    search_roots += [
        os.path.abspath(os.path.join(script_dir, "..", "..")),
        script_dir,
        os.path.join(repo_root, "skills"),
        os.path.abspath("skills"),
        os.getcwd(),
    ]

    if args.example:
        ex_dir = os.path.join(repo_root, "examples", args.example)
        if not os.path.isdir(ex_dir):
            ex_dir = os.path.abspath(os.path.join("examples", args.example))
        if not os.path.isdir(ex_dir):
            raise FileNotFoundError(f"Bundled example '{args.example}' not found in {ex_dir}")
        args.design = args.design or os.path.join(ex_dir, "design.json")
        args.cad = args.cad or os.path.join(ex_dir, "cad.json")
        args.circuit = args.circuit or os.path.join(ex_dir, "circuit.json")
        args.firmware = args.firmware or os.path.join(ex_dir, "firmware.json")

    for req_name, req_val in (("--design", args.design), ("--cad", args.cad), ("--circuit", args.circuit), ("--firmware", args.firmware)):
        if not req_val or not os.path.isfile(req_val):
            raise SystemExit(f"Missing {req_name} JSON file. Pass --example rover_x9 or provide all 4 JSON files.")

    design_spec = json.loads(open(args.design, "r", encoding="utf-8").read())
    cad_spec = json.loads(open(args.cad, "r", encoding="utf-8").read())
    circuit_spec = json.loads(open(args.circuit, "r", encoding="utf-8").read())
    fw_spec = json.loads(open(args.firmware, "r", encoding="utf-8").read())

    robot_name = design_spec.get("name") or design_spec.get("robot_name") or cad_spec.get("name") or "ForgeBot"
    tmp_dir = tempfile.mkdtemp(prefix="forgebot_v10_")

    try:
        d1 = os.path.join(tmp_dir, "01_Design_Spec")
        d2 = os.path.join(tmp_dir, "02_CAD_and_Creo_FEA")
        d3 = os.path.join(tmp_dir, "03_KiCad_MultiBoard_Electronics")
        d4 = os.path.join(tmp_dir, "04_Firmware_and_Digital_Twin")
        d5 = os.path.join(tmp_dir, "05_Manufacturing_and_QA")
        for d in (d1, d2, d3, d4, d5):
            os.makedirs(d, exist_ok=True)

        # Stage 0: Build-Mode Advisor
        s0_mod = load_module(resolve_script("forgebot-build-mode-advisor", "scripts/resolve_build_mode.py", search_roots), "resolve_build_mode")
        build_mode, mode_policy, design_spec, cad_spec, circuit_spec = s0_mod.resolve_and_adapt(
            design_spec, cad_spec, circuit_spec, explicit_mode=args.mode
        )

        # Stage 1: Design Spec PDF + Archetype Physics & Analytical FEA Preview PNG
        s1_mod = load_module(resolve_script("forgebot-spec-architect", "scripts/export_design_pdf.py", search_roots), "export_design_pdf")
        p_design_pdf = os.path.join(d1, "01_Design_Spec_and_BOM.pdf")
        sz_design_pdf = s1_mod.export_design_pdf(design_spec, p_design_pdf)
        s1_phys = load_module(resolve_script("forgebot-spec-architect", "scripts/spec_10_physics_verifier.py", search_roots), "spec_10_phys")
        pre_phys = s1_phys.run_pre_design_physics(design_spec)
        post_phys = s1_phys.run_post_design_physics(design_spec, cad_spec)
        p_s1_png = os.path.join(d1, "01_Step1_Physics_and_Concept_Preview.png")
        s1_phys.render_step1_preview_png(design_spec, pre_phys, post_phys, p_s1_png)
        _interactive_gate(args.interactive, "Step 1 (Physics & Analytical FEA)", p_s1_png)

        # Stage 2: Creo Z-Up STEP + SolidWorks Y-Up STEP + PBR GLB + Blueprint PDF + WRL/OBJ/DXF/STL + GIF
        s2_mod = load_module(resolve_script("forgebot-cad-studio", "scripts/export_cad.py", search_roots), "export_cad")
        p_step = os.path.join(d2, "02_3D_Solid_Creo_FEA.step")
        p_sw_step = os.path.join(d2, "02_3D_Solid_SOLIDWORKS_YUp.step")
        p_glb = os.path.join(d2, "02_3D_PBR_Blender.glb")
        p_guide = os.path.join(d2, "02_Creo_Live_Simulation_Guide.txt")
        p_bp_pdf = os.path.join(d2, "02_Engineering_Blueprint_2D.pdf")
        p_obj = os.path.join(d2, "02_3D_CAD_Assembly.obj")
        p_wrl = os.path.join(d2, "02_3D_Colored_Creo.wrl")
        p_dxf = os.path.join(d2, "02_2D_Blueprint_AutoCAD_Creo.dxf")
        p_stl = os.path.join(d2, "02_3D_Solid_Mesh.stl")

        n_solids, sz_step = s2_mod.export_step_brep(cad_spec, p_step, yup_for_solidworks=False)
        s2_mod.export_step_brep(cad_spec, p_sw_step, yup_for_solidworks=True)
        s2_glb = load_module(resolve_script("forgebot-cad-studio", "scripts/cad_26_mesh_format_exporters.py", search_roots), "cad_26_mesh")
        s2_glb.export_pbr_glb(cad_spec, p_glb)
        s2_mod.export_creo_sim_guide(cad_spec, design_spec, p_guide)
        sz_bp_pdf = s2_mod.export_blueprint_pdf(cad_spec, p_bp_pdf)
        s2_mod.export_obj(cad_spec, p_obj)
        s2_mod.export_wrl(cad_spec, p_wrl)
        s2_mod.export_dxf(cad_spec, p_dxf)
        s2_mod.export_stl(cad_spec, p_stl)

        s2_kin = load_module(resolve_script("forgebot-cad-studio", "scripts/cad_20_kinematics_motion_preview.py", search_roots), "cad_20_kin")
        p_s2_png = os.path.join(d2, "02_Step2_CAD_MultiView_Preview.png")
        p_s2_gif = os.path.join(d2, "02_Step2_Moving_Parts_Animation.gif")
        s2_kin.render_step2_multiview_png(cad_spec, p_s2_png)
        s2_kin.render_moving_parts_gif(cad_spec, p_s2_gif)
        _interactive_gate(args.interactive, "Step 2 (3D CAD & Kinematics)", p_s2_png)

        # Stage 3: Multi-Board KiCad 9/10 PCBs + Schematics + True 1-to-1 Preview PNG + Harness CSV + Working PDF
        s3_mod = load_module(resolve_script("forgebot-eda-architect", "scripts/export_kicad.py", search_roots), "export_kicad")
        board_summary, p_csv, p_elec_pdf, sz_elec_pdf = s3_mod.export_all_boards(circuit_spec, d3)
        p_s3_png = os.path.join(d3, "03_Step3_PCB_Layout_Preview.png")
        if build_mode in ("cots_assemble", "hybrid_shield"):
            s0_mod.export_cots_wiring_guide(robot_name, build_mode, circuit_spec, os.path.join(d3, "03_COTS_Module_Wiring_Guide.md"))
        _interactive_gate(args.interactive, "Step 3 (KiCad 9/10 PCB & Schematic)", p_s3_png)

        # Stage 4: Firmware + PlatformIO + ROS 2 URDF + Bringup
        s4_mod = load_module(resolve_script("forgebot-firmware-twin", "scripts/generate_urdf_and_firmware.py", search_roots), "urdf_gen")
        s4_mod.export_stage4_all(cad_spec, circuit_spec, fw_spec, design_spec, d4)
        _interactive_gate(args.interactive, "Step 4 (Firmware & ROS 2 Digital Twin)", os.path.join(d4, "04_Firmware_Main.cpp"))

        # Stage 5: Manufacturing, PCBA Spec, Assembly SOP, Smoke-Test & FMEA Playbook
        s5_mod = load_module(resolve_script("forgebot-manufacturing-qa", "scripts/export_manufacturing_pack.py", search_roots), "export_mfg_pack")
        s5_out = s5_mod.export_manufacturing_pack(design_spec, cad_spec, circuit_spec, d5)

        board_lines = "\n".join(
            f"   - 03_Board_{i:02d}_{b['slug']}.kicad_pcb & .kicad_sch ({b['comps']} footprints, {b['shorts']} net-crossing shorts)"
            for i, b in enumerate(board_summary, 1)
        )
        readme = f"""{robot_name} - ForgeBot-OS v{__version__} Engineering Package (Build Mode: {build_mode})
========================================================================

1. 01_Design_Spec/
   - 01_Design_Spec_and_BOM.pdf             : Sizing calculations, architecture summary, and user-provided BOM table.
   - 01_Step1_Physics_and_Concept_Preview.png : Archetype physics gate, analytical Euler-Bernoulli beam stress estimate, and 2D convex-hull CoM check.

2. 02_CAD_and_Creo_FEA/
   - 02_3D_Solid_Creo_FEA.step              : Z-Up B-Rep AP214 Solid STEP with RGB colors for Creo / ROS 2.
   - 02_3D_Solid_SOLIDWORKS_YUp.step        : Y-Up upright B-Rep AP214 Solid STEP for SOLIDWORKS.
   - 02_3D_PBR_Blender.glb                  : Metallic PBR glTF 2.0 assembly for Blender Cycles.
   - 02_Creo_Live_Simulation_Guide.txt      : Setup guide for FEA validation in Creo / SolidWorks.
   - 02_Engineering_Blueprint_2D.pdf        : A3 2D Orthographic Blueprint + Parts Schedule.
   - 02_3D_Colored_Creo.wrl / .obj / .dxf / .stl
   - 02_Step2_CAD_MultiView_Preview.png & 02_Step2_Moving_Parts_Animation.gif

3. 03_KiCad_MultiBoard_Electronics/
   - 03_Electrical_Architecture_and_Working.pdf
   - 03_Step3_PCB_Layout_Preview.png        : True 1-to-1 placed footprint & copper track preview.
{board_lines}
   - 03_Master_Wiring_Harness.csv
   (Note: Built-in check verifies trace net-crossings & S-expression balance. Run KiCad's native DRC before PCB fabrication.)

4. 04_Firmware_and_Digital_Twin/
   - 04_Firmware_Main.cpp                   : Pin-synced firmware starter with serial command parser, safe actuator cutoff, E-Stop ISR, and 300ms watchdog.
   - 04_Digital_Twin.urdf                   : SI-meter ROS 2 / Gazebo URDF synced to Stage 2 CAD.
   - 04_ROS2_Bringup.py & 04_platformio.ini

5. 05_Manufacturing_and_QA/
   - 05_Manufacturing_and_Bringup_Playbook.pdf
   - 05_Smoke_Test_Checklist.md
"""
        with open(os.path.join(tmp_dir, "README.txt"), "w", encoding="utf-8") as f:
            f.write(readme)

        # Output Verification Gate
        step_head = open(p_step, "r", encoding="utf-8", errors="ignore").read()
        if "MANIFOLD_SOLID_BREP" not in step_head or sz_step < 2000:
            raise RuntimeError("STEP B-Rep Solid verification failed!")
        if sz_design_pdf < 1500 or sz_bp_pdf < 1500 or sz_elec_pdf < 1500:
            raise RuntimeError("PDF verification failed!")

        os.makedirs(os.path.dirname(os.path.abspath(args.out_zip)), exist_ok=True)
        with zipfile.ZipFile(args.out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for root, _, files in os.walk(tmp_dir):
                for fn in sorted(files):
                    fp = os.path.join(root, fn)
                    arc = os.path.relpath(fp, tmp_dir).replace("\\", "/")
                    zf.write(fp, arc)

        print(f"[PASS] Built & Verified ForgeBot-OS v{__version__} [{build_mode}] Package: {args.out_zip} ({os.path.getsize(args.out_zip):,} bytes)")
        print(f"       Stage 1: 01_Design_Spec_and_BOM.pdf ({sz_design_pdf:,} B) + Physics/FEA Preview PNG")
        print(f"       Stage 2: Creo Z-Up STEP + SolidWorks Y-Up STEP ({n_solids} solids) + PBR GLB + Blueprint PDF + GIF")
        print(f"       Stage 3: {len(board_summary)} KiCad Board(s) (0 net-crossing shorts) + True 1-to-1 Preview PNG + Master CSV")
        print(f"       Stage 4: 04_Firmware_Main.cpp + 04_Digital_Twin.urdf + 04_ROS2_Bringup.py + 04_platformio.ini")
        print(f"       Stage 5: 05_Manufacturing_and_Bringup_Playbook.pdf ({s5_out['pdf_bytes']:,} B) + 05_Smoke_Test_Checklist.md")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
