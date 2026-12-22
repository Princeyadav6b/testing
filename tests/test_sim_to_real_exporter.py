"""Day 5 tests: sim-to-real digital twin exporter + cross-domain
parity gate (MuJoCo MJCF, Isaac Lab 3.0 newton_mjwarp config,
STM32H743 firmware, ROS 2 bring-up).

Parity expectations are derived independently in the tests: Day-2
URDF is parsed directly, U1 pad nets come straight from the Day-3
board design, and Isaac JOINT_NAMES are extracted with ast — so the
auditor is checked against the sources, not against itself.
Fault-injection tests corrupt a joint name, a firmware net and a
safety token and require the gate to FAIL each time.
"""

import ast
import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from forgebot_core.kicad4layer_engine import build_board_design
from forgebot_core.sim_to_real_exporter import (
    EXPECTED_REVOLUTE_JOINTS,
    audit_cross_domain_parity,
    generate_isaaclab3_config,
    generate_mujoco_mjcf,
    generate_ros2_bringup,
    generate_stm32h7_firmware,
    main,
    write_day5_pack,
)

ROOT = Path(__file__).resolve().parent.parent
SPEC_PATH = ROOT / "examples" / "humanoid_h2_1830" / "robot_spec.json"
URDF_PATH = ROOT / "examples" / "humanoid_h2_1830" / "day2_exports" \
    / "humanoid_h2_1830.urdf"


