<p align="center">
  <img src="assets/forgebot_banner.jpg" alt="ForgeBot-OS v8.0 Banner" width="100%" />
</p>

<p align="center">
  <img src="assets/forgebot_logo.jpg" alt="ForgeBot-OS Logo" width="120" />
</p>

<h1 align="center">ForgeBot-OS v8.0</h1>

<p align="center">
  <b>Autonomous End-to-End Robotics & Hardware Engineering Skill Suite</b><br/>
  <i>One Prompt -> 6 Coordinated Skills -> 45 Deterministic Python Modules (Stages 1.1 to 5.9) -> ONE Production ZIP Package</i>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Version-v8.0.0-0284C7?style=for-the-badge" alt="Version v8.0.0" />
  <img src="https://img.shields.io/badge/Skills-6%20Coordinated-10B981?style=for-the-badge" alt="6 Skills" />
  <img src="https://img.shields.io/badge/Modules-45%20Python%20Engines-F59E0B?style=for-the-badge" alt="45 Modules" />
  <img src="https://img.shields.io/badge/KiCad-9%2F10%203D%20STEP%20%2B%200%20Shorts-8B5CF6?style=for-the-badge" alt="KiCad 9/10" />
  <img src="https://img.shields.io/badge/Creo%20FEA-AP214%20B--Rep%20Solid-EF4444?style=for-the-badge" alt="Creo FEA" />
  <img src="https://img.shields.io/badge/License-MIT-334155?style=for-the-badge" alt="MIT License" />
</p>

---

## Why ForgeBot-OS v8.0?

ForgeBot-OS v8.0 transforms a single natural-language hardware prompt into a complete, build-ready engineering package with **zero web-app clutter** and **45 modular, deterministic Python sub-engines** spanning mechanical CAD, Creo Live Simulation FEA, Pro-EDA KiCad 9/10 PCB layout, embedded C++/ROS 2 firmware, and factory bring-up QA.

---

## Complete 6-Skill / 45-Module Architecture

| Skill | Stage | Sub-Modules | Key Production Deliverables |
| :--- | :---: | :---: | :--- |
| **`forgebot-orchestrator`** | Master | Pipeline | Orchestrates Stages 1 to 5 and bundles everything into ONE verified `<robot>_forgebot_v8_package.zip` |
| **`forgebot-spec-architect`** | Stage 1 | `1.1` -> `1.9` | `01_Design_Spec_and_BOM.pdf` with sizing math, live local-country market pricing, stock badges, clickable vendor buy URLs, real hardware photos & 200-DPI Matplotlib charts |
| **`forgebot-cad-studio`** | Stage 2 | `2.1` -> `2.9` | Creo Live Simulation FEA-ready full-color **AP214 B-Rep Solid `.step`** (with edge fillets), DFM wall/boss specs, A3 2D Blueprint PDF, `.wrl`, `.obj`+`.mtl`, `.dxf`, `.stl` & Creo FEA Guide |
| **`forgebot-eda-architect`** | Stage 3 | `3.1` -> `3.9` | Adaptive board count (1 unified PCB for hubs/SBCs, 2 for rovers/arms, 3+ for humanoids), flush perimeter-edge I/O, 100% verified KiCad 9 `.step` 3D models, dense SMD sub-circuits, dual-layer GND pours, 45-deg 0-short routing, partitioned A3 schematics, JLCPCB CPL CSV & `03_Electrical_Architecture_and_Working.pdf` |
| **`forgebot-firmware-twin`** | Stage 4 | `4.1` -> `4.9` | Pin-synced `04_Firmware_Main.cpp` (100 Hz PID, E-Stop ISR, 300 ms watchdog, telemetry), `04_platformio.ini`, SI-meter ROS 2 / Gazebo Harmonic `04_Digital_Twin.urdf` & `04_ROS2_Bringup.py` |
| **`forgebot-manufacturing-qa`** | Stage 5 | `5.1` -> `5.9` | **NEW!** `05_Manufacturing_and_Bringup_Playbook.pdf` (3D-print/CNC slicer plan, JLCPCB/PCBWay PCBA spec, fastener/insert kit, assembly SOP, current-limited bench PSU smoke-test, calibration & FMEA) + `05_Smoke_Test_Checklist.md` |

---

## Deep Dive: All 45 Modular Sub-Stages (`1.1` to `5.9`)

- **Stage 1 (`1.1` -> `1.9`) Spec & Live Market BOM**: `1.1` Mission Requirements -> `1.2` Kinematics & Dynamics -> `1.3` Power & Battery -> `1.4` Thermal Dissipation -> `1.5` Material & DFM -> `1.6` Compute & Sensor Matrix -> `1.7` Live Local-Country Market BOM -> `1.8` Matplotlib Visual Chart Engine -> `1.9` Dossier PDF Compiler.
- **Stage 2 (`2.1` -> `2.9`) CAD & Creo Live Simulation FEA**: `2.1` Z-Up Datum -> `2.2` Parametric Solids & Fillets -> `2.3` Enclosure Shell DFM -> `2.4` Fasteners & Brass Bosses -> `2.5` AP214 RGB STEP Exporter -> `2.6` WRL/OBJ/STL Mesh Exporters -> `2.7` R12 2D DXF -> `2.8` A3 Blueprint PDF -> `2.9` Creo Live Simulation 4-Click Guide.
- **Stage 3 (`3.1` -> `3.9`) Pro-EDA KiCad 9/10**: `3.1` Adaptive Board Architecture -> `3.2` Dense SMD Sub-Circuit Synthesizer -> `3.3` Verified Official KiCad 9 3D STEP Library -> `3.4` Flush Perimeter-Edge Placer -> `3.5` Dual-Layer Copper Zones & EMI Stitching Vias -> `3.6` 45-Deg 0-Short Router -> `3.7` Partitioned A3 Schematic -> `3.8` DRC/ERC Zero-Short Verifier -> `3.9` JLCPCB CPL, Harness CSV & Circuit Working PDF.
- **Stage 4 (`4.1` -> `4.9`) Firmware & ROS 2 Digital Twin**: `4.1` Pinmap Sync -> `4.2` MCU HAL Driver Synth -> `4.3` 100 Hz PID Control Loop -> `4.4` Safety E-Stop ISR & 300 ms Watchdog -> `4.5` Telemetry Protocol -> `4.6` PlatformIO Config -> `4.7` URDF Inertia Tensor Builder -> `4.8` Gazebo Harmonic Sensor Plugins -> `4.9` ROS 2 Bring-Up Bridge.
- **Stage 5 (`5.1` -> `5.9`) Manufacturing, Bring-Up & QA**: `5.1` 3D-Print / CNC Slicer Plan -> `5.2` PCBA Fab & SMT Spec -> `5.3` Fastener & Harness Kit BOM -> `5.4` Assembly SOP -> `5.5` Current-Limited Bench PSU Smoke-Test -> `5.6` Sensor & PID Calibration -> `5.7` FMEA Safety Matrix -> `5.8` Printable QA Sign-Off Checklist -> `5.9` Manufacturing Playbook PDF Compiler.

---

## Quick Install

- **Windows (PowerShell)**: `./install.ps1`
- **Linux / macOS**: `./install.sh`
- **Cross-Platform Python**: `python3 install_skills.py`

---

## License

Released under the [MIT License](LICENSE). Built with passion for open-source robotics and hardware engineering.
