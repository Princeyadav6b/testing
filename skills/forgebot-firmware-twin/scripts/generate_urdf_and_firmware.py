#!/usr/bin/env python3
"""
ForgeBot-OS v8.0 Stage 4 Orchestrator (Sub-stages 4.1 -> 4.9).
Generates pin-synced C++ firmware, PlatformIO config, SI-meter ROS 2 URDF with Gazebo plugins,
and ROS 2 host bring-up bridge.
"""
import argparse, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from fw_41_pinmap_sync import extract_pinmap, render_pin_defines
from fw_42_hal_driver_synth import render_hal_init
from fw_43_pid_control_loop import render_pid_block
from fw_44_safety_estop_watchdog import render_safety_block
from fw_45_telemetry_protocol import render_telemetry_block
from fw_46_platformio_config import build_platformio_ini
from fw_47_urdf_inertia_builder import calc_inertia, build_urdf_links
from fw_48_gazebo_sensor_plugins import build_gazebo_plugins_xml
from fw_49_ros2_bringup_gen import build_ros2_bringup


def build_urdf(robot_spec):
    _, lines = build_urdf_links(robot_spec)
    lines.append(build_gazebo_plugins_xml(robot_spec))
    lines.append("</robot>")
    return "\n".join(lines)


def build_firmware_cpp(fw_spec, circuit_spec):
    pin_ctx = extract_pinmap(fw_spec, circuit_spec)
    parts = [
        "// ForgeBot-OS v8.0 Stage 4 Auto-Synthesized Firmware (Sub-stages 4.1 -> 4.5)",
        "#include <Arduino.h>",
        "#include <Wire.h>",
        "",
        render_pin_defines(pin_ctx),
        "",
        render_pid_block(fw_spec),
        render_safety_block(fw_spec),
        render_telemetry_block(),
        render_hal_init(pin_ctx),
        """void setup() {
  hal_init_peripherals();
  attachInterrupt(digitalPinToInterrupt(PIN_ESTOP), isr_estop_handler, FALLING);
  g_last_host_rx_ms = millis();
}

void loop() {
  static uint32_t last_ctrl = 0;
  uint32_t now = millis();
  if (Serial.available()) {
    String line = Serial.readStringUntil('\n');
    if (line.length() > 0) g_last_host_rx_ms = now;
  }
  if (now - last_ctrl >= CONTROL_PERIOD_MS) {
    float dt = (now - last_ctrl) / 1000.0f;
    last_ctrl = now;
    float bus_v = 12.0f, bus_a = 0.8f;
    bool ok = safety_check_ok(bus_v);
    float out_l = ok ? pid_left.step(0.0f, 0.0f, dt) : 0.0f;
    float out_r = ok ? pid_right.step(0.0f, 0.0f, dt) : 0.0f;
    emit_telemetry(bus_v, bus_a, out_l, out_r, ok);
  }
}
""",
    ]
    return "\n".join(parts)


def export_stage4_all(cad_spec, circuit_spec, fw_spec, design_spec, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    p_cpp = os.path.join(out_dir, "04_Firmware_Main.cpp")
    p_urdf = os.path.join(out_dir, "04_Digital_Twin.urdf")
    p_py = os.path.join(out_dir, "04_ROS2_Bringup.py")
    p_ini = os.path.join(out_dir, "04_platformio.ini")
    with open(p_cpp, "w", encoding="utf-8") as f:
        f.write(build_firmware_cpp(fw_spec, circuit_spec))
    urdf_xml = fw_spec.get("urdf_xml") if len(str(fw_spec.get("urdf_xml", ""))) > 40 else build_urdf(cad_spec)
    with open(p_urdf, "w", encoding="utf-8") as f:
        f.write(urdf_xml)
    with open(p_py, "w", encoding="utf-8") as f:
        f.write(build_ros2_bringup(fw_spec, design_spec))
    with open(p_ini, "w", encoding="utf-8") as f:
        f.write(build_platformio_ini(fw_spec))
    return {"cpp": p_cpp, "urdf": p_urdf, "bringup": p_py, "platformio": p_ini}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cad", required=True, help="Path to ROBOT_SPEC json")
    ap.add_argument("--out", required=True, help="Output .urdf path")
    args = ap.parse_args()
    with open(args.cad, "r", encoding="utf-8") as f:
        cad = json.load(f)
    urdf = build_urdf(cad)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(urdf)
    print(f"Generated URDF ({len(urdf)} bytes) -> {args.out}")


if __name__ == "__main__":
    main()
