"""Day 4 — Full physics verification engine for ForgeBot-OS robots.

Pure-Python (stdlib-only), deterministic, JSON-serializable closed-loop
physics audit that runs BEFORE manufacturing:

1. ``solve_joint_torques`` — multi-body static/dynamic joint-torque
   solver.  Humanoid operating cases (standing posture hold, 90 deg
   deep squat with bimanual payload, single-stance 1.35 m/s cruise
   push-off, full-reach carry), plus rover slope gradeability and
   cobot-arm full-reach cases for those archetypes.  Required torques
   are compared with each actuator's ``torque_nm_rated`` /
   ``torque_nm_peak`` from the spec ``dof_info``; Safety Factor
   SF = rating / required must be >= 1.25 for gated (load-bearing)
   joints in every case.

2. ``simulate_motor_thermals`` — motor winding heating from an RMS
   duty-torque profile: copper loss P_cu = I_rms^2 * R_phase plus
   drivetrain inefficiency loss, through a first-order thermal model
   (R_th degC/W, time constant tau).  Reports 30-minute and
   steady-state stator temperatures; overload flag at > 105 degC.

3. ``simulate_battery_mission`` — time-stepped 14S Li-ion mission:
   OCV(SOC) curve, pack internal resistance, Day-3 power-budget load
   phases.  Reports active runtime, peak-load voltage sag
   (V_sag = V_ocv - I_peak * R_int) and brownout safety (V_sag > 42 V).

4. ``run_structural_fea`` — analytical Euler-Bernoulli FEA for the
   primary limb spars (thigh, shin, upper arm, torso spine) over a
   7-material database: bending stress, tip deflection, Euler
   buckling load and yield/buckling safety factors (SF >= 2.0).

5. ``compute_zmp_stability`` — exact 2D convex hull of the foot
   contact patches, static tipping angle, and dynamic Zero-Moment
   Point margins under forward acceleration and a lateral push
   impulse (linear inverted pendulum capture shift).

6. ``generate_dashboard_html`` / ``write_day4_pack`` — standalone
   offline dashboard (``04_Physics_FEA_Dashboard.html``, zero external
   resources, inline SVG charts) plus ``physics_audit.json``.

Modelling assumptions are explicit constants below and are echoed in
every report under ``assumptions`` so QA can challenge them.  Every
computed joint torque is SF-gated — no actuator class is exempt.
(Fix Sprint 1 removed the former ankle exemption, under which the
humanoid ankle ran at SF 0.44 ungated; the spec ankle motor was
genuinely upsized to rated 60 Nm / peak 105 Nm so the gate passes
on merit, not by exemption.)

Coordinates follow the spec contract: +X right/lateral, +Y forward,
+Z up, positions in mm, masses in kg.
"""

import json
import math
from pathlib import Path

GRAVITY = 9.81  # m/s^2

# ----------------------------------------------------------------------
# Material database (E in Pa, yield strength in Pa, density kg/m^3)
# ----------------------------------------------------------------------

MATERIALS = {
    "7075-T6":   {"e_gpa": 71.7, "yield_mpa": 503.0, "density": 2810.0},
    "6061-T6":   {"e_gpa": 68.9, "yield_mpa": 276.0, "density": 2700.0},
    "T700_CF":   {"e_gpa": 121.0, "yield_mpa": 1200.0, "density": 1600.0},
    "304_SS":    {"e_gpa": 193.0, "yield_mpa": 215.0, "density": 7900.0},
    "PA12_CF":   {"e_gpa": 9.0,  "yield_mpa": 100.0, "density": 1300.0},
    "PETG_CF":   {"e_gpa": 5.5,  "yield_mpa": 60.0,  "density": 1270.0},
    "PLA_PLUS":  {"e_gpa": 3.5,  "yield_mpa": 50.0,  "density": 1240.0},
}

# Li-ion 18650-class OCV curve: (state of charge 0..1, cell volts).
OCV_CURVE = [
    (0.00, 3.00), (0.05, 3.30), (0.10, 3.50), (0.20, 3.65),
    (0.30, 3.72), (0.50, 3.79), (0.70, 3.86), (0.90, 4.05), (1.00, 4.20),
]

# Motor electrical/thermal classes by rated torque band (Nm).
# Kt is derived as torque_rated / I_rated so the model stays consistent
# with the actuator sizes already chosen in the robot spec.
MOTOR_CLASSES = [
    # (max rated Nm, I_rated A, R_phase ohm, R_th C/W, tau s, duty omega rad/s)
    (25.0,   4.0,  0.90, 4.0, 1200.0, 2.0),   # small (ankle, wrist, neck)
    (70.0,   8.0,  0.35, 2.2, 1800.0, 1.5),   # medium (shoulder, elbow)
    (1e9,   14.0,  0.15, 1.3, 2400.0, 1.2),   # large (hip, knee, waist)
]
DRIVETRAIN_EFFICIENCY = 0.85
THERMAL_LIMIT_C = 105.0
TORQUE_SF_REQUIRED = 1.25
FEA_SF_REQUIRED = 2.0
BROWNOUT_MIN_V = 42.0


# ----------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------

def _finite_positive(name, value):
    if not isinstance(value, (int, float)) or isinstance(value, bool) \
            or not math.isfinite(float(value)) or float(value) <= 0:
        raise ValueError(f"{name} must be a finite positive number, got {value!r}")
    return float(value)


def _round(value, places=6):
    out = round(float(value), places)
    return 0.0 if out == 0 else out  # normalise -0.0


def _parts(spec):
    return list(spec["parts"])


def _load_spec(spec):
    if isinstance(spec, (str, Path)):
        return json.loads(Path(spec).read_text(encoding="utf-8"))
    return spec


def _total_mass(parts):
    return sum(p["mass_kg"] for p in parts)


def _com_mm(parts):
    total = _total_mass(parts)
    return [sum(p["mass_kg"] * p["pos_mm"][i] for p in parts) / total for i in range(3)]


def _side_of(part):
    name = part["name"].lower()
    if name.startswith("left_") or part["pos_mm"][0] < -5.0:
        return "left"
    if name.startswith("right_") or part["pos_mm"][0] > 5.0:
        return "right"
    return "shared"


def _mass_where(parts, keywords, side=None):
    total = 0.0
    for p in parts:
        name = p["name"].lower()
        if all(k in name for k in keywords):
            if side is None or _side_of(p) == side:
                total += p["mass_kg"]
    return total


def _actuator_parts(parts):
    out = []
    for p in parts:
        info = p.get("dof_info") or {}
        if info.get("torque_nm_rated") is not None:
            out.append(p)
    return out


def _segment_length_mm(parts, upper_actuator, lower_actuator):
    """Joint-to-joint distance between two named actuators (spec pose)."""
    def find(token):
        for p in parts:
            if token in p["name"].lower():
                return p["pos_mm"]
        raise ValueError(f"actuator {token!r} not found in spec")
    a, b = find(upper_actuator), find(lower_actuator)
    return math.dist(a, b)


def _moment_about(joint_y, joint_z, forces):
    """Pitch moment (Nm) about a joint in the YZ plane.

    forces: iterable of (y_m, z_m, fy_N, fz_N).  Moment about the X
    (lateral) axis through the joint: tau_x = dy*fz - dz*fy.
    """
    tau = 0.0
    for y, z, fy, fz in forces:
        tau += (y - joint_y) * fz - (z - joint_z) * fy
    return tau


# ----------------------------------------------------------------------
# 1. Multi-body joint torque solver
# ----------------------------------------------------------------------

def _sf_entry(required_nm, rating_nm, basis, gated=True):
    required = abs(required_nm)
    sf = rating_nm / required if required > 1e-12 else float("inf")
    return {
        "required_nm": _round(required),
        "rating_nm": _round(rating_nm),
        "rating_basis": basis,
        "safety_factor": _round(sf, 4) if math.isfinite(sf) else None,
        "passed": (sf >= TORQUE_SF_REQUIRED) if gated else None,
        "gated": gated,
    }


def _standing_torques(parts):
    """Exact pitch/roll gravity torques at the spec pose (from above)."""
    actuators = _actuator_parts(parts)
    out = {}
    for act in actuators:
        name = act["name"].lower()
        side = _side_of(act)
        jx, jy, jz = act["pos_mm"]
        if "shoulder" in name:
            chain = [p for p in parts if _side_of(p) == side and any(
                k in p["name"].lower() for k in
                ("upperarm", "forearm", "hand", "wrist", "elbow", "shoulder"))]
            weights = [(p["mass_kg"], 1.0) for p in chain]
        elif "elbow" in name:
            chain = [p for p in parts if _side_of(p) == side and any(
                k in p["name"].lower() for k in ("forearm", "hand", "wrist", "elbow"))]
            weights = [(p["mass_kg"], 1.0) for p in chain]
        elif "wrist" in name:
            chain = [p for p in parts if _side_of(p) == side and "hand" in p["name"].lower()]
            weights = [(p["mass_kg"], 1.0) for p in chain]
        elif "ankle" in name or "knee" in name or "hip" in name:
            chain = [p for p in parts if p["pos_mm"][2] > jz]
            weights = []
            for p in chain:
                ps = _side_of(p)
                if ps == side:
                    weights.append((p["mass_kg"], 1.0))
                elif ps == "shared":
                    weights.append((p["mass_kg"], 0.5))
        else:  # waist, neck and any other proximal joint: everything above
            chain = [p for p in parts if p["pos_mm"][2] > jz]
            weights = [(p["mass_kg"], 1.0) for p in chain]
        tau_pitch = 0.0
        tau_roll = 0.0
        for part, (mass, frac) in zip(chain, weights):
            m = mass * frac
            tau_pitch += m * GRAVITY * (part["pos_mm"][1] - jy) / 1000.0
            tau_roll += m * GRAVITY * (jx - part["pos_mm"][0]) / 1000.0
        out[act["name"]] = {
            "pitch_nm": tau_pitch, "roll_nm": tau_roll,
            "rated": act["dof_info"]["torque_nm_rated"],
            "peak": act["dof_info"]["torque_nm_peak"],
        }
    return out


