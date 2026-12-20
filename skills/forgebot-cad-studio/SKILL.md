---
name: forgebot-cad-studio
description: Stage 2 ForgeBot-OS v8.0 9-Stage CAD & Creo FEA Studio (2.1 to 2.9) that generates Creo Live Simulation FEA-ready full-color B-Rep Solid STEP (.step, ISO-10303-21 AP214 via OpenCASCADE/CadQuery with edge fillets), enclosure DFM checks, fastener/boss specs, A3 2D Orthographic Blueprint PDF, colored VRML 2.0 (.wrl), multi-part OBJ+MTL, 2D DXF, solid STL, and Creo FEA guide via scripts/export_cad.py. Zero web app wrapper. Use whenever the user asks for Creo FEA-ready STEP files, 3D robot CAD, or 2D blueprints. Do not trigger for non-robotics tasks.
---
# ForgeBot-OS v8.0 - Stage 2: CAD & Creo FEA Studio (2.1 -> 2.9)

## 9-Stage Modular Architecture
Run `scripts/export_cad.py` alongside modular sub-stages `cad_21` through `cad_29`:
- **2.1 `cad_21_coordinate_datum.py`**: Right-handed Z-Up millimeter datum, origin grounding, and bounding envelopes.
- **2.2 `cad_22_parametric_primitives.py`**: CadQuery/OpenCASCADE solid boxes, cylinders, and safe vertical-edge fillets.
- **2.3 `cad_23_enclosure_shell_dfm.py`**: Wall-thickness, draft, overhang, and 0.25 mm print-clearance DFM validator.
- **2.4 `cad_24_fasteners_bosses.py`**: M3/M4 brass heat-set insert bosses, standoff clearances, and fastener callouts.
- **2.5 `cad_25_step_brep_exporter.py`**: Full-color ISO-10303-21 AP214 B-Rep Solid `.step` for Creo Live Simulation FEA.
- **2.6 `cad_26_mesh_format_exporters.py`**: Multi-part colored `.wrl`, `.obj`+`.mtl`, and watertight `.stl`.
- **2.7 `cad_27_dxf_orthographic.py`**: 1:1 mm ASCII R12 2D DXF with TOP/SIDE/FRONT layers.
- **2.8 `cad_28_blueprint_a3_pdf.py`**: A3 2D Engineering Blueprint PDF with orthographic views, title block, and parts schedule.
- **2.9 `cad_29_creo_fea_guide.py`**: Generates `02_Creo_Live_Simulation_Guide.txt` (4-click Solid STEP -> Material -> Fixed -> Load -> Simulate).

## Rules
1. Always verify `MANIFOLD_SOLID_BREP` exists in `02_3D_Solid_Creo_FEA.step`.
2. Never generate HTML or web app wrappers.