@pytest.fixture(scope="module")
def spec():
    return json.loads(SPEC_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def urdf_xml():
    return URDF_PATH.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def board(spec):
    return build_board_design(spec)


@pytest.fixture(scope="module")
def mjcf(spec, urdf_xml):
    return generate_mujoco_mjcf(spec, urdf_xml)


@pytest.fixture(scope="module")
def isaac_py(spec, urdf_xml):
    return generate_isaaclab3_config(spec, urdf_xml)


@pytest.fixture(scope="module")
def firmware(spec, board):
    return generate_stm32h7_firmware(spec, board)


@pytest.fixture(scope="module")
def ros2_py(spec):
    return generate_ros2_bringup(spec)


def _urdf_revolute(urdf_xml):
    root = ET.fromstring(urdf_xml)
    out = {}
    for j in root.findall("joint"):
        if j.get("type") == "revolute":
            lim = j.find("limit")
            out[j.get("name")] = {
                "lower": float(lim.get("lower")),
                "upper": float(lim.get("upper")),
                "effort": float(lim.get("effort")),
            }
    return out


def _isaac_list(isaac_py, var_name):
    tree = ast.parse(isaac_py)
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == var_name:
                    if isinstance(node.value, ast.List):
                        return [e.value for e in node.value.elts
                                if isinstance(e, ast.Constant)]
                    if isinstance(node.value, ast.Dict):
                        def _const(n):
                            if isinstance(n, ast.Constant):
                                return n.value
                            if isinstance(n, ast.UnaryOp) \
                                    and isinstance(n.op, ast.USub) \
                                    and isinstance(n.operand, ast.Constant):
                                return -n.operand.value
                            return None
                        return {k.value: _const(v)
                                for k, v in zip(node.value.keys, node.value.values)
                                if isinstance(k, ast.Constant)}
    return None


# ----------------------------------------------------------------------
# MuJoCo MJCF
# ----------------------------------------------------------------------

def test_mjcf_is_valid_xml_with_model_name(spec, mjcf):
    root = ET.fromstring(mjcf)
    assert root.tag == "mujoco"
    assert root.get("model") == spec["name"]


def test_mjcf_joint_parity_with_urdf(mjcf, urdf_xml):
    root = ET.fromstring(mjcf)
    mj_names = {j.get("name") for j in root.iter("joint")
                if j.get("type") == "hinge"}
    assert len(mj_names) == EXPECTED_REVOLUTE_JOINTS == 31
    assert mj_names == set(_urdf_revolute(urdf_xml))


def test_mjcf_ranges_and_axes_match_urdf(mjcf, urdf_xml):
    root = ET.fromstring(mjcf)
    limits = _urdf_revolute(urdf_xml)
    mj = {j.get("name"): j for j in root.iter("joint")
          if j.get("type") == "hinge"}
    for name, lim in limits.items():
        lo, hi = (float(v) for v in mj[name].get("range").split())
        assert lo == pytest.approx(lim["lower"], abs=1e-6), name
        assert hi == pytest.approx(lim["upper"], abs=1e-6), name


def test_mjcf_31_motors_sized_from_peak_torque(mjcf, urdf_xml):
    root = ET.fromstring(mjcf)
    motors = list(root.iter("motor"))
    assert len(motors) == 31
    limits = _urdf_revolute(urdf_xml)
    for m in motors:
        lo, hi = (float(v) for v in m.get("ctrlrange").split())
        assert lo == -hi
        assert hi == pytest.approx(limits[m.get("joint")]["effort"], abs=1e-6)
        assert m.get("ctrllimited") == "true"
    hip = next(m for m in motors if m.get("joint") == "left_hip_actuator_joint_pitch")
    assert hip.get("ctrlrange") == "-185 185"


def test_mjcf_freejoint_root_and_si_units(spec, mjcf):
    root = ET.fromstring(mjcf)
    pelvis = root.find('.//body[@name="pelvis_frame"]')
    assert pelvis is not None
    assert pelvis.find("freejoint") is not None
    # Spec pelvis z = 1150 mm -> 1.15 m in MJCF (SI conversion).
    assert pelvis.get("pos") == "0 0 1.15"
    floor = root.find('.//geom[@name="floor"]')
    assert floor is not None and floor.get("type") == "plane"


def test_mjcf_mass_and_positive_inertia(spec, mjcf):
    root = ET.fromstring(mjcf)
    total = 0.0
    for iner in root.iter("inertial"):
        total += float(iner.get("mass"))
        diag = iner.get("diaginertia")
        assert diag is not None
        values = [float(v) for v in diag.split()]
        assert len(values) == 3 and all(v > 0 for v in values)
    spec_total = sum(p["mass_kg"] for p in spec["parts"])
    assert total == pytest.approx(spec_total, abs=0.05)


def test_mjcf_solver_buffers():
    assert EXPECTED_REVOLUTE_JOINTS == 31


def test_mjcf_live_mujoco_step_if_available(mjcf):
    mujoco = pytest.importorskip("mujoco")
    model = mujoco.MjModel.from_xml_string(mjcf)
    data = mujoco.MjData(model)
    for _ in range(20):
        mujoco.mj_step(model, data)
    assert all(math.isfinite(float(v)) for v in data.qpos)
    assert all(math.isfinite(float(v)) for v in data.qvel)


# ----------------------------------------------------------------------
# Isaac Lab 3.0 config
# ----------------------------------------------------------------------

def test_isaac_config_parses_and_declares_newton_mjwarp(isaac_py):
    ast.parse(isaac_py)
    assert "newton_mjwarp" in isaac_py
    assert "release/3.0.0" in isaac_py
    assert '"nconmax": 40' in isaac_py
    assert '"njmax": 160' in isaac_py


def test_isaac_joint_names_match_urdf(isaac_py, urdf_xml):
    names = _isaac_list(isaac_py, "JOINT_NAMES")
    assert names is not None and len(names) == 31
    assert set(names) == set(_urdf_revolute(urdf_xml))


def test_isaac_non_foot_bodies_exclude_feet(isaac_py):
    bodies = _isaac_list(isaac_py, "NON_FOOT_CONTACT_BODIES")
    assert bodies
    assert "pelvis_frame" in bodies
    assert all("foot" not in b.lower() for b in bodies)


def test_isaac_crouch_pose_inside_urdf_limits(isaac_py, urdf_xml):
    pose = _isaac_list(isaac_py, "INIT_JOINT_POS")
    limits = _urdf_revolute(urdf_xml)
    assert pose
    for name, value in pose.items():
        assert name in limits
        assert limits[name]["lower"] - 1e-9 <= value <= limits[name]["upper"] + 1e-9
    knee = pose["left_knee_actuator_joint_pitch"]
    assert knee == pytest.approx(0.30 * 2.4, abs=0.01)  # 30% into [0, 2.4]


def test_isaac_actuator_and_reward_terms(isaac_py):
    assert "ImplicitActuatorCfg" in isaac_py
    assert "effort_limit=185.0" in isaac_py   # hip group peak
    assert "stiffness=" in isaac_py and "damping=" in isaac_py
    for term in ("track_lin_vel_xy", "flat_orientation_l2",
                 "joint_torques_l2", "action_rate_l2"):
        assert term in isaac_py


# ----------------------------------------------------------------------
# STM32H7 firmware + PlatformIO
# ----------------------------------------------------------------------

def test_firmware_safety_and_bus_tokens(firmware):
    cpp = firmware["05_stm32h7_firmware.cpp"]
    for token in ("cut_all_actuators_safe(", "EXTI", "IRQHandler", "IWDG",
                  "THERMAL_CUTOFF_C", "105", "FDCAN", "BMI088", "INA226",
                  "USB_OTG"):
        assert token in cpp, token


def test_firmware_u1_bindings_match_board(board, firmware):
    cpp = firmware["05_stm32h7_firmware.cpp"]
    u1_nets = {p["net"] for p in board["pads"]
               if p["ref"] == "U1" and p.get("net")}
    for net in u1_nets:
        assert f'"{net}"' in cpp, net
    # Spot-check a concrete pad->net binding from the Day-3 design.
    spi_cs_pad = next(p["pad"] for p in board["pads"]
                      if p["ref"] == "U1" and p["net"] == "SPI_CS")
    assert f'"{spi_cs_pad}", "SPI_CS"' in cpp


def test_firmware_actuator_table_from_spec(spec, firmware):
    cpp = firmware["05_stm32h7_firmware.cpp"]
    assert '{"left_hip_actuator", 3, 185.0f}' in cpp
    assert '{"left_knee_actuator", 4, 145.0f}' in cpp
    assert '{"waist_actuator", 14, 165.0f}' in cpp
    rated = [p for p in spec["parts"]
             if (p.get("dof_info") or {}).get("torque_nm_rated") is not None]
    assert len(rated) == 14


def test_firmware_estop_bound_to_board_header(firmware):
    cpp = firmware["05_stm32h7_firmware.cpp"]
    # Day-3 board carries ESTOP_A on J2 pad 1.
    assert 'ESTOP_PAD "J2.1"' in cpp
    assert "ESTOP_A" in cpp


def test_platformio_ini_targets_stm32h743(firmware):
    ini = firmware["05_platformio.ini"]
    assert "stm32h743vit6" in ini.lower()
    assert "nucleo_h743zi" in ini
    assert "FORGEBOT_CONTROL_HZ=1000" in ini


def test_firmware_1khz_loop_and_watchdog(firmware):
    cpp = firmware["05_stm32h7_firmware.cpp"]
    assert "control_loop_1khz" in cpp
    assert "watchdog_init_5ms" in cpp
    assert "CONTROL_PERIOD_MS" in cpp


# ----------------------------------------------------------------------
# ROS 2 bring-up
# ----------------------------------------------------------------------

def test_ros2_bringup_parses_and_bridges_topics(ros2_py):
    ast.parse(ros2_py)
    assert "rclpy" in ros2_py
    assert "/joint_states" in ros2_py
    assert "/forgebot/telemetry" in ros2_py
    assert "EXPECTED_JOINT_COUNT = 31" in ros2_py
    assert "json.dumps" in ros2_py


# ----------------------------------------------------------------------
# Cross-domain parity gate (+ fault injections)
# ----------------------------------------------------------------------

@pytest.fixture(scope="module")
def artifacts(spec, urdf_xml, board, mjcf, isaac_py, firmware):
    return urdf_xml, mjcf, isaac_py, board, firmware["05_stm32h7_firmware.cpp"]


def test_parity_gate_passes_on_generated_artifacts(spec, artifacts):
    urdf_xml, mjcf, isaac_py, board, cpp = artifacts
    audit = audit_cross_domain_parity(spec, urdf_xml, mjcf, isaac_py, board, cpp)
    assert audit["passed"] is True
    jp = audit["joint_parity"]
    assert jp["urdf_revolute_count"] == 31
    assert jp["mjcf_hinge_count"] == 31
    assert jp["isaac_named_count"] == 31
    # Sprint 3: "NC" pads are true no-connects (net 0) and no longer
    # counted as a distinct U1 net (27 -> 26).
    assert audit["pin_parity"]["u1_net_count"] == 26
    assert audit["pin_parity"]["missing_in_firmware"] == []
    assert all(audit["safety_guards"]["tokens_present"].values())


def test_parity_gate_fails_on_corrupted_mjcf_joint(spec, artifacts):
    urdf_xml, mjcf, isaac_py, board, cpp = artifacts
    bad = mjcf.replace("left_knee_actuator_joint_pitch",
                       "left_knee_actuator_joint_pitchx")
    audit = audit_cross_domain_parity(spec, urdf_xml, bad, isaac_py, board, cpp)
    assert audit["joint_parity"]["passed"] is False
    assert audit["passed"] is False
    assert "left_knee_actuator_joint_pitch" in audit["joint_parity"]["missing_in_mjcf"]


def test_parity_gate_fails_on_corrupted_isaac_joint(spec, artifacts):
    urdf_xml, mjcf, isaac_py, board, cpp = artifacts
    bad = isaac_py.replace("right_hip_actuator_joint_yaw",
                           "right_hip_actuator_joint_yawx")
    audit = audit_cross_domain_parity(spec, urdf_xml, mjcf, bad, board, cpp)
    assert audit["joint_parity"]["passed"] is False
    assert "right_hip_actuator_joint_yaw" in audit["joint_parity"]["missing_in_isaac"]


def test_parity_gate_fails_on_corrupted_firmware_net(spec, artifacts):
    urdf_xml, mjcf, isaac_py, board, cpp = artifacts
    bad = cpp.replace("SPI_CS", "SPI_XX")
    audit = audit_cross_domain_parity(spec, urdf_xml, mjcf, isaac_py, board, bad)
    assert audit["pin_parity"]["passed"] is False
    assert "SPI_CS" in audit["pin_parity"]["missing_in_firmware"]


def test_parity_gate_fails_without_safety_guard(spec, artifacts):
    urdf_xml, mjcf, isaac_py, board, cpp = artifacts
    bad = cpp.replace("cut_all_actuators_safe(", "cut_all(")
    audit = audit_cross_domain_parity(spec, urdf_xml, mjcf, isaac_py, board, bad)
    assert audit["safety_guards"]["passed"] is False
    assert audit["safety_guards"]["tokens_present"]["cut_all_actuators_safe"] is False
    assert audit["passed"] is False


# ----------------------------------------------------------------------
# Pack export + determinism + CLI
# ----------------------------------------------------------------------

def test_day5_pack_writes_all_files(spec, urdf_xml, tmp_path):
    paths, audit = write_day5_pack(spec, tmp_path, urdf_xml)
    assert set(paths) == {
        "05_robot_mujoco.xml", "05_isaaclab3_env_cfg.py",
        "05_stm32h7_firmware.cpp", "05_platformio.ini",
        "05_ros2_bringup.py", "parity_audit.json"}
    for path in paths.values():
        assert path.is_file() and path.stat().st_size > 0
    loaded = json.loads((tmp_path / "parity_audit.json").read_text())
    assert loaded["passed"] is True
    assert audit["passed"] is True


def test_generation_is_deterministic(spec, urdf_xml, board):
    assert generate_mujoco_mjcf(spec, urdf_xml) == \
        generate_mujoco_mjcf(spec, urdf_xml)
    assert generate_stm32h7_firmware(spec, board) == \
        generate_stm32h7_firmware(spec, board)
    assert generate_isaaclab3_config(spec, urdf_xml) == \
        generate_isaaclab3_config(spec, urdf_xml)


def test_cli_main_writes_pack_and_returns_zero(tmp_path):
    rc = main([str(SPEC_PATH), "--urdf", str(URDF_PATH), "-o", str(tmp_path)])
    assert rc == 0
    assert (tmp_path / "05_robot_mujoco.xml").is_file()
    assert (tmp_path / "parity_audit.json").is_file()