def _leg_segment_masses(parts, side):
    return {
        "foot": _mass_where(parts, ("foot",), side),
        "shin": _mass_where(parts, ("shin",), side)
                + _mass_where(parts, ("knee_actuator",), side),
        "thigh": _mass_where(parts, ("thigh",), side)
                 + _mass_where(parts, ("hip_actuator",), side),
    }


def _arm_segment_masses(parts, side):
    return {
        "upperarm": _mass_where(parts, ("upperarm",), side)
                    + _mass_where(parts, ("shoulder_actuator",), side),
        "forearm": _mass_where(parts, ("forearm",), side)
                   + _mass_where(parts, ("elbow_actuator",), side),
        "hand": _mass_where(parts, ("hand",), side)
                + _mass_where(parts, ("wrist_actuator",), side),
    }


def _case_squat(parts, payload_kg, cop_y_m=0.08):
    """90 deg knee-flexion deep squat, feet flat, load held forward.

    Posture (per leg, YZ plane): ankle fixed, shank inclined 45 deg
    from vertical (knee forward), thigh rotated a further 90 deg so
    the hip sits back above the ankle — the only statically
    consistent deep-squat geometry with feet flat.  Torques are
    computed from the ground up (GRF at the centre of pressure plus
    the weights of the segments below each joint).
    """
    total = _total_mass(parts) + payload_kg
    grf = total * GRAVITY / 2.0  # per leg, vertical
    ankle_z = 0.135
    shank_len = _segment_length_mm(parts, "knee_actuator", "ankle_actuator") / 1000.0
    thigh_len = _segment_length_mm(parts, "hip_actuator", "knee_actuator") / 1000.0
    s45 = math.sin(math.radians(45.0))
    knee = (shank_len * s45, ankle_z + shank_len * s45)
    hip = (knee[0] - thigh_len * s45, knee[1] + thigh_len * s45)
    cop = (cop_y_m, 0.02)

    results = {}
    for side in ("left", "right"):
        seg = _leg_segment_masses(parts, side)
        foot_com = (0.035, 0.025)
        shin_com = ((0.0 + knee[0]) / 2.0, (ankle_z + knee[1]) / 2.0)
        thigh_com = ((knee[0] + hip[0]) / 2.0, (knee[1] + hip[1]) / 2.0)
        f_foot = (foot_com[0], foot_com[1], 0.0, -seg["foot"] * GRAVITY)
        f_shin = (shin_com[0], shin_com[1], 0.0, -seg["shin"] * GRAVITY)
        f_thigh = (thigh_com[0], thigh_com[1], 0.0, -seg["thigh"] * GRAVITY)
        f_grf = (cop[0], cop[1], 0.0, grf)
        results[f"{side}_ankle_actuator"] = _moment_about(0.0, ankle_z,
                                                          [f_grf, f_foot])
        results[f"{side}_knee_actuator"] = _moment_about(knee[0], knee[1],
                                                         [f_grf, f_foot, f_shin])
        results[f"{side}_hip_actuator"] = _moment_about(hip[0], hip[1],
                                                        [f_grf, f_foot, f_shin, f_thigh])

    # Waist + arms from above: torso upright, arms forward carrying.
    upper_len = _segment_length_mm(parts, "elbow_actuator", "shoulder_actuator") / 1000.0
    fore_len = _segment_length_mm(parts, "wrist_actuator", "elbow_actuator") / 1000.0
    waist_tau = 0.0
    waist_z = next(p["pos_mm"][2] for p in parts
                   if p["name"].lower() == "waist_actuator")
    arm_tokens = ("upperarm", "forearm", "hand", "wrist", "elbow", "shoulder")
    above_waist = [p for p in parts
                   if p["pos_mm"][2] > waist_z
                   and not any(t in p["name"].lower() for t in arm_tokens)]
    for p in above_waist:
        waist_tau += p["mass_kg"] * GRAVITY * (p["pos_mm"][1] / 1000.0)
    for side in ("left", "right"):
        arm = _arm_segment_masses(parts, side)
        waist_tau += GRAVITY * (
            arm["upperarm"] * 0.14 + arm["forearm"] * (upper_len + fore_len / 2.0)
            + arm["hand"] * (upper_len + fore_len + 0.05)
            + (payload_kg / 2.0) * (upper_len + fore_len + 0.10))
        shoulder_tau = GRAVITY * (
            arm["upperarm"] * (upper_len / 2.0)
            + arm["forearm"] * (upper_len + fore_len / 2.0)
            + arm["hand"] * (upper_len + fore_len + 0.05)
            + (payload_kg / 2.0) * (upper_len + fore_len + 0.10))
        elbow_tau = GRAVITY * (
            arm["forearm"] * (fore_len / 2.0)
            + arm["hand"] * (fore_len + 0.05)
            + (payload_kg / 2.0) * (fore_len + 0.10))
        wrist_tau = GRAVITY * ((payload_kg / 2.0) * 0.10 + arm["hand"] * 0.03)
        results[f"{side}_shoulder_actuator"] = shoulder_tau
        results[f"{side}_elbow_actuator"] = elbow_tau
        results[f"{side}_wrist_actuator"] = wrist_tau
    results["waist_actuator"] = waist_tau
    return results


def _case_push_off(parts, dyn_vertical=1.15, propulsive_frac=0.12,
                   swing_theta_rad=0.6, swing_alpha=6.0, swing_alpha_knee=10.0,
                   stance_side="left"):
    """Single-stance cruise toe-off (trailing leg, heel raised).

    Walking-realistic GRF at toe-off: vertical 1.15x body weight,
    forward propulsive 0.12x BW, applied at the ball of the stance
    foot.  Posture points (Y forward, Z up, metres, rel. stance
    ankle ground projection): ankle (0, 0.16), knee (0.03, 0.58),
    hip (-0.06, 1.00) — trailing leg, hip just behind the toe.
    Segment lengths are the spec joint-to-joint values; the free
    (swing) leg uses a pendulum model (gravity + I*alpha).  Returns
    torques keyed by actuator ref for both legs.
    """
    total = _total_mass(parts)
    swing_side = "right" if stance_side == "left" else "left"
    cop = (-0.10, 0.02)
    ankle = (0.0, 0.16)
    knee = (0.03, 0.58)
    hip = (-0.06, 1.00)
    f_grf = (cop[0], cop[1],
             propulsive_frac * total * GRAVITY,
             dyn_vertical * total * GRAVITY)

    seg = _leg_segment_masses(parts, stance_side)
    f_foot = (-0.02, 0.03, 0.0, -seg["foot"] * GRAVITY)
    f_shin = ((ankle[0] + knee[0]) / 2.0, (ankle[1] + knee[1]) / 2.0,
              0.0, -seg["shin"] * GRAVITY)
    f_thigh = ((knee[0] + hip[0]) / 2.0, (knee[1] + hip[1]) / 2.0,
               0.0, -seg["thigh"] * GRAVITY)
    results = {
        f"{stance_side}_ankle_actuator": _moment_about(ankle[0], ankle[1],
                                                       [f_grf, f_foot]),
        f"{stance_side}_knee_actuator": _moment_about(knee[0], knee[1],
                                                      [f_grf, f_foot, f_shin]),
        f"{stance_side}_hip_actuator": _moment_about(hip[0], hip[1],
                                                     [f_grf, f_foot, f_shin, f_thigh]),
    }
    # Swing leg (free pendulum).
    s_seg = _leg_segment_masses(parts, swing_side)
    shank_len = _segment_length_mm(parts, "knee_actuator", "ankle_actuator") / 1000.0
    thigh_len = _segment_length_mm(parts, "hip_actuator", "knee_actuator") / 1000.0
    m_leg = s_seg["foot"] + s_seg["shin"] + s_seg["thigh"]
    d_com = 0.45 * (shank_len + thigh_len)
    inertia = m_leg * d_com ** 2
    results[f"{swing_side}_hip_actuator"] = (
        m_leg * GRAVITY * d_com * math.sin(swing_theta_rad) + inertia * swing_alpha)
    results[f"{swing_side}_knee_actuator"] = (
        s_seg["shin"] * (shank_len / 2.0) ** 2 * swing_alpha_knee)
    results[f"{swing_side}_ankle_actuator"] = s_seg["foot"] * GRAVITY * 0.04
    return results


