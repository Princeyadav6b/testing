---
name: forgebot-cad-studio
description: Stage 2 ForgeBot-OS v6.0 CAD & FEA solid geometry generator that outputs Creo Live Simulation FEA-ready full-color B-Rep Solid STEP (.step, ISO-10303-21 AP214 via OpenCASCADE/CadQuery), Creo Live Simulation setup guide, A3 2D Orthographic Blueprint PDF, colored VRML 2.0 (.wrl), colored multi-part OBJ+MTL, 2D DXF, and solid STL directly via scripts/export_cad.py with ZERO web app wrapper. Use whenever the user asks for Creo Parametric FEA-ready STEP files, colored 3D robot CAD, or 2D AutoCAD/Creo blueprints. Do not trigger for non-robotics tasks.
---

# ForgeBot CAD Studio (Stage 2 - Creo FEA Solid STEP & Blueprints)

Converts `cad.json` directly into **Creo Live Simulation FEA-ready B-Rep Solid `.step`** with full per-part RGB colors, plus A3 Blueprint PDF, `.wrl`, `.obj`+`.mtl`, `.dxf`, and `.stl`.

## ABSOLUTE RULES

- **NEVER generate an HTML web app or stub 2-triangle mesh.** Always run `scripts/export_cad.py`.
- **Always emit `02_3D_Solid_Creo_FEA.step`**: `.stl`, `.obj`, and `.wrl` are facet meshes that cannot run Creo Live Simulation. Only `MANIFOLD_SOLID_BREP` `.step` imports as true Solid Geometry in Creo Parametric.

## Workflow

```bash
python3 export_cad.py --cad cad.json --step 02_3D_Solid_Creo_FEA.step --pdf 02_Engineering_Blueprint_2D.pdf --wrl 02_3D_Colored_Creo.wrl --obj 02_3D_CAD_Assembly.obj --dxf 02_2D_Blueprint_AutoCAD_Creo.dxf --stl 02_3D_Solid_Mesh.stl
```
