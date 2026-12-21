#!/usr/bin/env python3
"""Deterministic robotics sizing calculator (v9.7) for wheeled bases, arm joints, drones, FEA beams, and batteries."""

import argparse
import json
import math
import sys

G = 9.81


def calc_wheel(args):
    r_m = (args.wheel_dia_mm / 1000.0) / 2.0
    theta_rad = math.radians(args.slope_deg)

    f_slope = args.mass_kg * G * math.sin(theta_rad)
    f_roll = args.c_rr * args.mass_kg * G * math.cos(theta_rad)
    f_accel = args.mass_kg * args.accel_ms2
    f_total = f_slope + f_roll + f_accel

    t_wheel_raw = (f_total * r_m) / args.drive_wheels
    t_wheel_req = (t_wheel_raw / args.efficiency) * args.safety_factor

    rpm_wheel = (args.speed_ms / (2.0 * math.pi * r_m)) * 60.0
    omega = (rpm_wheel * 2.0 * math.pi) / 60.0
    p_mech_per_wheel = t_wheel_req * omega
    p_mech_total = p_mech_per_wheel * args.drive_wheels

    clean_inputs = {k: v for k, v in vars(args).items() if k not in ("func", "cmd")}
    result = {
        "mode": "wheeled_mobile_robot",
        "inputs": clean_inputs,
        "forces_N": {
            "incline": round(f_slope, 3),
            "rolling_resistance": round(f_roll, 3),
            "acceleration": round(f_accel, 3),
            "total_tractive": round(f_total, 3),
        },
        "per_drive_wheel": {
            "raw_torque_Nm": round(t_wheel_raw, 4),
            "required_rated_torque_Nm": round(t_wheel_req, 4),
            "required_rated_torque_kgcm": round(t_wheel_req * 10.1972, 2),
            "required_rpm": round(rpm_wheel, 1),
            "mechanical_power_W": round(p_mech_per_wheel, 2),
        },
        "total_mechanical_power_W": round(p_mech_total, 2),
    }
    print(json.dumps(result, indent=2))


def calc_arm(args):
    links = json.loads(args.links_json)
    t_grav = 0.0
    j_total = 0.0

    for item in links:
        m = float(item["mass_kg"])
        d = float(item["com_dist_m"])
        length = float(item.get("length_m", 0.0))
        t_grav += m * G * d
        if length > 0:
            j_com = (1.0 / 12.0) * m * (length ** 2)
            j_total += j_com + m * (d ** 2)
        else:
            j_total += m * (d ** 2)

    if args.payload_kg > 0 and args.payload_dist_m > 0:
        t_grav += args.payload_kg * G * args.payload_dist_m
        j_total += args.payload_kg * (args.payload_dist_m ** 2)

    t_dyn = j_total * args.alpha_rads2
    t_raw = t_grav + t_dyn
    t_req = (t_raw / args.efficiency) * args.safety_factor
    p_mech = t_req * args.omega_rads

    result = {
        "mode": "arm_joint_worst_case_horizontal",
        "gravity_torque_Nm": round(t_grav, 4),
        "dynamic_torque_Nm": round(t_dyn, 4),
        "total_inertia_kgm2": round(j_total, 5),
        "raw_torque_Nm": round(t_raw, 4),
        "required_rated_torque_Nm": round(t_req, 4),
        "required_rated_torque_kgcm": round(t_req * 10.1972, 2),
        "mechanical_power_W": round(p_mech, 2),
    }
    print(json.dumps(result, indent=2))


def calc_drone(args):
    total_max_thrust_kg = args.num_rotors * args.max_thrust_per_motor_kg
    twr = total_max_thrust_kg / max(0.05, args.auw_kg)
    hover_throttle_pct = (1.0 / max(0.1, twr)) * 100.0
    prop_area_m2 = args.num_rotors * math.pi * ((args.prop_inch * 0.0254 / 2.0) ** 2)
    disk_loading = args.auw_kg / max(0.005, prop_area_m2)
    hover_power_w = (((args.auw_kg * G) ** 1.5) / math.sqrt(2.0 * 1.225 * prop_area_m2)) / args.prop_eff + args.avionics_w
    hover_min = ((args.battery_v * args.battery_ah * 0.80) / max(5.0, hover_power_w)) * 60.0
    result = {
        "mode": "multirotor_drone",
        "auw_kg": args.auw_kg,
        "total_max_thrust_kgf": round(total_max_thrust_kg, 2),
        "thrust_to_weight_ratio": round(twr, 2),
        "hover_throttle_pct": round(hover_throttle_pct, 1),
        "disk_loading_kg_per_m2": round(disk_loading, 2),
        "estimated_hover_power_W": round(hover_power_w, 1),
        "estimated_hover_flight_min": round(hover_min, 1),
        "status": "PASS" if twr >= 2.0 else "WARN",
    }
    print(json.dumps(result, indent=2))


def calc_fea(args):
    l_m = args.length_mm / 1000.0
    od_m = args.od_mm / 1000.0
    id_m = max(0.0, (args.od_mm - 2.0 * args.wall_mm) / 1000.0)
    I_m4 = (math.pi / 64.0) * (od_m**4 - id_m**4)
    c_m = od_m / 2.0
    moment_nm = args.load_n * l_m
    sigma_mpa = (moment_nm * c_m / max(1e-12, I_m4)) / 1e6
    defl_mm = (args.load_n * (l_m**3) / max(1e-9, 3.0 * (args.E_gpa * 1e9) * I_m4)) * 1000.0
    sf = args.yield_mpa / max(0.05, sigma_mpa)
    result = {
        "mode": "fea_cantilever_tube",
        "bending_moment_Nm": round(moment_nm, 2),
        "von_mises_stress_MPa": round(sigma_mpa, 2),
        "yield_strength_MPa": args.yield_mpa,
        "safety_factor": round(sf, 2),
        "tip_deflection_mm": round(defl_mm, 3),
        "status": "PASS" if sf >= 2.0 else "WARN",
    }
    print(json.dumps(result, indent=2))