def _case_full_reach(parts, payload_per_arm_kg):
    """Both arms horizontal at full reach, payload in each hand."""
    upper_len = _segment_length_mm(parts, "elbow_actuator", "shoulder_actuator") / 1000.0
    fore_len = _segment_length_mm(parts, "wrist_actuator", "elbow_actuator") / 1000.0
    results = {}
    waist_tau = 0.0
    for side in ("left", "right"):
        arm = _arm_segment_masses(parts, side)
        reach_hand = upper_len + fore_len + 0.08
        shoulder_tau = GRAVITY * (
            arm["upperarm"] * (upper_len / 2.0)
            + arm["forearm"] * (upper_len + fore_len / 2.0)
            + arm["hand"] * reach_hand
            + payload_per_arm_kg * (reach_hand + 0.05))
        elbow_tau = GRAVITY * (
            arm["forearm"] * (fore_len / 2.0)
            + arm["hand"] * (fore_len + 0.08)
            + payload_per_arm_kg * (fore_len + 0.13))
        wrist_tau = GRAVITY * (payload_per_arm_kg * 0.10 + arm["hand"] * 0.03)
        results[f"{side}_shoulder_actuator"] = shoulder_tau
        results[f"{side}_elbow_actuator"] = elbow_tau
        results[f"{side}_wrist_actuator"] = wrist_tau
        waist_tau += shoulder_tau
    # Waist pitch from both outstretched arms (+ torso CoM offset ~0).
    results["waist_actuator"] = waist_tau
    return results


def _quadruped_torques(parts, dyn_factor=1.3, stance_legs=2,
                       knee_offset_m=0.08, hip_offset_m=0.03):
    """Trot-stance crouch torques per leg (planar sagittal model).

    Ground reaction per stance leg = dyn * Mg / stance_legs acting
    vertically at the foot; knee pitch resists GRF x knee_offset
    (crouch geometry), hip pitch resists GRF x hip_offset.  Segment
    weights below each joint are included from the spec masses.
    """
    total = _total_mass(parts)
    grf = dyn_factor * total * GRAVITY / float(stance_legs)
    ratings = _rated_map(parts)
    torques = {}
    for ref in ratings:
        lname = ref.lower()
        if "hip" not in lname:
            continue
        leg = ref.split("_hip")[0].lower()
        thigh_m = _mass_where(parts, (leg, "thigh"))
        shin_m = _mass_where(parts, (leg, "shin"))
        foot_m = _mass_where(parts, (leg, "foot"))
        knee_ref = next((r for r in ratings
                         if r.lower().startswith(leg) and "knee" in r.lower()), None)
        if knee_ref:
            torques[knee_ref] = (grf * knee_offset_m
                                 + (shin_m + foot_m) * GRAVITY * knee_offset_m / 2.0)
        torques[ref] = (grf * hip_offset_m
                        + thigh_m * GRAVITY * 0.04
                        + (shin_m + foot_m) * GRAVITY * 0.06)
    return torques


def _rated_map(parts):
    return {p["name"]: (p["dof_info"]["torque_nm_rated"],
                         p["dof_info"]["torque_nm_peak"])
            for p in _actuator_parts(parts)}


def _build_case(name, torques, ratings, basis_by_joint, gated_by_joint):
    joints = {}
    passed = True
    for ref, required in torques.items():
        if ref not in ratings:
            continue
        rated, peak = ratings[ref]
        basis = basis_by_joint.get(ref, "rated")
        rating = rated if basis == "rated" else peak
        gated = gated_by_joint.get(ref, True)
        entry = _sf_entry(required, rating, basis, gated=gated)
        entry["rated_nm"] = _round(rated)
        entry["peak_nm"] = _round(peak)
        joints[ref] = entry
        if gated and not entry["passed"]:
            passed = False
    return {"name": name, "joints": joints, "passed": passed}


def _rover_case(parts, grade_deg=15.0, mu_rr=0.02):
    total = _total_mass(parts)
    drives = []
    for p in _actuator_parts(parts):
        n = p["name"].lower()
        if any(k in n for k in ("wheel", "drive", "hub")):
            drives.append(p)
    if not drives:
        drives = _actuator_parts(parts)
    theta = math.radians(grade_deg)
    force = total * GRAVITY * (math.sin(theta) + mu_rr * math.cos(theta))
    torques = {}
    for d in drives:
        radius_m = max(d["size_mm"]) / 2000.0  # diameter -> radius, mm->m
        torques[d["name"]] = force * radius_m / len(drives)
    return torques, {"grade_deg": grade_deg, "mu_rr": mu_rr,
                     "tractive_force_n": _round(force)}


def _cobot_case(parts, payload_kg):
    """Full horizontal reach: distal mass x horizontal offset per joint."""
    actuators = sorted(_actuator_parts(parts),
                       key=lambda p: p["pos_mm"][0])
    if not actuators:
        return {}
    tip_x = max(p["pos_mm"][0] for p in parts) / 1000.0
    torques = {}
    for act in actuators:
        jx = act["pos_mm"][0] / 1000.0
        tau = payload_kg * GRAVITY * (tip_x - jx)
        for p in parts:
            if p["pos_mm"][0] > act["pos_mm"][0]:
                tau += p["mass_kg"] * GRAVITY * (p["pos_mm"][0] / 1000.0 - jx)
        torques[act["name"]] = tau
    return torques


def solve_joint_torques(spec, *, payload_squat_kg=10.0, payload_reach_kg=5.0,
                        cruise_speed_mps=1.35, grade_deg=15.0,
                        cobot_payload_kg=5.0, sf_required=TORQUE_SF_REQUIRED):
    """Solve required joint torques for all critical operating cases.

    Returns a JSON-serializable report.  Case classification:
    ``standing`` is a continuous posture hold (gated vs rated torque);
    squat / push-off / full-reach are transient envelope cases (gated
    vs peak torque), with continuous duty covered separately by the
    thermal RMS model.  All joints — ankle included — are SF-gated.
    """
    spec = _load_spec(spec)
    parts = _parts(spec)
    ratings = _rated_map(parts)
    archetype = str(spec.get("archetype", "")).lower()
    name = str(spec.get("name", "")).lower()
    if "rover" in archetype or "rover" in name:
        robot_type = "rover"
    elif "cobot" in archetype or "cobot" in name:
        robot_type = "cobot_arm"
    elif "quadruped" in archetype or "quadruped" in name or "quad" in name:
        robot_type = "quadruped"
    else:
        robot_type = "humanoid"
    cases = []

    if robot_type == "rover":
        torques, extra = _rover_case(parts, grade_deg=grade_deg)
        case = _build_case(f"rover_slope_{grade_deg:g}deg", torques, ratings,
                           {}, {})
        case["extra"] = extra
        cases.append(case)
    elif robot_type == "cobot_arm":
        torques = _cobot_case(parts, cobot_payload_kg)
        cases.append(_build_case("cobot_full_horizontal_reach", torques,
                                 ratings, {}, {}))
    elif robot_type == "quadruped":
        torques = _quadruped_torques(parts)
        cases.append(_build_case("quadruped_trot_stance_crouch", torques,
                                 ratings, {r: "peak" for r in ratings}, {}))
    else:
        standing = _standing_torques(parts)
        stand_torques = {ref: max(abs(v["pitch_nm"]), abs(v["roll_nm"]))
                         for ref, v in standing.items()}
        basis = {r: "rated" for r in ratings}
        gated = {r: True for r in ratings}  # ankle gated like every joint
        cases.append(_build_case("standing", stand_torques, ratings, basis, gated))

        squat = _case_squat(parts, payload_squat_kg)
        basis = {r: "peak" for r in ratings}  # transient envelope case
        cases.append(_build_case(
            f"deep_squat_90deg_payload_{payload_squat_kg:g}kg",
            squat, ratings, basis, gated))

        push = _case_push_off(parts)  # left = stance, right = swing
        for ref in stand_torques:  # arms/waist/neck in standing posture
            push.setdefault(ref, stand_torques[ref])
        cases.append(_build_case(
            f"single_stance_push_off_{cruise_speed_mps:g}mps",
            push, ratings, {r: "peak" for r in ratings}, gated))

        reach = _case_full_reach(parts, payload_reach_kg)
        for ref in stand_torques:  # legs stay in standing posture
            reach.setdefault(ref, stand_torques[ref])
        cases.append(_build_case(
            f"full_reach_carry_{payload_reach_kg:g}kg_per_arm",
            reach, ratings, {r: "peak" for r in ratings}, gated))

    overall = all(c["passed"] for c in cases) and bool(cases)
    worst = {}
    for case in cases:
        for ref, entry in case["joints"].items():
            sf = entry["safety_factor"]
            if ref not in worst or (sf is not None and sf < (worst[ref]["sf"] or 1e18)):
                worst[ref] = {"sf": sf, "case": case["name"],
                              "required_nm": entry["required_nm"],
                              "rating_nm": entry["rating_nm"],
                              "gated": entry["gated"]}
    return {
        "robot_type": robot_type,
        "spec_name": spec.get("name", ""),
        "total_mass_kg": _round(_total_mass(parts), 3),
        "sf_required": sf_required,
        "cases": cases,
        "worst_case_per_joint": worst,
        "passed": overall,
        "assumptions": {
            "gravity_mps2": GRAVITY,
            "squat_payload_kg": payload_squat_kg,
            "reach_payload_kg_per_arm": payload_reach_kg,
            "cruise_speed_mps": cruise_speed_mps,
            "ankle_note": "ankle pitch SF-gated vs rated/peak like "
                          "every joint (Fix Sprint 1; spec ankle sized "
                          "rated 60 Nm / peak 105 Nm)",
        },
    }


