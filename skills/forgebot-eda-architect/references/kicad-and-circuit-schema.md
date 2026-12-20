# CIRCUIT_SPEC Schema, KiCad 8/9 Schematic & PCB Export Reference

Use this schema for both `scripts/electrical_analyzer.py` and `assets/circuit-studio-template.html`.

## 1. `CIRCUIT_SPEC` JSON Structure

```json
{
  "name": "4WD Autonomous Delivery Rover - Power & Control PCB",
  "subtitle": "6S 22.2V Motor Bus + 5.1V Compute + 3.3V Control | KiCad 8/9 Schematic & PCB",
  "pcb_mm": { "width": 130, "height": 95 },
  "battery": {
    "name": "6S2P 21700 Li-ion Pack",
    "nominal_v": 22.2,
    "full_v": 25.2,
    "capacity_ah": 10.0,
    "dod": 0.80
  },
  "converters": [
    { "id": "BUCK1", "name": "5.1V 8A Sync Buck", "in_rail": "VBATT_22V", "out_rail": "V5_SBC", "out_v": 5.1, "max_a": 8.0, "efficiency": 0.88 }
  ],
  "components": [
    {
      "id": "BATT1",
      "ref": "J1",
      "name": "XT60 6S Battery Input",
      "category": "Power",
      "zone": 1,
      "rail": "VBATT_22V",
      "voltage_v": 22.2,
      "cont_a": 0.0,
      "peak_a": 0.0,
      "is_source": true,
      "pos": [60, 140],
      "pins": ["VBATT+", "GND"],
      "notes": "22.2V nom / 25.2V full, 10Ah (222 Wh), 40A BMS"
    }
  ],
  "wires": [
    {
      "net": "VBATT_RAW",
      "type": "hv",
      "from": "BATT1.VBATT+",
      "to": "FUSE1.IN",
      "voltage_v": 22.2,
      "max_a": 30.0,
      "length_m": 0.15,
      "awg": "12 AWG",
      "color": "Red"
    }
  ]
}
```

## 2. KiCad 8/9 `.kicad_sch` Coordinate Rules

- Snap all KiCad coordinates to the **2.54 mm (100 mil)** grid.
- Symbol pin coordinate transform:
  - Inside `(lib_symbols ...)`, `+Y` is UP.
  - On the schematic sheet `(at X Y)`, `+Y` is DOWN.
  - Therefore a pin at local `(px, py)` maps to world `(symX + px, symY - py)`.
- Every wire in `CIRCUIT_SPEC.wires` is routed as orthogonal Manhattan `(wire ...)` segments from the exact world pin tip of `from` to the exact world pin tip of `to`, with a `(label "NET_NAME" ...)` placed directly on the wire.
- Spread components across the A3 sheet (`420 x 297 mm`) by `zone` (1..5) into clean dashed functional zone boxes so no text or wires ever overlap.

## 3. KiCad 8/9 `.kicad_pcb` Export Rules

- Uses KiCad 8/9 native format `(kicad_pcb (version 20240108) ...)`.
- Draws rectangular `Edge.Cuts` board outline (`pcb_mm.width x pcb_mm.height`) plus 4x M3 corner mounting holes (`3.2 mm` drill, `6.0 mm` copper ring).
- Places a real multi-pin THT header/module footprint for every component with numbered pads assigned to their exact electrical nets, silkscreen outlines, and `Reference` labels.
- Routes Manhattan copper tracks on `F.Cu` (horizontal) and `B.Cu` (vertical) with `via` transitions and current-appropriate trace widths (`1.5 mm` HV, `0.8 mm` 5V/GND, `0.3 mm` signals) so the board opens cleanly in KiCad PCB Editor and KiCad 3D Viewer (`Alt+3`).


## 4. KiCad 9/10 3D STEP Model & Footprint Mapping

Every exported footprint in `.kicad_pcb` MUST include an official KiCad `.step` 3D model using `${KICAD9_3DMODEL_DIR}` (resolved automatically in KiCad 9 and KiCad 10):

- **Electrolytic Capacitors (`C*`)**: `Capacitor_THT:CP_Radial_D10.0mm_P5.00mm` -> `${KICAD9_3DMODEL_DIR}/Capacitor_THT.3dshapes/CP_Radial_D10.0mm_P5.00mm.step`
- **TVS / Power Diodes (`D*`)**: `Diode_SMD:D_SMB` -> `${KICAD9_3DMODEL_DIR}/Diode_SMD.3dshapes/D_SMB.step`
- **ATO Blade Fuse (`F*`)**: `Fuse:Fuse_Blade_ATO_directSolder` -> `${KICAD9_3DMODEL_DIR}/Fuse.3dshapes/Fuse_Blade_ATO_directSolder.step`
- **Axial Resistors (`R*`, 2-pin)**: `Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal` -> `${KICAD9_3DMODEL_DIR}/Resistor_THT.3dshapes/R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal.step`
- **Power / Motor / E-Stop Terminal Blocks (`J*`, `M*`, `SW*`, 2-9 pins)**: `TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-N-5.08_1x0N_P5.08mm_Horizontal` -> `${KICAD9_3DMODEL_DIR}/TerminalBlock_Phoenix.3dshapes/TerminalBlock_Phoenix_MKDS-1,5-N-5.08_1x0N_P5.08mm_Horizontal.step`
- **Modules / Drivers / MCUs / Sensors (`U*`)**: `Connector_PinSocket_2.54mm:PinSocket_1xNN_P2.54mm_Vertical` (placed at `(at X Y 90)`) -> `${KICAD9_3DMODEL_DIR}/Connector_PinSocket_2.54mm.3dshapes/PinSocket_1xNN_P2.54mm_Vertical.step`

## 5. PCB Routing & Ground Plane Rules

- **Alley Routing**: Horizontal `F.Cu` segments MUST run in dedicated open routing alleys between component rows (never at a component row's Y coordinate).
- **Current-Graded Widths & Vias**: HV motor/battery traces = `1.8 mm` (via `1.6 mm / 0.8 mm` drill); 5V/GND traces = `1.0 mm` (via `1.2 mm / 0.6 mm`); signal traces = `0.35 mm` (via `0.8 mm / 0.4 mm`).
- **Ground Plane**: Emit a full-board `B.Cu` `(zone (net <gnd>) (net_name "GND") ...)` inset 1.5 mm from `Edge.Cuts`.
