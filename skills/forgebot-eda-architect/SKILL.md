---
name: forgebot-eda-architect
description: Step 3 of ForgeBot-OS v9.6 (Pro-EDA KiCad 9/10): Smart best-in-class component selector (eda_31b_smart_component_selector.py), 30+ verified official KiCad 9/10 3D STEP footprints (XT60, STM32 LQFP-64, BMI088 QFN-24, TMC2209/DRV8874 QFN-28, TPS54560 buck, INA226 + 2512 shunt, TJA1051 CAN + 120R, USBLC6-2SC6 ESD, buzzer, SWD, DIP-4, SMA, RJ45, real USB-A), collision-free net-wired SMD sub-circuit synthesis, 4-edge perimeter floorplanning, true 1-to-1 KiCad PCB Layout Preview PNG (03_Step3_PCB_Layout_Preview.png), dual-layer GND pours, 45-deg 0-short routing, partitioned A3 schematics, JLCPCB CPL CSV, and 03_Electrical_Architecture_and_Working.pdf. Always show the Step 3 preview PNG and ask user approval before Step 4. Never generates HTML or web apps.
---
# ForgeBot-OS v9.6 - Step 3: Pro-EDA KiCad 9/10 & COTS Wiring (3.0 -> 3.9)

## Core Upgrades in v9.6
- **3.1b `eda_31b_smart_component_selector.py`**: Selects best-in-class production robotics ICs, power protection (XT60 + TVS + PTC fuse + reverse-polarity MOSFET + TPS54560 + INA226 + 2512 shunt), sensors (BMI088 6-DOF IMU), motor drivers (DRV8874/TMC2209), CAN FD + 120R termination, USB-C + USBLC6-2SC6 ESD, SWD debug, and buzzer/DIP UI per robot archetype.
- **3.3 `eda_33_footprint_3d_lib.py`**: 30+ verified official KiCad 9/10 3D STEP footprints with zero missing 3D bodies and real USB-A Molex 67643 geometry.
- **3.2 `eda_32_subcircuit_synthesizer.py`**: 2D AABB collision-avoidance placement with real net wiring (`3V3`, `5V`, `VBAT`, `GND`) instead of unconnected `net 0` pads.
- **3.4 `eda_34_perimeter_placer.py`**: 4-edge perimeter I/O placement (Left, Right, Top, Bottom) with dynamic board sizing and zero overlapping main footprints.
- **3.0 `eda_30_pcb_preview_png.py`**: True 1-to-1 KiCad PCB layout renderer plotting exact placed footprints, SMD passives, F.Cu/B.Cu routed traces, mounting holes, and board dimensions.

## Interactive Gate
After generating Step 3, always show `03_Step3_PCB_Layout_Preview.png` (and `03_COTS_Module_Wiring_Guide.md` in `cots_assemble` mode) and ask the user for approval before advancing to Step 4.
