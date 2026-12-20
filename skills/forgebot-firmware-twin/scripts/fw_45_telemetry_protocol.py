"""Stage 4.5: Framed Serial Telemetry & INA226 Diagnostics."""

def render_telemetry_block():
    return """// --- Stage 4.5: Telemetry Packetizer (JSON / Host Bridge) ---
void emit_telemetry(float bus_v, float bus_a, float cmd_l, float cmd_r, bool safe_ok) {
  Serial.printf("{\"t\":%lu,\"v\":%.2f,\"a\":%.2f,\"l\":%.1f,\"r\":%.1f,\"ok\":%d,\"estop\":%d}\n",
                (unsigned long)millis(), bus_v, bus_a, cmd_l, cmd_r, safe_ok ? 1 : 0, g_estop_tripped ? 1 : 0);
}
"""
