---
name: forgebot-cad-studio
description: "Step 2 of ForgeBot-OS v9.5 (SolidWorks-Grade Advanced Industrial CAD): Zero-gap connected parametric CAD with floating-part auto-healer (cad_21_connectivity_engine.py), advanced non-boxy B-Rep primitives (beveled_hull armored chassis, 16-lug treaded_wheel, CNC finned_heatsink, multi-coil coil_spring, tapered_tube, accent_ring, flanged_base with forklift cutouts & M10 holes, spline_cable with chrome glands, suction_cup, airfoil propeller, motor_bell), 4 built-in zero-gap industrial archetypes (ForgeCobot-6X Pro, ForgeRover-X9 Tactical AMR, ForgeBot-H2 Humanoid, HexaForge-680 Pro), BOTH Creo Z-Up STEP & SOLIDWORKS Y-Up Upright STEP (--sw-step), metallic PBR glTF 2.0 (.glb), 1-click Blender Cycles photorealistic renderer (cad_29_blender_studio_render.py), Blinn-Phong metallic Studio Preview PNG, and FK Moving-Parts GIF. Always show Step 2 previews and ask approval before Step 3. Zero web app wrapper."
---
# ForgeBot-OS v9.5 - Step 2: Advanced SolidWorks-Grade Industrial CAD & PBR Studio

## Core Guarantees
1. **Zero Floating Parts (`cad_21_connectivity_engine.py`)**: Every export (`STEP`, `SW Y-Up STEP`, `GLB`, `OBJ`, `STL`, Studio PNG, FK GIF) runs `validate_and_heal_assembly()` first, guaranteeing 0 floating parts across all archetypes.
2. **Advanced Non-Boxy Industrial Primitives (`cad_22_parametric_primitives.py`)**:
   - `beveled_hull` (chamfered armored aerodynamic hull), `treaded_wheel` (16-lug knobby off-road tire), `finned_heatsink` (CNC radiator fins), `coil_spring` (multi-coil anodized suspension spring), `flanged_base` (forklift cutouts & M10 holes), `spline_cable` (curved umbilical cables with metallic glands), `tapered_tube`, `accent_ring`, `suction_cup`, `propeller`, `motor_bell`, `strut_link`, `octagonal_plate`, `hex_plate`.
3. **4 Built-In Zero-Gap Industrial Archetypes (`cad_23_archetype_builders.py`)**:
   - `build_cobot_arm_spec(...)`: 6-DOF SolidWorks-matched cobot arm with CNC control box heatsink & zero-clip umbilical cables.
   - `build_rover_spec(...)`: Tactical 4WD AMR with beveled armored hull, 16-lug treaded wheels, 6-coil orange shocks, chrome exo-roll-cage, CNC heatsink & 360-deg LiDAR.
   - `build_humanoid_spec(...)`: Sculpted bipedal industrial humanoid with armored torso, CNC chest core, cyan visor & orange harmonic-drive joints.
   - `build_multirotor_spec(...)`: Carbon-fiber industrial hexacopter/quadcopter with zero-gap landing skids.
4. **SOLIDWORKS Y-Up + Creo Z-Up + PBR GLB + 1-Click Blender Cycles (`export_cad.py`, `cad_26_mesh_format_exporters.py`, `cad_29_blender_studio_render.py`)**:
   - Always export `--step` (Creo/ROS Z-up), `--sw-step` (SOLIDWORKS Y-up upright so models never open sideways!), and `--glb` (metallic PBR). Use `cad_29_blender_studio_render.py` for 1-command photorealistic Cycles renders.
