---
name: forgebot-spec-architect
description: Step 1 of ForgeBot-OS v9.7 (1.0 to 1.9): Archetype-aware Pre-Design & Post-Design Physics Verifier (multirotor Thrust-to-Weight TWR & hover throttle, cobot full-reach torque & base overturning moment, humanoid knee torque & ZMP tipping angle, rover slope gradeability, 3D CoM stability) + Analytical FEA Structural Bending Stress & Deflection Estimator (7 engineering materials) + live local-country market BOM pricing, 200-DPI Matplotlib charts, 5-panel Step 1 Approval Preview PNG (01_Step1_Physics_and_Concept_Preview.png), and 01_Design_Spec_and_BOM.pdf. Always show the Step 1 preview image and ask user approval before moving to Step 2.
---
# ForgeBot-OS v9.7 - Step 1: Physics-First Spec, FEA Stress & Live Market BOM (1.0 -> 1.9)

## Core Upgrades in v9.7
- **1.0 `spec_10_physics_verifier.py`**:
  - Archetype-aware Pre-Design Physics: `multirotor` (TWR, hover throttle %, disk loading, hover flight time), `cobot_arm` (full-reach gravity + dynamic shoulder torque, base overturning moment), `humanoid` (single-stance knee/hip torque SF, ZMP stability), `rover` (slope gradeability deg, wheel torque SF, runtime).
  - Analytical Structural FEA (`run_fea_structural_estimate`): Euler-Bernoulli Von Mises bending stress (MPa), tip deflection (mm), and Safety Factor across 7 materials (`6061-T6 Aluminum`, `7075-T6 Aluminum`, `Carbon Fiber T700`, `304 Stainless Steel`, `PA12-CF Nylon`, `PETG-CF`, `PLA+`).
  - Post-Design 3D CoM & Static Tipping Angle (`tipping_angle_deg`) from CAD part masses and support polygon.
  - 5-Panel Engineering Dashboard PNG (`01_Step1_Physics_and_Concept_Preview.png`).
- **CLI Calculator (`sizing_calculator.py`)**: Supports `wheel`, `arm`, `drone`, `fea`, and `battery` subcommands.
- **1.1 to 1.9 (`export_design_pdf.py`)**: Mission profile, kinematics/dynamics, battery, thermal, DFM materials, compute/sensor matrix, live local-country market BOM, Matplotlib charts, and `01_Design_Spec_and_BOM.pdf`.

## Interactive Gate
After generating Step 1, always display `01_Step1_Physics_and_Concept_Preview.png` and ask the user to approve Step 1 before advancing to Step 2.
