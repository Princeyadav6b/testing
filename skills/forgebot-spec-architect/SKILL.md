---
name: forgebot-spec-architect
description: Stage 1 ForgeBot-OS v8.0 9-Stage Robotics Spec & BOM Architect (1.1 to 1.9) that calculates mission envelopes, kinematics/torque, battery Wh/C-rate, thermal budgets, DFM materials, compute/sensor matrices, live local-country market prices with direct vendor purchase URLs, auto-generated Matplotlib charts, and compiles 01_Design_Spec_and_BOM.pdf via scripts/export_design_pdf.py. Use whenever the user asks to design, size, or specify a robot or generate an illustrated robotics engineering dossier. Do not trigger for software-only AI questions.
---
# ForgeBot-OS v8.0 - Stage 1: Spec & BOM Architect (1.1 -> 1.9)

## 9-Stage Modular Architecture
Run `scripts/export_design_pdf.py` (which chains `spec_11` through `spec_19`):
- **1.1 `spec_11_mission_requirements.py`**: Mission profile, payload/speed/runtime envelopes, and compliance targets.
- **1.2 `spec_12_kinematics_dynamics.py`**: Deterministic wheel/joint torque, RPM, power, and safety-factor sizing.
- **1.3 `spec_13_power_battery_engine.py`**: Battery pack Wh, voltage rails, peak C-rate, and runtime verification.
- **1.4 `spec_14_thermal_dissipation.py`**: Steady-state & peak heat dissipation, heatsink/airflow sizing.
- **1.5 `spec_15_material_dfm_selector.py`**: Structural chassis material selection and DFM wall/tolerance rules.
- **1.6 `spec_16_compute_sensor_matrix.py`**: MCU/SBC compute allocation, bus mapping, and sensor fusion budget.
- **1.7 `spec_17_live_market_bom.py`**: Live local-country market pricing (e.g. INR on Robu.in, Evelta, Mouser India), stock badges, and clickable vendor buy links.
- **1.8 `spec_18_visual_chart_engine.py`**: Auto-generates 200-DPI Matplotlib Architecture & Cost Distribution charts.
- **1.9 `spec_19_dossier_pdf_compiler.py`**: Compiles `01_Design_Spec_and_BOM.pdf` with real hardware photos and charts.

## Rules
1. Always perform live web searches for real local-country component prices, stock status, and direct vendor URLs before populating `design_spec.json`.
2. Never generate HTML or web app wrappers. Output `01_Design_Spec_and_BOM.pdf`.
