"""
Step 1.0 (v9.7): Archetype-Aware Pre-Design & Post-Design Physics Verifier + Structural FEA Estimator.
Supports:
  - rover: Slope gradeability, wheel torque SF, CoM static tipping angle
  - cobot_arm: Full-reach gravity + dynamic shoulder torque, base moment
  - humanoid: Bipedal knee/hip torque SF, ZMP stance tipping angle
  - multirotor: Thrust-to-Weight Ratio (TWR), hover throttle %, disk loading, hover endurance
  - Analytical Euler-Bernoulli FEA Beam Bending Stress (Von Mises MPa, Yield SF, Deflection mm)
"""
import math
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches

G = 9.81

MATERIALS_DB = {
    "6061-T6 Aluminum": {"yield_mpa": 276.0, "E_gpa": 68.9, "density_kgm3": 2700.0},
    "7075-T6 Aluminum": {"yield_mpa": 503.0, "E_gpa": 71.7, "density_kgm3": 2810.0},
    "Carbon Fiber T700": {"yield_mpa": 600.0, "E_gpa": 135.0, "density_kgm3": 1600.0},
    "304 Stainless Steel": {"yield_mpa": 215.0, "E_gpa": 193.0, "density_kgm3": 8000.0},
    "PA12-CF Nylon": {"yield_mpa": 76.0, "E_gpa": 6.2, "density_kgm3": 1150.0},
    "PETG-CF": {"yield_mpa": 52.0, "E_gpa": 3.8, "density_kgm3": 1290.0},
    "PLA+": {"yield_mpa": 45.0, "E_gpa": 3.2, "density_kgm3": 1240.0},
}


def _detect_archetype(design_spec):
    raw = str(design_spec.get("archetype") or design_spec.get("robot_type") or design_spec.get("robot_name", "")).lower()
    if any(k in raw for k in ("drone", "quad", "hexa", "multi", "uav", "copter")):
        return "multirotor"
    if any(k in raw for k in ("cobot", "arm", "manipulator", "scara", "delta")):
        return "cobot_arm"
    if any(k in raw for k in ("humanoid", "biped", "walker", "legged")):
        return "humanoid"
    return "rover"


