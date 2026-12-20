---
name: forgebot-orchestrator
description: Master ForgeBot-OS v9.0 interactive Step-by-Step autonomous robotics engineering orchestrator (Step 0 to Step 5 across 7 coordinated skills and 53 deterministic Python modules). ALWAYS works step-by-step: after EACH Step, generates and displays a visual Preview Image or Moving-Parts Animation GIF to the user and asks for approval ("Design pasand aaya ya kuch change karna hai? Next Step par badhein?") before advancing to the next Step, and finally bundles every approved Step into ONE downloadable ZIP (<robot>_forgebot_v9_package.zip). NEVER generates HTML or web apps. Use whenever the user asks to design a complete robot or hardware product end-to-end with ForgeBot-OS.
---
# ForgeBot-OS v9.0 - Interactive Step-by-Step Orchestrator (Step 0 -> Step 5)

## Mandatory Interactive Step-by-Step Approval Protocol
Always label every main stage as **Step 0, Step 1, Step 2, Step 3, Step 4, Step 5** and **PAUSE FOR USER APPROVAL AFTER EACH STEP** (unless the user explicitly asks to run all steps nonstop in one shot):

1. **Step 0 (`forgebot-build-mode-advisor`, 0.1 -> 0.5)**: Ask the user whether they want:
   - **Option A (`cots_assemble`)**: Buy ready-made online electronics modules + 3D-print only the body/frame + plug-and-play wiring (`03_COTS_Module_Wiring_Guide.md`, zero SMD soldering).
   - **Option B (`custom_scratch`)**: Full custom bare-IC SMD PCB from scratch (KiCad 9/10 + JLCPCB CPL) + custom CAD/Creo FEA.
   - **Option C (`hybrid_shield`)**: Buy core online modules + simple custom header-only carrier PCB.
2. **Step 1 (`forgebot-spec-architect`, 1.0 -> 1.9)**: Run Pre-Design & Post-Design Physics Verification (`spec_10_physics_verifier.py`), live local-country market BOM pricing, and show **`01_Step1_Physics_and_Concept_Preview.png`** in chat. Ask the user if Step 1 physics & BOM look good before proceeding to Step 2.
3. **Step 2 (`forgebot-cad-studio`, 2.0 -> 2.9)**: Generate sculpted filleted/chamfered B-Rep CAD (`02_3D_Solid_Creo_FEA.step`, `.stl`, `.dxf`, A3 Blueprint PDF) PLUS **`02_Step2_CAD_MultiView_Preview.png`** and **`02_Step2_Moving_Parts_Animation.gif`** so the user can visually inspect the 3D shape AND moving joints! Show both previews and ask for approval before Step 3.
4. **Step 3 (`forgebot-eda-architect`, 3.0 -> 3.9)**: Generate adaptive KiCad 9/10 PCBs & Schematics (or COTS Module Wiring Guide) PLUS **`03_Step3_PCB_Layout_Preview.png`**. Show preview and ask for approval before Step 4.
5. **Step 4 (`forgebot-firmware-twin`, 4.1 -> 4.9)**: Generate pin-synced `04_Firmware_Main.cpp`, `04_platformio.ini`, `04_Digital_Twin.urdf`, and `04_ROS2_Bringup.py`. Present pinout & control summary and ask for approval before Step 5.
6. **Step 5 (`forgebot-manufacturing-qa`, 5.1 -> 5.9)**: Generate mode-aware `05_Manufacturing_and_Bringup_Playbook.pdf` + `05_Smoke_Test_Checklist.md`, run `scripts/run_forgebot.py` to bundle all approved Steps into ONE final verified ZIP, and deliver it via `google:show_file`.

## Strict Rules
- NEVER generate HTML or web app wrappers.
- NEVER use old v5.2 `robot-*` scripts; always use `forgebot-*` v9.0 scripts.
