---
name: robot-designer
description: Designs complete, build-ready robots from scratch with engineering calculations, material selection, exact dimensions, actuator and battery sizing, electronics and sensor architecture, CAD/DFM guidelines, and a full Bill of Materials (BOM). Use whenever the user asks to design, architect, size, or plan a robot (mobile rover, AMR, robotic arm, quadruped, drone, UGV, line follower, or custom mechatronic machine), choose robot chassis materials or dimensions, calculate motor torque or battery capacity, or generate a robotics build spec. Do not trigger for purely software-only AI questions unrelated to physical robot hardware, or for shopping advice on off-the-shelf consumer appliances like robot vacuums.
---

# Robot Designer

An end-to-end robotics engineering workflow for turning a user's robot concept into a buildable, dimensionally consistent, and mathematically verified mechanical, electrical, and control design.

## When to Use

- User asks to design a new robot from scratch (wheeled rover, AMR, manipulator arm, quadruped, tracked UGV, drone, or desktop mechatronic machine).
- User wants material recommendations, chassis dimensions, wall thicknesses, tolerances, or fastener specs for a robot.
- User needs actuator torque sizing, wheel or joint calculations, battery and power budget sizing, or sensor and compute selection.
- User wants a complete robotics engineering spec, BOM, wiring/bus plan, or CAD-ready dimensions to build in Creo, AutoCAD, SolidWorks, Fusion, or Blender.

## Core Design Principles

- **Calculate, never guess**: Derive motor torque, RPM, and battery Wh/Ah from mass, geometry, and motion targets. Run `scripts/sizing_calculator.py` whenever Python execution is available so math is deterministic.
- **Size on rated torque, not stall torque**: Selecting a motor near its stall torque causes overheating, voltage sag, and instant stalling under friction.
- **Design for the user's fabrication reality**: Match materials, wall thicknesses, and tolerances to the tools the user actually has (for example, FDM 3D printing vs CNC aluminum vs laser-cut sheet).
- **Use decimal millimeters (mm) everywhere**: State all dimensions, hole diameters, clearances, and tolerances in decimal mm (plus SI units: kg, N-m, W, Wh, V, A) so values transfer directly into CAD.
- **State assumptions upfront**: If the user omits payload, speed, runtime, or budget, do not stall with a long interrogation. State concise, realistic engineering assumptions in Step 1 and deliver a complete first-pass design, then offer to adjust any parameter.

## Design Workflow

Follow these 8 steps in order. Load the reference files in `references/` as needed for exact engineering tables and formulas.

### Step 1: Mission Profile and Constraints

Lock the high-level requirements in a compact spec block before choosing parts:

- **Robot class and mission**: Wheeled/tracked mobile base, robotic arm, legged, aerial, or hybrid, plus the core task.
- **Operating environment**: Indoor flat floor, outdoor rough terrain, dust/moisture (IP rating), temperature range, and max climb angle (for mobile robots).
- **Performance targets**: Payload mass (kg), max speed (m/s) or cycle time, reach/workspace (mm), Degrees of Freedom (DOF), and target continuous runtime (hours or minutes).
- **Budget and fabrication tier**: Student/hobby (FDM + off-the-shelf modules), lab/prosumer (CF/extrusion/SLS + FOC/ROS 2), or industrial (CNC 6061/7075 + certified safety).

### Step 2: Mechanical Architecture and Exact Dimensions

Define the physical layout so every subsystem fits without collisions:

- **Overall bounding envelope**: Length x Width x Height (mm).
- **Key geometry**:
  - Mobile robots: Wheel diameter (mm), wheelbase (mm), track width (mm), ground clearance (mm), drive topology (2WD differential + caster, 4WD skid-steer, mecanum, Ackermann, or rocker-bogie).
  - Robotic arms: Joint types (revolute/prismatic), link lengths L1..Ln (mm), joint angle limits (deg), max horizontal reach (mm), and end-effector mount pattern (for example, ISO 9409-1 or custom bolt circle).
- **Center of Gravity (CoG) and stability**: Keep the battery and heavy motors low and centered. Verify static tip-over margin on the steepest target slope or at maximum arm extension.
- **Internal packaging zones**: Allocate explicit mm volumes for battery bay, compute/MCU board, motor drivers, wiring channels, and sensor field-of-view (unobstructed LiDAR/camera windows).

### Step 3: Material Selection and DFM Rules

Read `references/materials-and-dfm.md` before finalizing materials and tolerances.

- Assign a specific material and manufacturing process to each structural sub-assembly (main chassis/frame, motor brackets, load-bearing shafts/gears, protective shell/bumpers).
- Specify exact wall thicknesses, rib/fillet minimums, and dimensional tolerances matching the chosen process (for example, FDM +/-0.3 to 0.5 mm with >=1.6-2.4 mm structural walls; CNC 6061-T6 +/-0.05 to 0.13 mm).
- Specify standard metric fasteners (M2, M3, M4, M5), thread engagement method (brass heat-set inserts or captive hex/nyloc nuts for plastics; tapped holes for aluminum), and bearing/bushing specs for all rotating joints.

### Step 4: Mass Budget and Actuator Sizing