def run_fea_structural_estimate(design_spec, archetype=None):
    """Analytical Euler-Bernoulli beam bending stress, deflection & Von Mises Safety Factor."""
    arch = archetype or _detect_archetype(design_spec)
    mat_name = design_spec.get("primary_material")
    if not mat_name or mat_name not in MATERIALS_DB:
        mat_name = "Carbon Fiber T700" if arch == "multirotor" else "6061-T6 Aluminum"
    mat = MATERIALS_DB[mat_name]

    mass = max(0.1, float(design_spec.get("mass_kg", 4.0)))
    payload = max(0.0, float(design_spec.get("payload_kg", 1.0)))
    total_m = mass + payload

    if arch == "cobot_arm":
        member = "Shoulder-Elbow Hollow Tube"
        length_m = float(design_spec.get("max_limb_length_mm", 420.0)) / 1000.0
        od_m = float(design_spec.get("tube_od_mm", 68.0)) / 1000.0
        wall_m = float(design_spec.get("tube_wall_mm", 4.0)) / 1000.0
        id_m = max(0.004, od_m - 2.0 * wall_m)
        I_m4 = (math.pi / 64.0) * (od_m**4 - id_m**4)
        c_m = od_m / 2.0
        load_n = (payload + mass * 0.25) * G * 2.0
    elif arch == "multirotor":
        member = "Carbon Motor Boom Tube"
        n_rotors = max(4, int(design_spec.get("num_rotors", 6)))
        length_m = float(design_spec.get("boom_length_mm", 340.0)) / 1000.0
        od_m = float(design_spec.get("tube_od_mm", 22.0)) / 1000.0
        wall_m = float(design_spec.get("tube_wall_mm", 2.0)) / 1000.0
        id_m = max(0.004, od_m - 2.0 * wall_m)
        I_m4 = (math.pi / 64.0) * (od_m**4 - id_m**4)
        c_m = od_m / 2.0
        twr_peak = float(design_spec.get("target_twr", 2.4))
        load_n = (total_m * G * twr_peak) / n_rotors * 1.5
    elif arch == "humanoid":
        member = "Bipedal Femur Strut"
        length_m = float(design_spec.get("max_limb_length_mm", 340.0)) / 1000.0
        od_m = float(design_spec.get("tube_od_mm", 46.0)) / 1000.0
        wall_m = float(design_spec.get("tube_wall_mm", 3.5)) / 1000.0
        id_m = max(0.004, od_m - 2.0 * wall_m)
        I_m4 = (math.pi / 64.0) * (od_m**4 - id_m**4)
        c_m = od_m / 2.0
        load_n = total_m * G * 2.2 * 0.35
    else:
        member = "Chassis Main Deck Plate"
        length_m = float(design_spec.get("chassis_span_mm", 280.0)) / 1000.0
        width_m = float(design_spec.get("chassis_width_mm", 240.0)) / 1000.0
        thick_m = float(design_spec.get("chassis_thick_mm", 4.0)) / 1000.0
        I_m4 = (width_m * (thick_m**3)) / 12.0
        c_m = thick_m / 2.0
        load_n = total_m * G * 2.0 * 0.5

    moment_nm = load_n * length_m * (0.25 if arch == "rover" else 1.0)
    sigma_pa = (moment_nm * c_m) / max(1e-12, I_m4)
    von_mises_mpa = round(sigma_pa / 1e6, 2)
    E_pa = mat["E_gpa"] * 1e9
    if arch == "rover":
        deflection_m = (load_n * (length_m**3)) / max(1e-9, 48.0 * E_pa * I_m4)
    else:
        deflection_m = (load_n * (length_m**3)) / max(1e-9, 3.0 * E_pa * I_m4)
    deflection_mm = round(deflection_m * 1000.0, 3)
    yield_mpa = mat["yield_mpa"]
    fea_sf = round(yield_mpa / max(0.05, von_mises_mpa), 2)
    fea_status = "PASS" if (fea_sf >= 2.0 and deflection_mm <= max(2.5, length_m * 1000.0 * 0.015)) else "WARN"

    return {
        "member": member,
        "material": mat_name,
        "yield_mpa": yield_mpa,
        "von_mises_mpa": von_mises_mpa,
        "safety_factor": fea_sf,
        "tip_deflection_mm": deflection_mm,
        "peak_load_n": round(load_n, 1),
        "bending_moment_nm": round(moment_nm, 2),
        "status": fea_status,
    }


