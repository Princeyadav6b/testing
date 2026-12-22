# Changelog

All notable changes to ForgeBot-OS are documented here.
Versioning follows the project release trains below; the current
release is **v11.0.0**.

## v11.0.0 — Agent Ecosystem & Release (Days 7–10)

### Day 10 — World-Class Open-Source Release
- Flagship `README.md`: verified 4-robot benchmark table (live
  pipeline numbers), Mermaid closed-loop architecture diagram,
  60-second quickstart, honest scope/verification notes.
- `CONTRIBUTING.md`, MIT `LICENSE` (Prince Kumar Yadav), release
  metadata in `pyproject.toml` (readme, license, keywords, URLs).
- `.github/workflows/ci.yml` indentation locked by tests
  (6-space step indentation, zero column-0 steps).

### Day 9 — MCP Server v2, Unified CLI, Industrial CI
- Pure-stdlib JSON-RPC 2.0 MCP stdio server (`mcp_server.py`) with
  8 tools: doctor, list_examples, run_pipeline, audit_rules,
  generate_bom, generate_dashboard, audit_pcb_power,
  install_agent. Clean `-32700/-32601/-32602` error handling;
  the stdio loop never crashes.
- Unified `forgebot` CLI (`cli.py` + root `forgebot_cli.py`):
  doctor, examples, run, bom, audit, dashboard, install, mcp.
  `forgebot run` does pipeline + rules audit + BOM + dashboard
  in one command.
- `pyproject.toml` v11.0.0: `dependencies = []`, `[dev]`/`[sim]`
  extras, `forgebot` console entry point.
- GitHub Actions CI: Python 3.10/3.11/3.12 matrix, `pytest -v`,
  `doctor --json`, one-command CLI smoke test.

### Day 8 — Multi-Vendor BOM & Master Dashboard
- `bom_sourcing_engine.py`: Master BOM across Mechanical,
  Actuators, Electronics/PCBA, Power & Battery, Compute &
  Sensors, Fasteners; three build modes (`custom_scratch`,
  `cots_assemble`, `hybrid_shield`); exact USD + INR totals
  (LCSC/DigiKey/Mouser ↔ Robu.in/Evelta/LCSC); COTS wiring guide.
- `dashboard_generator.py`: offline
  `00_ForgeBot_Master_Dashboard.html` — KPI strip, Day 1–5 gates,
  100-rule breakdown, interactive BOM (USD/INR toggle + category
  filter + live vendor switching), bench smoke-test checklist.

### Day 7 — Universal Agent Ecosystem
- `forgebot doctor` CLI (`--json` for CI/MCP): Python, 15 module
  imports, 4 flagship specs, optional-toolchain probes.
- `references/hardware_rules_100.md`: 100 hard-won rules
  (25 MECH + 30 EDA + 25 PHYS + 20 SIM).
- `hardware_rules_auditor.py`: 20 automated checks mapped to
  rule IDs; 80 advisory manual-review rules.
- `agent_installer.py`: skill + MCP configs for antigravity,
  claude-code, codex, cursor, opencode, gemini; safe merge and
  zero-write `--dry-run`.

## v10.0.0 — Closed-Loop Multi-Archetype Baseline (Days 1–6)

- **Day 1** anatomy isometric cutaway HTML from a single spec.
- **Day 2** parametric CAD: watertight meshes, OBJ/STL/URDF,
  connectivity/interference/enclosure-fit/DFM/fastener audits.
- **Day 3** IPC-2221 power audit + 4-layer KiCad PCB/schematic,
  BOM/CPL, geometric DRC (internal geometric checks; native KiCad gate pending — Fix Sprint 3).
- **Day 4** physics: gated joint torques, I²R thermals, battery
  sag/runtime, FEA yield/buckling/deflection, ZMP stability.
- **Day 5** sim-to-real: MuJoCo MJCF, Isaac Lab 3.0 config,
  pin-synced STM32H7 firmware, ROS 2 bring-up, cross-domain
  parity gate with fault-injection proof.
- **Day 6** `pipeline_runner.py`: one command runs Days 1–5 on
  any archetype; 4 flagship robots (humanoid, rover, cobot,
  quadruped) verified end-to-end with a unified master report.

v10.0.0 established the non-negotiable engineering rule carried
into v11.0.0: **audit thresholds are gates — fix the design,
never weaken the check.**
