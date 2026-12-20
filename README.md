<p align="center">
  <img src="assets/forgebot_banner.jpg" alt="ForgeBot-OS v9.0 Banner" width="100%" />
</p>

<p align="center">
  <img src="assets/forgebot_logo.jpg" alt="ForgeBot-OS Logo" width="120" />
</p>

<h1 align="center">ForgeBot-OS v9.0</h1>

<p align="center">
  <b>Interactive Step-by-Step Autonomous Robotics & Hardware Engineering Skill Suite</b><br/>
  <i>Step 0 Build-Mode Gate -> Pre/Post Physics Verification -> Sculpted CAD + Moving-Parts Animation GIF -> Visual Approval After Every Step -> ONE Final ZIP</i>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Version-v9.0.0-0284C7?style=for-the-badge" alt="Version v9.0.0" />
  <img src="https://img.shields.io/badge/Workflow-Interactive%20Step--by--Step-10B981?style=for-the-badge" alt="Step-by-Step" />
  <img src="https://img.shields.io/badge/Modules-53%20Python%20Engines-F59E0B?style=for-the-badge" alt="53 Modules" />
  <img src="https://img.shields.io/badge/Physics-Pre%20%26%20Post%20CoM%20%2B%20Torque-EF4444?style=for-the-badge" alt="Physics" />
  <img src="https://img.shields.io/badge/Kinematics-Moving--Parts%20GIF-8B5CF6?style=for-the-badge" alt="Moving Parts GIF" />
  <img src="https://img.shields.io/badge/License-MIT-334155?style=for-the-badge" alt="MIT License" />
</p>

---

## NEW in ForgeBot-OS v9.0

1. **Interactive Step-by-Step Approval Workflow (`Step 0` -> `Step 5`)**: No more blind black-box ZIP dumps! After every Step, ForgeBot-OS renders a high-resolution **Preview Image or Animated GIF** and asks *"Design pasand aaya ya kuch change karna hai?"* before moving to the next Step — delivering ONE final verified ZIP once every Step is approved.
2. **Pre-Design & Post-Design Physics Verification (`Step 1.0`)**: Checks actuator torque safety factor, battery C-rate, runtime, 3D Center of Mass (CoM), and static support-polygon tipping margin BEFORE and AFTER CAD design, shown on `01_Step1_Physics_and_Concept_Preview.png`.
3. **Sculpted Non-Boxy CAD + Moving-Parts Kinematics Animation GIF (`Step 2.0` & `2.2`)**: Upgraded CadQuery solids with industrial fillets & chamfers (zero Minecraft blocky boxes) PLUS an automatic 18-frame **`02_Step2_Moving_Parts_Animation.gif`** and 4-panel **`02_Step2_CAD_MultiView_Preview.png`** so you can watch every moving arm, leg, wheel, or turret sweep before printing!
4. **Step 3 Visual PCB Preview (`Step 3.0`)**: Instant high-contrast **`03_Step3_PCB_Layout_Preview.png`** with 0-short DRC verification alongside KiCad 9/10 3D STEP PCBs (or `03_COTS_Module_Wiring_Guide.md` in Online Buy & Assemble mode).

---

## Complete Step-by-Step Architecture (7 Skills | 53 Modules)

| Step | Skill | Sub-Modules | Visual Approval Preview & Key Outputs |
| :---: | :--- | :---: | :--- |
| **Master** | **`forgebot-orchestrator`** | Pipeline | Coordinates Step 0 to Step 5 with user approval gates -> ONE final `<robot>_forgebot_v9_package.zip` |
| **Step 0** | **`forgebot-build-mode-advisor`** | `0.1` -> `0.5` | Asks user: Online Buy & Assemble (`cots_assemble`), Full Custom Scratch PCB (`custom_scratch`), or Hybrid Shield (`hybrid_shield`) |
| **Step 1** | **`forgebot-spec-architect`** | `1.0` -> `1.9` | **`01_Step1_Physics_and_Concept_Preview.png`** (Pre/Post Physics + CoM Stability + Torque Margin) + `01_Design_Spec_and_BOM.pdf` |
| **Step 2** | **`forgebot-cad-studio`** | `2.0` -> `2.9` | **`02_Step2_CAD_MultiView_Preview.png`** + **`02_Step2_Moving_Parts_Animation.gif`** + Creo FEA AP214 B-Rep `.step` + A3 Blueprint + `.stl`/`.dxf`/`.wrl`/`.obj` |
| **Step 3** | **`forgebot-eda-architect`** | `3.0` -> `3.9` | **`03_Step3_PCB_Layout_Preview.png`** + KiCad 9/10 0-short 3D `.kicad_pcb`/`.kicad_sch` + JLCPCB CPL + `03_COTS_Module_Wiring_Guide.md` |
| **Step 4** | **`forgebot-firmware-twin`** | `4.1` -> `4.9` | Pin-synced `04_Firmware_Main.cpp` (100 Hz PID, E-Stop ISR, 300 ms watchdog), `04_platformio.ini`, ROS 2 `04_Digital_Twin.urdf` & `04_ROS2_Bringup.py` |
| **Step 5** | **`forgebot-manufacturing-qa`** | `5.1` -> `5.9` | Mode-aware `05_Manufacturing_and_Bringup_Playbook.pdf` (3D-print/CNC slicer, PCBA/COTS prep, SOP, bench PSU smoke-test, FMEA) + `05_Smoke_Test_Checklist.md` |

---

## Quick Install

- **Windows (PowerShell)**: `./install.ps1`
- **Linux / macOS**: `./install.sh`
- **Cross-Platform Python**: `python3 install_skills.py`

---

## License

Released under the [MIT License](LICENSE). Built with passion for open-source robotics and hardware engineering.