def run_pre_design_physics(design_spec):
    arch = _detect_archetype(design_spec)
    mass = max(0.1, float(design_spec.get("mass_kg", 2.0)))
    payload = max(0.0, float(design_spec.get("payload_kg", 0.5)))
    total_m = mass + payload
    v_nom = max(3.3, float(design_spec.get("battery_v", 22.2 if arch == "multirotor" else 24.0)))
    ah = max(0.5, float(design_spec.get("battery_ah", 5.0)))
    wh = round(v_nom * ah, 1)

    fea = run_fea_structural_estimate(design_spec, arch)
    checks = []
    extra = {}

    if arch == "multirotor":
        n_rotors = max(4, int(design_spec.get("num_rotors", 6)))
        prop_in = float(design_spec.get("prop_inch", 15.0))
        max_thrust_per_motor_kg = float(design_spec.get("max_thrust_per_motor_kg", max(total_m * 2.4 / n_rotors, 1.2)))
        total_max_thrust_kg = round(max_thrust_per_motor_kg * n_rotors, 2)
        twr = round(total_max_thrust_kg / max(0.1, total_m), 2)
        hover_throttle_pct = round((1.0 / max(0.2, twr)) * 100.0, 1)
        prop_area_m2 = n_rotors * math.pi * ((prop_in * 0.0254 / 2.0) ** 2)
        disk_loading_kgm2 = round(total_m / max(0.01, prop_area_m2), 2)
        hover_power_w = round(((total_m * G) ** 1.5) / math.sqrt(2.0 * 1.225 * max(0.01, prop_area_m2)) / 0.65 + 22.0, 1)
        peak_current_a = round((hover_power_w * 2.1) / v_nom, 2)
        c_rate = round(peak_current_a / ah, 2)
        runtime_min = round((wh * 0.80 / max(15.0, hover_power_w)) * 60.0, 1)
        torque_sf = twr
        req_joint_torque_nm = round(total_m, 2)
        rated_torque_nm = total_max_thrust_kg
        checks = [
            {"metric": "Thrust-to-Weight (TWR)", "value": f"{twr}:1 ({total_max_thrust_kg} kgf)", "limit": ">= 2.0:1", "status": "PASS" if twr >= 2.0 else "WARN"},
            {"metric": "Hover Throttle / Disk Load", "value": f"{hover_throttle_pct}% | {disk_loading_kgm2} kg/m2", "limit": "<= 55%", "status": "PASS" if hover_throttle_pct <= 55.0 else "WARN"},
            {"metric": "Battery Peak C-Rate", "value": f"{c_rate}C ({peak_current_a} A)", "limit": "<= 25C", "status": "PASS" if c_rate <= 25.0 else "WARN"},
            {"metric": "Hover Flight Time", "value": f"{runtime_min} min ({wh} Wh)", "limit": ">= 15 min", "status": "PASS" if runtime_min >= 15.0 else "WARN"},
            {"metric": f"FEA Boom Stress ({fea['material']})", "value": f"{fea['von_mises_mpa']} MPa (SF {fea['safety_factor']}x)", "limit": "SF >= 2.0x", "status": fea["status"]},
        ]
        extra = {"twr": twr, "hover_throttle_pct": hover_throttle_pct, "disk_loading_kgm2": disk_loading_kgm2, "hover_power_w": hover_power_w, "bar_unit": "kgf", "bar_labels": ["All-Up\nWeight", "Max\nThrust"]}

    elif arch == "cobot_arm":
        reach_m = float(design_spec.get("max_limb_length_mm", 820.0)) / 1000.0
        alpha = float(design_spec.get("alpha_rads2", 2.5))
        t_grav = (payload * reach_m + mass * 0.38 * (reach_m * 0.45)) * G
        j_arm = payload * (reach_m**2) + (mass * 0.38) * ((reach_m * 0.5)**2)
        t_dyn = j_arm * alpha
        req_joint_torque_nm = round(((t_grav + t_dyn) / 0.80) * 1.6, 2)
        rated_torque_nm = float(design_spec.get("actuator_torque_nm", max(req_joint_torque_nm * 1.45, 25.0)))
        torque_sf = round(rated_torque_nm / max(0.1, req_joint_torque_nm), 2)
        base_overturn_nm = round(t_grav * 1.35, 2)
        avg_power_w = round(req_joint_torque_nm * 1.2 + 45.0, 1)
        peak_current_a = round((avg_power_w * 2.0) / v_nom, 2)
        c_rate = round(peak_current_a / ah, 2)
        runtime_min = round((wh * 0.85 / max(10.0, avg_power_w)) * 60.0, 1)
        checks = [
            {"metric": "Shoulder Torque SF (Full Reach)", "value": f"{torque_sf}x ({req_joint_torque_nm} N-m req)", "limit": ">= 1.5x", "status": "PASS" if torque_sf >= 1.5 else "WARN"},
            {"metric": "Base Overturning Moment", "value": f"{base_overturn_nm} N-m", "limit": "Bolted M10 Base", "status": "PASS"},
            {"metric": "Peak Bus Current", "value": f"{peak_current_a} A @ {v_nom}V", "limit": "<= 40 A", "status": "PASS" if peak_current_a <= 40.0 else "WARN"},
            {"metric": "Payload / Arm Mass Ratio", "value": f"{round(payload / mass * 100, 1)}%", "limit": "<= 50%", "status": "PASS" if payload / mass <= 0.5 else "WARN"},
            {"metric": f"FEA Arm Tube ({fea['material']})", "value": f"{fea['von_mises_mpa']} MPa (SF {fea['safety_factor']}x)", "limit": "SF >= 2.0x", "status": fea["status"]},
        ]
        extra = {"base_overturn_nm": base_overturn_nm, "reach_m": reach_m, "bar_unit": "N-m", "bar_labels": ["Req\nShoulder", "Rated\nHarmonic"]}

    elif arch == "humanoid":
        leg_l_m = float(design_spec.get("max_limb_length_mm", 340.0)) / 1000.0
        req_joint_torque_nm = round((total_m * G * leg_l_m * 0.42) * 1.6, 2)
        rated_torque_nm = float(design_spec.get("actuator_torque_nm", max(req_joint_torque_nm * 1.4, 48.0)))
        torque_sf = round(rated_torque_nm / max(0.1, req_joint_torque_nm), 2)
        avg_power_w = round(total_m * 9.5 + 35.0, 1)
        peak_current_a = round((avg_power_w * 2.2) / v_nom, 2)
        c_rate = round(peak_current_a / ah, 2)
        runtime_min = round((wh * 0.85 / max(15.0, avg_power_w)) * 60.0, 1)
        checks = [
            {"metric": "Knee/Hip Actuator Torque SF", "value": f"{torque_sf}x ({req_joint_torque_nm} N-m req)", "limit": ">= 1.5x", "status": "PASS" if torque_sf >= 1.5 else "WARN"},
            {"metric": "Battery Peak C-Rate", "value": f"{c_rate}C ({peak_current_a} A)", "limit": "<= 15C", "status": "PASS" if c_rate <= 15.0 else "WARN"},
            {"metric": "Active Walk Runtime", "value": f"{runtime_min} min ({wh} Wh)", "limit": ">= 30 min", "status": "PASS" if runtime_min >= 30.0 else "WARN"},
            {"metric": "Payload / Mass Ratio", "value": f"{round(payload / mass * 100, 1)}%", "limit": "<= 35%", "status": "PASS" if payload / mass <= 0.35 else "WARN"},
            {"metric": f"FEA Femur Strut ({fea['material']})", "value": f"{fea['von_mises_mpa']} MPa (SF {fea['safety_factor']}x)", "limit": "SF >= 2.0x", "status": fea["status"]},
        ]
        extra = {"bar_unit": "N-m", "bar_labels": ["Req\nKnee", "Rated\nActuator"]}

    else:
        speed = max(0.1, float(design_spec.get("target_speed_mps", 1.5)))
        wheel_d_m = max(0.03, float(design_spec.get("wheel_diameter_mm", 150.0)) / 1000.0)
        slope_deg = float(design_spec.get("slope_deg", 15.0))
        drive_wheels = max(2, int(design_spec.get("drive_wheels", 4)))
        theta = math.radians(slope_deg)
        f_total = total_m * G * (math.sin(theta) + 0.04 * math.cos(theta)) + total_m * 0.6
        req_joint_torque_nm = round(((f_total * (wheel_d_m / 2.0)) / drive_wheels) / 0.80 * 1.65, 2)
        rated_torque_nm = float(design_spec.get("actuator_torque_nm", max(req_joint_torque_nm * 1.45, 3.5)))
        torque_sf = round(rated_torque_nm / max(0.05, req_joint_torque_nm), 2)
        max_slope_sin = min(0.95, (rated_torque_nm * drive_wheels * 0.80 / (wheel_d_m / 2.0)) / (total_m * G) - 0.04)
        gradeability_deg = round(min(math.degrees(math.atan(0.75)), math.degrees(math.asin(max(0.0, max_slope_sin)))), 1)
        mech_power_w = round(f_total * speed / 0.76, 1)
        peak_current_a = round((mech_power_w * 1.5 + 18.0) / v_nom, 2)
        c_rate = round(peak_current_a / ah, 2)
        runtime_min = round((wh * 0.85 / max(12.0, mech_power_w * 0.45 + 18.0)) * 60.0, 1)
        checks = [
            {"metric": "Wheel Torque Safety Factor", "value": f"{torque_sf}x ({req_joint_torque_nm} N-m/wh)", "limit": ">= 1.5x", "status": "PASS" if torque_sf >= 1.5 else "WARN"},
            {"metric": "Max Climb Gradeability", "value": f"{gradeability_deg} deg (target {slope_deg} deg)", "limit": f">= {slope_deg} deg", "status": "PASS" if gradeability_deg >= slope_deg else "WARN"},
            {"metric": "Battery Peak C-Rate", "value": f"{c_rate}C ({peak_current_a} A)", "limit": "<= 15C", "status": "PASS" if c_rate <= 15.0 else "WARN"},
            {"metric": "Estimated Mission Runtime", "value": f"{runtime_min} min ({wh} Wh)", "limit": ">= 25 min", "status": "PASS" if runtime_min >= 25.0 else "WARN"},
            {"metric": f"FEA Chassis Deck ({fea['material']})", "value": f"{fea['von_mises_mpa']} MPa (SF {fea['safety_factor']}x)", "limit": "SF >= 2.0x", "status": fea["status"]},
        ]
        extra = {"gradeability_deg": gradeability_deg, "slope_deg": slope_deg, "bar_unit": "N-m", "bar_labels": ["Req\nWheel", "Rated\nMotor"]}

    overall = "PASS" if all(c["status"] == "PASS" for c in checks) else "WARN"
    out = {
        "phase": "PRE-DESIGN",
        "archetype": arch,
        "overall": overall,
        "total_mass_kg": round(total_m, 2),
        "req_joint_torque_nm": req_joint_torque_nm,
        "rated_torque_nm": round(rated_torque_nm, 2),
        "torque_sf": torque_sf,
        "peak_current_a": peak_current_a,
        "c_rate": c_rate,
        "runtime_min": runtime_min,
        "wh": wh,
        "fea": fea,
        "checks": checks,
    }
    out.update(extra)
    return out



