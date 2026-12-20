---
name: forgebot-spec-architect
description: Step 1 of ForgeBot-OS v9.0 (1.0 to 1.9): Pre-Design & Post-Design Physics Verifier (CoM stability, tipping margin, torque safety factor, battery C-rate), live local-country market BOM pricing with clickable vendor buy links, 200-DPI Matplotlib charts, visual Step 1 Approval Preview PNG (01_Step1_Physics_and_Concept_Preview.png), and 01_Design_Spec_and_BOM.pdf. Always show the Step 1 preview image and ask user approval before moving to Step 2.
---
# ForgeBot-OS v9.0 - Step 1: Physics-First Spec & Live Market BOM (1.0 -> 1.9)

## Step 1 Modules
- **1.0 `spec_10_physics_verifier.py`**: Runs Pre-Design Physics (torque safety factor, battery C-rate, runtime, payload ratio) and Post-Design Physics (3D Center of Mass, support polygon tipping margin) and renders `01_Step1_Physics_and_Concept_Preview.png`.
- **1.1 to 1.9 (`export_design_pdf.py`)**: Mission profile, kinematics/dynamics, battery, thermal, DFM materials, compute/sensor matrix, live local-country market BOM, Matplotlib charts, and `01_Design_Spec_and_BOM.pdf`.

## Interactive Gate
After generating Step 1, always display `01_Step1_Physics_and_Concept_Preview.png` and ask the user to approve Step 1 before advancing to Step 2.
