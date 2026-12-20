---
name: forgebot-orchestrator
description: Master ForgeBot-OS v6.0 autonomous robotics engineering orchestrator that executes all four ForgeBot skills in sequence and bundles every deliverable into ONE single downloadable ZIP (<robot>_forgebot_v6_package.zip) containing an illustrated Design Spec & BOM PDF with real component photos, Creo Live Simulation FEA-ready full-color B-Rep Solid STEP (.step) + A3 Blueprint PDF + WRL/OBJ+MTL/DXF/STL, Multi-Board zero-short 3D KiCad 9/10 PCBs & Schematics covering 100% of motors/sensors + Circuit Working Guide PDF, and pin-synced C++ Firmware + ROS 2 URDF + Bringup script. NEVER generates HTML or web apps. Use whenever the user asks to design a complete robot end-to-end with ForgeBot-OS or across mechanics, Creo FEA CAD, multi-board KiCad electronics, and firmware. Do not trigger for single-stage isolated tasks.
---

# ForgeBot-OS v6.0 Orchestrator (Single-ZIP Complete Robotics Engineering Suite)

Executes all four ForgeBot-OS v6.0 engineering stages from a single prompt and packages every deliverable into **ONE downloadable ZIP archive (`<robot_slug>_forgebot_v6_package.zip`)** with zero HTML or web app wrapper.

## ABSOLUTE RULES

- **NEVER generate an `.html` file or web app.** Always deliver the single `<robot_slug>_forgebot_v6_package.zip` built by `scripts/run_forgebot.py`.
- **100% Complete Multi-Board Electronics**: Every single motor, servo, driver, sensor, BMS, fuse, E-stop, TVS diode, bulk cap, and buck converter in the BOM MUST be modeled and wired across 2 to 3 dedicated KiCad PCBs (`boards: [...]` in `circuit.json`: Power Distribution Board, Main Compute & Sensor Board, Actuator/Motor Bus Board). Never omit actuators or collapse a complex robot into one sparse board.
- **Real Component Photos in PDF**: Fetch or download real hardware photos for the key BOM components (MCU, servos/motors, LiDAR/IMU, battery/buck) into `/tmp/forgebot_imgs/` when network/tools allow, and reference their local `image_path` in `design.json` -> `component_gallery` so `01_Design_Spec_and_BOM.pdf` renders an illustrated hardware showcase.
- **True B-Rep Solid STEP for Creo Live Simulation**: Always generate `02_3D_Solid_Creo_FEA.step` via `export_cad.py` (CadQuery/OpenCASCADE) so Creo Parametric imports genuine solid geometry with RGB colors for FEA simulation.

## Step 0: Locate or Fetch Bundled ForgeBot-OS v6.0 Scripts

If `skills/forgebot-orchestrator/scripts/run_forgebot.py` is not on disk (for example, inside Gemini sandbox), immediately call `get_skill_resources` and save all 6 scripts into `/tmp/forgebot_scripts/`:

1. `user:forgebot-orchestrator`: `["scripts/run_forgebot.py"]`
2. `user:forgebot-spec-architect`: `["scripts/export_design_pdf.py", "scripts/sizing_calculator.py"]`
3. `user:forgebot-cad-studio`: `["scripts/export_cad.py"]`
4. `user:forgebot-eda-architect`: `["scripts/export_kicad.py", "scripts/electrical_analyzer.py"]`
5. `user:forgebot-firmware-twin`: `["scripts/generate_urdf_and_firmware.py"]`

## 4-Stage Pipeline Execution

Write `design.json`, `cad.json`, `circuit.json` (with `boards: [...]` + `working_explanation` + `inter_board_harness`), and `firmware.json`, then run:

```bash
python3 /tmp/forgebot_scripts/run_forgebot.py \
  --design design.json --cad cad.json --circuit circuit.json --firmware firmware.json \
  --scripts-dir /tmp/forgebot_scripts \
  --out-zip <output_dir>/<robot_slug>_forgebot_v6_package.zip
```

Confirm `[PASS] Built & Verified ForgeBot-OS v6.0 1-ZIP Package` in stdout, then present the `.zip` file via `google:show_file`.
