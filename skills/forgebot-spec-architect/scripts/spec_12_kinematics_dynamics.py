#!/usr/bin/env python3
"""Stage 1.2: Actuator Torque, RPM, Gear Ratio & Kinematics Sizing Engine."""
import math

def compute_actuator_sizing(mass_kg, radius_m=0.05, accel_mps2=0.8, incline_deg=10.0, safety=1.8, n_motors=2):
    g = 9.81
    f_total = mass_kg * (g * math.sin(math.radians(incline_deg)) + accel_mps2 + 0.05 * g)
    torque_per_motor = (f_total * radius_m / max(1, n_motors)) * safety
    return {
        "total_force_N": round(f_total, 2),
        "rated_torque_Nm": round(torque_per_motor, 3),
        "stall_torque_target_Nm": round(torque_per_motor * 2.5, 3),
    }
