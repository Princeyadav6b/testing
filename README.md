<p align="center">
  <img src="assets/forgebot_banner.jpg" alt="ForgeBot-OS v6.2 Hero Banner" width="100%" />
</p>

<p align="center">
  <img src="assets/forgebot_logo.jpg" alt="ForgeBot-OS Icon" width="128" style="border-radius: 22px;" />
</p>

<h1 align="center">ForgeBot-OS v6.2</h1>

<p align="center">
  <strong>Autonomous End-to-End Robotics Engineering Suite</strong><br />
  <em>One Prompt &rarr; Illustrated Engineering Spec PDF &bull; Creo Live Simulation FEA Solid STEP &bull; Multi-Board Matte-Black ENIG KiCad 9/10 PCBs &bull; Pin-Synced C++ Firmware &amp; ROS 2 Digital Twin</em>
</p>

<p align="center">
  <a href="#-quick-install"><img src="https://img.shields.io/badge/Version-v6.2-00D4FF?style=for-the-badge&logo=github&logoColor=white" alt="Version v6.2" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-F59E0B?style=for-the-badge" alt="MIT License" /></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/KiCad-9%20%2F%2010%20ENIG-10B981?style=for-the-badge&logo=kicad&logoColor=white" alt="KiCad 9/10" />
  <img src="https://img.shields.io/badge/Creo-Live%20FEA%20STEP-6366F1?style=for-the-badge" alt="Creo Live Simulation FEA" />
  <img src="https://img.shields.io/badge/ROS%202-URDF%20%2B%20C%2B%2B-EF4444?style=for-the-badge&logo=ros&logoColor=white" alt="ROS 2 + C++" />
  <img src="https://img.shields.io/badge/DRC-0%20Shorts%20Verified-22C55E?style=for-the-badge" alt="0-Short DRC" />
</p>

<p align="center">
  <a href="#-pipeline-architecture">Architecture</a> &bull;
  <a href="#-the-5-coordinated-skills">5-Skill Suite</a> &bull;
  <a href="#-v61-production-grade-kicad-pcb-engine">Pro PCB Engine</a> &bull;
  <a href="#-creo-live-simulation-fea-workflow">Creo FEA</a> &bull;
  <a href="#-quick-install">Quick Install</a> &bull;
  <a href="#-example-prompts">Example Prompts</a>
</p>

---

## Overview

**ForgeBot-OS** is an open-source, deterministic 5-skill AI robotics engineering suite built for **Gemini**, **Antigravity**, **Claude**, **Cursor**, and **Codex**. Instead of generating fragile mockups or toy HTML viewers, ForgeBot-OS executes verified Python CAD, EDA, and embedded exporters to deliver **one complete, build-ready engineering ZIP package (`<robot>_forgebot_v6_package.zip`)**:

- **Zero Web-App Fluff:** Pure engineering files ready to open directly in **Creo Parametric**, **AutoCAD**, **SolidWorks**, **KiCad 9/10**, **PlatformIO / STM32CubeIDE**, and **ROS 2 / Gazebo**.
- **Mathematically Verified:** Every actuator torque, battery C-rate, wire gauge (AWG), PCB trace clearance, and URDF inertia tensor is computed deterministically in Python.
- **Production Hardware Feel:** Matte-black ENIG gold multi-board KiCad PCBs populated with real 3D SMD ICs, staggered QFP/WROOM fanout, 45-degree chamfered traces, perimeter EMI ground stitching vias, and watertight AP214 RGB B-Rep STEP solids.

---

## Pipeline Architecture

```mermaid
flowchart LR
    P["User Prompt\n(Robot Concept & Specs)"] --> O["forgebot-orchestrator\nMaster v6.2 Pipeline"]
    O --> S1["Stage 1: forgebot-spec-architect\nTorque/Battery Math + Illustrated Spec PDF"]
    O --> S2["Stage 2: forgebot-cad-studio\nAP214 RGB B-Rep STEP + A3 Blueprint + WRL/OBJ/DXF/STL"]
    O --> S3["Stage 3: forgebot-eda-architect\nMulti-Board ENIG KiCad 9/10 PCBs + Partitioned Schematics + Working PDF"]
    O --> S4["Stage 4: forgebot-firmware-twin\n100 Hz PID C++ Firmware + ROS 2 URDF + Bring-Up"]
    S1 --> Z["Single Downloadable Package\n<robot>_forgebot_v6_package.zip"]
    S2 --> Z
    S3 --> Z
    S4 --> Z
```

