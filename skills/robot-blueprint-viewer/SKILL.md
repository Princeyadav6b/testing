---
name: robot-blueprint-viewer
description: Generates a studio-grade, interactive single-file web 3D CAD assembly viewer, live parametric editor, and 2D orthographic engineering blueprint from any robot design specification (such as output from robot-designer). Renders exact decimal-mm parts in Three.js (3D) and vector SVG (2D Top, Front, and Side views with dimension lines), lets users edit part dimensions/positions live in the browser, and exports 1:1 mm DXF (AutoCAD/Creo 2D), STL, and multi-part OBJ (Creo Parametric/AutoCAD/Blender 3D) files. Use whenever the user asks to visualize, preview, edit, or render a robot design in 3D and 2D, create an interactive robot blueprint, inspect individual parts separately and together, or export robot CAD files for AutoCAD or Creo Parametric. Do not trigger for designing a robot from scratch without visual output (use robot-designer first), or for non-robotics web apps.
---

# Robot Blueprint Viewer

Turns any robot engineering specification into a sleek, industrial CAD studio HTML web app with a 1:1 millimeter Three.js 3D viewer, live in-browser parametric part editing, a crisp vector SVG 2D orthographic blueprint sheet, and direct CAD exports (`.DXF`, `.STL`, `.OBJ`, `.SVG`) for AutoCAD and Creo Parametric.

## When to Use

- User has a robot design (from `robot-designer` or their own dimensional spec) and wants a studio-quality interactive 3D and 2D web viewer.
- User wants to inspect every robot part individually ("alag alag") as well as assembled and exploded ("ek sath").
- User wants to tweak part dimensions, positions, or colors interactively in the browser and immediately see updated 3D geometry, 2D blueprints, and recalculated CoG.
- User wants to export exact 1:1 mm `.DXF` (2D CAD), `.STL` (3D solid mesh), or multi-part `.OBJ` (named assembly groups) to import and edit further in AutoCAD, Creo Parametric, SolidWorks, or Blender.

## Studio UI and Visual Design Standards

- **Aesthetic**: Industrial CAD studio dark theme using Obsidian/Graphite surfaces (`#0b0d11`, `#12151c`, `#1a1f29`) with warm Copper/Amber (`#f59e0b`, `#d97706`) and Titanium Slate (`#e2e8f0`) accents. Avoid generic flat blue UI palettes.
- **Lighting and Realism**: Use 3-point studio lighting + HemisphereLight + ACESFilmic tone mapping + soft ground contact shadows (`PCFSoftShadowMap`). Render recognizable mechanical geometry (wheels with rubber tread + metallic rim hub, motors with gearbox + body + encoder cap, LiDAR turret, brushed aluminum sheen for extrusions) instead of flat featureless primitives.
- **Strict View Isolation**: Never stack 3D and 2D panes vertically when only one mode is active. Enforce strict `display: none !important` on hidden panes so `3D View`, `2D Blueprint`, and `Split (3D + 2D)` switch cleanly.
- **Language**: Keep all UI labels, tooltips, inspector fields, and blueprint annotations in clean English.

## Workflow

### Step 1: Extract and Normalize the Robot Specification

Read `references/spec-schema-and-coords.md` for the exact JSON schema and coordinate convention.

- Parse all dimensions in **decimal millimeters (mm)** and **kilograms (kg)**.
- Normalize every component to a right-handed robot coordinate frame (`+X` forward, `+Y` left, `+Z` upward from `Z = 0.0 mm` ground plane).
- Separate the robot into individual, selectable parts grouped by subsystem (`Chassis`, `Drivetrain`, `Power`, `Electronics`, `Sensors`, `Payload`, `Protection`). Tag specialized parts with `"style"` (`"wheel"`, `"motor"`, `"lidar"`, `"extrusion"`, `"pcb"`, `"battery"`) so the 3D builder renders detailed CAD geometry.
- Assign logical `explode` vectors `[ex, ey, ez]` (mm) so the Explode slider separates every layer cleanly along its true assembly axis.

### Step 2: Verify Dimensional Consistency

- Verify wheel bottoms touch `Z = 0.0 mm` (`wheel_center_z = wheel_diameter / 2`).
- Check for unintended solid overlaps between battery bay, motors, frame rails, and electronics decks; call out any tight clearances in part notes.
- Include `dry_cog_mm` and `loaded_cog_mm` for accurate CoG visualization.

### Step 3: Build the Self-Contained Interactive CAD Studio HTML

Read `assets/viewer-template.html` and `references/cad-blueprint-standards.md`.

- Start from `assets/viewer-template.html` and replace the `ROBOT_SPEC` JSON block with the full robot data.
- Preserve every studio capability:
  - **View Modes**: `3D View`, `2D Blueprint`, and `Split (3D + 2D)`.
  - **Full Assembly + Individual Part Isolation**: Left Parts Tree with subsystem filters, search, visibility toggles, and click-to-isolate (synced across 3D, 2D, and CAD exports).
  - **Live Parametric Editing**: Right Inspector provides live numeric inputs (`L, W, H` or `OD, Length`, `X, Y, Z`, `RX, RY, RZ`, `mass_kg`, `color`) that update the 3D viewport, 2D SVG blueprint, bounding envelope, and CoG in real time, plus `Reset Part` and `Reset All`.
  - **Direct AutoCAD & Creo Parametric Exports**:
    - `Export DXF`: 1:1 mm ASCII R12 DXF with Top, Side, and Front orthographic layers (`TOP_VIEW`, `SIDE_VIEW`, `FRONT_VIEW`, `CENTERLINES`, `ANNOTATIONS`) ready to open in AutoCAD or import into Creo Parametric.
    - `Export OBJ`: Multi-part 1:1 mm 3D assembly in Z-up robot coordinates with named `o <part_id>` groups so every part imports separately into Creo Parametric, AutoCAD, or Blender.
    - `Export STL`: 1:1 mm Z-up solid mesh of either the Full Assembly or the currently Isolated Part for Creo Parametric, AutoCAD, or 3D printer slicers.
    - `Export SVG` & `Print / PDF`: Crisp vector 2D engineering blueprint sheet.

### Step 4: Deliver and Verify

- Save as `<robot-name>-cad-blueprint.html` (present via `google:show_file` in Gemini Canvas; open/preview in browser in Antigravity).
- Summarize modeled part count, overall envelope (mm), and confirm which CAD export formats (`.DXF`, `.OBJ`, `.STL`, `.SVG`) are ready for AutoCAD / Creo Parametric import.

## Gotchas

- **Export coordinate system**: Three.js renders with `+Y` up, while AutoCAD, Creo Parametric, and 3D slicers expect robot `+Z` up. Always convert exported `.STL` and `.OBJ` vertices back to robot `(X, Y, Z)` millimeter coordinates before writing the file.
- **Broken view switching**: Do not override `.pane.hidden` with `display: flex` or `display: grid`; keep `.pane.hidden { display: none !important; }` so 2D never leaks underneath 3D mode.
- **Live edit sync**: Whenever a user edits a part's dimensions or position in the inspector, rebuild that part's 3D geometry/edges, recalculate the robot envelope and CoG, and re-render the 2D SVG immediately.
- **Monolithic parts**: Never merge all 2020 rails or wheels into one single entry; keep each distinct physical component separate so individual part isolation and `.OBJ` named-group export stay clean.
