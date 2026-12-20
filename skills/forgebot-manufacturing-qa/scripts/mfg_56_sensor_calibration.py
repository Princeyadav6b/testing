"""Stage 5.6: Sensor, IMU, Encoder & PID Calibration Procedure."""

def build_calibration_plan():
    return [
        "IMU 6-Axis Bias Calibration: Place robot on level surface for 5 s; record gyro zero-rate offsets (< 0.02 rad/s drift).",
        "INA226 Current Shunt Trim: Compare reported current against series multimeter at 1.00 A load; adjust shunt calibration constant.",
        "Encoder / Actuator Direction Check: Command +10% forward PWM; verify positive encoder delta on both left and right channels.",
        "PID Step-Response Tuning: Start with Ki=0, Kd=0; increase Kp until slight oscillation, then add Kd (damping) and small Ki.",
    ]
