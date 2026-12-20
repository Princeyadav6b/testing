# Electronics, Compute, and Sensor Architecture Reference

Use this reference during Step 6 to select compute boards, microcontrollers, sensors, and communication buses.

## 1. Compute and Microcontroller Tiers

Split real-time deterministic control from high-level autonomy whenever a robot needs both precise motor control and perception/SLAM.

| Tier | Typical Hardware | Role | Typical Power |
| :--- | :--- | :--- | :--- |
| Tier 1: Real-time MCU | ESP32-S3, STM32F4/G4, Teensy 4.1, RP2040 | Motor PID/FOC, encoder reading, IMU sampling, E-stop watchdog (100 Hz - 10 kHz) | 0.5 - 2 W |
| Tier 2: Edge SBC | Raspberry Pi 5 (8GB), Orange Pi 5 | ROS 2 Nav2, 2D LiDAR SLAM, basic OpenCV, web telemetry | 5 - 15 W |
| Tier 3: AI Edge Compute | NVIDIA Jetson Orin Nano / Orin NX | 3D SLAM, real-time object detection, depth perception, VLA/local models | 10 - 25 W |
| Tier 4: Industrial Mini-PC | Intel NUC / x86 IPC | Multi-sensor industrial AMR, heavy MoveIt2 motion planning | 25 - 65 W |

### Selection Rule

- **Simple teleop, line follower, or fixed-sequence arm**: Tier 1 MCU only.
- **Autonomous indoor mapping/navigation (2D SLAM)**: Tier 1 MCU + Tier 2 SBC (connected over USB-Serial, UART, or CAN).
- **Vision-guided manipulation, 3D obstacle avoidance, or AI autonomy**: Tier 1 MCU + Tier 3 AI Edge Compute.

## 2. Sensor Selection Matrix

| Category | Sensor | Typical Interface | Best Use | Placement / Design Rule |
| :--- | :--- | :--- | :--- | :--- |
| Proprioceptive | Quadrature / Magnetic Encoder (AS5048A, hall) | Timer AB / SPI / I2C | Wheel odometry, joint angle feedback | Mount directly on motor or output shaft; shield wires from motor PWM |
| Proprioceptive | 6-DOF / 9-DOF IMU (BNO085, ICM-42688-P, MPU6050) | SPI / I2C | Orientation, tilt, dead-reckoning fusion | Mount near robot CoG on rigid plate; avoid soft vibrating brackets; keep magnetometers away from motors/battery |
| Proprioceptive | Current & Voltage Monitor (INA219, INA226) | I2C | Battery state-of-charge, stall/overload detection | Place inline on main power bus after fuse |
| Exteroceptive | 2D Spinning LiDAR (RPLIDAR A1/C1/S2, LD19) | UART / USB | 360-deg indoor SLAM and obstacle avoidance | Mount level with unobstructed 360-deg horizontal field of view |
| Exteroceptive | RGB-D Depth Camera (RealSense D435i, OAK-D) | USB 3.0 | 3D obstacle detection, pick-and-place vision | Mount forward-facing with clear cone; avoid direct sunlight glare for IR stereo |
| Exteroceptive | Time-of-Flight (VL53L1X) / Ultrasonic (HC-SR04) | I2C / GPIO | Short-range cliff detection, docking, low-cost obstacle stop | Space ultrasonic sensors or trigger sequentially to avoid crosstalk |
| Exteroceptive | GNSS / RTK GPS (u-blox M10 / F9P) | UART / USB | Outdoor waypoint navigation | Mount antenna on highest clear top surface with ground plane |
| Safety | Mechanical Limit Switches / Bumpers | GPIO (NC preferred) | Arm homing, hard-stop collision detection | Wire Normally Closed (NC) so a broken wire triggers a safe stop |

## 3. Communication Bus Guidelines

- **CAN Bus (500 kbps - 1 Mbps)**: Best for multi-motor robots, industrial arms, and noisy electrical environments. Use twisted-pair wiring and 120-ohm termination resistors at both ends of the bus.
- **RS485 (Half-duplex)**: Ideal for daisy-chained smart serial servos (Dynamixel, Feetech) over longer runs.
- **UART / USB-Serial**: Standard MCU-to-SBC bridge (micro-ROS or custom binary protocol with CRC + heartbeat timeout).
- **SPI**: High-speed short-range (<15 cm) for IMUs and magnetic encoders.
- **I2C**: Short-range (<20 cm) for low-speed sensors (power monitors, ToF, OLED). Keep pull-up resistors (2.2k - 4.7k ohm) and avoid running parallel to motor phase wires.

## 4. Electrical Hygiene Checklist

- **Separate power and logic rails**: Run motors from the main battery rail; feed MCU/SBC via dedicated regulated buck converters (never linear regulators for >500 mA drops).
- **Common star ground**: Tie battery negative, motor driver ground, and logic ground at a single low-impedance distribution point to prevent ground loops.
- **Bulk decoupling**: Place low-ESR electrolytic capacitors (470 uF - 2200 uF rated >=1.5x battery voltage) near motor driver inputs to absorb regenerative spikes and startup sag.
- **Software watchdog**: Configure the MCU to halt all motors if no valid command heartbeat arrives from the SBC/operator within 200-500 ms.
