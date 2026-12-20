"""Stage 4.3: 100 Hz Closed-Loop PID & Ramp Controller."""

def render_pid_block(fw_spec):
    kp = float(fw_spec.get("pid_kp", 1.8))
    ki = float(fw_spec.get("pid_ki", 0.35))
    kd = float(fw_spec.get("pid_kd", 0.05))
    hz = int(fw_spec.get("control_hz", 100))
    return f"""// --- Stage 4.3: {hz} Hz Closed-Loop PID Controller ---
struct PidAxis {{
  float kp = {kp:.3f}f, ki = {ki:.3f}f, kd = {kd:.3f}f;
  float integral = 0.0f, prev_err = 0.0f, out_limit = 255.0f;
  float step(float target, float measured, float dt) {{
    float err = target - measured;
    integral = constrain(integral + err * dt, -100.0f, 100.0f);
    float deriv = (err - prev_err) / max(dt, 1e-4f);
    prev_err = err;
    return constrain(kp * err + ki * integral + kd * deriv, -out_limit, out_limit);
  }}
  void reset() {{ integral = 0.0f; prev_err = 0.0f; }}
}};
PidAxis pid_left, pid_right;
constexpr uint32_t CONTROL_PERIOD_MS = {max(1, int(1000 // max(1, hz)))};
"""