---

## The 5 Coordinated Skills

| Skill | Stage | Engineering Responsibility & Output Files |
| :--- | :---: | :--- |
| **`forgebot-orchestrator`** | **Master** | Runs Stages 1-4 in sequence with automated `[PASS]` verification gates and bundles everything into ONE `<robot>_forgebot_v6_package.zip`. |
| **`forgebot-spec-architect`** | **Stage 1** | Deterministic torque/RPM/battery/thermal math + **live local-country web pricing, stock badges & clickable vendor Buy links** + auto-generated 200-DPI architecture/cost charts inside **`01_Design_Spec_and_BOM.pdf`**. |
| **`forgebot-cad-studio`** | **Stage 2** | **Creo Live Simulation FEA-ready** watertight RGB B-Rep Solid **`02_3D_Solid_Creo_FEA.step`** (OpenCASCADE/CadQuery), FEA setup guide, A3 2D Blueprint PDF, `.wrl`, `.obj`+`.mtl`, `.dxf`, `.stl`. |
| **`forgebot-eda-architect`** | **Stage 3** | **Adaptive Board-Count** (1 unified PCB for compact hubs/bots, 2 for rovers/arms, 3+ for humanoids) **Matte-Black ENIG KiCad 9/10 PCBs & Partitioned A3 Schematics** with 0-short DRC + **`03_Electrical_Architecture_and_Working.pdf`** + Master Harness CSV. |
| **`forgebot-firmware-twin`** | **Stage 4** | Pin-synced **`04_Firmware_Main.cpp`** (100 Hz PID, E-Stop ISR, 300 ms watchdog, INA226 telemetry), SI-meter **`04_Digital_Twin.urdf`**, and **`04_ROS2_Bringup.py`**. |

---

## v6.2 Production-Grade KiCad PCB Engine

Built to look and behave like a real commercial robotics controller straight out of KiCad 9/10 3D Viewer:

| Feature | What ForgeBot-OS v6.2 Generates Automatically |
| :--- | :--- |
| **17 Real 3D SMD & THT Packages** | `ESP32-S3-WROOM-1`, `LQFP-48` MCU, `HTSSOP-28` motor/bus drivers, `SOIC-8` IMU/INA226/CAN ICs, `Bourns SRR1260` power inductors, `TO-252` DPAK MOSFETs, `USB-C`, `USB-A`, `RJ45 Ethernet`, `microSD`, `JST-XH` servo ports, `Phoenix 5.08mm` power terminals, `16 MHz 3225` crystal, `0805` SMD passives, `4-LED` status bar, `Test Points`, and `Reset` switch — 100% official `${KICAD9_3DMODEL_DIR}` `.step` models. |
| **Auto-Clustered SMD Passives** | Automatically populates local `100nF` / `10uF` 0805 decoupling capacitors, `4.7k` pull-ups, companion `MP2315` buck controller ICs, and crystal oscillators directly beside every active IC. |
| **Zero-Short 45° Routing** | Staggered QFP/WROOM outward fanout + 45-degree chamfered traces + collision-checked `F.Cu` alleys and `B.Cu` drops enforced by `verify_zero_shorts()` (`0 shorts` hard gate). |
| **Industrial Finish & EMI** | Matte-Black soldermask + **ENIG Gold** copper finish + 3 mm rounded `Edge.Cuts` corners + M3 grounded mounting holes + perimeter GND stitching vias + solid `B.Cu` GND plane. |
| **Partitioned A3 Schematics** | Multi-block bordered functional zones (`POWER INPUT & PROTECTION`, `PROCESSOR & LOGIC CORE`, `ACTUATOR & MOTOR DRIVERS`, `SENSORS & TELEMETRY`) with crisp net labels. |

---

## Creo Live Simulation FEA Workflow

Every Stage 2 package includes a true **OpenCASCADE B-Rep Solid `.step`** (never a facet-only `.stl`/`.wrl`) so Creo Live Simulation runs cleanly:

