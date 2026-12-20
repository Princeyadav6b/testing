---
name: robot-circuit-architect
description: Designs complete robot electrical systems, power distribution trees, pin-to-pin wiring harnesses, interactive web schematics, and production-ready KiCad 8/9/10 schematics (.kicad_sch) and 3D-populated routed 2-layer PCBs (.kicad_pcb) with deterministic power/current/thermal/AWG wire-gauge calculations, plus netlist (.net), CSV wiring harness, and SVG exports. Use whenever the user asks to design a robot circuit, create a KiCad schematic or PCB for a robot, wire all robot components together, calculate component-by-component power consumption and total circuit power rating, size fuses/buck converters/AWG wires, or build an electrical architecture from a robot-designer spec. Do not trigger for mechanical CAD geometry (use robot-blueprint-viewer) or non-electrical software tasks.
---

# Robot Circuit Architect

An end-to-end robotics electrical engineering skill that turns a robot's component list into a verified power distribution architecture, pin-to-pin wiring harness, deterministic power and thermal budget, interactive Web EDA Schematic & PCB Studio, and fully wired KiCad 8/9/10 `.kicad_sch` + 3D-populated routed `.kicad_pcb` files.

## When to Use

- User wants to wire and assemble all electrical components of a robot (battery, BMS, fuse, E-stop, TVS diode, bulk capacitors, buck converters, motor drivers, motors, SBC, MCU, LiDAR, IMU, encoders, sensors) into a complete circuit.
- User asks to generate a clean, fully wired KiCad schematic (`.kicad_sch`) and a 3D-populated 2-layer routed PCB (`.kicad_pcb`) or an interactive web circuit studio.
- User wants exact component-by-component power consumption (Watts, Amps, % share), total circuit power rating (Continuous W vs Peak Surge W), converter thermal losses, fuse ratings, and copper wire gauge (AWG) with voltage drop checks.
- User wants a complete electrical BOM, pinout map, and hardware bring-up safety checklist.

## KiCad Quality Standards

- **Fully Wired Schematics (Never Floating Boxes)**: Every connection in `CIRCUIT_SPEC.wires` MUST emit real orthogonal KiCad `(wire ...)` traces snapped to the 2.54 mm grid starting and ending on exact pin tip coordinates, with clean net labels on the wires and zero overlapping text.
- **Discrete Protection & Passive Components**: Always model real discrete parts (main fuse `F1`, E-stop `SW1`, TVS diode `D1`, bulk decoupling caps `C1..Cn`, I2C pull-up resistors `R1, R2` or `RN1`, power connectors `J1..Jn`) instead of hiding them inside text notes.
- **Functional Schematic Zones**: Organize the A3 KiCad sheet cleanly from left to right into labeled dashed zones (`1. POWER & PROTECTION`, `2. DC-DC REGULATORS`, `3. MOTOR DRIVERS & ACTUATORS`, `4. COMPUTE & CONTROL`, `5. SENSORS`).
- **3D-Populated Routed 2-Layer KiCad PCB (`.kicad_pcb`)**: Export a real KiCad 9/10 `(version 20241229)` 2-layer PCB with `Edge.Cuts` outline, 4x M3 mounting holes, component-matched footprints (5.08 mm Phoenix screw terminals for power/motors, radial D10mm electrolytic caps, SMD SMB TVS diodes, ATO blade fuse, 2.54 mm PinSockets for modules), official `${KICAD9_3DMODEL_DIR}/.../*.step` 3D models on every footprint, alley-routed non-overlapping traces with current-graded widths/vias, and a `B.Cu` `GND` copper pour zone so every component renders in full 3D in KiCad 3D Viewer (`Alt+3`).

## Workflow

### Step 1: Extract Electrical Loads, Protection Parts, and Voltage Rails

Read `references/power-protection-and-wiring.md` and `references/kicad-and-circuit-schema.md`.