Read `references/actuator-power-sizing.md` and run `scripts/sizing_calculator.py` when shell execution is available.

- Build a **mass budget table** summing chassis, actuators, battery, electronics, sensors, fasteners/wiring (+10-15% contingency), and payload.
- Compute worst-case torque:
  - Mobile base: Static slope force + rolling resistance + linear acceleration force, divided across drive wheels, adjusted for gearbox efficiency (0.70-0.90 per stage) and safety factor (1.5-2.0x).
  - Arm or leg joint: Worst-case horizontal static gravity torque (including link mass, downstream actuator mass, and payload mass) + dynamic inertia torque + friction, adjusted for transmission efficiency and safety factor (1.5-2.0x).
- Verify required **output RPM** and **mechanical power** (`P = T * omega`).
- Select a concrete actuator + gearbox + encoder + motor driver combination whose **continuous rated torque** exceeds the required torque and whose driver continuous current exceeds peak operating current with margin.

### Step 5: Power System and Battery Sizing

Use `references/actuator-power-sizing.md` and `scripts/sizing_calculator.py battery` to size power cleanly.

- Build a **duty-cycle power budget** listing every load (motors, compute/SBC, MCU, sensors, servos) with operating voltage, average current, peak current, and power (W).
- Compute total energy (Wh) over the target runtime, add 10-15% DC-DC converter and wiring losses, divide by usable Depth of Discharge (0.80 for LiPo/Li-ion, 0.85-0.90 for LiFePO4), and add a 20% aging/temperature margin.
- Choose battery chemistry and series count (for example, 3S/4S/6S LiPo, Li-ion 18650/21700, or LiFePO4) matching the primary motor rail voltage.
- Verify **continuous and peak C-rate** so motor startup current will not sag voltage and brown out the controller.
- Define the **power distribution tree**: main fuse, physical E-stop switch (inline with motor power), BMS, separate regulated buck converters for 5V/3.3V logic rails, bulk decoupling capacitors, and recommended wire gauges (AWG).

### Step 6: Electronics, Compute, and Sensor Architecture

Read `references/electronics-sensors-architecture.md`.

- Select the **control and compute tier**:
  - Low-level real-time MCU (ESP32, STM32, RP2040, or Teensy) for motor PID/FOC, encoder reading, IMU fusion, and E-stop watchdog.
  - High-level SBC (Raspberry Pi 5, Jetson Orin Nano, or mini-PC) only when SLAM, computer vision, or ROS 2 navigation is needed.
- Specify the **sensor suite** (proprioceptive: wheel/joint encoders, 6/9-DOF IMU, current/voltage monitor; exteroceptive: 2D/3D LiDAR, RGB-D camera, ToF/ultrasonic, GPS) with mounting locations and clearance angles.
- Provide a clean **bus and interface map** (CAN, RS485, UART, SPI, I2C, PWM, USB) avoiding bus conflicts and specifying voltage-level matching.

### Step 7: CAD, Simulation, and Firmware Handoff

Make the design immediately actionable for building:

- Summarize **CAD modeling parameters** (key sketch dimensions in decimal mm, mounting hole bolt circles, shaft diameters, and critical clearance gaps).
- Outline the **software and control stack** (firmware loop rates, ROS 2 / micro-ROS topics if applicable, kinematics/PID strategy, and fail-safe watchdog behavior).
- If the current environment has active CAD, 3D, or EDA MCP tools (for example, Creo, AutoCAD, Blender, or Proteus MCP in Antigravity), offer to generate the parametric 3D parts, assembly, or schematic directly from the locked dimensions.

### Step 8: Bill of Materials (BOM) and Bring-Up Checklist

- Provide a consolidated **BOM table** (Subsystem, Part/Spec, Qty, Est. Mass, Est. Cost, Notes) with total estimated mass and cost.
- Give a numbered **assembly and bring-up sequence** starting with mechanical dry-fit, then power-rail continuity/voltage verification before connecting logic boards, unloaded motor direction/encoder calibration, and finally loaded endurance testing.

## Output Format

Structure the final robot design cleanly with clear headings, compact engineering tables (Mass Budget, Actuator Sizing, Power Budget, BOM), and exact SI/decimal-mm numbers. Avoid filler text, vague ranges like "use a strong motor", or unverified calculations.

## Gotchas

- **Stall torque trap**: Never pick a motor whose stall torque barely equals the calculated load; use continuous rated torque at the target operating RPM.
- **Brownout resets**: Powering an MCU or Raspberry Pi directly from a noisy motor rail without a dedicated buck converter and decoupling capacitance causes random reboots on motor startup.
- **Forgotten self-weight on arms**: On multi-DOF arms, the shoulder and base joints must lift every downstream link and actuator, not just the payload.
- **Zero-clearance CAD**: 3D-printed mating parts modeled at nominal 0.0 mm clearance will not fit; always specify process-appropriate clearance (+0.2 to 0.4 mm for FDM sliding fits).
- **High Center of Gravity**: Mounting the battery on top of a tall narrow chassis causes tip-over during braking or incline climbing.
- **Missing hardware safety**: Always include a main fuse sized above continuous draw (below wire ampacity) and a physical E-stop or power kill switch on any robot with high-torque actuators or lithium packs.
