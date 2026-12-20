---
name: robot-architect-pipeline
description: Master end-to-end robotics engineering orchestrator that automatically executes all three robot skills in sequence (1. robot-designer engineering spec and BOM, 2. robot-blueprint-viewer 3D/2D CAD with AutoCAD/Creo DXF/OBJ/STL exports, and 3. robot-circuit-architect schematic, 3D-populated KiCad 8/9/10 PCB, and power/AWG analysis) and compiles every output into a single Unified 3-Tab Robot Architect Studio web app with a central Download Center. Use whenever the user asks to design a complete robot end-to-end with mechanical CAD, 3D/2D blueprints, and KiCad circuits/PCBs in one workflow. Do not trigger for single-stage requests that only want one isolated step.
---

# Robot Architect Pipeline (End-to-End 1 -> 2 -> 3 Suite)

Automatically orchestrates the complete three-stage robotics engineering pipeline from a single user prompt and delivers one unified, interactive 3-Tab Web Studio (`<robot-name>-unified-studio.html`) containing every calculation, 3D/2D CAD model, KiCad schematic/PCB, and download button.

## When to Use

- User asks to design a complete robot from scratch including mechanical specs, 3D/2D CAD blueprints (for AutoCAD / Creo Parametric / Blender), and complete KiCad electrical schematics + 3D PCBs in one go.
- User wants all three skills (`robot-designer`, `robot-blueprint-viewer`, `robot-circuit-architect`) to run automatically 1 by 1 and present all outputs inside one unified 3-tab web app.

## Automatic 3-Stage Workflow

Execute all three stages sequentially without stopping between stages unless a critical mission constraint is impossible to infer:

### Stage 1: Mechanical, Drivetrain, Power & BOM Design (`robot-designer`)

- Apply `robot-designer` engineering formulas and run `robot-designer/scripts/robot_calculator.py` when Python is available.
- Produce `DESIGN_SPEC` JSON containing: mission profile, KPI cards (payload, mass, speed, continuous/peak power, runtime, torque safety factor), 1:1 mm dimensional envelope, subsystem Z-stacking zones, material/DFM table, and complete Bill of Materials (`bom`).

### Stage 2: 3D CAD Assembly & 2D Orthographic Blueprint (`robot-blueprint-viewer`)

- Convert Stage 1 dimensions into `ROBOT_SPEC` JSON using exact decimal millimeters (`+X` forward, `+Y` left, `+Z` up from `Z = 0.0 mm` ground plane).
- Separate every physical component into individual selectable parts with logical `explode` vectors and CAD styles (`extrusion`, `wheel`, `motor`, `lidar`, `pcb`, `battery`).
- Inject `ROBOT_SPEC` into `robot-blueprint-viewer/assets/viewer-template.html` so Tab 2 delivers live 3D inspection, parametric editing, 2D SVG blueprints, and 1-click `.DXF`, `.OBJ`, and `.STL` exports for AutoCAD & Creo Parametric.

### Stage 3: Electrical Schematic, 3D KiCad PCB & Power Budget (`robot-circuit-architect`)

- Convert Stage 1 electrical components into `CIRCUIT_SPEC` JSON with discrete protection parts (main fuse `F1`, E-stop `SW1`, TVS diode `D1`, bulk caps `C1..Cn`, I2C pull-ups, star ground `J2`) and run `robot-circuit-architect/scripts/electrical_analyzer.py` when available.
- Inject `CIRCUIT_SPEC` into `robot-circuit-architect/assets/circuit-studio-template.html` so Tab 3 delivers the interactive schematic, 2-layer PCB preview, power/thermal/AWG dashboard, and 1-click KiCad 8/9/10 `.kicad_sch`, 3D-populated `.kicad_pcb` (with `${KICAD9_3DMODEL_DIR}` `.step` models and `B.Cu` GND plane), `.net`, and `.csv` exports.

### Stage 4: Assemble the Unified 3-Tab Web Studio

Read `assets/unified-robot-studio.html`.

- Inject `DESIGN_SPEC` (Tab 1), the populated CAD studio HTML string `CAD_STUDIO_HTML` (Tab 2), and the populated Circuit studio HTML string `EDA_STUDIO_HTML` (Tab 3) into `assets/unified-robot-studio.html`.
- Save as `<robot-name>-unified-studio.html` and present it to the user (via `google:show_file` in Gemini Canvas or open in browser locally).
- Provide a concise summary of all 3 stages and remind the user they can download `.md`, `.csv`, `.dxf`, `.obj`, `.stl`, `.kicad_sch`, and `.kicad_pcb` directly from the top-right **Download CAD & KiCad** menu.

## Gotchas

- **Script tag escaping**: When embedding `CAD_STUDIO_HTML` and `EDA_STUDIO_HTML` as JS string literals inside `unified-robot-studio.html`, always escape closing script tags as `<\/script>` so the outer HTML parser does not terminate early.
- **Keep all UI labels in clean English**: Even if the user chats in another language, keep all studio tabs, CAD annotations, schematic labels, and BOM headers in crisp technical English.
- **No missing 3D KiCad models**: Ensure every PCB footprint uses official KiCad 9/10 `.step` models (`${KICAD9_3DMODEL_DIR}/.../*.step`) and remind the user to press `B` (Fill Zones) and `Alt+3` (3D Viewer) in KiCad.