# ----------------------------------------------------------------------
# 2. Motor thermal model
# ----------------------------------------------------------------------

def motor_thermal_state(power_w, r_th_c_per_w, tau_s, t_s, ambient_c=25.0):
    """First-order thermal step response: dT(t) = P*R_th*(1-exp(-t/tau))."""
    if not isinstance(power_w, (int, float)) or not math.isfinite(power_w) or power_w < 0:
        raise ValueError(f"power_w must be finite and >= 0, got {power_w!r}")
    _finite_positive("r_th_c_per_w", r_th_c_per_w)
    _finite_positive("tau_s", tau_s)
    if t_s < 0 or not math.isfinite(t_s):
        raise ValueError(f"t_s must be finite and >= 0, got {t_s!r}")
    delta_ss = power_w * r_th_c_per_w
    delta_t = delta_ss * (1.0 - math.exp(-t_s / tau_s))
    return {
        "power_w": _round(power_w, 4),
        "delta_t_ss_c": _round(delta_ss, 3),
        "delta_t_c": _round(delta_t, 3),
        "temp_c": _round(ambient_c + delta_t, 3),
        "temp_ss_c": _round(ambient_c + delta_ss, 3),
    }


def _motor_class(rated_nm):
    for max_nm, i_rated, r_phase, r_th, tau, omega in MOTOR_CLASSES:
        if rated_nm <= max_nm:
            return {"i_rated_a": i_rated, "r_phase_ohm": r_phase,
                    "r_th_c_per_w": r_th, "tau_s": tau, "omega_rad_s": omega}
    raise AssertionError("unreachable")


def _duty_torque_rms(rated_nm, peak_nm):
    """RMS torque over a representative work duty cycle."""
    return math.sqrt(0.45 * (0.12 * rated_nm) ** 2
                     + 0.40 * (0.45 * rated_nm) ** 2
                     + 0.15 * (0.75 * peak_nm) ** 2)


def simulate_motor_thermals(spec, torque_report=None, ambient_c=25.0,
                            overrides=None, duration_s=1800.0,
                            limit_c=THERMAL_LIMIT_C):
    """Per-actuator winding/stator temperature simulation.

    ``overrides`` maps actuator ref -> partial dict that may set
    ``i_rms_a``, ``r_th_c_per_w``, ``r_phase_ohm`` or ``torque_rms_nm``
    (used by fault-injection tests).
    """
    spec = _load_spec(spec)
    parts = _parts(spec)
    overrides = overrides or {}
    actuators = {}
    worst_ref, worst_temp = None, -1e18
    for act in _actuator_parts(parts):
        ref = act["name"]
        rated = act["dof_info"]["torque_nm_rated"]
        peak = act["dof_info"]["torque_nm_peak"]
        cls = _motor_class(rated)
        kt = rated / cls["i_rated_a"]
        torque_rms = _duty_torque_rms(rated, peak)
        r_phase = cls["r_phase_ohm"]
        r_th = cls["r_th_c_per_w"]
        ov = overrides.get(ref, {})
        if "torque_rms_nm" in ov:
            torque_rms = _finite_positive("torque_rms_nm", ov["torque_rms_nm"])
        i_rms = ov.get("i_rms_a", torque_rms / kt)
        i_rms = _finite_positive("i_rms_a", i_rms)
        r_phase = _finite_positive("r_phase_ohm", ov.get("r_phase_ohm", r_phase))
        r_th = _finite_positive("r_th_c_per_w", ov.get("r_th_c_per_w", r_th))
        p_cu = i_rms ** 2 * r_phase
        p_mech_out = torque_rms * cls["omega_rad_s"]
        p_mech_loss = p_mech_out * (1.0 - DRIVETRAIN_EFFICIENCY) / DRIVETRAIN_EFFICIENCY
        p_total = p_cu + p_mech_loss
        state = motor_thermal_state(p_total, r_th, cls["tau_s"],
                                    duration_s, ambient_c)
        passed = state["temp_ss_c"] <= limit_c and state["temp_c"] <= limit_c
        actuators[ref] = {
            "torque_rated_nm": _round(rated),
            "torque_rms_nm": _round(torque_rms, 3),
            "kt_nm_per_a": _round(kt, 4),
            "i_rms_a": _round(i_rms, 3),
            "r_phase_ohm": r_phase,
            "r_th_c_per_w": r_th,
            "tau_s": cls["tau_s"],
            "p_cu_w": _round(p_cu, 3),
            "p_mech_loss_w": _round(p_mech_loss, 3),
            "p_total_w": _round(p_total, 3),
            "temp_30min_c": state["temp_c"],
            "temp_steady_state_c": state["temp_ss_c"],
            "delta_t_ss_c": state["delta_t_ss_c"],
            "passed": passed,
        }
        if state["temp_ss_c"] > worst_temp:
            worst_temp, worst_ref = state["temp_ss_c"], ref
    overall = all(a["passed"] for a in actuators.values()) and bool(actuators)
    return {
        "ambient_c": ambient_c,
        "duration_s": duration_s,
        "limit_c": limit_c,
        "actuators": actuators,
        "worst_actuator": worst_ref,
        "worst_temp_ss_c": _round(worst_temp, 3) if worst_ref else None,
        "passed": overall,
        "assumptions": {
            "drivetrain_efficiency": DRIVETRAIN_EFFICIENCY,
            "duty_mix": "45% light (0.12x rated), 40% work (0.45x rated), "
                        "15% burst (0.75x peak), RMS-combined",
            "motor_classes_by_rated_torque": "small <25Nm, medium <70Nm, large >=70Nm",
        },
    }


# ----------------------------------------------------------------------
# 3. Battery discharge & voltage-sag mission simulator
# ----------------------------------------------------------------------

def _ocv_cell(soc):
    soc = min(1.0, max(0.0, soc))
    for (s0, v0), (s1, v1) in zip(OCV_CURVE, OCV_CURVE[1:]):
        if s0 <= soc <= s1:
            frac = 0.0 if s1 == s0 else (soc - s0) / (s1 - s0)
            return v0 + frac * (v1 - v0)
    return OCV_CURVE[-1][1]


def ocv_pack(soc, series=14):
    return series * _ocv_cell(soc)


def simulate_battery_mission(spec=None, budget=None, pack=None, phases=None,
                             required_runtime_h=1.0, brownout_v=BROWNOUT_MIN_V,
                             eta_conv=0.92, dt_s=10.0):
    """Time-stepped battery mission with Day-3 budget load phases.

    Default pack: 14S6P of 3.0 Ah / 15 mohm cells (18 Ah, R_int 35 mohm)
    — inside the mass budget of the spec's two battery parts.
    ``pack`` may override: {series, capacity_ah, r_int_ohm, cell_r_ohm,
    parallel}.  Load phases default to fractions of the Day-3 budget
    continuous/peak bus currents (standby/cruise/work/peak bursts).
    """
    if pack is None:
        pack = {}
    series = int(pack.get("series", 14))
    parallel = int(pack.get("parallel", 6))
    capacity_ah = _finite_positive(
        "capacity_ah", pack.get("capacity_ah", parallel * 3.0))
    if "r_int_ohm" in pack:
        r_int = _finite_positive("r_int_ohm", pack["r_int_ohm"])
    else:
        r_cell = _finite_positive("cell_r_ohm", pack.get("cell_r_ohm", 0.015))
        r_int = r_cell * series / parallel

    if budget is None and spec is not None:
        try:
            from forgebot_core.ipc2221_power_audit import (
                estimate_robot_current_budget)
            budget = estimate_robot_current_budget(_load_spec(spec))
        except Exception:
            budget = None
    if budget is not None:
        rails = budget["rail_currents_a"]
        i_cont = rails["48V_cont"] / eta_conv
        i_peak = rails["48V_peak"] / eta_conv
    else:
        i_cont, i_peak = 18.0, 26.0
    if phases is None:
        phases = [
            {"name": "standby", "fraction": 0.10, "current_a": 0.17 * i_cont},
            {"name": "cruise", "fraction": 0.45, "current_a": 0.50 * i_cont},
            {"name": "work", "fraction": 0.35, "current_a": i_cont},
            {"name": "peak_burst", "fraction": 0.10, "current_a": i_peak},
        ]
    # Rover rolling resistance: tractive power scales with total mass,
    # P_roll = C_rr * m * g * v.  Added to every phase current so a
    # heavier rover genuinely drains its battery faster (Fix Sprint 1:
    # previously runtime was identical for a 47 kg and a 942 kg rover
    # because load came only from torque-rating sums).
    rolling = None
    if spec is not None:
        try:
            _spec = _load_spec(spec)
        except Exception:
            _spec = None
        if _spec is not None:
            _arch = (str(_spec.get("archetype", "")).lower()
                     + " " + str(_spec.get("name", "")).lower())
            if "rover" in _arch:
                _mass = _total_mass(_spec.get("parts", []))
                _c_rr, _speed = 0.03, 2.0
                _p_roll = _c_rr * _mass * GRAVITY * _speed
                _i_roll = _p_roll / (eta_conv * series * 3.7)
                for _phase in phases:
                    _phase["current_a"] = _phase["current_a"] + _i_roll
                rolling = {"mass_kg": _round(_mass, 3), "c_rr": _c_rr,
                           "speed_mps": _speed,
                           "power_w": _round(_p_roll, 2),
                           "current_a": _round(_i_roll, 3)}
    i_avg = sum(p["fraction"] * p["current_a"] for p in phases)
    if abs(sum(p["fraction"] for p in phases) - 1.0) > 1e-6:
        raise ValueError("phase fractions must sum to 1.0")

    i_peak_sag = max(p["current_a"] for p in phases)
    v_peak_sag = ocv_pack(0.10, series) - i_peak_sag * r_int
    soc_min = 0.05
    usable_ah = capacity_ah * (1.0 - soc_min)
    runtime_h = usable_ah / i_avg if i_avg > 0 else float("inf")

    # Time-stepped discharge (phase order repeated). Deterministic.
    soc = 1.0
    t_h = [0.0]
    soc_curve = [1.0]
    v_curve = [ocv_pack(1.0, series) - phases[0]["current_a"] * r_int]
    t = 0.0
    phase_idx = 0
    phase_time = 0.0
    # Expand phases into a repeating schedule by fraction of total time.
    total_steps_budget = int(runtime_h * 3600 / dt_s) + 10
    cycle = []
    for p in phases:
        cycle.extend([p["current_a"]] * max(1, int(round(p["fraction"] * 360))))
    min_v = v_curve[0]
    step = 0
    while soc > soc_min and step < total_steps_budget * 4:
        current = cycle[step % len(cycle)]
        soc -= current * (dt_s / 3600.0) / capacity_ah
        t += dt_s
        v = ocv_pack(max(soc, 0.0), series) - current * r_int
        min_v = min(min_v, v)
        if step % 6 == 0:
            t_h.append(_round(t / 3600.0, 4))
            soc_curve.append(_round(max(soc, 0.0), 4))
            v_curve.append(_round(v, 3))
        step += 1
    simulated_h = t / 3600.0

    brownout_safe = v_peak_sag > brownout_v
    runtime_ok = runtime_h >= required_runtime_h
    return {
        "pack": {
            "series": series, "parallel": parallel,
            "capacity_ah": _round(capacity_ah, 3),
            "r_int_ohm": _round(r_int, 4),
            "nominal_v": _round(series * 3.7, 2),
            "energy_wh": _round(series * 3.7 * capacity_ah, 1),
        },
        "load": {
            "rolling_resistance": rolling,
            "i_cont_a": _round(i_cont, 3), "i_peak_a": _round(i_peak, 3),
            "i_avg_a": _round(i_avg, 3),
            "phases": [{"name": p["name"], "fraction": p["fraction"],
                        "current_a": _round(p["current_a"], 3)} for p in phases],
        },
        "runtime_h": _round(runtime_h, 3),
        "simulated_runtime_h": _round(simulated_h, 3),
        "required_runtime_h": required_runtime_h,
        "peak_sag_v": _round(v_peak_sag, 3),
        "peak_sag_soc": 0.10,
        "brownout_threshold_v": brownout_v,
        "brownout_safe": brownout_safe,
        "min_voltage_v": _round(min_v, 3),
        "passed": bool(brownout_safe and runtime_ok),
        "curve": {"t_h": t_h, "soc": soc_curve, "v_term": v_curve},
        "assumptions": {
            "eta_dc_dc": eta_conv,
            "soc_min": soc_min,
            "ocv_curve": "14S 18650-class, linear interpolation",
        },
    }


