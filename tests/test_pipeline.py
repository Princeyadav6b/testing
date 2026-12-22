"""Automated pytest suite for ForgeBot-OS v10.0.0."""
import json
import os
import subprocess
import sys
import zipfile

import pytest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SKILLS_ROOT = os.path.join(REPO_ROOT, "skills")

for _rel in (
    "forgebot-spec-architect/scripts",
    "forgebot-cad-studio/scripts",
    "forgebot-eda-architect/scripts",
    "forgebot-firmware-twin/scripts",
):
    _p = os.path.join(SKILLS_ROOT, _rel)
    if _p not in sys.path:
        sys.path.insert(0, _p)


def test_installer_lists_all_7_skills():
    import install_skills
    assert len(install_skills.SKILLS) == 7
    for s in install_skills.SKILLS:
        assert os.path.isdir(os.path.join(SKILLS_ROOT, s))


def test_physics_and_convex_hull():
    pytest.importorskip("matplotlib")
    pytest.importorskip("numpy")
    from spec_10_physics_verifier import run_pre_design_physics, run_post_design_physics
    from cad_23_archetype_builders import build_rover_spec, build_multirotor_spec

    d_rover = json.loads(open(os.path.join(REPO_ROOT, "examples/rover_x9/design.json"), encoding="utf-8").read())
    c_rover = build_rover_spec("TestRover")
    pre = run_pre_design_physics(d_rover)
    post = run_post_design_physics(d_rover, c_rover)
    assert pre["overall"] == "PASS"
    assert pre["fea"]["status"] == "PASS"
    assert post["overall"] == "PASS"
    assert len(post["support_hull_mm"]) >= 3

    d_drone = {"robot_name": "Hexa", "archetype": "multirotor", "mass_kg": 3.2, "payload_kg": 1.3, "num_rotors": 6, "prop_inch": 15.0, "max_thrust_per_motor_kg": 2.1, "battery_v": 22.2, "battery_ah": 10.0}
    pre_d = run_pre_design_physics(d_drone)
    assert pre_d["twr"] >= 2.0
    assert pre_d["overall"] == "PASS"


def test_cad_zero_floating_parts(tmp_path):
    pytest.importorskip("cadquery")
    pytest.importorskip("trimesh")
    pytest.importorskip("numpy")
    from cad_23_archetype_builders import build_rover_spec
    from export_cad import export_step_brep
    from cad_26_mesh_format_exporters import export_pbr_glb

    spec = build_rover_spec("TestRover")
    creo_step = tmp_path / "rover_creo.step"
    sw_step = tmp_path / "rover_sw.step"
    glb = tmp_path / "rover.glb"

    n1, sz1 = export_step_brep(spec, str(creo_step), yup_for_solidworks=False)
    n2, sz2 = export_step_brep(spec, str(sw_step), yup_for_solidworks=True)
    export_pbr_glb(spec, str(glb))
    assert n1 > 20 and sz1 > 5000
    assert n2 == n1 and sz2 > 5000
    assert glb.stat().st_size > 5000


def test_kicad_zero_net_crossings(tmp_path):
    pytest.importorskip("matplotlib")
    from eda_31b_smart_component_selector import build_pro_circuit_spec
    from export_kicad import export_kicad_pcb, export_kicad_sch

    spec = build_pro_circuit_spec("TestRover", "rover")
    pcb = tmp_path / "rover.kicad_pcb"
    sch = tmp_path / "rover.kicad_sch"
    cpl = tmp_path / "rover_cpl.csv"
    png = tmp_path / "rover_preview.png"

    n_fp, n_seg, n_via, shorts = export_kicad_pcb(spec, str(pcb), cpl_path=str(cpl), preview_path=str(png))
    n_sym, n_lbl = export_kicad_sch(spec, str(sch))
    assert n_fp >= 60 and n_seg >= 100 and shorts == 0
    assert n_sym >= 15 and png.stat().st_size > 10000


def test_firmware_has_real_cutoff_and_rx():
    from generate_urdf_and_firmware import build_firmware_cpp
    cpp = build_firmware_cpp({"robot_name": "TestRover", "mcu": "ESP32-S3"}, {"components": [], "wires": []})
    assert "cut_all_actuators_safe()" in cpp
    assert "digitalWrite(PIN_MOTOR_EN, LOW)" in cpp
    assert "poll_host_commands(" in cpp
    assert "g_last_host_rx_ms = now;" in cpp


def test_full_end_to_end_pipeline_zip(tmp_path):
    for _mod in ("matplotlib", "numpy", "PIL", "reportlab", "cadquery", "trimesh"):
        pytest.importorskip(_mod)
    out_zip = tmp_path / "rover_x9_full.zip"
    runner = os.path.join(SKILLS_ROOT, "forgebot-orchestrator", "scripts", "run_forgebot.py")
    proc = subprocess.run(
        [sys.executable, runner, "--example", "rover_x9", "--mode", "custom_scratch", "--out-zip", str(out_zip)],
        capture_output=True, text=True, check=True,
    )
    assert "[PASS]" in proc.stdout
    assert out_zip.is_file() and out_zip.stat().st_size > 100_000
    with zipfile.ZipFile(out_zip) as zf:
        names = set(zf.namelist())
        assert "01_Design_Spec/01_Design_Spec_and_BOM.pdf" in names
        assert "01_Design_Spec/01_Step1_Physics_and_Concept_Preview.png" in names
        assert "02_CAD_and_Creo_FEA/02_3D_Solid_Creo_FEA.step" in names
        assert "02_CAD_and_Creo_FEA/02_3D_Solid_SOLIDWORKS_YUp.step" in names
        assert "02_CAD_and_Creo_FEA/02_3D_PBR_Blender.glb" in names
        assert "03_KiCad_MultiBoard_Electronics/03_Step3_PCB_Layout_Preview.png" in names
        assert "04_Firmware_and_Digital_Twin/04_Firmware_Main.cpp" in names
        assert "05_Manufacturing_and_QA/05_Smoke_Test_Checklist.md" in names