1. Open **`02_CAD_and_Creo_FEA/02_3D_Solid_Creo_FEA.step`** in **Creo Parametric** (`Solid Geometry` check turns green automatically).
2. Assign material: **Model &rarr; Prepare &rarr; Model Properties &rarr; Material &rarr; Change** &rarr; select `ALUMINUM_6061` (or `ABS`).
3. Switch to the **Live Simulation** tab and apply a **Fixed** constraint to the ground-contact feet or chassis base faces.
4. Add **Gravity (`-Z`)** and a payload **Force**, then click **Simulate** to view real-time Von Mises stress and deformation contours.

---

## Quick Install

Clone the repository and install all 5 skills into your local AI environment in one command:

```bash
git clone https://github.com/Princeyadav6b/testing.git ForgeBot-OS
cd ForgeBot-OS
```

- **Windows (PowerShell):**
  ```powershell
  .\install.ps1
  ```
- **Linux / macOS:**
  ```bash
  chmod +x install.sh && ./install.sh
  ```
- **Cross-Platform Python:**
  ```bash
  python3 install_skills.py
  ```

> **Optional Python Dependencies (for local CAD/PDF generation):**
> ```bash
> pip install reportlab matplotlib cadquery pillow
> ```

---

## Example Prompts

Copy and paste any of these into **Gemini** or **Antigravity** once ForgeBot-OS is installed:

<details open>
<summary><strong>12-DOF Bipedal Humanoid Robot (Full Multi-Board + Creo FEA)</strong></summary>

```text
Use forgebot-orchestrator to design a complete 12-DOF bipedal humanoid robot (650 mm tall, 4.5 kg target mass, 4S LiPo, ESP32-S3 + STM32 motion co-processor, BNO085 IMU + stereo depth camera, 12 high-torque bus servos) and deliver the single v6.2 ZIP package with illustrated Spec PDF (with component photos), Creo Live Simulation FEA-ready colored B-Rep STEP, Multi-Board Matte-Black ENIG KiCad 9/10 PCBs covering all 12 servos and sensors + Electrical Working Guide PDF, and pin-synced firmware + ROS 2 URDF.
```

</details>

<details>
<summary><strong>6-DOF Desktop Robotic Arm (Cobot Manipulator)</strong></summary>

```text
Use forgebot-orchestrator to design a 6-DOF desktop robotic arm (480 mm reach, 1.2 kg payload, 24V power supply, STM32 + CAN bus stepper/servo drivers, aluminum 6061 links) and deliver the complete v6.2 ZIP package for Creo Live Simulation, KiCad 9/10, and ROS 2.
```

</details>

<details>
<summary><strong>4WD Autonomous Off-Road Rover (AMR)</strong></summary>

```text
Use forgebot-orchestrator to design a 4WD outdoor autonomous rover (450 x 350 mm aluminum chassis, 10 kg payload, 6S LiPo, dual BLDC motor drivers, 2D LiDAR + depth camera + RTK GPS) and generate the full v6.2 engineering ZIP package.
```

</details>

---

## Repository Structure

```text
ForgeBot-OS/
├── assets/
│   ├── forgebot_banner.jpg          # Dark-mode hero banner
│   └── forgebot_logo.jpg            # ForgeBot-OS industrial icon
├── skills/
│   ├── forgebot-orchestrator/       # Master 4-stage single-ZIP pipeline
│   ├── forgebot-spec-architect/     # Stage 1: Math + Illustrated Spec & BOM PDF
│   ├── forgebot-cad-studio/         # Stage 2: Creo FEA B-Rep STEP + A3 Blueprint + CAD
│   ├── forgebot-eda-architect/      # Stage 3: Multi-Board ENIG KiCad 9/10 + Working PDF
│   └── forgebot-firmware-twin/      # Stage 4: C++ 100 Hz PID + ROS 2 URDF + Bring-Up
├── install.ps1                      # Windows one-click installer
├── install.sh                       # Linux / macOS installer
├── install_skills.py                # Cross-platform Python skill installer
├── .gitattributes                   # Clean line endings & Linguist config
├── LICENSE                          # MIT License
└── README.md                        # You are here
```

---

<p align="center">
  Built with precision engineering by <a href="https://github.com/Princeyadav6b"><strong>Prince Kumar Yadav</strong></a> &bull; Released under the <a href="LICENSE">MIT License</a>
</p>
