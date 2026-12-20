# Robot Architect Studio (Open-Source AI Robotics Engineering Suite)

An open-source, multi-stage AI Agent Skill suite that turns a plain-English robot prompt into a complete, build-ready engineering package:

1. **Stage 1 — `robot-designer`**: Drivetrain torque/RPM calculations, battery sizing, material selection, 1:1 mm packaging envelope, DFM rules, and full Bill of Materials (BOM).
2. **Stage 2 — `robot-blueprint-viewer`**: Interactive Three.js 3D CAD assembly viewer, live parametric editor, 2D orthographic SVG blueprints, and 1:1 mm **`.DXF`**, multi-part **`.OBJ`**, and **`.STL`** exports for **AutoCAD**, **Creo Parametric**, SolidWorks, and Blender.
3. **Stage 3 — `robot-circuit-architect`**: Power distribution tree, deterministic component-by-component power/thermal/AWG wire-gauge analysis, interactive vector schematic, 2-layer PCB preview, and production-ready **KiCad 8/9/10** wired **`.kicad_sch`** + **3D-populated `.kicad_pcb`** (with official `${KICAD9_3DMODEL_DIR}` `.step` models and `B.Cu` GND plane).
4. **Master Orchestrator — `robot-architect-pipeline`**: Automatically chains Stages `1 -> 2 -> 3` in one prompt and compiles every result into a single **Unified 3-Tab Web Studio** with a central **Download CAD & KiCad** menu.

---

## Repository Structure

```text
robot-architect-studio/
├── README.md
├── LICENSE
├── install_skills.py                              # Universal installer (Antigravity, Claude, Cursor, custom)
├── install.ps1                                    # Windows PowerShell installer
├── install.sh                                     # macOS / Linux installer
├── demo/
│   └── 4wd-delivery-rover-unified-studio.html     # Live 3-Tab Web Studio demo (open in any browser)
└── skills/
    ├── robot-architect-pipeline/                  # Master 1->2->3 orchestrator + 3-Tab Studio template
    ├── robot-designer/                            # Skill 1: Engineering specs, physics scripts, BOM
    ├── robot-blueprint-viewer/                    # Skill 2: 3D/2D CAD viewer + DXF/OBJ/STL exporter
    └── robot-circuit-architect/                   # Skill 3: Schematics, 3D KiCad PCB, power/AWG analyzer
```

---

## Quick Start

### 1. Try the Live 3-Tab Demo Immediately
Double-click `demo/4wd-delivery-rover-unified-studio.html` in any browser to inspect the 4WD Delivery Rover across all 3 tabs and test 1-click `.DXF`, `.OBJ`, `.STL`, `.kicad_sch`, and 3D `.kicad_pcb` downloads.

### 2. Install All 4 Skills (Antigravity / Gemini / Claude / Cursor)

**Windows (PowerShell):**
```powershell
python install_skills.py
```
*(Installs all 4 skills globally into `%USERPROFILE%\.gemini\config\skills\` for Google Antigravity.)*

**Custom Target (Workspace / Claude Code / Cursor):**
```bash
python install_skills.py --target ./.agents/skills
python install_skills.py --target ~/.claude/skills
```

### 3. Open Exported PCB in KiCad 9 / 10 (3D View)
1. Download `.kicad_pcb` from Tab 3 (or the top-right **Download CAD & KiCad** menu).
2. Open it in **KiCad PCB Editor**.
3. Press **`B`** to fill the bottom `B.Cu` GND copper plane.
4. Press **`Alt + 3`** to open KiCad 3D Viewer and inspect all 3D components.

---

## Example Prompt (Full 1 -> 2 -> 3 Pipeline)

> Use `robot-architect-pipeline` to design a 4WD indoor autonomous delivery rover carrying a 4 kg payload at 1.2 m/s for 2 hours runtime using 2020 aluminum extrusion, 3D printed PETG/TPU, Raspberry Pi 5, ESP32-S3, RPLIDAR C1, and 6S2P 21700 Li-ion battery. Run all 3 stages automatically and generate the Unified 3-Tab Web Studio with CAD (DXF/OBJ/STL) and KiCad 3D PCB downloads.

---

## License
MIT License. Free to use, modify, and share.
