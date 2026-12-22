"""Fix Sprint 1 regression tests (external audit findings B3/B4/B5/B6).

These tests verify the *fixes* against independent expectations:
URDF joint axes follow the spec convention (+Y forward: pitch about
X, roll about Y, yaw about Z), forward kinematics moves the foot in
the sagittal Y-Z plane when the knee flexes, rover wheels are
continuous cylinder joints, the humanoid ankle is SF-gated and
genuinely sized, rover battery runtime scales with mass, the agent
installer writes real home paths, BOM SKUs are estimate-tagged, and
the README carries the safety warning without native-gate overclaims.
"""

import copy
import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from forgebot_core.agent_installer import install_agent
from forgebot_core.bom_sourcing_engine import build_master_bom
from forgebot_core.cad_urdf_exporter import export_urdf
from forgebot_core.physics_dynamics_engine import (
    run_full_physics_audit, simulate_battery_mission)
from forgebot_core.sim_to_real_exporter import generate_mujoco_mjcf

ROOT = Path(__file__).resolve().parent.parent


def _load_spec(robot):
    return json.loads((ROOT / "examples" / robot / "robot_spec.json")
                      .read_text(encoding="utf-8"))


def _joints_by_name(urdf_text):
    root = ET.fromstring(urdf_text)
    out = {}
    for joint in root.findall("joint"):
        ax = joint.find("axis")
        out[joint.get("name")] = {
            "type": joint.get("type"),
            "axis": tuple(float(v) for v in ax.get("xyz").split())
            if ax is not None else None,
            "limit": joint.find("limit"),
            "element": joint,
        }
    return out


# --- minimal URDF forward kinematics (independent of exporter code) ---

def _matmul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)]
            for i in range(3)]


def _matvec(a, v):
    return tuple(sum(a[i][k] * v[k] for k in range(3)) for i in range(3))


def _rot_axis(axis, q):
    x, y, z = axis
    c, s = math.cos(q), math.sin(q)
    return [
        [c + x * x * (1 - c), x * y * (1 - c) - z * s, x * z * (1 - c) + y * s],
        [y * x * (1 - c) + z * s, c + y * y * (1 - c), y * z * (1 - c) - x * s],
        [z * x * (1 - c) - y * s, z * y * (1 - c) + x * s, c + z * z * (1 - c)],
    ]


def _rpy_rot(rpy):
    r, p, y = rpy
    rx = [[1, 0, 0], [0, math.cos(r), -math.sin(r)],
          [0, math.sin(r), math.cos(r)]]
    ry = [[math.cos(p), 0, math.sin(p)], [0, 1, 0],
          [-math.sin(p), 0, math.cos(p)]]
    rz = [[math.cos(y), -math.sin(y), 0], [math.sin(y), math.cos(y), 0],
          [0, 0, 1]]
    return _matmul(rz, _matmul(ry, rx))


def _urdf_link_positions(urdf_text, qmap):
    root = ET.fromstring(urdf_text)
    children = {}
    child_links = set()
    joints = []
    for jel in root.findall("joint"):
        origin = jel.find("origin")
        xyz = tuple(float(v) for v in origin.get("xyz").split())
        rpy = tuple(float(v) for v in origin.get("rpy", "0 0 0").split())
        ax = jel.find("axis")
        axis = tuple(float(v) for v in ax.get("xyz").split()) \
            if ax is not None else (1.0, 0.0, 0.0)
        joint = {"name": jel.get("name"), "type": jel.get("type"),
                 "parent": jel.find("parent").get("link"),
                 "child": jel.find("child").get("link"),
                 "xyz": xyz, "rpy": rpy, "axis": axis}
        joints.append(joint)
        children.setdefault(joint["parent"], []).append(joint)
        child_links.add(joint["child"])
    links = [el.get("name") for el in root.findall("link")]
    root_link = next(n for n in links if n not in child_links)
    identity = [[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]]
    world = {root_link: ((0.0, 0.0, 0.0), identity)}
    queue = [root_link]
    while queue:
        parent = queue.pop(0)
        p_pos, p_rot = world[parent]
        for joint in children.get(parent, []):
            delta = _matvec(p_rot, joint["xyz"])
            pos = tuple(p_pos[i] + delta[i] for i in range(3))
            rot = _matmul(p_rot, _matmul(
                _rpy_rot(joint["rpy"]),
                _rot_axis(joint["axis"], qmap.get(joint["name"], 0.0))))
            world[joint["child"]] = (pos, rot)
            queue.append(joint["child"])
    return {name: pos for name, (pos, _rot) in world.items()}