# ----------------------------------------------------------------------
# 4. Analytical structural FEA (Euler-Bernoulli + Euler buckling)
# ----------------------------------------------------------------------

def material(name):
    if name not in MATERIALS:
        raise ValueError(f"unknown material {name!r}; choices: {sorted(MATERIALS)}")
    m = MATERIALS[name]
    return {"name": name, "e_pa": m["e_gpa"] * 1e9,
            "yield_pa": m["yield_mpa"] * 1e6, "density": m["density"]}


def hollow_rect_section(outer_w_m, outer_h_m, wall_m):
    """Hollow rectangular tube section properties (bending about the
    strong axis: depth = outer_h).  wall >= min(w,h)/2 gives a solid
    section, which is how the hand-check tests use it."""
    _finite_positive("outer_w_m", outer_w_m)
    _finite_positive("outer_h_m", outer_h_m)
    if wall_m < 0 or not math.isfinite(wall_m):
        raise ValueError(f"wall_m must be finite and >= 0, got {wall_m!r}")
    wi = max(outer_w_m - 2.0 * wall_m, 0.0)
    hi = max(outer_h_m - 2.0 * wall_m, 0.0)
    area = outer_w_m * outer_h_m - wi * hi
    inertia = (outer_w_m * outer_h_m ** 3 - wi * hi ** 3) / 12.0
    inertia_weak = (outer_h_m * outer_w_m ** 3 - hi * wi ** 3) / 12.0
    return {"area_m2": area, "i_m4": inertia, "i_weak_m4": inertia_weak,
            "c_m": outer_h_m / 2.0, "inner_w_m": wi, "inner_h_m": hi}


def cantilever_beam(force_n, length_m, e_pa, outer_w_m, outer_h_m, wall_m):
    """Euler-Bernoulli cantilever with transverse end load (fixed-free).

    Max bending stress sigma = F*L*c/I at the fixed end; tip
    deflection delta = F*L^3/(3*E*I).  Returns dict in SI units.
    """
    _finite_positive("length_m", length_m)
    _finite_positive("e_pa", e_pa)
    if force_n < 0 or not math.isfinite(force_n):
        raise ValueError(f"force_n must be finite and >= 0, got {force_n!r}")
    sec = hollow_rect_section(outer_w_m, outer_h_m, wall_m)
    moment = force_n * length_m
    sigma = moment * sec["c_m"] / sec["i_m4"]
    deflection = force_n * length_m ** 3 / (3.0 * e_pa * sec["i_m4"])
    return {"moment_nm": moment, "sigma_pa": sigma,
            "deflection_m": deflection, "section": sec}


def euler_buckling(e_pa, inertia_m4, length_m, k=2.0):
    """Euler critical load P_cr = pi^2 * E * I / (K*L)^2 (K=2 cantilever)."""
    _finite_positive("e_pa", e_pa)
    _finite_positive("inertia_m4", inertia_m4)
    _finite_positive("length_m", length_m)
    _finite_positive("k", k)
    return math.pi ** 2 * e_pa * inertia_m4 / (k * length_m) ** 2


def _spec_members(parts, payload_kg, dynamic_factor):
    total = _total_mass(parts)
    half_weight = total * GRAVITY / 2.0
    thigh_size = next(p["size_mm"] for p in parts if "thigh_frame" in p["name"].lower())
    shin_size = next(p["size_mm"] for p in parts if "shin_frame" in p["name"].lower())
    upper_size = next(p["size_mm"] for p in parts if "upperarm_frame" in p["name"].lower())
    torso_size = next(p["size_mm"] for p in parts if p["name"].lower() == "torso_frame")
    arm_distal = sum(_arm_segment_masses(parts, s)["forearm"]
                     + _arm_segment_masses(parts, s)["hand"]
                     for s in ("left", "right")) / 2.0
    above_pelvis = sum(p["mass_kg"] for p in parts if p["pos_mm"][2] > 1150.0)
    return [
        {"name": "thigh_spar", "material": "7075-T6",
         "length_m": _segment_length_mm(parts, "hip_actuator", "knee_actuator") / 1000.0,
         "outer_w_mm": thigh_size[0], "outer_h_mm": thigh_size[1], "wall_mm": 6.0,
         "load_n": dynamic_factor * half_weight,
         "axial_load_n": dynamic_factor * half_weight},
        {"name": "shin_spar", "material": "7075-T6",
         "length_m": _segment_length_mm(parts, "knee_actuator", "ankle_actuator") / 1000.0,
         "outer_w_mm": shin_size[0], "outer_h_mm": shin_size[1], "wall_mm": 6.0,
         "load_n": dynamic_factor * half_weight,
         "axial_load_n": dynamic_factor * half_weight},
        {"name": "upper_arm_spar", "material": "7075-T6",
         "length_m": _segment_length_mm(parts, "elbow_actuator", "shoulder_actuator") / 1000.0,
         "outer_w_mm": upper_size[0], "outer_h_mm": upper_size[1], "wall_mm": 5.0,
         "load_n": dynamic_factor * (arm_distal + payload_kg) * GRAVITY,
         "axial_load_n": 0.0},
        {"name": "torso_spine", "material": "6061-T6", "length_m": 0.45,
         "outer_w_mm": torso_size[0], "outer_h_mm": torso_size[1], "wall_mm": 8.0,
         "load_n": 0.35 * above_pelvis * GRAVITY,
         "axial_load_n": above_pelvis * GRAVITY},
    ]


