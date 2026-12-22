"""Day 4 tests: multi-body physics, inverse dynamics, motor thermals,
battery sag, structural FEA and ZMP stability.

Analytical reference values are hand-derived inside the tests
(Euler-Bernoulli cantilever, Euler buckling, I^2R first-order
thermal step, OCV - I*R sag, convex hull / tipping angle, gravity
torque sums) so the engine is checked against independent math,
not against itself.  Fault-injection tests prove every subsystem
can FAIL: 25 kg/arm payload, undersized battery, thin PLA spar,
excessive RMS motor current.
"""

import json
import math
from pathlib import Path

import pytest

from forgebot_core.physics_dynamics_engine import (
    MATERIALS,
    cantilever_beam,
    compute_zmp_stability,
    convex_hull_2d,
    euler_buckling,
    generate_dashboard_html,
    hollow_rect_section,
    material,
    motor_thermal_state,
    ocv_pack,
    run_full_physics_audit,
    run_structural_fea,
    simulate_battery_mission,
    simulate_motor_thermals,
    solve_joint_torques,
    write_day4_pack,
)

ROOT = Path(__file__).resolve().parent.parent
SPEC_PATH = ROOT / "examples" / "humanoid_h2_1830" / "robot_spec.json"


@pytest.fixture(scope="module")
def spec():
    return json.loads(SPEC_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def report(spec):
    return run_full_physics_audit(spec)


def _synthetic_cobot():
    return {"name": "cobot_test", "archetype": "cobot_arm", "parts": [
        {"name": "base_link", "pos_mm": [0, 0, 200], "size_mm": [200, 200, 400],
         "mass_kg": 3.0, "dof_info": {"dof": 0}},
        {"name": "shoulder_actuator", "pos_mm": [100, 0, 400],
         "size_mm": [150, 150, 150], "mass_kg": 1.5,
         "dof_info": {"dof": 1, "torque_nm_rated": 80, "torque_nm_peak": 120}},
        {"name": "upper_link", "pos_mm": [400, 0, 400], "size_mm": [500, 120, 120],
         "mass_kg": 2.0, "dof_info": {"dof": 2}},
        {"name": "elbow_actuator", "pos_mm": [650, 0, 400],
         "size_mm": [120, 120, 120], "mass_kg": 1.0,
         "dof_info": {"dof": 3, "torque_nm_rated": 40, "torque_nm_peak": 60}},
        {"name": "forearm_link", "pos_mm": [900, 0, 400],
         "size_mm": [400, 100, 100], "mass_kg": 1.5, "dof_info": {"dof": 4}},
    ]}


def _synthetic_rover():
    wheel = lambda name, x, y, dof: {
        "name": name, "pos_mm": [x, y, 150], "size_mm": [100, 300, 300],
        "mass_kg": 5.0,
        "dof_info": {"dof": dof, "torque_nm_rated": 60, "torque_nm_peak": 90}}
    return {"name": "rover_test", "archetype": "rover", "parts": [
        {"name": "chassis", "pos_mm": [0, 0, 300], "size_mm": [600, 800, 200],
         "mass_kg": 40.0, "dof_info": {"dof": 0}},
        wheel("wheel_fl_drive", -300, 250, 1), wheel("wheel_fr_drive", 300, 250, 2),
        wheel("wheel_rl_drive", -300, -250, 3), wheel("wheel_rr_drive", 300, -250, 4),
    ]}


# ----------------------------------------------------------------------
# Hand-checked analytical references
# ----------------------------------------------------------------------

def test_cantilever_solid_rectangle_hand_values():
    # Solid 50x100 mm steel bar, 1 m, 100 N tip load.
    # I = b*h^3/12 = 0.05*0.1^3/12; sigma = F*L*c/I; delta = F*L^3/(3EI).
    beam = cantilever_beam(100.0, 1.0, 200e9, 0.05, 0.10, 0.05)
    i_expected = 0.05 * 0.10 ** 3 / 12.0
    assert beam["section"]["i_m4"] == pytest.approx(i_expected, rel=1e-9)
    assert beam["sigma_pa"] == pytest.approx(100.0 * 1.0 * 0.05 / i_expected, rel=1e-9)
    assert beam["deflection_m"] == pytest.approx(
        100.0 / (3.0 * 200e9 * i_expected), rel=1e-9)
    assert beam["sigma_pa"] / 1e6 == pytest.approx(1.2, abs=0.01)  # 1.2 MPa


def test_euler_buckling_hand_value():
    p_cr = euler_buckling(71.7e9, 1e-6, 1.0, k=2.0)
    expected = math.pi ** 2 * 71.7e9 * 1e-6 / (2.0 * 1.0) ** 2
    assert p_cr == pytest.approx(expected, rel=1e-9)


def test_hollow_section_inertia():
    sec = hollow_rect_section(0.12, 0.12, 0.006)
    expected = (0.12 ** 4 - 0.108 ** 4) / 12.0
    assert sec["i_m4"] == pytest.approx(expected, rel=1e-9)
    assert sec["area_m2"] == pytest.approx(0.12 ** 2 - 0.108 ** 2, rel=1e-9)


def test_convex_hull_square_with_interior_point():
    pts = [(0, 0), (10, 0), (10, 10), (0, 10), (5, 5), (10, 5), (0, 0)]
    hull = convex_hull_2d(pts)
    assert sorted(hull) == [(0.0, 0.0), (0.0, 10.0), (10.0, 0.0), (10.0, 10.0)]
    # Shoelace area of the hull must be 100 mm^2.
    area = 0.0
    for i in range(len(hull)):
        x1, y1 = hull[i]
        x2, y2 = hull[(i + 1) % len(hull)]
        area += x1 * y2 - x2 * y1
    assert abs(area) / 2.0 == pytest.approx(100.0)


def test_ocv_pack_curve_points():
    assert ocv_pack(1.0, 14) == pytest.approx(58.8)
    assert ocv_pack(0.10, 14) == pytest.approx(49.0)
    # Linear interpolation halfway between the 10% and 20% points.
    assert ocv_pack(0.15, 14) == pytest.approx(14 * 3.575)


def test_voltage_sag_arithmetic():
    # Single-phase 20 A draw, R_int 0.08 ohm: sag at 10% SOC = 49.0 - 1.6.
    mission = simulate_battery_mission(
        pack={"capacity_ah": 18.0, "r_int_ohm": 0.08, "series": 14},
        phases=[{"name": "peak", "fraction": 1.0, "current_a": 20.0}],
        required_runtime_h=0.0)
    assert mission["peak_sag_v"] == pytest.approx(49.0 - 20.0 * 0.08, abs=0.01)
    assert mission["brownout_safe"] is True


def test_thermal_step_response_hand_values():
    state = motor_thermal_state(20.0, 2.0, 1800.0, 1800.0, ambient_c=25.0)
    assert state["delta_t_ss_c"] == pytest.approx(40.0)
    assert state["delta_t_c"] == pytest.approx(40.0 * (1.0 - math.exp(-1.0)), abs=0.01)
    assert state["temp_ss_c"] == pytest.approx(65.0)


def test_cobot_full_reach_gravity_torque_hand_sum():
    # Shoulder at x=0.1 m; distal masses at full horizontal reach.
    g = 9.81
    expected = g * (2.0 * 0.3 + 1.0 * 0.55 + 1.5 * 0.8 + 5.0 * 0.8)
    result = solve_joint_torques(_synthetic_cobot(), cobot_payload_kg=5.0)
    assert result["robot_type"] == "cobot_arm"
    case = result["cases"][0]
    assert case["joints"]["shoulder_actuator"]["required_nm"] == \
        pytest.approx(expected, abs=0.05)
    assert case["passed"] is True


def test_rover_gradeability_hand_force():
    # 60 kg rover, 15 deg grade, mu_rr 0.02, 4 wheel drives r=0.15 m.
    g = 9.81
    theta = math.radians(15.0)
    force = 60.0 * g * (math.sin(theta) + 0.02 * math.cos(theta))
    result = solve_joint_torques(_synthetic_rover(), grade_deg=15.0)
    case = result["cases"][0]
    assert result["robot_type"] == "rover"
    assert case["extra"]["tractive_force_n"] == pytest.approx(force, abs=0.1)
    assert case["joints"]["wheel_fl_drive"]["required_nm"] == \
        pytest.approx(force * 0.15 / 4.0, abs=0.01)
    assert case["passed"] is True


def test_tipping_angle_synthetic_spec():
    parts = [
        {"name": "foot_left", "pos_mm": [-100, 0, 25], "size_mm": [200, 200, 50],
         "mass_kg": 1.0, "dof_info": {"dof": 0}},
        {"name": "foot_right", "pos_mm": [100, 0, 25], "size_mm": [200, 200, 50],
         "mass_kg": 1.0, "dof_info": {"dof": 1}},
        {"name": "torso_block", "pos_mm": [0, 0, 1010], "size_mm": [200, 200, 200],
         "mass_kg": 98.0, "dof_info": {"dof": 2}},
    ]
    spec = {"name": "tip_test", "archetype": "humanoid", "parts": parts}
    zmp = compute_zmp_stability(spec)
    com_z = (2 * 25.0 + 98 * 1010.0) / 100.0
    assert zmp["static_margin_mm"] == pytest.approx(100.0, abs=0.5)
    assert zmp["tipping_angle_deg"] == pytest.approx(
        math.degrees(math.atan2(100.0, com_z)), abs=0.05)


# ----------------------------------------------------------------------
# Humanoid end-to-end (real spec) — must PASS everywhere
# ----------------------------------------------------------------------

def test_humanoid_torque_cases_all_pass(report):
    torques = report["torques"]
    assert torques["robot_type"] == "humanoid"
    assert torques["passed"] is True
    names = [c["name"] for c in torques["cases"]]
    assert any("standing" in n for n in names)
    assert any("squat" in n for n in names)
    assert any("push_off" in n for n in names)
    assert any("full_reach" in n for n in names)
    for case in torques["cases"]:
        assert case["passed"] is True, case["name"]


def test_standing_torques_within_rated(report):
    standing = report["torques"]["cases"][0]
    for ref, entry in standing["joints"].items():
        if entry["gated"]:
            assert entry["rating_basis"] == "rated"
            assert entry["safety_factor"] >= 1.25, ref


def test_squat_knee_and_ankle_reporting(report):
    squat = next(c for c in report["torques"]["cases"] if "squat" in c["name"])
    knee = squat["joints"]["left_knee_actuator"]
    assert knee["passed"] is True
    assert knee["safety_factor"] >= 1.8
    # Fix Sprint 1: ankle is gated like every joint (spec upsized to
    # rated 60 Nm / peak 105 Nm so it passes on merit, not exemption).
    ankle = squat["joints"]["left_ankle_actuator"]
    assert ankle["gated"] is True
    assert ankle["passed"] is True
    assert ankle["required_nm"] > 0.0


def test_push_off_stance_and_swing(report):
    push = next(c for c in report["torques"]["cases"] if "push_off" in c["name"])
    assert push["joints"]["left_knee_actuator"]["passed"] is True
    assert push["joints"]["left_hip_actuator"]["passed"] is True
    # Swinging (right) hip torque comes from the pendulum model.
    assert push["joints"]["right_hip_actuator"]["required_nm"] > 0.0


def test_full_reach_shoulder_sf(report):
    reach = next(c for c in report["torques"]["cases"] if "full_reach" in c["name"])
    shoulder = reach["joints"]["left_shoulder_actuator"]
    assert shoulder["rating_basis"] == "peak"
    assert shoulder["safety_factor"] >= 1.4


def test_humanoid_thermals_pass(report):
    thermals = report["thermals"]
    assert thermals["passed"] is True
    assert thermals["worst_temp_ss_c"] < 105.0
    assert thermals["worst_temp_ss_c"] < 70.0  # comfortable margin
    for ref, a in thermals["actuators"].items():
        assert a["temp_ss_c"] if "temp_ss_c" in a else True
        assert a["temp_steady_state_c"] <= 105.0, ref


def test_humanoid_battery_mission_passes(report):
    battery = report["battery"]
    assert battery["passed"] is True
    assert battery["runtime_h"] >= battery["required_runtime_h"]
    assert battery["peak_sag_v"] > 42.0
    assert battery["brownout_safe"] is True
    assert battery["pack"]["series"] == 14


def test_humanoid_fea_passes(report):
    fea = report["fea"]
    assert fea["passed"] is True
    names = {m["name"] for m in fea["members"]}
    assert {"thigh_spar", "shin_spar", "upper_arm_spar", "torso_spine"} <= names
    thigh = next(m for m in fea["members"] if m["name"] == "thigh_spar")
    assert thigh["material"] == "7075-T6"
    assert thigh["sf_yield"] > 100.0


def test_humanoid_zmp_passes(report):
    zmp = report["zmp"]
    assert zmp["passed"] is True
    assert zmp["tipping_angle_deg"] == pytest.approx(5.25, abs=0.05)
    assert zmp["static_margin_mm"] == pytest.approx(98.08, abs=0.5)
    assert zmp["support_bounds_mm"]["x"] == [-167.5, 167.5]
    assert zmp["support_bounds_mm"]["y"] == [-100.0, 170.0]
    for case in zmp["cases"]:
        assert case["passed"] is True, case["name"]


def test_full_audit_report_structure(report):
    for key in ("torques", "thermals", "battery", "fea", "zmp", "passed"):
        assert key in report
    assert report["passed"] is True
    json.dumps(report)  # must be JSON-serializable


def test_battery_curve_sane(report):
    curve = report["battery"]["curve"]
    assert len(curve["t_h"]) > 10
    assert curve["soc"][0] == pytest.approx(1.0)
    assert curve["soc"][-1] < curve["soc"][0]
    assert all(b >= a for a, b in zip(curve["t_h"], curve["t_h"][1:]))
    assert curve["v_term"][-1] < curve["v_term"][0]


def test_battery_loads_come_from_day3_budget(report, spec):
    # Derived live from the Day-3 budget of the (up-sized ankle) spec
    # rather than hard-coded currents: i_pack = i_rail / eta 0.92.
    from forgebot_core.ipc2221_power_audit import (
        estimate_robot_current_budget)
    budget = estimate_robot_current_budget(spec)
    load = report["battery"]["load"]
    assert load["i_cont_a"] == pytest.approx(
        budget["rail_currents_a"]["48V_cont"] / 0.92, rel=0.01)
    assert load["i_peak_a"] == pytest.approx(
        budget["rail_currents_a"]["48V_peak"] / 0.92, rel=0.01)


# ----------------------------------------------------------------------
# Fault injection — every subsystem must be able to FAIL
# ----------------------------------------------------------------------

def test_fault_25kg_arm_payload_fails_torque(spec):
    result = solve_joint_torques(spec, payload_reach_kg=25.0)
    reach = next(c for c in result["cases"] if "full_reach" in c["name"])
    assert reach["passed"] is False
    assert result["passed"] is False
    assert reach["joints"]["left_shoulder_actuator"]["safety_factor"] < 0.6


def test_fault_undersized_battery_brownout(spec):
    mission = simulate_battery_mission(
        spec=spec, pack={"capacity_ah": 2.0, "r_int_ohm": 0.35})
    assert mission["passed"] is False
    assert mission["brownout_safe"] is False
    assert mission["peak_sag_v"] < 42.0
    assert mission["runtime_h"] < 0.2


def test_fault_thin_pla_thigh_spar_fails_fea():
    members = [{"name": "thigh_spar", "material": "PLA_PLUS", "length_m": 0.45,
                "outer_w_mm": 120, "outer_h_mm": 120, "wall_mm": 1.0,
                "load_n": 622.0, "axial_load_n": 622.0}]
    fea = run_structural_fea(members=members)
    member = fea["members"][0]
    assert fea["passed"] is False
    assert member["deflection_mm"] > member["deflection_limit_mm"]


def test_fault_excessive_rms_current_fails_thermal(spec):
    thermals = simulate_motor_thermals(
        spec, overrides={"left_knee_actuator": {"i_rms_a": 40.0}})
    assert thermals["passed"] is False
    assert thermals["actuators"]["left_knee_actuator"]["temp_steady_state_c"] > 105.0


# ----------------------------------------------------------------------
# FEA / materials behaviour
# ----------------------------------------------------------------------

def test_fea_explicit_member_hand_values():
    # Solid 100x100 mm 304 SS bar, 1 m, 1000 N: I = 0.1^4/12.
    members = [{"name": "test_bar", "material": "304_SS", "length_m": 1.0,
                "outer_w_mm": 100, "outer_h_mm": 100, "wall_mm": 50,
                "load_n": 1000.0, "axial_load_n": 0.0}]
    fea = run_structural_fea(members=members)
    m = fea["members"][0]
    i_val = 0.1 * 0.1 ** 3 / 12.0
    assert m["sigma_mpa"] == pytest.approx(1000.0 * 0.05 / i_val / 1e6, abs=0.01)
    assert m["deflection_mm"] == pytest.approx(
        1000.0 / (3.0 * 193e9 * i_val) * 1000.0, abs=0.001)


def test_material_database_contents():
    assert set(MATERIALS) == {"7075-T6", "6061-T6", "T700_CF", "304_SS",
                              "PA12_CF", "PETG_CF", "PLA_PLUS"}
    assert material("7075-T6")["yield_pa"] == pytest.approx(503e6)
    with pytest.raises(ValueError):
        material("unobtanium")


def test_invalid_inputs_raise():
    with pytest.raises(ValueError):
        cantilever_beam(-1.0, 1.0, 200e9, 0.05, 0.1, 0.005)
    with pytest.raises(ValueError):
        motor_thermal_state(-5.0, 2.0, 100.0, 60.0)
    with pytest.raises(ValueError):
        euler_buckling(200e9, 0.0, 1.0)
    with pytest.raises(ValueError):
        simulate_battery_mission(
            phases=[{"name": "x", "fraction": 0.5, "current_a": 5.0}])


# ----------------------------------------------------------------------
# Dashboard + pack export + determinism
# ----------------------------------------------------------------------

def test_dashboard_html_is_standalone(report):
    html = generate_dashboard_html(report)
    assert "<svg" in html
    assert "<table" in html
    assert "http://" not in html
    assert "https://" not in html
    assert "NaN" not in html
    assert "Infinity" not in html
    assert "Physics" in html


def test_day4_pack_writes_files(spec, tmp_path):
    paths, report = write_day4_pack(spec, tmp_path)
    assert set(paths) == {"04_Physics_FEA_Dashboard.html", "physics_audit.json"}
    for path in paths.values():
        assert path.is_file()
        assert path.stat().st_size > 0
    loaded = json.loads((tmp_path / "physics_audit.json").read_text())
    assert loaded["passed"] is True
    assert loaded["battery"]["runtime_h"] == pytest.approx(
        report["battery"]["runtime_h"])


def test_full_audit_is_deterministic(spec):
    first = json.dumps(run_full_physics_audit(spec), sort_keys=True)
    second = json.dumps(run_full_physics_audit(spec), sort_keys=True)
    assert first == second
