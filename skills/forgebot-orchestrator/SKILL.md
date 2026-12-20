---
name: forgebot-orchestrator
description: Master ForgeBot-OS v8.0 autonomous robotics engineering orchestrator that executes all five 9-stage ForgeBot skills (45 deterministic Python engineering modules across Stages 1.1 to 5.9) in sequence and bundles every deliverable into ONE single downloadable ZIP (<robot>_forgebot_v8_package.zip) containing Stage 1 Design Spec & Live Market BOM PDF with charts/photos, Stage 2 Creo FEA B-Rep Solid STEP + A3 Blueprint + WRL/OBJ/DXF/STL, Stage 3 Pro-EDA 0-short KiCad 9/10 PCBs & Schematics + JLCPCB CPL + Working Guide PDF, Stage 4 Pin-Synced C++ Firmware + PlatformIO + ROS 2 URDF + Bringup, and Stage 5 Manufacturing & Bring-Up QA Playbook PDF + Smoke-Test Checklist. NEVER generates HTML or web apps. Use whenever the user asks to design a complete robot or hardware product end-to-end with ForgeBot-OS. Do not trigger for single-stage isolated tasks.
---
# ForgeBot-OS v8.0 - Master Orchestrator (5 Stages x 9 Sub-Modules = 45 Modules)

## End-to-End Pipeline
Run `scripts/run_forgebot.py` with `--design`, `--cad`, `--circuit`, `--firmware`, and `--out-zip`:
1. **Stage 1 (`forgebot-spec-architect`, 1.1 -> 1.9)**: Live local-country market pricing, sizing math, 200-DPI Matplotlib charts, and `01_Design_Spec_and_BOM.pdf`.
2. **Stage 2 (`forgebot-cad-studio`, 2.1 -> 2.9)**: Creo Live Simulation FEA-ready AP214 RGB B-Rep Solid `.step`, A3 Blueprint PDF, WRL, OBJ+MTL, DXF, STL, and Creo FEA Guide.
3. **Stage 3 (`forgebot-eda-architect`, 3.1 -> 3.9)**: Adaptive board count (1 unified PCB for hubs/SBCs, 2 for rovers/arms, 3+ for humanoids), perimeter-edge I/O, 100% verified KiCad 9 `.step` 3D models, dense SMD sub-circuits, dual-layer GND pours, 45-deg 0-short routing, partitioned A3 schematics, JLCPCB CPL CSV, and `03_Electrical_Architecture_and_Working.pdf`.
4. **Stage 4 (`forgebot-firmware-twin`, 4.1 -> 4.9)**: Pin-synced `04_Firmware_Main.cpp`, `04_platformio.ini`, `04_Digital_Twin.urdf`, and `04_ROS2_Bringup.py`.
5. **Stage 5 (`forgebot-manufacturing-qa`, 5.1 -> 5.9)**: `05_Manufacturing_and_Bringup_Playbook.pdf` (3D-print/CNC slicer plan, PCBA fab spec, fastener kit, assembly SOP, current-limited smoke-test, calibration, FMEA) + `05_Smoke_Test_Checklist.md`.

## Strict Rules
- NEVER generate HTML or web app wrappers.
- Always bundle all 5 stages into ONE single verified ZIP file and present it via `google:show_file`.
