---
name: forgebot-manufacturing-qa
description: Stage 5 ForgeBot-OS v8.0 9-Stage Manufacturing, Bring-Up & QA Playbook Generator (5.1 to 5.9) that outputs a part-by-part 3D-printing/CNC slicing plan, JLCPCB/PCBWay PCBA fabrication spec, fastener & brass-insert hardware kit BOM, step-by-step assembly SOP, current-limited bench PSU smoke-test protocol, sensor/PID calibration guide, FMEA safety risk matrix, printable QA checklist (05_Smoke_Test_Checklist.md), and 05_Manufacturing_and_Bringup_Playbook.pdf via scripts/export_manufacturing_pack.py. Never generates HTML or web apps.
---
# ForgeBot-OS v8.0 - Stage 5: Manufacturing, Bring-Up & QA (5.1 -> 5.9)

## 9-Stage Modular Architecture
Run `scripts/export_manufacturing_pack.py` (which chains `mfg_51` through `mfg_59`):
- **5.1 `mfg_51_3dprint_cnc_slicer.py`**: Part-by-part FDM/SLS/CNC manufacturing method, material, infill, wall loops, and mass estimates.
- **5.2 `mfg_52_pcba_fab_spec.py`**: Production PCBA spec (layers, copper oz, ENIG finish, soldermask, SAC305 reflow, JLCPCB CPL).
- **5.3 `mfg_53_fastener_kit_bom.py`**: Complete M3/M4 fastener, brass heat-set insert, standoff, silicone wire, and threadlocker kit.
- **5.4 `mfg_54_assembly_sop_builder.py`**: Ordered mechanical + electrical assembly Standard Operating Procedure (SOP).
- **5.5 `mfg_55_smoke_test_protocol.py`**: Safe current-limited bench PSU bring-up (Ohms check -> 0.30 A limit -> 5V/3.3V rails -> USB -> E-Stop).
- **5.6 `mfg_56_sensor_calibration.py`**: IMU bias calibration, INA226 shunt trim, encoder direction verify, and PID tuning.
- **5.7 `mfg_57_fmea_safety_matrix.py`**: FMEA safety table with Severity, Occurrence, Detection, and RPN mitigation scores.
- **5.8 `mfg_58_qa_signoff_checklist.py`**: Generates printable `05_Smoke_Test_Checklist.md` with pass/fail checkboxes.
- **5.9 `mfg_59_manufacturing_pdf_exporter.py`**: Compiles `05_Manufacturing_and_Bringup_Playbook.pdf`.

## Rules
1. Always include current-limited bench PSU smoke-test safety gates before battery connection.
2. Never generate HTML or web app wrappers.
