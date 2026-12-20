---
name: forgebot-eda-architect
description: Stage 3 ForgeBot-OS v6.2 adaptive electrical architect that automatically decides the optimal PCB count (1 unified single-board PCB for compact hubs/gadgets/small bots, 2 boards for mid-size rovers/arms, or 3+ boards for complex humanoids/heavy robots) and generates Matte-Black ENIG KiCad 9/10 PCBs and partitioned A3 Schematics with 17 real 3D SMD/THT packages, 45-degree chamfered 0-short routing, Master Wiring Harness CSV, and 03_Electrical_Architecture_and_Working.pdf via scripts/export_kicad.py. Never generates HTML or web apps. Use whenever the user asks for robot or hardware circuits, KiCad PCBs, or electrical working documentation.
---
# ForgeBot-OS EDA Architect (Stage 3 - Adaptive Board-Count Matte-Black ENIG KiCad 9/10 Engine)

Designs complete, zero-short production-grade KiCad 9/10 PCBs (`.kicad_pcb`), partitioned A3 Schematics (`.kicad_sch`), Master Wiring Harness CSV, and `03_Electrical_Architecture_and_Working.pdf` with zero web app wrapper.

## Adaptive Board-Count Rule (Decide Smartly Before Laying Out)

NEVER blindly split every project into 3 boards. Choose the optimal number of PCBs inside `circuit.json` (`boards: [...]`) based on physical size, power isolation, and component count:

- **1 Unified Single-Board PCB (`boards` length = 1):** Compact desktop devices, AI voice/smart-home hubs, single-board computers, drones, line followers, or small bots with `< 20` primary components and `<= 60W` total power (matches commercial single-board products).
- **2 Dedicated PCBs (`boards` length = 2):** Mid-size 4WD rovers, AMRs, or 4-6 DOF robotic arms (`> 60W` actuator power) -> Board 01 Power & Motor Driver + Board 02 Main Compute & Sensors.
- **3+ Dedicated PCBs (`boards` length >= 3):** Complex bipedal humanoids, quadrupeds, or heavy industrial robots (`>= 8` actuators or `> 150W`) -> Board 01 Power Distribution & BMS + Board 02 Main Compute & Sensors + Board 03 Actuator/Servo Bus.

## ABSOLUTE NO-WEB-APP RULE

- **NEVER generate an HTML web app.** Output `.kicad_pcb`, `.kicad_sch`, `.csv`, and `.pdf` directly via `scripts/export_kicad.py`.
- **NEVER hand-code stub KiCad files.** Fetch `scripts/export_kicad.py` and `scripts/electrical_analyzer.py` via `get_skill_resources` if not on disk.

## Workflow

1. Decide optimal board count (1, 2, or 3+) and justify it in `working_explanation`.
2. Build `circuit.json` with real IC/connector names (`ESP32-S3-WROOM-1`, `STM32`, `USB-C`, `RJ45 Ethernet`, `USB-A`, `microSD`, `Buck Regulator`, `MOSFET`, `IMU`, `INA226`, `CAN Transceiver`, `Servo Bus Driver`) so `export_kicad.py` maps all 17 official `${KICAD9_3DMODEL_DIR}` `.step` 3D packages and auto-clusters 0805 SMD passives.
3. Run `scripts/electrical_analyzer.py` and `scripts/export_kicad.py` (enforcing `0 shorts` hard DRC gate).
