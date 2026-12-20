# 2D Blueprint and CAD Export Standards (AutoCAD & Creo Parametric)

Use these standards when generating 2D SVG blueprints and exporting `.DXF`, `.OBJ`, and `.STL` files from `assets/viewer-template.html`.

## 1. 2D Orthographic Blueprint (SVG)

Every blueprint renders three aligned orthographic projections at a single unified scale (`px/mm`) computed from the active bounding box (Full Assembly or Isolated Part):

1. **Top View (XY Plan)**: Horizontal = `+X`, Vertical = `+Y`.
2. **Side View (XZ Elevation)**: Horizontal = `+X`, Vertical = `+Z` with ground datum `Z = 0.0 mm`.
3. **Front View (YZ Profile)**: Horizontal = `Y`, Vertical = `+Z` with ground datum `Z = 0.0 mm`.

## 2. AutoCAD & Creo Parametric Export Guide

### `.DXF` (2D Orthographic CAD Drawing, 1:1 mm)
- ASCII R12 DXF format with `$INSUNITS` = millimeters (`4`).
- Organized CAD layers:
  - `TOP_VIEW`: 1:1 mm Top (XY) rectangles and circles positioned cleanly above the Side view.
  - `SIDE_VIEW`: 1:1 mm Side (XZ) elevation.
  - `FRONT_VIEW`: 1:1 mm Front (YZ) profile placed to the right of Side view.
  - `CENTERLINES`: Geometric centerlines for each view.
  - `ANNOTATIONS`: View labels and overall millimeter envelope text.
- **Import into AutoCAD**: Open `.dxf` directly (`File -> Open`); all lines and circles are immediately editable 1:1 mm entities.
- **Import into Creo Parametric**: `File -> Open` (choose DXF as Drawing or Sketch) or inside Sketcher use `File System -> Import Data` to pull exact 1:1 mm profiles directly onto a datum plane.

### `.OBJ` (Multi-Part 3D Assembly, 1:1 mm, +Z Up)
- Exports every visible part (or the isolated part) as a distinct named group (`o <part_id>`) using exact millimeter vertices in robot `+Z` up coordinates.
- **Import into Creo Parametric / AutoCAD / Blender**: Preserves part separation so individual components can be hidden, measured, or used as reference geometry.

### `.STL` (3D Solid Mesh, 1:1 mm, +Z Up)
- Exports a clean triangulated ASCII STL of either the Full Assembly or the currently Isolated Part in exact millimeter coordinates.
- Ideal for importing single parts into **Creo Parametric** (`Import -> Facet/STL`), **AutoCAD**, or slicing directly for **FDM 3D printing**.
