---
name: forgebot-firmware-twin
description: Stage 4 ForgeBot-OS v8.0 9-Stage Embedded Firmware & ROS 2 Digital Twin Generator (4.1 to 4.9) that outputs pin-synced ESP32-S3/STM32/RP2040 C++ firmware (04_Firmware_Main.cpp with 100 Hz PID, E-Stop ISR, 300 ms watchdog, telemetry), PlatformIO config (04_platformio.ini), SI-meter ROS 2 / Gazebo Harmonic URDF (04_Digital_Twin.urdf), and ROS 2 host bring-up bridge (04_ROS2_Bringup.py) via scripts/generate_urdf_and_firmware.py. Zero web app wrapper. Use whenever the user asks for robot firmware, URDF simulation models, or ROS 2 bring-up code synced to Stage 3 PCBs.
---
# ForgeBot-OS v8.0 - Stage 4: Firmware & Digital Twin (4.1 -> 4.9)

## 9-Stage Modular Architecture
Run `scripts/generate_urdf_and_firmware.py` (which chains `fw_41` through `fw_49`):
- **4.1 `fw_41_pinmap_sync.py`**: Syncs GPIO, PWM, I2C, SPI, UART, and E-Stop pins directly from Stage 3 `circuit_spec`.
- **4.2 `fw_42_hal_driver_synth.py`**: Synthesizes MCU HAL peripheral initialization (400 kHz I2C, Serial, PWM, LEDs).
- **4.3 `fw_43_pid_control_loop.py`**: Deterministic 100 Hz closed-loop PID controller with integral anti-windup.
- **4.4 `fw_44_safety_estop_watchdog.py`**: Hardware `IRAM_ATTR` E-Stop ISR, 300 ms host watchdog, and undervoltage cutoff.
- **4.5 `fw_45_telemetry_protocol.py`**: Framed JSON serial telemetry packetizer (voltage, current, commands, fault flags).
- **4.6 `fw_46_platformio_config.py`**: Generates ready-to-flash `04_platformio.ini` with board target and library deps.
- **4.7 `fw_47_urdf_inertia_builder.py`**: SI-meter ROS 2 URDF builder with analytical box/cylinder inertia tensors and RGBA materials.
- **4.8 `fw_48_gazebo_sensor_plugins.py`**: Injects Gazebo Harmonic IMU and sensor plugin XML blocks.
- **4.9 `fw_49_ros2_bringup_gen.py`**: Generates `04_ROS2_Bringup.py` (ROS 2 `rclpy` node + standalone pyserial heartbeat bridge).

## Rules
1. Always sync pin definitions with Stage 3 PCB nets.
2. Never generate HTML or web app wrappers.
