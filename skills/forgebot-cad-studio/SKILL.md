---
name: forgebot-cad-studio
description: Step 2 of ForgeBot-OS v9.0 (2.0 to 2.9): Sculpted Industrial CAD (filleted/chamfered non-boxy B-Rep Solid AP214 RGB STEP for Creo Live Simulation FEA), Moving-Parts Kinematics Animation GIF (02_Step2_Moving_Parts_Animation.gif), 4-View CAD Approval Preview PNG (02_Step2_CAD_MultiView_Preview.png), A3 2D Blueprint PDF, WRL, OBJ+MTL, DXF, STL, and Creo FEA Guide. Always show the Step 2 Multi-View PNG + Moving-Parts GIF and ask user approval before Step 3. Zero web app wrapper.
---
# ForgeBot-OS v9.0 - Step 2: Sculpted CAD & Moving-Parts Kinematics Studio (2.0 -> 2.9)

## Step 2 Modules
- **2.0 `cad_20_kinematics_motion_preview.py`**: Renders `02_Step2_CAD_MultiView_Preview.png` (4-panel 3D Iso/Front/Side/Top with orange moving-part highlights) and `02_Step2_Moving_Parts_Animation.gif` (animated joint sweep so the user can inspect moving parts before fabrication).
- **2.1 to 2.9 (`export_cad.py` + `cad_21`..`cad_29`)**: Z-Up datum, sculpted filleted/chamfered CadQuery solids (zero blocky Minecraft boxes), enclosure DFM, brass-insert bosses, AP214 RGB Solid STEP, WRL/OBJ+MTL/STL, R12 DXF, A3 Blueprint PDF, and Creo Live Simulation Guide.

## Interactive Gate
After generating Step 2, always show `02_Step2_CAD_MultiView_Preview.png` and `02_Step2_Moving_Parts_Animation.gif` and ask the user whether the shape and moving parts look good before advancing to Step 3.
