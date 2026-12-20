"""Stage 4.4: Hardware E-Stop ISR, 300 ms Watchdog & Brownout Guard."""

def render_safety_block(fw_spec):
    wd_ms = int(fw_spec.get("watchdog_ms", 300))
    v_min = float(fw_spec.get("undervoltage_v", 10.2))
    return f"""// --- Stage 4.4: Safety E-Stop ISR & {wd_ms} ms Host Watchdog ---
volatile bool g_estop_tripped = false;
uint32_t g_last_host_rx_ms = 0;
constexpr uint32_t WATCHDOG_TIMEOUT_MS = {wd_ms};
constexpr float UNDERVOLTAGE_CUTOFF_V = {v_min:.2f}f;

void IRAM_ATTR isr_estop_handler() {{
  g_estop_tripped = true;
}}

void actuators_safe_stop() {{
  analogWrite(PIN_PWM_L, 0);
  analogWrite(PIN_PWM_R, 0);
  pid_left.reset();
  pid_right.reset();
}}

bool safety_check_ok(float bus_v) {{
  if (g_estop_tripped || digitalRead(PIN_ESTOP) == LOW) {{
    actuators_safe_stop();
    return false;
  }}
  if ((millis() - g_last_host_rx_ms) > WATCHDOG_TIMEOUT_MS) {{
    actuators_safe_stop();
    return false;
  }}
  if (bus_v > 1.0f && bus_v < UNDERVOLTAGE_CUTOFF_V) {{
    actuators_safe_stop();
    return false;
  }}
  return true;
}}
"""
