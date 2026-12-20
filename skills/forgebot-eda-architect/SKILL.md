---
name: forgebot-eda-architect
description: Step 3 of ForgeBot-OS v9.0 (3.0 to 3.9): Pro-EDA KiCad 9/10 electrical architect with Step 3 PCB Visual Approval Preview PNG (03_Step3_PCB_Layout_Preview.png), adaptive board count (1 unified PCB for hubs/SBCs, 2 for rovers/arms, 3+ for humanoids), flush perimeter-edge I/O, 100% verified official KiCad 9 3D STEP models, dense SMD sub-circuits, dual-layer GND pours, 45-deg 0-short routing, partitioned A3 schematics, JLCPCB CPL CSV, and 03_Electrical_Architecture_and_Working.pdf. Always show the Step 3 preview PNG and ask user approval before Step 4. Never generates HTML or web apps.
---
# ForgeBot-OS v9.0 - Step 3: Pro-EDA KiCad 9/10 & COTS Wiring (3.0 -> 3.9)

## Step 3 Modules
- **3.0 `eda_30_pcb_preview_png.py`**: Renders `03_Step3_PCB_Layout_Preview.png` (matte-black/emerald solder mask, gold ENIG pads, perimeter connectors, 0-short DRC badge) for user approval.
- **3.1 to 3.9 (`export_kicad.py` + `eda_31`..`eda_39`)**: Adaptive board architecture, dense SMD sub-circuits, 100% verified KiCad 9 3D STEP models, perimeter placer, dual-layer GND pours + EMI vias, 45-deg 0-short router, partitioned A3 schematics, DRC/ERC verifier, JLCPCB CPL CSV, and Electrical Working PDF.

## Interactive Gate
After generating Step 3, always show `03_Step3_PCB_Layout_Preview.png` (and `03_COTS_Module_Wiring_Guide.md` in `cots_assemble` mode) and ask the user for approval before advancing to Step 4.