- List every electrical module AND its required discrete protection/support components (fuse, E-stop, TVS diode, bulk caps, I2C pull-ups, terminal connectors).
- Group loads onto clean shared voltage rails (HV Motor Rail, 5.1V Compute Rail, 5V/3.3V Logic Rail, and Common Star Ground).
- Assign every physical pin a unique net name; never attach two conflicting signal nets to the same pin.

### Step 2: Run Deterministic Power, Thermal, and Wire-Gauge Analysis

Build the `CIRCUIT_SPEC` JSON and run `scripts/electrical_analyzer.py` whenever Python execution is available.

Calculate and report:

- **Per-component power table**: Supply Rail (V), Continuous Current (A), Peak/Stall Current (A), Continuous Power (W), Peak Power (W), and % of total load.
- **Buck/Boost Converter Analysis**: Output load (W), input power drawn from battery (W), and heat dissipated (`P_loss = P_in - P_out` in W).
- **Total Circuit Power Rating**: Total Continuous Power (W), Total Peak Surge Power (W), Battery Current (A), Runtime (hours), Main Fuse (A), and Copper AWG Wire Gauge + Voltage Drop (%).

### Step 3: Build the Interactive Web EDA Studio with KiCad Schematic & 3D PCB Export

Read `assets/circuit-studio-template.html`.

- Start from `assets/circuit-studio-template.html` and inject the complete `CIRCUIT_SPEC` JSON (including discrete protection parts, clean column-based `pos` coordinates, and full `wires`).
- Preserve all studio views and exporters:
  - **Schematic View**: Pan/zoom vector SVG with functional zones, color-coded orthogonal wires, click-to-inspect pinouts, and rail filters.
  - **PCB Layout Preview**: 2D Top/Bottom copper preview showing board outline, M3 mounting holes, package-matched footprints, B.Cu GND plane, and alley-routed traces.
  - **Power & Harness Dashboard**: Component power bars, Continuous/Peak KPI cards, converter heat losses, and pin-to-pin AWG wire schedule.
  - **1-Click Exports**: `Export KiCad (.kicad_sch)`, `Export KiCad PCB (.kicad_pcb)`, `Netlist (.net)`, `Wiring CSV (.csv)`, `SVG`, and `Print`.
- Keep all UI labels and annotations in clean English.

### Step 4: Deliver Summary and Bring-Up Checklist

- Save and present `<robot-name>-circuit-studio.html` (via `google:show_file` in Gemini Canvas or open in browser in Antigravity).
- Summarize the total circuit power rating (Continuous W, Peak Surge W, Runtime, Main Fuse, Wire Gauges), remind the user to press `B` (Fill Zones) and `Alt+3` (3D Viewer) in KiCad PCB Editor, and provide a numbered **Safe Smoke-Test Bring-Up Sequence**.

## Gotchas

- **Invisible 3D components in KiCad 9/10**: Official KiCad 9.0.4+ and KiCad 10 libraries standardized on `.step` 3D models (removing `.wrl` in KiCad 10). Always attach `(model "${KICAD9_3DMODEL_DIR}/<Lib>.3dshapes/<Model>.step" ...)` to every footprint so KiCad 3D Viewer renders real 3D bodies.
- **Pad-to-model rotation alignment**: Standard KiCad `PinSocket_1xNN_P2.54mm_Vertical` and `PinHeader_1xNN_P2.54mm_Vertical` models step along `+Y`. Define pads along local `(0, i * 2.54)` with zero model offset/rotation and rotate the footprint `(at X Y 90)` so pads, silkscreen, and 3D pins stay 100% locked together.
- **Traces shorting across same-row pads**: Never route a horizontal trace along a component row Y coordinate. Always route horizontal segments inside dedicated open alleys between component rows and skip zero-length segments.
- **KiCad Y-axis inversion in symbols**: Inside `(lib_symbols ...)`, `+Y` points UP, while on the schematic canvas `(at x y)`, `+Y` points DOWN. A pin defined at local `(px, py)` connects at world `(symX + px, symY - py)`.
- **Missing common ground**: Every power converter, motor driver, MCU, and sensor must tie cleanly to the common star ground net (`GND`).