def _generic_members(parts, dynamic_factor):
    """Archetype-generic FEA members for non-humanoid specs: the
    largest frame parts as cantilever box spars (cross-section from
    the two smaller dims, wall 8% of the smaller cross dim clamped
    to [3, 10] mm), loaded with half the total weight x dynamic
    factor.  Material: carbon-named -> T700_CF, limb-named ->
    7075-T6, everything else 6061-T6."""
    total = _total_mass(parts)
    cands = [p for p in parts
             if str(p.get("category", "")).lower() == "frame"
             and max(float(v) for v in p["size_mm"]) >= 150.0
             and min(float(v) for v in p["size_mm"]) >= 30.0]
    cands.sort(key=lambda p: -(max(float(v) for v in p["size_mm"])
                                * float(p["mass_kg"])))
    members = []
    for p in cands[:4]:
        size = [float(v) for v in p["size_mm"]]
        axis = size.index(max(size))
        cross = [size[i] for i in range(3) if i != axis]
        name_l = p["name"].lower()
        mat_l = str(p.get("material", "")).lower()
        if "carbon" in mat_l or "carbon" in name_l:
            mat = "T700_CF"
        elif any(t in name_l for t in ("thigh", "shin", "arm", "link", "leg")):
            mat = "7075-T6"
        else:
            mat = "6061-T6"
        members.append({
            "name": p["name"], "material": mat,
            "length_m": size[axis] / 1000.0,
            "outer_w_mm": cross[0], "outer_h_mm": cross[1],
            "wall_mm": max(3.0, min(10.0, 0.08 * min(cross))),
            "load_n": dynamic_factor * 0.5 * total * GRAVITY,
            "axial_load_n": 0.5 * total * GRAVITY,
        })
    return members


def run_structural_fea(spec=None, members=None, payload_kg=5.0,
                       dynamic_factor=2.0, sf_required=FEA_SF_REQUIRED):
    """Analytical FEA audit of primary load-bearing spars.

    Each member: cantilever bending stress + tip deflection, Euler
    buckling (fixed-free, K=2) vs axial load, yield SF = Sy/sigma and
    buckling SF = P_cr/P_axial; both must be >= sf_required.
    ``members`` may be supplied explicitly (fault-injection tests):
    dicts with name/material/length_m/outer_w_mm/outer_h_mm/wall_mm/
    load_n/axial_load_n.
    """
    if members is None:
        if spec is None:
            raise ValueError("run_structural_fea needs a spec or explicit members")
        spec = _load_spec(spec)
        try:
            members = _spec_members(_parts(spec), payload_kg, dynamic_factor)
        except (StopIteration, ValueError, KeyError):
            members = _generic_members(_parts(spec), dynamic_factor)
    results = []
    overall = True
    for m in members:
        mat = material(m["material"])
        w_m = m["outer_w_mm"] / 1000.0
        h_m = m["outer_h_mm"] / 1000.0
        wall_m = m["wall_mm"] / 1000.0
        beam = cantilever_beam(m["load_n"], m["length_m"], mat["e_pa"], w_m, h_m, wall_m)
        sec = beam["section"]
        # Buckling about the weak axis (conservative).
        p_cr = euler_buckling(mat["e_pa"], sec["i_weak_m4"], m["length_m"], k=2.0)
        axial = m.get("axial_load_n", 0.0)
        sf_yield = mat["yield_pa"] / beam["sigma_pa"] if beam["sigma_pa"] > 0 else float("inf")
        sf_buckle = p_cr / axial if axial > 0 else float("inf")
        # Serviceability limit state: tip deflection <= L/180.
        deflection_mm = beam["deflection_m"] * 1000.0
        deflection_limit_mm = m["length_m"] * 1000.0 / 180.0
        passed = (sf_yield >= sf_required and sf_buckle >= sf_required
                  and deflection_mm <= deflection_limit_mm)
        overall = overall and passed
        mass = mat["density"] * sec["area_m2"] * m["length_m"]
        results.append({
            "name": m["name"], "material": m["material"],
            "length_m": _round(m["length_m"], 4),
            "section_mm": [m["outer_w_mm"], m["outer_h_mm"]],
            "wall_mm": m["wall_mm"],
            "load_n": _round(m["load_n"], 2),
            "axial_load_n": _round(axial, 2),
            "sigma_mpa": _round(beam["sigma_pa"] / 1e6, 3),
            "yield_mpa": mat["yield_pa"] / 1e6,
            "deflection_mm": _round(deflection_mm, 4),
            "deflection_limit_mm": _round(deflection_limit_mm, 3),
            "p_cr_n": _round(p_cr, 1),
            "sf_yield": _round(sf_yield, 3) if math.isfinite(sf_yield) else None,
            "sf_buckling": _round(sf_buckle, 3) if math.isfinite(sf_buckle) else None,
            "mass_kg": _round(mass, 3),
            "passed": passed,
        })
    return {"members": results, "sf_required": sf_required,
            "dynamic_factor": dynamic_factor, "passed": overall and bool(results),
            "assumptions": {
                "model": "Euler-Bernoulli cantilever, fixed-free (K=2 buckling)",
                "materials": sorted(MATERIALS),
                "deflection_limit": "tip deflection <= L/180 (serviceability)",
            }}


# ----------------------------------------------------------------------
# 5. CoM, convex-hull support polygon & dynamic ZMP margin
# ----------------------------------------------------------------------

def convex_hull_2d(points):
    """Andrew monotone-chain convex hull.  Returns CCW hull points
    (no repeated closing point); collinear edge points removed."""
    pts = sorted({(float(x), float(y)) for x, y in points})
    if len(pts) <= 1:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower = []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    upper = []
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def _signed_edge_distance(hull, px, py):
    """Min signed distance from point to hull edges (positive = inside
    for a CCW hull)."""
    best = float("inf")
    n = len(hull)
    for i in range(n):
        x1, y1 = hull[i]
        x2, y2 = hull[(i + 1) % n]
        ex, ey = x2 - x1, y2 - y1
        length = math.hypot(ex, ey)
        if length == 0:
            continue
        dist = (ex * (py - y1) - ey * (px - x1)) / length
        best = min(best, dist)
    return best


def _contact_rects(parts):
    """Ground-contact rectangles: feet first, then wheels, then the
    bolted base flange (cobot).  Returns (rects, kind) where kind is
    'feet' | 'wheels' | 'base'.  Wheel patches use 40% of the wheel
    diameter as the contact length (pneumatic tyre approximation)."""
    rects = []
    for p in parts:
        if "foot" in p["name"].lower():
            cx, cy = p["pos_mm"][0], p["pos_mm"][1]
            sx, sy = p["size_mm"][0], p["size_mm"][1]
            corners = [(cx - sx / 2.0, cy - sy / 2.0), (cx + sx / 2.0, cy - sy / 2.0),
                       (cx + sx / 2.0, cy + sy / 2.0), (cx - sx / 2.0, cy + sy / 2.0)]
            rects.append({"ref": p["name"], "center_mm": [cx, cy],
                          "size_mm": [sx, sy], "corners": corners})
    if rects:
        return rects, "feet"
    for p in parts:
        if "wheel" in p["name"].lower():
            cx, cy = p["pos_mm"][0], p["pos_mm"][1]
            sx = p["size_mm"][0]
            sy = 0.4 * p["size_mm"][1]
            corners = [(cx - sx / 2.0, cy - sy / 2.0), (cx + sx / 2.0, cy - sy / 2.0),
                       (cx + sx / 2.0, cy + sy / 2.0), (cx - sx / 2.0, cy + sy / 2.0)]
            rects.append({"ref": p["name"], "center_mm": [cx, cy],
                          "size_mm": [sx, sy], "corners": corners})
    if rects:
        return rects, "wheels"
    bases = [p for p in parts if "base" in p["name"].lower()
             and str(p.get("category", "")).lower() == "frame"]
    if bases:
        p = max(bases, key=lambda q: q["size_mm"][0] * q["size_mm"][1])
        cx, cy = p["pos_mm"][0], p["pos_mm"][1]
        sx, sy = p["size_mm"][0], p["size_mm"][1]
        corners = [(cx - sx / 2.0, cy - sy / 2.0), (cx + sx / 2.0, cy - sy / 2.0),
                   (cx + sx / 2.0, cy + sy / 2.0), (cx - sx / 2.0, cy + sy / 2.0)]
        rects.append({"ref": p["name"], "center_mm": [cx, cy],
                      "size_mm": [sx, sy], "corners": corners})
        return rects, "base"
    return rects, "none"


