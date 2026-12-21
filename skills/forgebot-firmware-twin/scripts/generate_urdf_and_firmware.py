#!/usr/bin/env python3
"""
ForgeBot-OS v10.0.0 Stage 4 Orchestrator (Sub-stages 4.1 -> 4.9).
Generates pin-synced C++ firmware with real actuator safe-cutoff and serial command RX
watchdog re-arm, PlatformIO config, SI-meter ROS 2 URDF with Gazebo plugins, and ROS 2 bring-up bridge.
"""
import argparse
import json
import os
import sys

__version__ = "10.0.0"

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
        f"// ForgeBot-OS v{__version__} Stage 4 Auto-Synthesized Firmware (Sub-stages 4.1 -> 4.5)",
        "// SAFETY DISCLAIMER: Starter control firmware. Bench-test on a current-limited PSU with wheels",
        "// elevated and verify hardware E-Stop relay wiring before operating any physical robot.",
        "#include <Arduino.h>",
        "#include <Wire.h>",
        "",
        render_pin_defines(pin_ctx),
        "#ifndef PIN_MOTOR_EN",
        "#define PIN_MOTOR_EN 12  // Active-HIGH motor driver enable / nSLEEP",
        "#endif",
        "#ifndef PIN_PWM_LEFT",
        "#define PIN_PWM_LEFT 13",
        "#endif",
        "#ifndef PIN_PWM_RIGHT",
        "#define PIN_PWM_RIGHT 14",
        "#endif",
        "",
        render_pid_block(fw_spec),
        render_safety_block(fw_spec),
        render_telemetry_block(),
        render_hal_init(pin_ctx),
        """static float g_target_left = 0.0f;
static float g_target_right = 0.0f;
static bool g_safe_latched = false;

void cut_all_actuators_safe() {
  digitalWrite(PIN_MOTOR_EN, LOW);
  analogWrite(PIN_PWM_LEFT, 0);
  analogWrite(PIN_PWM_RIGHT, 0);
  g_target_left = 0.0f;
  g_target_right = 0.0f;
  if (!g_safe_latched) {
    g_safe_latched = true;
    Serial.println("[SAFE] Actuators disabled (E-Stop or 300ms watchdog timeout)");
  }
}

void apply_motor_pwm(float out_l, float out_r) {
  g_safe_latched = false;
  digitalWrite(PIN_MOTOR_EN, HIGH);
  int pwm_l = constrain((int)(fabs(out_l) * 255.0f), 0, 255);
  int pwm_r = constrain((int)(fabs(out_r) * 255.0f), 0, 255);
  analogWrite(PIN_PWM_LEFT, pwm_l);
  analogWrite(PIN_PWM_RIGHT, pwm_r);
}

void poll_host_commands(uint32_t now) {
  if (!Serial.available()) return;
  String line = Serial.readStringUntil('\\n');
  line.trim();
  if (line.length() == 0) return;
  // Protocol: "CMD,<left_vel>,<right_vel>" or "PING" re-arms the 300ms watchdog
  if (line.startsWith("CMD,")) {
    int c1 = line.indexOf(',');
    int c2 = line.indexOf(',', c1 + 1);
    if (c1 > 0 && c2 > c1) {
      g_target_left = line.substring(c1 + 1, c2).toFloat();
      g_target_right = line.substring(c2 + 1).toFloat();
      g_last_host_rx_ms = now;
    }
  } else if (line == "PING") {
    g_last_host_rx_ms = now;
  } else if (line == "ESTOP") {
    g_estop_latched = true;
    cut_all_actuators_safe();
  }
}

void setup() {
  hal_init_peripherals();
  pinMode(PIN_MOTOR_EN, OUTPUT);
  pinMode(PIN_PWM_LEFT, OUTPUT);
  pinMode(PIN_PWM_RIGHT, OUTPUT);
  cut_all_actuators_safe();
  attachInterrupt(digitalPinToInterrupt(PIN_ESTOP), isr_estop_handler, FALLING);
  g_last_host_rx_ms = millis();
  Serial.println("[BOOT] ForgeBot-OS v10.0.0 firmware ready (send PING or CMD,<l>,<r> every <300ms)");
}

void loop() {
  static uint32_t last_ctrl = 0;
  uint32_t now = millis();
  poll_host_commands(now);
  if (now - last_ctrl >= CONTROL_PERIOD_MS) {
    float dt = (now - last_ctrl) / 1000.0f;
    last_ctrl = now;
    float bus_v = 24.0f, bus_a = 0.8f;
    bool ok = safety_check_ok(bus_v);
    if (!ok) {
      cut_all_actuators_safe();
      emit_telemetry(bus_v, bus_a, 0.0f, 0.0f, false);
    } else {
      float out_l = pid_left.step(g_target_left, 0.0f, dt);
      float out_r = pid_right.step(g_target_right, 0.0f, dt);
      apply_motor_pwm(out_l, out_r);
      emit_telemetry(bus_v, bus_a, out_l, out_r, true);
    }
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
    ap = argparse.ArgumentParser(description=f"ForgeBot-OS v{__version__} Stage 4 Firmware & URDF generator.")
    ap.add_argument("--cad", required=True, help="Path to cad.json")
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