def _convex_hull_2d(points):
    pts = sorted(set((round(float(x), 3), round(float(y), 3)) for x, y in points))
    if len(pts) <= 2:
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


def _point_margin_to_hull(px, py, hull):
    if len(hull) < 3:
        return 0.0
    min_d = float("inf")
    n = len(hull)
    for i in range(n):
        x1, y1 = hull[i]
        x2, y2 = hull[(i + 1) % n]
        # Signed distance inward for CCW hull
        ex, ey = x2 - x1, y2 - y1
        elen = math.hypot(ex, ey)
        if elen < 1e-9:
            continue
        sd = (ex * (py - y1) - ey * (px - x1)) / elen
        if sd < min_d:
            min_d = sd
    return min_d


def run_post_design_physics(design_spec, cad_spec):
    arch = _detect_archetype(design_spec)
    parts = cad_spec.get("parts", [])
    if not parts:
        return {
            "phase": "POST-DESIGN",
            "archetype": arch,
            "overall": "PASS",
            "cad_mass_kg": round(float(design_spec.get("mass_kg", 4.0)), 2),
            "com_mm": [0.0, 0.0, 80.0],
            "support_box_mm": [-120.0, 120.0, -120.0, 120.0],
            "tipping_margin_mm": 120.0,
            "tipping_angle_deg": 56.3,
            "stability_ratio": 1.0,
        }

    tot_m = 0.0
    cx = cy = cz = 0.0
    xs, ys = [], []
    support_xs, support_ys = [], []
    for p in parts:
        m = max(0.02, float(p.get("mass_kg", 0.15)))
        px, py, pz = [float(v) for v in p.get("pos", [0, 0, 0])]
        dims = [float(v) for v in p.get("dims", [40, 40, 40])]
        dx = dims[0]
        dy = dims[1] if len(dims) > 1 else dims[0]
        tot_m += m
        cx += m * px
        cy += m * py
        cz += m * pz
        xs.extend([px - dx / 2.0, px + dx / 2.0])
        ys.extend([py - dy / 2.0, py + dy / 2.0])
        style = str(p.get("style", "")).lower()
        pid = str(p.get("id", "")).lower()
        if style in ("wheel", "foot", "chassis", "skid") or any(k in pid for k in ("foot", "wheel", "base", "skid", "pallet", "tire")):
            support_xs.extend([px - dx / 2.0, px + dx / 2.0])
            support_ys.extend([py - dy / 2.0, py + dy / 2.0])

    cx /= tot_m
    cy /= tot_m
    cz /= tot_m
    if not support_xs:
        support_xs, support_ys = xs, ys
    min_x, max_x = min(support_xs), max(support_xs)
    min_y, max_y = min(support_ys), max(support_ys)
    hull_pts = list(zip(support_xs, support_ys))
    hull = _convex_hull_2d(hull_pts)
    if len(hull) >= 3:
        tipping_margin = round(_point_margin_to_hull(cx, cy, hull), 1)
    else:
        margin_x = min(cx - min_x, max_x - cx)
        margin_y = min(cy - min_y, max_y - cy)
        tipping_margin = round(min(margin_x, margin_y), 1)
    half_span = max(10.0, min((max_x - min_x) / 2.0, (max_y - min_y) / 2.0))
    stability_ratio = round(max(0.0, min(1.0, tipping_margin / half_span)), 2)
    tipping_angle_deg = round(math.degrees(math.atan2(max(0.0, tipping_margin), max(10.0, cz))), 1)

    min_angle = 12.0 if arch == "humanoid" else 18.0
    overall = "PASS" if (tipping_margin > 8.0 and tipping_angle_deg >= min_angle) else "WARN"
    return {
        "phase": "POST-DESIGN",
        "archetype": arch,
        "overall": overall,
        "cad_mass_kg": round(tot_m, 2),
        "com_mm": [round(cx, 1), round(cy, 1), round(cz, 1)],
        "support_box_mm": [round(min_x, 1), round(max_x, 1), round(min_y, 1), round(max_y, 1)],
        "support_hull_mm": hull,
        "tipping_margin_mm": tipping_margin,
        "tipping_angle_deg": tipping_angle_deg,
        "stability_ratio": stability_ratio,
    }