def compute_zmp_stability(spec, forward_accel_mps2=0.6, push_impulse_ns=25.0):
    """Support-polygon / ZMP stability audit.

    Cases: double-support static; double-support under forward
    acceleration (ZMP shift = -h*a/g); lateral push impulse treated
    with the linear-inverted-pendulum capture shift
    dx = dv*sqrt(h/g); and single-stance with the CoM gait-shifted
    80% toward the stance foot under the same forward acceleration.
    Margin = min signed distance from the (ZMP/capture) point to the
    support hull edges; the case passes when the margin is > 0.
    """
    spec = _load_spec(spec)
    parts = _parts(spec)
    rects, contact_kind = _contact_rects(parts)
    if not rects:
        raise ValueError("no ground-contact parts (foot/wheel/base) in spec")
    bolted = contact_kind == "base"
    all_corners = [c for r in rects for c in r["corners"]]
    hull = convex_hull_2d(all_corners)
    com = _com_mm(parts)
    h_m = com[2] / 1000.0
    total_mass = _total_mass(parts)

    static_margin = _signed_edge_distance(hull, com[0], com[1])
    tipping_deg = math.degrees(math.atan2(static_margin, com[2]))

    fwd_shift = h_m * forward_accel_mps2 / GRAVITY * 1000.0  # mm, rearward
    dv = push_impulse_ns / total_mass
    cap_shift = dv * math.sqrt(h_m / GRAVITY) * 1000.0  # mm, along push

    left_rects = [r for r in rects if "left" in r["ref"].lower()]
    left_hull = None
    left_center = None
    if left_rects:
        left_hull = convex_hull_2d(
            [c for r in left_rects for c in r["corners"]])
        left_center = [sum(r["center_mm"][0] for r in left_rects) / len(left_rects),
                       sum(r["center_mm"][1] for r in left_rects) / len(left_rects)]

    cases = []
    def add_case(name, hull_pts, zx, zy, note, gated=True):
        margin = _signed_edge_distance(hull_pts, zx, zy)
        # Bolted-base dynamic cases are reacted by the anchor bolts,
        # not by tipping: reported (margin may be negative) but not
        # gated.  The static CoM-over-base case is always gated.
        passed = (margin > 0) if gated else True
        cases.append({
            "name": name,
            "zmp_mm": [_round(zx, 2), _round(zy, 2)],
            "margin_mm": _round(margin, 2),
            "passed": passed,
            "gated": gated,
            "note": note,
        })

    add_case("double_support_static", hull, com[0], com[1],
             "CoM projection inside support hull")
    add_case("double_support_forward_accel", hull, com[0], com[1] - fwd_shift,
             f"a={forward_accel_mps2} m/s^2, ZMP shift -h*a/g",
             gated=not bolted)
    add_case("lateral_push_capture", hull, com[0] + cap_shift, com[1],
             f"J={push_impulse_ns} N.s, dv={dv:.3f} m/s, LIP capture shift",
             gated=not bolted)
    if left_hull is not None:
        # Single support: the gait places the CoM over the stance
        # contact centroid (standard inverted-pendulum assumption).
        shifted_x = left_center[0]
        add_case("single_stance_left_gait_shifted", left_hull,
                 shifted_x, com[1] - fwd_shift,
                 "CoM over stance contact centroid + forward accel")

    xs = [c[0] for c in all_corners]
    ys = [c[1] for c in all_corners]
    area = 0.0
    for i in range(len(hull)):
        x1, y1 = hull[i]
        x2, y2 = hull[(i + 1) % len(hull)]
        area += x1 * y2 - x2 * y1
    return {
        "com_mm": [_round(c, 3) for c in com],
        "com_height_mm": _round(com[2], 2),
        "total_mass_kg": _round(total_mass, 3),
        "feet": [{"ref": r["ref"], "center_mm": r["center_mm"],
                  "size_mm": r["size_mm"]} for r in rects],
        "hull_mm": [[_round(x, 2), _round(y, 2)] for x, y in hull],
        "support_area_mm2": _round(abs(area) / 2.0, 1),
        "support_bounds_mm": {"x": [_round(min(xs), 1), _round(max(xs), 1)],
                              "y": [_round(min(ys), 1), _round(max(ys), 1)]},
        "static_margin_mm": _round(static_margin, 2),
        "tipping_angle_deg": _round(tipping_deg, 3),
        "contact_kind": contact_kind,
        "bolted_base": bolted,
        "cases": cases,
        "passed": all(c["passed"] for c in cases if c.get("gated", True)),
        "assumptions": {
            "forward_accel_mps2": forward_accel_mps2,
            "push_impulse_ns": push_impulse_ns,
            "push_model": "LIP capture point shift dv*sqrt(h/g)",
        },
    }


# ----------------------------------------------------------------------
# 6. Offline dashboard + full physics audit + pack writer + CLI
# ----------------------------------------------------------------------

def _fmt(value, places=1):
    if value is None:
        return "—"
    return f"{float(value):.{places}f}"


def _torque_chart_svg(torques):
    rows = [(ref, info) for ref, info in sorted(
        torques.get("worst_case_per_joint", {}).items()) if info.get("gated")]
    if not rows:
        return "<p>No gated joints.</p>"
    width, bar_h, gap, label_w = 760, 15, 7, 150
    plot_w = width - label_w - 90
    vmax = max(max(info["required_nm"], info["rating_nm"]) for _, info in rows) * 1.05
    height = len(rows) * (2 * (bar_h + gap)) + 30
    out = [f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
           f'role="img" aria-label="Joint torque vs rating">']
    y = 8
    for ref, info in rows:
        label = ref.replace("_actuator", "")
        req = info["required_nm"] / vmax * plot_w
        rat = info["rating_nm"] / vmax * plot_w
        out.append(f'<text x="{label_w - 8}" y="{y + bar_h - 3}" text-anchor="end" '
                   f'font-size="11">{label}</text>')
        out.append(f'<rect x="{label_w}" y="{y}" width="{req:.1f}" height="{bar_h}" '
                   f'fill="#e67e22"><title>required {info["required_nm"]:.1f} Nm'
                   f' ({info["case"]})</title></rect>')
        out.append(f'<rect x="{label_w}" y="{y + bar_h + gap - 4}" width="{rat:.1f}" '
                   f'height="{bar_h}" fill="#27ae60"><title>rating '
                   f'{info["rating_nm"]:.1f} Nm</title></rect>')
        out.append(f'<text x="{label_w + rat + 6}" y="{y + 2 * bar_h + gap - 7}" '
                   f'font-size="11">SF {_fmt(info["sf"], 2)} of '
                   f'{info["rating_nm"]:.0f} Nm</text>')
        y += 2 * (bar_h + gap)
    out.append(f'<rect x="0" y="{height - 22}" width="12" height="10" fill="#e67e22"/>'
               f'<text x="18" y="{height - 12}" font-size="11">required (worst case)</text>')
    out.append(f'<rect x="200" y="{height - 22}" width="12" height="10" fill="#27ae60"/>'
               f'<text x="218" y="{height - 12}" font-size="11">rating</text>')
    out.append("</svg>")
    return "\n".join(out)


def _battery_chart_svg(battery):
    curve = battery["curve"]
    ts, volts, socs = curve["t_h"], curve["v_term"], curve["soc"]
    if not ts:
        return "<p>No discharge data.</p>"
    width, height = 760, 240
    pad_l, pad_r, pad_t, pad_b = 46, 46, 14, 26
    t_max = max(ts) or 1.0
    v_lo, v_hi = 40.0, 60.0

    def X(t):
        return pad_l + (t / t_max) * (width - pad_l - pad_r)

    def Yv(v):
        return pad_t + (1.0 - (v - v_lo) / (v_hi - v_lo)) * (height - pad_t - pad_b)

    def Ys(s):
        return pad_t + (1.0 - s) * (height - pad_t - pad_b)

    v_pts = " ".join(f"{X(t):.1f},{Yv(v):.1f}" for t, v in zip(ts, volts))
    s_pts = " ".join(f"{X(t):.1f},{Ys(s):.1f}" for t, s in zip(ts, socs))
    return (
        f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'role="img" aria-label="Battery discharge curve">'
        f'<line x1="{pad_l}" y1="{height - pad_b}" x2="{width - pad_r}" '
        f'y2="{height - pad_b}" stroke="#999"/>'
        f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{height - pad_b}" stroke="#999"/>'
        f'<polyline points="{v_pts}" fill="none" stroke="#2471a3" stroke-width="2"/>'
        f'<polyline points="{s_pts}" fill="none" stroke="#ca6f1e" stroke-width="2" '
        f'stroke-dasharray="5 3"/>'
        f'<line x1="{pad_l}" y1="{Yv(battery["brownout_threshold_v"]):.1f}" '
        f'x2="{width - pad_r}" y2="{Yv(battery["brownout_threshold_v"]):.1f}" '
        f'stroke="#c0392b" stroke-dasharray="3 3"/>'
        f'<text x="4" y="{Yv(battery["brownout_threshold_v"]) + 4:.1f}" font-size="11" '
        f'fill="#c0392b">42V</text>'
        f'<text x="{pad_l}" y="{height - 6}" font-size="11">0 h</text>'
        f'<text x="{width - pad_r - 42}" y="{height - 6}" font-size="11">'
        f'{t_max:.2f} h</text>'
        f'<text x="{pad_l + 6}" y="{pad_t + 12}" font-size="11" fill="#2471a3">'
        f'terminal V</text>'
        f'<text x="{pad_l + 86}" y="{pad_t + 12}" font-size="11" fill="#ca6f1e">'
        f'SOC</text></svg>'
    )


