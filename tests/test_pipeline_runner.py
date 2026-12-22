"""Day 6 tests: flagship robot specs + master closed-loop pipeline.

The same Day 1–5 engines must pass unchanged on four physically
different robots (humanoid, 4WD rover, 6-DOF cobot, quadruped).
Spec expectations are recomputed from the JSON parts (mass/DOF
sums), Day-2 audits are called directly, and the pipeline runner is
executed end-to-end once per robot into a temp directory; every
stage artifact is then re-opened and validated (HTML cleanliness,
XML validity, JSON structure) rather than trusting the report.
"""

import ast
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from forgebot_core.cad_urdf_exporter import export_urdf
from forgebot_core.parametric_cad_engine import audit_mechanical_assembly
from forgebot_core.physics_dynamics_engine import run_full_physics_audit
from forgebot_core.pipeline_runner import main, run_closed_loop_pipeline
from forgebot_core.sim_to_real_exporter import (
    generate_isaaclab3_config, write_day5_pack)

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"
ROBOTS = ["humanoid_h2_1830", "rover_x9_amr", "cobot_6x_pro",
          "quadruped_q4_dog"]
EXPECTED_DOF = {"humanoid_h2_1830": 31, "rover_x9_amr": 4,
                "cobot_6x_pro": 6, "quadruped_q4_dog": 12}


