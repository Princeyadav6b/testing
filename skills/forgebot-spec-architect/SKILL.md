---
name: forgebot-spec-architect
description: Stage 1 ForgeBot-OS v6.0 robotics engineering architect that calculates actuator torque, RPM, battery Wh/C-rate, thermal budgets, materials/DFM, full actuator/sensor inventory, step-by-step circuit-working explanations, and generates an illustrated multi-page Engineering Design Spec & BOM PDF (01_Design_Spec_and_BOM.pdf) with real hardware component photos via scripts/export_design_pdf.py. Use whenever the user asks to design, size, or specify a robot or generate a detailed illustrated robotics engineering PDF. Do not trigger for software-only AI questions.
---

# ForgeBot Spec Architect (Stage 1 - Illustrated Engineering Dossier)

Turns a robot concept into a mathematically verified engineering dossier (`01_Design_Spec_and_BOM.pdf`) with real component photos, full sizing calculations, circuit-working explanation, 1:1 mm dimensions, DFM rules, and costed BOM.

## Workflow

1. Run `scripts/sizing_calculator.py` for deterministic torque, RPM, and battery Wh/Ah math.
2. Populate `design.json` with `summary`, `kpis`, `component_gallery` (including local `image_path` photos of real hardware parts), `calculations`, `circuit_working` (step-by-step power, control, actuator, and safety working explanation), `envelope`, `subsystems`, `materials`, and complete `bom`.
3. Run `scripts/export_design_pdf.py --design design.json --pdf 01_Design_Spec_and_BOM.pdf`.