# ----------------------------------------------------------------------
# B3: kinematics — axes, FK sagittal plane, rover wheels
# ----------------------------------------------------------------------

def test_axis_mapping_pitch_x_roll_y_yaw_z():
    joints = _joints_by_name(export_urdf(_load_spec("humanoid_h2_1830")))
    assert joints["left_knee_actuator_joint_pitch"]["axis"] == (1, 0, 0)
    assert joints["left_ankle_actuator_joint_pitch"]["axis"] == (1, 0, 0)
    assert joints["left_ankle_actuator_joint_roll"]["axis"] == (0, 1, 0)
    yaw_axes = [j["axis"] for j in joints.values()
                if j["axis"] == (0, 0, 1)]
    assert yaw_axes, "expected at least one yaw (Z) joint in humanoid"


def test_fk_knee_flexion_moves_foot_in_sagittal_plane_only():
    urdf = export_urdf(_load_spec("humanoid_h2_1830"))
    p0 = _urdf_link_positions(urdf, {})
    p1 = _urdf_link_positions(
        urdf, {"left_knee_actuator_joint_pitch": 1.0})
    foot0, foot1 = p0["left_foot_shell"], p1["left_foot_shell"]
    dx = foot1[0] - foot0[0]
    dy = foot1[1] - foot0[1]
    dz = foot1[2] - foot0[2]
    # Sagittal flexion: Y/Z change substantially, X (lateral) stays put.
    # The old pitch-about-Y bug moved the foot ~0.46 m sideways in X.
    assert abs(dx) < 1e-6, (dx, dy, dz)
    assert math.hypot(dy, dz) > 0.05


def test_rover_wheel_joints_continuous_x_axle_no_lock():
    joints = _joints_by_name(export_urdf(_load_spec("rover_x9_amr")))
    wheel_joints = {n: j for n, j in joints.items() if "wheel" in n}
    assert len(wheel_joints) == 4
    for name, joint in wheel_joints.items():
        assert joint["type"] == "continuous", name
        assert joint["axis"] == (1, 0, 0), name
        limit = joint["limit"]
        assert limit is not None
        assert limit.get("lower") is None and limit.get("upper") is None
        assert float(limit.get("effort")) == 85.0


def test_rover_wheel_colliders_are_cylinders_x_axle():
    root = ET.fromstring(export_urdf(_load_spec("rover_x9_amr")))
    checked = 0
    for link in root.findall("link"):
        if "wheel" not in link.get("name"):
            continue
        collision = link.find("collision")
        geom = collision.find("geometry")
        cyl = geom.find("cylinder")
        assert cyl is not None, link.get("name")
        assert float(cyl.get("radius")) == pytest.approx(0.15)
        assert float(cyl.get("length")) == pytest.approx(0.11)
        assert collision.find("origin").get("rpy") == "0 1.570796 0"
        checked += 1
    assert checked == 4


def test_rover_mjcf_wheel_hinges_unlimited_cylinder_geoms():
    mjcf = generate_mujoco_mjcf(_load_spec("rover_x9_amr"))
    root = ET.fromstring(mjcf)
    wheel_joints = [j for j in root.iter("joint")
                    if "wheel" in (j.get("name") or "")]
    assert len(wheel_joints) == 4
    for joint in wheel_joints:
        assert joint.get("type") == "hinge"
        assert joint.get("limited") == "false"
        assert joint.get("range") is None
        assert joint.get("axis") == "1 0 0"
    wheel_geoms = [g for g in root.iter("geom")
                   if "wheel" in (g.get("name") or "")]
    assert len(wheel_geoms) == 4
    for geom in wheel_geoms:
        assert geom.get("type") == "cylinder"
        size = [float(v) for v in geom.get("size").split()]
        assert size == [0.15, 0.055]


def test_humanoid_mjcf_knee_axis_is_x():
    mjcf = generate_mujoco_mjcf(_load_spec("humanoid_h2_1830"))
    root = ET.fromstring(mjcf)
    knee = next(j for j in root.iter("joint")
                if j.get("name") == "left_knee_actuator_joint_pitch")
    assert knee.get("axis") == "1 0 0"
    assert knee.get("limited") == "true"


# ----------------------------------------------------------------------
# B4: honest physics gates
# ----------------------------------------------------------------------