def _load(robot):
    return json.loads((EXAMPLES / robot / "robot_spec.json")
                      .read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def pipelines(tmp_path_factory):
    """Run the full pipeline once per flagship robot (module scope)."""
    results = {}
    for robot in ROBOTS:
        out = Path(tmp_path_factory.mktemp(robot)) / "pipeline_out"
        report = run_closed_loop_pipeline(EXAMPLES / robot / "robot_spec.json", out)
        results[robot] = (report, out)
    return results


# ----------------------------------------------------------------------
# Flagship spec structure (recomputed expectations)
# ----------------------------------------------------------------------

@pytest.mark.parametrize("robot", ROBOTS)
def test_flagship_spec_structure(robot):
    spec = _load(robot)
    assert spec["schema"] == "forgebot-os.robot_spec.v1"
    parts = spec["parts"]
    mass = sum(p["mass_kg"] for p in parts)
    dof = sum(int((p.get("dof_info") or {}).get("dof", 0) or 0) for p in parts)
    expected = spec["expected"]
    assert mass == pytest.approx(expected["total_mass_kg"], abs=0.01)
    assert dof == expected["total_dof"] == EXPECTED_DOF[robot]
    assert len(parts) == expected["part_count"]
    assert any("pcb" in p["name"].lower() for p in parts)
    names = [p["name"] for p in parts]
    assert len(names) == len(set(names)), "part names must be unique"


def test_rover_spec_is_4wd_tactical_amr():
    spec = _load("rover_x9_amr")
    wheels = [p for p in spec["parts"] if "wheel" in p["name"].lower()
              and (p.get("dof_info") or {}).get("torque_nm_rated")]
    assert len(wheels) == 4
    assert 40.0 <= sum(p["mass_kg"] for p in spec["parts"]) <= 55.0
    assert spec["archetype"] == "rover"


def test_cobot_spec_is_6dof_with_gripper():
    spec = _load("cobot_6x_pro")
    assert spec["archetype"] == "cobot_arm"
    assert any("gripper" in p["name"].lower() for p in spec["parts"])
    assert 20.0 <= sum(p["mass_kg"] for p in spec["parts"]) <= 26.0


def test_quadruped_spec_is_12dof_four_legged():
    spec = _load("quadruped_q4_dog")
    hips = [p for p in spec["parts"] if "hip" in p["name"].lower()
            and (p.get("dof_info") or {}).get("torque_nm_rated")]
    knees = [p for p in spec["parts"] if "knee" in p["name"].lower()
             and (p.get("dof_info") or {}).get("torque_nm_rated")]
    assert len(hips) == 4 and len(knees) == 4
    for hip in hips:
        assert hip["dof_info"]["dof"] == 2  # roll + pitch per Gemini spec
    assert 17.0 <= sum(p["mass_kg"] for p in spec["parts"]) <= 23.0


# ----------------------------------------------------------------------
# Per-robot direct engine gates (independent of the pipeline runner)
# ----------------------------------------------------------------------

@pytest.mark.parametrize("robot", ROBOTS)
def test_flagship_day2_audit_passes_single_component(robot):
    audit = audit_mechanical_assembly(_load(robot))
    assert audit["passed"] is True, audit["summary"]
    assert len(audit["connectivity"]["components"]) == 1
    assert audit["summary"]["floating_parts"] == []


@pytest.mark.parametrize("robot", ROBOTS)
def test_flagship_day4_physics_passes(robot):
    report = run_full_physics_audit(_load(robot))
    assert report["passed"] is True
    for sub in ("torques", "thermals", "battery", "fea", "zmp"):
        assert report[sub]["passed"] is True, sub


@pytest.mark.parametrize("robot", ROBOTS)
def test_flagship_day5_parity_passes(robot, tmp_path):
    spec = _load(robot)
    urdf = export_urdf(spec)
    _, audit = write_day5_pack(spec, tmp_path, urdf)
    assert audit["passed"] is True
    assert audit["joint_parity"]["urdf_revolute_count"] == EXPECTED_DOF[robot]


def test_isaac_rewards_cfg_ordering_nit_fixed():
    """Regression: RewardsCfg must be defined BEFORE its use in the
    env cfg, as a clean `rewards: RewardsCfg = RewardsCfg()` field."""
    spec = _load("humanoid_h2_1830")
    urdf = export_urdf(spec)
    isaac_py = generate_isaaclab3_config(spec, urdf)
    ast.parse(isaac_py)
    assert isaac_py.index("class RewardsCfg") < \
        isaac_py.index("class ForgeBotHumanoidCfg")
    assert "rewards: RewardsCfg = RewardsCfg()" in isaac_py
    assert "RewardsCfg = None" not in isaac_py


# ----------------------------------------------------------------------
# End-to-end pipeline (all four robots)
# ----------------------------------------------------------------------

def test_pipeline_master_gate_all_robots_pass(pipelines):
    for robot, (report, out) in pipelines.items():
        assert report["passed"] is True, robot
        assert set(report["stages"]) == {
            "day1_anatomy", "day2_mechanical", "day3_eda",
            "day4_physics", "day5_sim_twin"}
        for stage_name, stage in report["stages"].items():
            assert stage["passed"] is True, (robot, stage_name, stage)
        assert (out / "master_verification_report.json").is_file()


def test_pipeline_day1_html_clean(pipelines):
    for robot, (_, out) in pipelines.items():
        html = (out / "01_anatomy.html").read_text(encoding="utf-8")
        assert "<svg" in html or "<html" in html.lower()
        assert "http://" not in html and "https://" not in html
        assert "NaN" not in html


def test_pipeline_day2_artifacts(pipelines):
    for robot, (report, out) in pipelines.items():
        stage = report["stages"]["day2_mechanical"]
        assert stage["connected_components"] == 1
        audit = json.loads((out / "02_mechanical_audit.json").read_text())
        assert audit["passed"] is True
        urdf_path = out / f"02_{robot}.urdf"
        root = ET.fromstring(urdf_path.read_text(encoding="utf-8"))
        # Actuated joints: revolute (legs/arms) + continuous (rover wheels,
        # Fix Sprint 1 — wheels must not be position-locked revolutes).
        rev = [j for j in root.findall("joint")
               if j.get("type") in ("revolute", "continuous")]
        assert len(rev) == EXPECTED_DOF[robot]
        assert (out / f"02_{robot}.obj").stat().st_size > 0
        assert (out / f"02_{robot}.stl").stat().st_size > 0


def test_pipeline_day3_eda_artifacts(pipelines):
    for robot, (report, out) in pipelines.items():
        stage = report["stages"]["day3_eda"]
        assert stage["drc_passed"] is True
        assert stage["drc_violations"] == 0
        assert stage["fit_passed"] is True
        for name in ("03_Main_Controller_4L.kicad_pcb",
                     "03_Main_Controller.kicad_sch",
                     "jlcpcb_bom.csv", "jlcpcb_cpl.csv",
                     "03_PCB_4Layer_Preview.html"):
            assert (out / "03_eda" / name).is_file(), (robot, name)


def test_pipeline_day4_physics_artifacts(pipelines):
    for robot, (report, out) in pipelines.items():
        stage = report["stages"]["day4_physics"]
        assert stage["worst_torque_safety_factor"] >= 1.25
        assert stage["battery_runtime_h"] > 0.75
        audit = json.loads((out / "04_physics" / "physics_audit.json").read_text())
        assert audit["passed"] is True
        dash = (out / "04_physics" / "04_Physics_FEA_Dashboard.html").read_text()
        assert "http://" not in dash and "NaN" not in dash


def test_pipeline_day5_sim_twin_artifacts(pipelines):
    for robot, (report, out) in pipelines.items():
        stage = report["stages"]["day5_sim_twin"]
        assert stage["parity_score"] == 1.0
        assert stage["revolute_joints"] == EXPECTED_DOF[robot]
        mjcf = (out / "05_sim_twin" / "05_robot_mujoco.xml").read_text()
        root = ET.fromstring(mjcf)
        hinges = [j for j in root.iter("joint") if j.get("type") == "hinge"]
        assert len(hinges) == EXPECTED_DOF[robot]
        audit = json.loads((out / "05_sim_twin" / "parity_audit.json").read_text())
        assert audit["passed"] is True


def test_pipeline_master_report_fields(pipelines):
    for robot, (report, _) in pipelines.items():
        spec = _load(robot)
        assert report["spec_name"] == robot
        assert report["total_mass_kg"] == pytest.approx(
            sum(p["mass_kg"] for p in spec["parts"]), abs=0.01)
        assert report["dof_count"] == EXPECTED_DOF[robot]
        assert report["drc_violations"] == 0
        assert report["parity_score"] == 1.0
        assert report["pipeline_runtime_s"] > 0
        json.dumps(report)  # must stay JSON-serializable


def test_pipeline_cli_main_returns_zero(tmp_path):
    spec_path = EXAMPLES / "rover_x9_amr" / "robot_spec.json"
    out = tmp_path / "pipeline_out"
    rc = main([str(spec_path), "-o", str(out)])
    assert rc == 0
    report = json.loads((out / "master_verification_report.json").read_text())
    assert report["passed"] is True
    assert report["spec_name"] == "rover_x9_amr"
