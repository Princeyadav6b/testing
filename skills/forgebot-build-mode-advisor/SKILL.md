---
name: forgebot-build-mode-advisor
description: Stage 0 ForgeBot-OS v8.1 Build-Mode Intake & Strategy Gate (0.1 to 0.5) that ALWAYS asks the user first whether they want to (A) buy ready-made online modules and only 3D-print & assemble the body/frame (cots_assemble - zero SMD soldering), (B) design a full custom scratch bare-IC PCB + mechanical build (custom_scratch), or (C) use a Hybrid header-only carrier shield (hybrid_shield), then automatically routes Stages 1 to 5 and generates 03_COTS_Module_Wiring_Guide.md when buying online modules. Use at the start of every ForgeBot-OS robot or hardware design request before generating BOM, CAD, or KiCad circuits.
---
# ForgeBot-OS v8.1 - Stage 0: Build-Mode Advisor (0.1 -> 0.5)

## Mandatory First-Turn Intake Rule
Before designing any robot or hardware circuit, check whether the user already specified their build style:
- If the user did **NOT** specify whether they want to buy ready-made online modules or build custom PCBs from scratch, **ASK THEM FIRST** (using `ask_question` or a crisp 3-option choice) before generating the full package:
  1. **Online Buy & Assemble (`cots_assemble`)**: Buy all electronics as ready-made online modules (ESP32/Arduino/Pi DevKits, pre-made motor driver boards, buck modules, sensor breakouts), 3D-print only the body/frame, and wire via plug-and-play jumper/JST/XT60 harnesses (zero SMD soldering).
  2. **Full Custom Scratch Build (`custom_scratch`)**: Design a brand-new bare-IC SMD PCB from scratch in KiCad 9/10 (45-deg traces, JLCPCB CPL, ENIG stackup) + custom CNC/3D-print enclosure + Creo FEA.
  3. **Hybrid Carrier Shield (`hybrid_shield`)**: Buy core DevKit/driver/sensor modules online and plug them cleanly into one simple custom header-only carrier PCB (neat wiring, no tiny SMD soldering).

## 5 Modular Sub-Stages (`0.1` -> `0.5`)
Run via `scripts/resolve_build_mode.py`:
- **0.1 `mode_01_intake_classifier.py`**: Classifies prompt intent into `cots_assemble`, `custom_scratch`, or `hybrid_shield`.
- **0.2 `mode_02_cots_module_catalog.py`**: Maps functional blocks to real off-the-shelf online modules (DevKits, LM2596/XL4015 bucks, TB6612FNG/BTS7960 drivers, BNO085/INA226 breakouts, 3S BMS).
- **0.3 `mode_03_circuit_mode_adapter.py`**: Generates `03_COTS_Module_Wiring_Guide.md` with ready-made module shopping mapping and color-coded plug-and-play jumper/harness wiring tables.
- **0.4 `mode_04_cad_mount_adapter.py`**: Configures Stage 2 CAD strategy for 3D-printable M3 standoff/snap-fit module cradles.
- **0.5 `mode_05_pipeline_router.py`**: Routes policy flags to Stages 1, 2, 3, 4, and 5.
