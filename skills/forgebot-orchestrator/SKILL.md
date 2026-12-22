---
name: forgebot-orchestrator
description: "ForgeBot-OS v11.0.0: run the closed-loop robotics verification pipeline (anatomy, CAD, 4-layer PCB, physics, sim-to-real), audit the 100 hardware rules, generate USD and INR BOMs and the offline dashboard, or call the eight-tool MCP server."
license: MIT
compatibility: "Requires Python 3.10 or newer; no runtime dependencies"
metadata:
  version: "11.0.0"
  domain: "robotics verification"
---

# ForgeBot-OS Orchestrator Skill

ForgeBot-OS turns one `robot_spec.json` into a verified engineering
package across seven stages, with hard gates that report FAIL
honestly instead of being weakened.

## Stages

1. **01 · Interactive Anatomy** — self-contained isometric cutaway HTML.
2. **02 · Mechanical CAD and URDF** — OBJ/STL/URDF exports, connectivity,
   interference, enclosure-fit, DFM and fastener-BOM audits.
3. **03 · 4-Layer PCB and Power** — KiCad PCB/schematic, IPC-2221 trace
   sizing, geometric DRC, LCSC-verified BOM/CPL.
4. **04 · Physics, Thermal and Structural Audit** — gated joint torques
   (SF at least 1.25), I-squared-R thermals, battery sag/runtime,
   FEA yield/buckling/deflection, ZMP stability.
5. **05 · Sim-to-Real Twin and Firmware** — MuJoCo MJCF, Isaac Lab 3.0
   config, STM32H7 firmware, ROS 2 bring-up, cross-domain parity gate.
6. **06 · Hardware Rules and Compliance** — the 100 rules in
   `references/hardware_rules_100.md`; 20 checks are automated and
   80 remain manual-review advisory.
7. **07 · Multi-Vendor BOM and Master Dashboard** — USD and INR totals
   in `custom_scratch`, `cots_assemble` and `hybrid_shield` modes
   (including `08_COTS_Wiring_Guide.md`), plus the offline
   `00_ForgeBot_Master_Dashboard.html`.

## Quickstart

```bash
pip install -e .
forgebot doctor
forgebot run humanoid_h2_1830 -o out/humanoid --mode cots_assemble --currency INR --with-dashboard
```

Module equivalents work from a clone without installing:
`python3 -m forgebot_core.cli ...` and `python3 -m forgebot_core.doctor`.

Flagship robots: `humanoid_h2_1830`, `rover_x9_amr`, `cobot_6x_pro`,
`quadruped_q4_dog`. Short names and spec file paths are interchangeable.

## MCP tools

Start the stdio server with `python3 -m forgebot_core.mcp_server`
(pure standard library, no pip package required). Available tools:

- `forgebot_doctor` — environment health report as JSON.
- `forgebot_list_examples` — flagship robots with mass, DOF, archetype.
- `forgebot_run_pipeline` — full closed-loop pipeline run.
- `forgebot_audit_rules` — 100-rule audit on a pipeline report.
- `forgebot_generate_bom` — USD/INR Master BOM, three build modes.
- `forgebot_generate_dashboard` — offline Master Cockpit HTML.
- `forgebot_audit_pcb_power` — IPC-2221 trace width and temperature rise.
- `forgebot_install_agent` — per-agent skill and MCP config installer;
  dry-run is the default for safety.

## Safety rules for agents

- Treat generated PCB and firmware artifacts as **conceptual outputs**.
  Do not fabricate boards or flash hardware without native KiCad 9
  DRC/ERC, a real STM32H743 compile, and bench verification with a
  current-limited supply and a proven E-Stop.
- Never weaken an audit threshold to make a design pass. Fix the
  design or the spec, then re-run the gate.
- Non-LCSC BOM references tagged `EST-REF-` are estimates only;
  re-verify live prices and part numbers before ordering anything.
- Report stage failures exactly as written in
  `master_verification_report.json`; do not summarise a FAIL as a pass.