def test_ankle_actuator_genuinely_sized_in_spec():
    spec = _load_spec("humanoid_h2_1830")
    ankles = [p for p in spec["parts"] if "ankle" in p["name"]]
    assert len(ankles) == 2
    for ankle in ankles:
        assert ankle["dof_info"]["torque_nm_rated"] >= 55
        assert ankle["dof_info"]["torque_nm_peak"] >= 95


def test_ankle_sf_gated_and_passing_all_cases():
    report = run_full_physics_audit(_load_spec("humanoid_h2_1830"))
    assert report["passed"] is True
    for case in report["torques"]["cases"]:
        for ref, entry in case["joints"].items():
            if "ankle" in ref:
                assert entry["gated"] is True, (case["name"], ref)
                assert entry["passed"] is True, (case["name"], ref)
    for ref, worst in report["torques"]["worst_case_per_joint"].items():
        if "ankle" in ref:
            assert worst["gated"] is True
            assert worst["sf"] >= 1.25


def test_rover_runtime_scales_with_mass_rolling_resistance():
    spec = _load_spec("rover_x9_amr")
    base = simulate_battery_mission(spec)
    scaled = copy.deepcopy(spec)
    for part in scaled["parts"]:
        part["mass_kg"] *= 20  # 47.1 kg -> 942 kg
    heavy = simulate_battery_mission(scaled)
    assert heavy["load"]["rolling_resistance"]["mass_kg"] == \
        pytest.approx(942.0, abs=0.1)
    assert heavy["load"]["rolling_resistance"]["power_w"] > \
        10 * base["load"]["rolling_resistance"]["power_w"]
    # Before the fix both returned 3.338 h; now heavy is < 1/2 of base.
    assert heavy["runtime_h"] < 0.5 * base["runtime_h"]


# ----------------------------------------------------------------------
# B5: installer real home paths
# ----------------------------------------------------------------------

def test_installer_home_dest_uses_real_tool_paths():
    home = Path.home()
    expected = {
        "cursor": home / ".cursor" / "mcp.json",
        "codex": home / ".codex" / "config.toml",
        "claude-code": home / ".claude" / "settings.json",
        "gemini": home / ".gemini" / "settings.json",
        "antigravity": home / ".gemini" / "antigravity" / "mcp_config.json",
        "opencode": home / ".config" / "opencode" / "opencode.json",
    }
    for agent, native in expected.items():
        result = install_agent(agent, home, dry_run=True)
        assert str(native) in result["files"], agent
        # No nested <home>/<agent>/... doubling.
        assert not any(f"/{agent}/." in f for f in result["files"]), agent


def test_installer_tmp_layout_unchanged(tmp_path):
    result = install_agent("cursor", tmp_path)
    assert (tmp_path / "cursor" / ".cursor" / "mcp.json").is_file()
    assert (tmp_path / "cursor" / "forgebot_mcp_config.json").is_file()
    assert result["dry_run"] is False


# ----------------------------------------------------------------------
# B6: BOM estimate-only SKUs
# ----------------------------------------------------------------------

def test_bom_skus_est_ref_and_only_lcsc_real():
    import re
    bom = build_master_bom(_load_spec("humanoid_h2_1830"),
                           mode="custom_scratch")
    for entry in bom["lines"]:
        if entry["lcsc"]:
            assert re.fullmatch(r"C\d+", entry["lcsc"])
            assert entry["sku_usd"] == entry["lcsc"]
            assert entry["sku_inr"] == entry["lcsc"]
        else:
            assert entry["sku_usd"].startswith("EST-REF-"), entry
            assert entry["sku_inr"].startswith("EST-REF-"), entry
        for sku in (entry["sku_usd"], entry["sku_inr"]):
            assert not sku.startswith(("ROBU-", "DGK-", "MOU-", "EVL-"))


# ----------------------------------------------------------------------
# README honesty
# ----------------------------------------------------------------------

def test_readme_safety_warning_and_no_native_overclaims():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    lower = text.lower()
    assert "do not fabricate" in lower
    assert "native kicad 9" in lower or "native kicad 10" in lower
    assert "arm-none-eabi-gcc" in lower
    assert "current-limited" in lower
    assert "not yet wired into ci" in lower
    for overclaim in ("0 DRC violations", "100% Parity", "0-Violation",
                      "DRC-clean"):
        assert overclaim not in text
    assert "Pending" in text or "PENDING" in text
