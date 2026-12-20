# ForgeBot-OS v6.0

Autonomous End-to-End Robotics Engineering Skill Suite (Prompt -> Illustrated Engineering PDF + Creo Live Simulation FEA-Ready Colored B-Rep STEP + Multi-Board Zero-Short 3D KiCad 9/10 PCBs + ROS 2 Firmware & URDF in ONE ZIP Package).

## Included 5 Coordinated Skills

| Skill | Stage | Key Deliverables |
|---|---|---|
| `forgebot-orchestrator` | Master Pipeline | Orchestrates Stages 1-4 into ONE `<robot>_forgebot_v6_package.zip` (zero web app) |
| `forgebot-spec-architect` | Stage 1 | Illustrated `01_Design_Spec_and_BOM.pdf` (real component photos, sizing math, circuit working, BOM) |
| `forgebot-cad-studio` | Stage 2 | **Creo Live Simulation FEA-Ready B-Rep Solid `.step` (AP214 RGB)**, Creo FEA Guide, A3 Blueprint PDF, `.wrl`, `.obj`+`.mtl`, `.dxf`, `.stl` |
| `forgebot-eda-architect` | Stage 3 | **Multi-Board KiCad 9/10 PCBs & Schematics** (Power + Compute/Sensors + Actuator/Motor Bus, 0 shorts, ENIG stackup, 3D `.step` models) + `03_Electrical_Architecture_and_Working.pdf` + Master Harness CSV |
| `forgebot-firmware-twin` | Stage 4 | Pin-synced `04_Firmware_Main.cpp` (100 Hz PID, E-Stop ISR, 300 ms watchdog) + `04_Digital_Twin.urdf` + `04_ROS2_Bringup.py` |

## Quick Install

- **Windows (PowerShell):** `./install.ps1`
- **Linux / macOS:** `./install.sh`
- **Cross-platform Python:** `python3 install_skills.py`