def calc_battery(args):
    e_load_wh = (args.avg_power_w * args.runtime_h) + (args.idle_power_w * args.idle_h)
    e_gross_wh = e_load_wh / args.conv_eff
    e_pack_wh = (e_gross_wh / args.dod) * args.margin
    cap_ah = e_pack_wh / args.voltage_v

    i_cont = args.avg_power_w / args.voltage_v
    i_peak = args.peak_power_w / args.voltage_v
    min_c_cont = i_cont / cap_ah if cap_ah > 0 else 0.0
    min_c_peak = i_peak / cap_ah if cap_ah > 0 else 0.0
    recommended_fuse_a = math.ceil(i_cont * 1.35)

    result = {
        "mode": "battery_sizing",
        "load_energy_Wh": round(e_load_wh, 2),
        "gross_energy_with_losses_Wh": round(e_gross_wh, 2),
        "recommended_pack_Wh": round(e_pack_wh, 2),
        "recommended_capacity_Ah": round(cap_ah, 2),
        "recommended_capacity_mAh": int(round(cap_ah * 1000)),
        "continuous_current_A": round(i_cont, 2),
        "peak_current_A": round(i_peak, 2),
        "min_continuous_C_rate": round(min_c_cont, 2),
        "min_peak_C_rate": round(min_c_peak, 2),
        "recommended_main_fuse_A": recommended_fuse_a,
    }
    print(json.dumps(result, indent=2))


def main():
    parser = argparse.ArgumentParser(description="Robot engineering sizing calculator (v9.7).")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_w = sub.add_parser("wheel", help="Size wheeled/tracked robot drive motors.")
    p_w.add_argument("--mass-kg", type=float, required=True)
    p_w.add_argument("--wheel-dia-mm", type=float, required=True)
    p_w.add_argument("--speed-ms", type=float, required=True)
    p_w.add_argument("--accel-ms2", type=float, default=0.5)
    p_w.add_argument("--slope-deg", type=float, default=10.0)
    p_w.add_argument("--c-rr", type=float, default=0.03)
    p_w.add_argument("--drive-wheels", type=int, default=2)
    p_w.add_argument("--efficiency", type=float, default=0.80)
    p_w.add_argument("--safety-factor", type=float, default=1.75)
    p_w.set_defaults(func=calc_wheel)

    p_a = sub.add_parser("arm", help="Size robotic arm/leg joint torque.")
    p_a.add_argument("--links-json", type=str, required=True, help="JSON list of {name, mass_kg, com_dist_m, length_m}")
    p_a.add_argument("--payload-kg", type=float, default=0.0)
    p_a.add_argument("--payload-dist-m", type=float, default=0.0)
    p_a.add_argument("--alpha-rads2", type=float, default=2.0)
    p_a.add_argument("--omega-rads", type=float, default=1.5)
    p_a.add_argument("--efficiency", type=float, default=0.80)
    p_a.add_argument("--safety-factor", type=float, default=1.75)
    p_a.set_defaults(func=calc_arm)

    p_d = sub.add_parser("drone", help="Size multirotor TWR, hover throttle, disk loading & flight time.")
    p_d.add_argument("--auw-kg", type=float, required=True)
    p_d.add_argument("--num-rotors", type=int, default=6)
    p_d.add_argument("--prop-inch", type=float, default=15.0)
    p_d.add_argument("--max-thrust-per-motor-kg", type=float, required=True)
    p_d.add_argument("--battery-v", type=float, default=22.2)
    p_d.add_argument("--battery-ah", type=float, default=10.0)
    p_d.add_argument("--prop-eff", type=float, default=0.65)
    p_d.add_argument("--avionics-w", type=float, default=22.0)
    p_d.set_defaults(func=calc_drone)

    p_f = sub.add_parser("fea", help="Analytical FEA cantilever tube bending stress, deflection & SF.")
    p_f.add_argument("--length-mm", type=float, required=True)
    p_f.add_argument("--od-mm", type=float, required=True)
    p_f.add_argument("--wall-mm", type=float, required=True)
    p_f.add_argument("--load-n", type=float, required=True)
    p_f.add_argument("--yield-mpa", type=float, default=276.0)
    p_f.add_argument("--E-gpa", type=float, default=68.9)
    p_f.set_defaults(func=calc_fea)

    p_b = sub.add_parser("battery", help="Size robot battery pack (Wh, Ah, C-rate, fuse).")
    p_b.add_argument("--avg-power-w", type=float, required=True)
    p_b.add_argument("--peak-power-w", type=float, required=True)
    p_b.add_argument("--runtime-h", type=float, required=True)
    p_b.add_argument("--idle-power-w", type=float, default=0.0)
    p_b.add_argument("--idle-h", type=float, default=0.0)
    p_b.add_argument("--voltage-v", type=float, required=True)
    p_b.add_argument("--conv-eff", type=float, default=0.88)
    p_b.add_argument("--dod", type=float, default=0.80)
    p_b.add_argument("--margin", type=float, default=1.20)
    p_b.set_defaults(func=calc_battery)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    sys.exit(main())