def _zmp_plot_svg(zmp):
    hull = zmp["hull_mm"]
    xs = [p[0] for p in hull] + [f["center_mm"][0] for f in zmp["feet"]]
    ys = [p[1] for p in hull] + [f["center_mm"][1] for f in zmp["feet"]]
    span_x = (max(xs) - min(xs)) * 1.25 or 100.0
    span_y = (max(ys) - min(ys)) * 1.25 or 100.0
    width, height = 760, 420
    scale = min((width - 160) / span_x, (height - 60) / span_y)
    cx, cy = (min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0

    def PX(x):
        return width / 2.0 + (x - cx) * scale

    def PY(y):
        return height / 2.0 - (y - cy) * scale

    out = [f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
           f'role="img" aria-label="ZMP support polygon">']
    pts = " ".join(f"{PX(x):.1f},{PY(y):.1f}" for x, y in hull)
    out.append(f'<polygon points="{pts}" fill="rgba(39,174,96,0.18)" '
               f'stroke="#27ae60" stroke-width="2"/>')
    for foot in zmp["feet"]:
        fx, fy = foot["center_mm"]
        sx, sy = foot["size_mm"]
        out.append(f'<rect x="{PX(fx - sx / 2):.1f}" y="{PY(fy + sy / 2):.1f}" '
                   f'width="{sx * scale:.1f}" height="{sy * scale:.1f}" '
                   f'fill="rgba(36,113,163,0.35)" stroke="#2471a3"/>')
    com_x, com_y = zmp["com_mm"][0], zmp["com_mm"][1]
    out.append(f'<path d="M {PX(com_x) - 7:.1f} {PY(com_y):.1f} L {PX(com_x) + 7:.1f} '
               f'{PY(com_y):.1f} M {PX(com_x):.1f} {PY(com_y) - 7:.1f} L '
               f'{PX(com_x):.1f} {PY(com_y) + 7:.1f}" stroke="#c0392b" stroke-width="2"/>'
               f'<text x="{PX(com_x) + 10:.1f}" y="{PY(com_y) - 8:.1f}" '
               f'font-size="11" fill="#c0392b">CoM proj</text>')
    colors = ["#7d3c98", "#b7950b", "#117a65", "#ca6f1e"]
    ly = 24
    for i, case in enumerate(zmp["cases"]):
        zx, zy = case["zmp_mm"]
        color = colors[i % len(colors)]
        out.append(f'<circle cx="{PX(zx):.1f}" cy="{PY(zy):.1f}" r="5" fill="{color}"/>')
        out.append(f'<text x="12" y="{ly}" font-size="11" fill="{color}">{case["name"]}: '
                   f'margin {_fmt(case["margin_mm"], 1)} mm '
                   f'({"PASS" if case["passed"] else "FAIL"})</text>')
        ly += 18
    out.append("</svg>")
    return "\n".join(out)


def _fea_table_html(fea):
    rows = []
    for m in fea["members"]:
        cls = "pass" if m["passed"] else "fail"
        rows.append(
            f"<tr><td>{m['name']}</td><td>{m['material']}</td>"
            f"<td>{_fmt(m['load_n'], 0)} N</td><td>{_fmt(m['sigma_mpa'], 1)} MPa</td>"
            f"<td>{_fmt(m['deflection_mm'], 3)} mm</td>"
            f"<td>{_fmt(m['p_cr_n'], 0)} N</td>"
            f"<td>{_fmt(m['sf_yield'], 1)}</td><td>{_fmt(m['sf_buckling'], 1)}</td>"
            f'<td class="{cls}">{"PASS" if m["passed"] else "FAIL"}</td></tr>')
    return ("<table><thead><tr><th>Member</th><th>Material</th><th>Load</th>"
            "<th>Von Mises σ</th><th>Tip δ</th><th>P<sub>cr</sub> Euler</th>"
            "<th>SF yield</th><th>SF buckling</th><th>Result</th></tr></thead>"
            f"<tbody>{''.join(rows)}</tbody></table>")


def generate_dashboard_html(report):
    """Standalone offline dashboard: inline CSS/SVG only, no external
    resources.  Charts: joint torque vs rating, battery discharge,
    FEA table, top-down ZMP support polygon."""
    torques, thermals = report["torques"], report["thermals"]
    battery, fea, zmp = report["battery"], report["fea"], report["zmp"]

    def badge(ok):
        return ('<span class="badge pass">PASS</span>' if ok
                else '<span class="badge fail">FAIL</span>')

    thermal_rows = "".join(
        f"<tr><td>{ref}</td><td>{_fmt(a['temp_30min_c'], 1)} °C</td>"
        f"<td>{_fmt(a['temp_steady_state_c'], 1)} °C</td>"
        f"<td>{_fmt(a['p_total_w'], 1)} W</td>"
        f'<td class="{"pass" if a["passed"] else "fail"}">'
        f'{"PASS" if a["passed"] else "FAIL"}</td></tr>'
        for ref, a in sorted(thermals["actuators"].items()))
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ForgeBot Day 4 — Physics / FEA Dashboard</title>
<style>
  body {{ font-family: system-ui, sans-serif; margin: 24px; color: #1a1a2e; background:#f7f7fa; }}
  h1 {{ font-size: 22px; }} h2 {{ font-size: 16px; margin-top: 28px; }}
  .card {{ background: #fff; border: 1px solid #ddd; border-radius: 8px; padding: 16px; margin: 14px 0; }}
  table {{ border-collapse: collapse; font-size: 13px; }}
  th, td {{ border: 1px solid #ccc; padding: 5px 9px; text-align: left; }}
  .badge {{ padding: 2px 10px; border-radius: 10px; color: #fff; font-weight: 600; }}
  .pass {{ color: #1e8449; }} .fail {{ color: #c0392b; }}
  span.badge.pass {{ background: #27ae60; color:#fff; }}
  span.badge.fail {{ background: #c0392b; color:#fff; }}
  .meta {{ color: #555; font-size: 13px; }}
</style>
</head>
<body>
<h1>ForgeBot Day 4 — Full Physics &amp; FEA Audit {badge(report["passed"])}</h1>
<p class="meta">Spec: {report.get("spec_name", "")} · mass {_fmt(torques["total_mass_kg"], 1)} kg ·
Torques {badge(torques["passed"])} · Thermals {badge(thermals["passed"])} ·
Battery {badge(battery["passed"])} · FEA {badge(fea["passed"])} ·
ZMP {badge(zmp["passed"])}</p>

<div class="card">
<h2>Joint torque vs rating (worst gated case per joint, SF ≥ 1.25)</h2>
{_torque_chart_svg(torques)}
</div>

<div class="card">
<h2>Motor thermals — worst: {thermals["worst_actuator"]} at
{_fmt(thermals["worst_temp_ss_c"], 1)} °C steady-state (limit {_fmt(thermals["limit_c"], 0)} °C)</h2>
<table><thead><tr><th>Actuator</th><th>T (30 min)</th><th>T (steady)</th>
<th>P<sub>total</sub></th><th>Result</th></tr></thead>
<tbody>{thermal_rows}</tbody></table>
</div>

<div class="card">
<h2>Battery mission — runtime {_fmt(battery["runtime_h"], 2)} h
(required {_fmt(battery["required_runtime_h"], 2)} h), peak sag
{_fmt(battery["peak_sag_v"], 1)} V at 10% SOC (brownout &gt; {_fmt(battery["brownout_threshold_v"], 0)} V)</h2>
{_battery_chart_svg(battery)}
</div>

<div class="card">
<h2>Structural FEA — Euler-Bernoulli spars (SF ≥ {_fmt(fea["sf_required"], 1)})</h2>
{_fea_table_html(fea)}
</div>

<div class="card">
<h2>ZMP stability — tipping angle {_fmt(zmp["tipping_angle_deg"], 2)}°,
static margin {_fmt(zmp["static_margin_mm"], 1)} mm</h2>
{_zmp_plot_svg(zmp)}
</div>
</body>
</html>
"""
    return html


def run_full_physics_audit(spec):
    """Run all Day-4 subsystems and aggregate into one report dict."""
    spec = _load_spec(spec)
    torques = solve_joint_torques(spec)
    thermals = simulate_motor_thermals(spec, torques)
    battery = simulate_battery_mission(spec=spec)
    fea = run_structural_fea(spec)
    zmp = compute_zmp_stability(spec)
    return {
        "spec_name": spec.get("name", ""),
        "robot_type": torques["robot_type"],
        "torques": torques,
        "thermals": thermals,
        "battery": battery,
        "fea": fea,
        "zmp": zmp,
        "passed": bool(torques["passed"] and thermals["passed"]
                       and battery["passed"] and fea["passed"] and zmp["passed"]),
    }


def write_day4_pack(spec, output_dir):
    """Write 04_Physics_FEA_Dashboard.html + physics_audit.json."""
    spec = _load_spec(spec)
    report = run_full_physics_audit(spec)
    folder = Path(output_dir)
    folder.mkdir(parents=True, exist_ok=True)
    files = {
        "04_Physics_FEA_Dashboard.html": generate_dashboard_html(report),
        "physics_audit.json": json.dumps(report, indent=1, sort_keys=True),
    }
    paths = {}
    for filename, content in files.items():
        path = folder / filename
        path.write_text(content, encoding="utf-8")
        paths[filename] = path
    return paths, report


def main(argv=None) -> int:
    import argparse

    parser = argparse.ArgumentParser(
        description="Day 4 physics/FEA audit for a ForgeBot robot spec.")
    parser.add_argument(
        "input", nargs="?",
        default="examples/humanoid_h2_1830/robot_spec.json",
        help="Robot spec JSON (default: humanoid H2 example).")
    parser.add_argument("-o", "--output-dir", default="day4_physics",
                        help="Output directory (default: day4_physics).")
    args = parser.parse_args(argv)
    spec_path = Path(args.input)
    if not spec_path.is_file():
        parser.error(f"spec not found: {spec_path}")
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    paths, report = write_day4_pack(spec, args.output_dir)
    for name, path in paths.items():
        print(f"wrote {path} ({path.stat().st_size} bytes)")
    print(f"torques_passed={report['torques']['passed']} "
          f"thermals_passed={report['thermals']['passed']} "
          f"battery_passed={report['battery']['passed']} "
          f"fea_passed={report['fea']['passed']} "
          f"zmp_passed={report['zmp']['passed']} "
          f"overall_passed={report['passed']}")
    print(f"runtime_h={report['battery']['runtime_h']} "
          f"peak_sag_v={report['battery']['peak_sag_v']} "
          f"worst_motor={report['thermals']['worst_actuator']} "
          f"worst_motor_temp_ss_c={report['thermals']['worst_temp_ss_c']}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
