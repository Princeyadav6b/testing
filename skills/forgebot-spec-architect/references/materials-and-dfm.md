# Robot Materials and Design for Manufacturing (DFM) Reference

Use this reference during Step 3 to pick structural materials, wall thicknesses, tolerances, fasteners, and bearings grounded in real engineering properties.

## 1. Structural Material Selection Matrix

| Material | Density (g/cm3) | Tensile Strength (MPa) | Heat Deflection (C) | Best Robot Applications | Key Limitations |
| :--- | :--- | :--- | :--- | :--- | :--- |
| PLA / PLA+ (FDM) | 1.23 | 55-63 | 53-55 | Fast indoor prototypes, sensor brackets, low-heat housings | Softens near hot motors/sunlight; brittle under impact |
| PETG (FDM) | 1.27 | 48-52 | 64-70 | Everyday robot chassis parts, outdoor/water-resistant mounts | Moderate stiffness; slight flex under heavy cantilevered loads |
| ABS / ASA (FDM) | 1.06 | 40-45 | 73-95 | Motor mounts, outdoor UV-exposed enclosures (ASA) | Warps without enclosed printer; fumes during printing |
| Nylon PA6 / PA12 (FDM/SLS) | 1.14 | 50-60 | 80-110 | Gears, bushings, living hinges, impact-resistant brackets | Absorbs moisture (must dry before printing); moderate stiffness |
| PA-CF (Carbon-filled Nylon) | 1.20 | 75-90 | 120-150 | High-stiffness gripper fingers, structural arm links, drone mounts | Abrasive (needs hardened steel nozzle); higher filament cost |
| POM / Delrin (CNC) | 1.41 | 62-70 | 110 | Precision low-friction gears, sliding blocks, wear pads | Hard to glue; CNC-only (not practical for FDM) |
| Carbon Fiber Plate / Tube | 1.55-1.60 | 600-3000 (fiber dir.) | 120-150 | Drone frames, long robot arm links, lightweight flat deck plates | Brittle on sharp impact; conductive dust; cannot tap threads |
| Aluminum 6061-T6 (CNC/Extrusion) | 2.70 | 290-310 | >200 | Primary load-bearing chassis, motor plates, T-slot frames (2020/3030) | Heavier than CF/plastics; needs CNC, saw, or drill press |
| Aluminum 7075-T6 (CNC) | 2.81 | 500-570 | >200 | High-stress legged robot hips, combat/heavy industrial joints | Expensive; harder to bend/weld |
| Stainless Steel 304 / 316 | 8.00 | 505-580 | >400 | Drive shafts, fasteners, skid plates, corrosive/marine hardware | Very heavy; hard to machine |
| TPU 95A (FDM) | 1.21 | 30-45 | 60 | Tire treads, vibration dampeners, bumper guards, gripper pads | Flexible; not structural |

### Quick Selection Rules

- **Budget / Desktop / Student builds**: 2020 aluminum extrusion or 3-5 mm acrylic/plywood baseplate + PETG or PLA+ printed brackets + TPU tires/bumpers.
- **High-performance / Lightweight builds**: 2-3 mm carbon fiber plates or tubes + CNC 6061-T6 aluminum joint hubs + PA-CF printed sensor mounts.
- **Heavy / Industrial / Outdoor builds**: CNC 6061-T6 or laser-cut bent aluminum/steel sheet chassis + sealed bearings + ASA/PC protective covers.
- **Hot zones (near stepper/BLDC motors >60 C)**: Never use PLA; use PETG (minimum), ABS/ASA, PA-CF, or aluminum.

## 2. Manufacturing Process Tolerances and Minimum Walls

| Process | Typical Tolerance | Min Structural Wall | Min Hole Dia | Design Notes |
| :--- | :--- | :--- | :--- | :--- |
| FDM 3D Printing | +/-0.30 to 0.50 mm | 1.6-2.4 mm (load: >=3.0 mm) | 1.5 mm | Print load paths along XY layers, not Z; use >=4 perimeters and 30-50% gyroid infill for structural parts |
| SLA / Resin 3D Printing | +/-0.05 to 0.13 mm | 0.8-1.2 mm | 0.5 mm | Great for fine sensor housings; standard resin is brittle (use Tough/ABS-like resin) |
| SLS / MJF (Nylon PA12) | +/-0.20 to 0.25 mm | 1.0-1.5 mm | 1.0 mm | Near-isotropic strength; no supports needed; add escape holes for hollow cavities |
| CNC Milling (Aluminum/POM) | +/-0.05 to 0.13 mm (tight: +/-0.025 mm) | 1.0-1.5 mm (metal), 1.5-2.0 mm (plastic) | 1.0 mm | Add internal corner fillets (>=3 mm radius) to match endmills; avoid deep narrow pockets (>4x tool dia) |
| Sheet Metal (Laser + Bend) | +/-0.25 to 0.75 mm | 1.5-3.0 mm (Al), 1.0-2.0 mm (Steel) | >= thickness | Keep holes >=2x thickness away from bend lines; specify inner bend radius >= thickness |
| Laser Cutting (Acrylic/Delrin/Ply) | +/-0.15 to 0.25 mm | 3.0-6.0 mm plates | 1.5 mm | Ideal for flat multi-deck chassis with M3/M4 aluminum standoffs |

## 3. Fasteners, Clearances, and Rotating Joints (Decimal mm)

### Standard Metric Fastener Sizing

| Thread | Clearance Hole (Close / Normal) | FDM Print Clearance Hole | Brass Heat-Set Insert Hole (Approx) | Typical Robot Use |
| :--- | :--- | :--- | :--- | :--- |
| M2 | 2.2 / 2.4 mm | 2.4 mm | 3.2 mm | Micro-servos, small PCBs, micro-sensors |
| M2.5 | 2.7 / 2.9 mm | 2.9 mm | 3.8 mm | Raspberry Pi, Jetson, flight controllers |
| M3 | 3.2 / 3.4 mm | 3.4-3.5 mm | 4.6-4.7 mm | Primary small-robot frame, NEMA 17 mounts, brackets |
| M4 | 4.3 / 4.5 mm | 4.6 mm | 5.6-5.8 mm | Medium robot chassis, 2020 extrusion T-nuts |
| M5 | 5.3 / 5.5 mm | 5.6 mm | 7.1-7.2 mm | Heavy chassis, 2020/3030 structural joints, wheel hubs |
| M6 | 6.4 / 6.6 mm | 6.7 mm | N/A (use nut/tapped metal) | Heavy industrial arms, suspension pivots |

### Clearance and Fit Guidelines

- **FDM sliding fit** (moving parts, battery door): Add **+0.30 to +0.40 mm** radial clearance.
- **FDM snug / press fit** (bearing pockets, dowels): Add **+0.10 to +0.15 mm** and test-print a calibration coupon.
- **CNC bearing press fit**: H7/k6 or H7/j6 (~0.00 to -0.02 mm interference on shaft, +0.00 to +0.015 mm housing slip).
- **Thread retention**: Always use **blue threadlocker (Loctite 243)** on metal-to-metal vibrating joints and **nyloc nuts** or **brass heat-set inserts** on plastics (never self-tap structural loads directly into bare PLA).
- **Rotating shafts**: Never run a steel shaft directly inside a 3D-printed hole under load. Support shafts with **608 (8x22x7 mm)**, **6800/6700 series thin-section**, or **MR105/625** ball bearings, or flanged bronze/IGUS bushings.