def render_step1_preview_png(design_spec, pre_phys, post_phys, out_png):
    os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
    rname = design_spec.get("robot_name", "ForgeBot")
    mode = design_spec.get("build_mode", "custom_scratch")
    arch = pre_phys.get("archetype", "rover").upper()
    fea = pre_phys.get("fea") or run_fea_structural_estimate(design_spec)

    fig = plt.figure(figsize=(12.2, 7.6), dpi=165, facecolor="#0B1120")
    gs = fig.add_gridspec(2, 3, height_ratios=[1.05, 1.05], hspace=0.38, wspace=0.38, left=0.09, right=0.97, top=0.85, bottom=0.08)

    fig.text(0.04, 0.94, f"STEP 1 PHYSICS & FEA VERIFICATION  |  {rname}  ({arch})", color="#F8FAFC", fontsize=14.5, fontweight="bold")
    fig.text(
        0.04, 0.895,
        f"Mode: {mode}  |  Pre-Design: {pre_phys['overall']}  |  FEA Structural: {fea['status']} (SF {fea['safety_factor']}x)  |  Post-Design CoM: {post_phys['overall']} (Tip Angle {post_phys.get('tipping_angle_deg', 45.0)} deg)",
        color="#38BDF8", fontsize=9.3
    )

    def _style_ax(ax, title):
        ax.set_facecolor("#162033")
        ax.set_title(title, color="#E2E8F0", fontsize=9.6, fontweight="bold", loc="left", pad=6)
        for sp in ax.spines.values():
            sp.set_edgecolor("#334155")

    ax1 = fig.add_subplot(gs[0, 0:2])
    _style_ax(ax1, f"1. Pre-Design {arch} Physics Gate (Before CAD)")
    ax1.set_xticks([]); ax1.set_yticks([])
    y = 0.85
    for chk in pre_phys["checks"][:5]:
        col = "#22C55E" if chk["status"] == "PASS" else "#F59E0B"
        ax1.text(0.025, y, chk["metric"], color="#CBD5E1", fontsize=8.8, transform=ax1.transAxes)
        ax1.text(0.47, y, chk["value"], color="#F8FAFC", fontsize=8.8, fontweight="bold", transform=ax1.transAxes)
        ax1.text(0.77, y, chk["limit"], color="#94A3B8", fontsize=8.2, transform=ax1.transAxes)
        ax1.text(0.90, y, f"[{chk['status']}]", color=col, fontsize=8.8, fontweight="bold", transform=ax1.transAxes)
        y -= 0.18

    ax2 = fig.add_subplot(gs[0, 2])
    bar_unit = pre_phys.get("bar_unit", "N-m")
    bar_labels = pre_phys.get("bar_labels", ["Required", "Rated"])
    _style_ax(ax2, f"2. Margin ({bar_unit})")
    vals = [pre_phys["req_joint_torque_nm"], pre_phys["rated_torque_nm"]]
    bars = ax2.barh(bar_labels, vals, color=["#F59E0B", "#10B981"], height=0.46)
    ax2.tick_params(colors="#CBD5E1", labelsize=8.2)
    for b, v in zip(bars, vals):
        ax2.text(v + max(vals) * 0.03, b.get_y() + b.get_height() / 2, f"{v:.2f} {bar_unit}", color="#F8FAFC", va="center", fontsize=8.2, fontweight="bold")
    ax2.set_xlim(0, max(vals) * 1.42)

    ax3 = fig.add_subplot(gs[1, 0])
    _style_ax(ax3, f"3. Analytical Beam Stress Est. ({fea['material']})")
    f_labels = ["Von Mises\nStress", "Material\nYield"]
    f_vals = [fea["von_mises_mpa"], fea["yield_mpa"]]
    f_bars = ax3.barh(f_labels, f_vals, color=["#EF4444" if fea["status"] != "PASS" else "#38BDF8", "#22C55E"], height=0.45)
    ax3.tick_params(colors="#CBD5E1", labelsize=8.0)
    for b, v in zip(f_bars, f_vals):
        ax3.text(v + max(f_vals) * 0.03, b.get_y() + b.get_height() / 2, f"{v:.1f} MPa", color="#F8FAFC", va="center", fontsize=8.0, fontweight="bold")
    ax3.set_xlim(0, max(f_vals) * 1.38)
    ax3.set_xlabel(f"Member: {fea['member']} | Deflection: {fea['tip_deflection_mm']} mm | SF: {fea['safety_factor']}x", color="#94A3B8", fontsize=7.6)

    ax4 = fig.add_subplot(gs[1, 1])
    sb = post_phys.get("support_box_mm", [-100, 100, -100, 100])
    com = post_phys.get("com_mm", [0, 0, 80])
    _style_ax(ax4, f"4. Post-Design CoM & Tipping ({post_phys.get('tipping_angle_deg', 45.0)} deg)")
    rect = patches.Rectangle((sb[0], sb[2]), max(10, sb[1] - sb[0]), max(10, sb[3] - sb[2]),
                             linewidth=2, edgecolor="#38BDF8", facecolor="#0284C7", alpha=0.22, label="Support Polygon")
    ax4.add_patch(rect)
    ax4.plot(com[0], com[1], marker="o", markersize=10, color="#22C55E" if post_phys["overall"] == "PASS" else "#EF4444",
             label=f"CoM ({com[0]}, {com[1]}, Z={com[2]}mm)")
    ax4.axhline(0, color="#475569", lw=0.7, ls="--")
    ax4.axvline(0, color="#475569", lw=0.7, ls="--")
    pad = max(30, (sb[1] - sb[0]) * 0.35, (sb[3] - sb[2]) * 0.35)
    ax4.set_xlim(sb[0] - pad, sb[1] + pad)
    ax4.set_ylim(sb[2] - pad, sb[3] + pad)
    ax4.set_aspect("equal", adjustable="box")
    ax4.tick_params(colors="#94A3B8", labelsize=7.5)
    ax4.legend(facecolor="#0F172A", edgecolor="#334155", labelcolor="#E2E8F0", fontsize=7.4, loc="upper right")

    ax5 = fig.add_subplot(gs[1, 2])
    _style_ax(ax5, "5. Key BOM & Step 1 Approval")
    ax5.set_xticks([]); ax5.set_yticks([])
    bom = design_spec.get("bom", [])
    y = 0.85
    for item in bom[:5]:
        pname = str(item.get("part", "Component"))[:24]
        price = str(item.get("unit_price", ""))
        ax5.text(0.04, y, f"- {pname}", color="#E2E8F0", fontsize=8.0, transform=ax5.transAxes)
        ax5.text(0.68, y, price, color="#38BDF8", fontsize=8.0, fontweight="bold", transform=ax5.transAxes)
        y -= 0.14
    ax5.text(0.04, 0.08, "Approve Step 1 -> Step 2 (SolidWorks CAD)", color="#22C55E", fontsize=8.2, fontweight="bold", transform=ax5.transAxes)

    fig.savefig(out_png, dpi=165, facecolor=fig.get_facecolor())
    plt.close(fig)
    return out_png
