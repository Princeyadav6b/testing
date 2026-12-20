# URDF, Embedded Firmware & Commissioning Standards (v4.0)

## 1. URDF Coordinate & Inertia Rules
- Units: Strictly SI meters (`m`), kilograms (`kg`), and radians (`rad`).
- Frame: REP-103 (`+X` forward, `+Y` left, `+Z` up).
- Box inertia: `Ixx = m*(y^2 + z^2)/12`, `Iyy = m*(x^2 + z^2)/12`, `Izz = m*(x^2 + y^2)/12`.
- Cylinder inertia (axis along Z): `Ixx = Iyy = m*(3*r^2 + h^2)/12`, `Izz = 0.5*m*r^2`.

## 2. Embedded Safety Architecture (Mandatory)
1. **300 ms Command Watchdog**: If no valid velocity/angle packet arrives from SBC/host within 300 ms, immediately zero all motor PWM / hold safe servo pose.
2. **Hardware E-Stop Sense**: Poll or ISR-monitor `ESTOP_SENSE` (`INPUT_PULLUP`); halt control loop and publish fault status if triggered.
3. **Battery Under-Voltage Cutoff**: Read `INA226` bus voltage; trigger soft warning at 3.3 V/cell and hard actuator cutoff at 3.1 V/cell.

## 3. FIRMWARE_SPEC JSON Schema
```json
{
  "robot_name": "4WD Autonomous Delivery Rover",
  "mcu": "ESP32-S3 DevKitC-1",
  "framework": "Arduino / PlatformIO + micro-ROS (ROS 2 Jazzy)",
  "control_hz": 100,
  "watchdog_ms": 300,
  "pin_map": [
    {"signal": "PWM_LEFT", "gpio": "GPIO4", "dir": "OUT", "target": "MDD10A Left PWM1", "notes": "20 kHz LEDC PWM"}
  ],
  "checklist": [
    {"step": 1, "phase": "Power Off", "title": "Continuity & Polarity Check", "detail": "Verify open circuit across VBATT-GND and 5V-GND before inserting fuse."}
  ],
  "urdf_xml": "<robot name="...">...</robot>",
  "firmware_cpp": "// ESP32-S3 firmware...",
  "bringup_py": "#!/usr/bin/env python3..."
}
```
