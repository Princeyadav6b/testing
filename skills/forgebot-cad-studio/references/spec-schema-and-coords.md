# ROBOT_SPEC JSON Schema and Coordinate System

Use this schema inside `assets/viewer-template.html` so the Three.js 3D CAD viewer, live parametric editor, 2D SVG blueprint engine, and `.DXF` / `.OBJ` / `.STL` CAD exporters all share one source of truth.

## 1. Coordinate Convention (Right-Handed Robot Frame, 1:1 mm)

- **Origin `(0, 0, 0)`**: Geometric center of the robot projected onto the ground plane (`Z = 0.0 mm`).
- **`+X`**: Forward (front of robot).
- **`+Y`**: Left side of robot.
- **`+Z`**: Upward from ground (`Z = 0.0` is floor contact).

### Mapping Robot Frame <-> Three.js Scene Frame

- **Robot -> Three.js**: `(rx, ry, rz) -> (rx, rz, -ry)`
- **Three.js -> Robot (used for `.STL` / `.OBJ` CAD export)**: `(tx, ty, tz) -> (tx, -tz, ty)`

This ensures exported `.STL` and `.OBJ` files open upright (`+Z` up, 1 unit = 1 mm) in AutoCAD, Creo Parametric, SolidWorks, Blender, and 3D slicers.

## 2. `ROBOT_SPEC` JSON Structure

```json
{
  "name": "4WD Autonomous Delivery Rover",
  "subtitle": "ROS 2 Indoor AMR - 1:1 mm Parametric CAD",
  "units": "mm",
  "projection": "3rd Angle Orthographic",
  "envelope_mm": { "length": 420.0, "width": 395.0, "height": 366.0 },
  "mass_kg": { "dry": 7.0, "loaded": 11.0 },
  "cog_mm": {
    "dry": [0.46, 0.0, 99.9],
    "loaded": [0.29, 0.0, 169.39]
  },
  "key_dims": [
    { "label": "Wheelbase", "value": "240.0 mm" },
    { "label": "Track Width", "value": "360.0 mm" },
    { "label": "Ground Clearance", "value": "28.0 mm" }
  ],
  "parts": [
    {
      "id": "wheel_fl",
      "name": "Front-Left Wheel (100x35)",
      "category": "Drivetrain",
      "style": "wheel",
      "shape": "cylinder",
      "axis": "y",
      "dims": [100.0, 35.0],
      "pos": [120.0, 180.0, 50.0],
      "rot_deg": [0, 0, 0],
      "explode": [0.0, 75.0, 0.0],
      "color": "#272a30",
      "material": "TPU 95A Tread / PETG Hub",
      "mass_kg": 0.22,
      "notes": "OD 100.0 mm, Width 35.0 mm, 6 mm D-shaft hub"
    }
  ]
}
```

## 3. Supported Part Shapes and CAD Styles

- `"shape": "box"` with `dims: [L_x, W_y, H_z]`
- `"shape": "cylinder"` with `dims: [diameter, length]`, `axis: "x" | "y" | "z"`
- Optional `"style"` for richer procedural CAD detail:
  - `"wheel"`: Rubber outer tire + metallic recessed inner rim + center axle hub.
  - `"motor"`: Brushed steel gearbox + dark motor housing + rear encoder cap.
  - `"lidar"`: Base mount + rotating optical turret ring.
  - `"extrusion"`: Brushed metallic aluminum finish + crisp T-slot accent edges.
  - `"pcb"`: Matte green/teal circuit board with metallic mounting standoffs/chips.
  - `"battery"`: Industrial shrink-wrapped cell pack look.
- Optional `"opacity"` (`0.0` to `1.0`, default `1.0`): Use `0.55` for removable payload envelopes or clear shields.
- Optional `"rot_deg": [rx, ry, rz]`: Euler rotation in degrees (robot frame).
