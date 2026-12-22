# ForgeBot-OS v11.0.0

**The zero-dependency, closed-loop Hardware, Mechanical CAD, 4-Layer KiCad PCB, Physics/FEA, Sim-to-Real & Multi-Vendor BOM verification engine for humans and AI coding agents.**

One `robot_spec.json` in → anatomy cutaway, manufacturable CAD + URDF, internally-DRC-checked 4-layer PCB, physics/thermal/battery/FEA/ZMP audit, MuJoCo MJCF + Isaac Lab 3.0 + STM32H7 firmware with a cross-domain parity gate, a 100-rule hardware audit, a USD/INR Master BOM, and one offline engineering dashboard out. Pure Python 3 standard library at runtime — clone, run, verify.

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![Runtime deps](https://img.shields.io/badge/Runtime%20deps-ZERO-brightgreen)
![Tests](https://img.shields.io/badge/Internal%20tests-285%2B_passing-brightgreen)
![Native KiCad gate](https://img.shields.io/badge/Native%20KiCad%20gate-PENDING-yellow)
![MCP tools](https://img.shields.io/badge/MCP%20tools-8-orange)
![AI agents](https://img.shields.io/badge/AI%20agents-6-purple)
![License](https://img.shields.io/badge/License-MIT-yellow)

> ⚠️ **Safety & Status Warning — read before fabricating anything.**
> ForgeBot-OS generated PCBs, firmware, and BOMs are **early conceptual outputs**
> validated by internal Python checks only. **DO NOT fabricate PCBs or run the
> firmware on real hardware without native KiCad 10 DRC/ERC (`kicad-cli`), real
> STM32H743 compilation (`arm-none-eabi-gcc` + CMSIS headers), and bench
> verification** (current-limited PSU, E-Stop proof, joint jog checks).
> Those native-tool gates are planned as follow-up native gates and are **not yet wired into CI** —
> until they are, every "PASS" below means
> *internal-consistency PASS*, not hardware-proven correctness.

---

## ⚡ 60-Second Quickstart

```bash
pip install -e .
forgebot doctor
forgebot run humanoid_h2_1830 -o out/humanoid --mode cots_assemble --currency INR --with-dashboard
```

No install yet? Every command also works module-style from a clone:
`python3 -m forgebot_core.cli run humanoid_h2_1830 -o out/humanoid --with-dashboard`
and `python3 -m forgebot_core.doctor`.

`forgebot run` executes the whole closed loop in about a second per robot:
stages 01–05 → 06 100-rule audit → 07 BOM → offline dashboard
(`00_ForgeBot_Master_Dashboard.html` — open it in any browser, no server).

Try the other flagship robots the same way: `rover_x9_amr`, `cobot_6x_pro`,
`quadruped_q4_dog` — names and file paths are interchangeable everywhere.

---

## 🏗️ Architecture: one spec, five gated domains, full traceability

```mermaid
flowchart TD
    A["robot_spec.json<br/>(parts, mass, DOF, torques, materials)"]
    B["01 · Interactive Anatomy<br/>isometric cutaway HTML<br/>(0 external URLs, 0 NaN)"]
    C["02 · Mechanical CAD & URDF<br/>OBJ / STL / URDF · fastener BOM<br/>connectivity · DFM · interference"]
    D["03 · 4-Layer PCB & Power<br/>4-layer KiCad PCB + SCH<br/>IPC-2221 power audit · geometric DRC"]
    E["04 · Physics, Thermal & FEA<br/>torque SF · thermal I²R · battery sag<br/>FEA yield/buckling/deflection · ZMP"]
    F["05 · Sim-to-Real Twin<br/>MuJoCo MJCF · Isaac Lab 3.0 cfg<br/>STM32H7 firmware · ROS 2<br/>URDF↔MJCF↔Isaac + pin parity gates"]
    G["06 · Hardware Rules (100)<br/>20 automated checks mapped<br/>80 advisory manual-review rules"]
    H["07 · Multi-Vendor BOM & Dashboard<br/>USD (LCSC/DigiKey/Mouser) + INR (Robu.in/Evelta)<br/>custom_scratch · cots_assemble · hybrid_shield"]
    I["Master Engineering Cockpit<br/>00_ForgeBot_Master_Dashboard.html<br/>offline · KPIs · tabs · smoke checklist"]
    J["MCP Server v2 (8 tools)<br/>+ unified forgebot CLI<br/>for 6 AI coding agents"]

    A --> B --> C --> D --> E --> F --> G --> H --> I
    J -.-> A
    J -.-> I
```

| Stage | Engine | Gate (never weakened to pass) |
|---|---|---|
| 01 · Interactive Anatomy | `anatomy_iso_svg.py` | valid spec, self-contained HTML |
| 02 · Mechanical CAD & URDF | `parametric_cad_engine.py`, `cad_urdf_exporter.py` | 1 connected component, 0 floating, DFM ≥2 mm walls |
| 03 · 4-Layer PCB & Power Integrity | `ipc2221_power_audit.py`, `kicad4layer_engine.py` | IPC-2221 trace sizing + KiCad 10 file grammar (stackup, integer nets, 2-layer vias) + **internal** geometric DRC (native `kicad-cli` re-verification pending) |
| 04 · Physics, Thermal & Structural Audit | `physics_dynamics_engine.py` | gated torque SF ≥ 1.25, thermal, battery, FEA, ZMP |
| 05 · Sim-to-Real Twin & Firmware | `sim_to_real_exporter.py` | internal text parity (joint names / pin sync / safety tokens) |
| 06 · Hardware Rules & Compliance | `hardware_rules_auditor.py`, `references/hardware_rules_100.md` | 100 rules; automated subset must pass |
| 07 · Multi-Vendor BOM & Dashboard | `bom_sourcing_engine.py`, `dashboard_generator.py` | exact USD↔INR sums, offline dashboard |
| Agent interface | `mcp_server.py`, `cli.py` | 8 stdlib MCP tools, one-command CLI |

---

## 📊 Internal Benchmarks — 4 flagship robots (Python-check level, not native-tool validated)

Generated by the actual pipeline/BOM engines from the committed specs
(re-run `forgebot run <robot>` to reproduce every cell):

| Robot | Archetype | Mass (kg) | DOF | Battery (h) | Worst torque SF | Internal DRC violations | Internal Parity (text) | 100-rule audit | Custom BOM USD / INR | COTS BOM USD / INR |
|---|---|---|---|---|---|---|---|---|---|---|
| `humanoid_h2_1830` | humanoid | 63.4 | 31 | 1.158 | 1.293 | 0 | 1.0 | 20✓ / 0✗ / 80 advisory | $3,276.75 / ₹275,247.00 | $3,649.52 / ₹306,559.68 |
| `rover_x9_amr` | rover | 47.1 | 4 | 2.997 | 11.412 | 0 | 1.0 | 20✓ / 0✗ / 80 advisory | $1,602.93 / ₹134,646.12 | $1,645.00 / ₹138,180.00 |
| `cobot_6x_pro` | cobot_arm | 22.6 | 6 | 1.764 | 1.371 | 0 | 1.0 | 20✓ / 0✗ / 80 advisory | $1,295.53 / ₹108,824.52 | $1,462.10 / ₹122,816.40 |
| `quadruped_q4_dog` | quadruped | 20.2 | 12 | 2.879 | 4.529 | 0 | 1.0 | 20✓ / 0✗ / 80 advisory | $1,504.13 / ₹126,346.92 | $1,745.40 / ₹146,613.60 |

Humanoid H2: 1830 mm, 31 joints, 140 fasteners, 37-component
4-layer board design with 27/27 internal firmware-pin text parity.
Every robot, internal checks only: 1 connected mechanical component,
0 floating parts, 0 internal-DRC violations, internal parity 1.0.
Native KiCad/MuJoCo/compiler validation is **pending** (see warning).

---

## 🤖 AI-Agent Ready: 6 agents, 8 MCP tools, zero-friction setup

```bash
forgebot install --agent all --dry-run   # targets all six agents below (preview only)
forgebot install --agent cursor          # write native MCP config + ForgeBot skill file
python3 -m forgebot_core.mcp_server      # stdio MCP server (pure stdlib, no pip package needed)
```

Supported agents: `antigravity`, `claude-code`, `codex`, `cursor`, `opencode`, `gemini` — or the agent value `all` for every agent at once.

Generated configs merge safely into existing agent files and are also
available as a universal `forgebot_mcp_config.json` snippet.

| MCP tool | What it does |
|---|---|
| `forgebot_doctor` | Environment health report (JSON) |
| `forgebot_list_examples` | Flagship robots with mass/DOF/archetype |
| `forgebot_run_pipeline` | Stages 01–05 closed-loop pipeline run |
| `forgebot_audit_rules` | 100-rule audit on a pipeline report |
| `forgebot_generate_bom` | USD/INR Master BOM (3 build modes) |
| `forgebot_generate_dashboard` | Offline Master Cockpit HTML |
| `forgebot_audit_pcb_power` | IPC-2221 trace-width / ΔT calculation |
| `forgebot_install_agent` | Skill + MCP config installer (dry-run by default) |

---

## 🛠️ Build modes & dual-currency sourcing

| Mode | What you buy | Soldering |
|---|---|---|
| `custom_scratch` | Stage-03 4-layer KiCad PCBA, verified LCSC C-codes (e.g. STM32H743 `C114409`), JLCPCB fab + SMT | SMT assembly (JLCPCB) |
| `cots_assemble` | DevKit + buck/driver/IMU/INA226 breakouts, XT60/JST harness (`08_COTS_Wiring_Guide.md` included) | **zero SMD soldering** |
| `hybrid_shield` | COTS modules on a header-only carrier PCB | hand headers only |

Prices are computed in **USD** (LCSC / DigiKey / Mouser / JLCPCB) and
**INR** (Robu.in / Evelta / LCSC) simultaneously at a caller-set FX rate
(`--fx-inr`, default 84.0), with exact `sum(qty × unit) = grand total`
accounting in both currencies.

---

## ⚖️ Honest comparison

| Capability | ForgeBot-OS v11 | Typical KiCad/MCP generators | Manual CAD+PCB+sim workflow |
|---|---|---|---|
| Anatomy cutaway from one spec | ✓ | — | manual renders |
| Mechanical audit + OBJ/STL/URDF + fasteners | ✓ | — | separate CAD sessions |
| 4-layer KiCad + IPC-2221 sizing + geometric DRC | ✓ | partial (board gen) | manual checks |
| Closed-loop torque/thermal/FEA/ZMP physics gates | ✓ | — | spreadsheet-by-hand |
| Sim-to-real parity gate (URDF↔MJCF↔Isaac↔pins) | ✓ | rare | ad-hoc |
| 100 curated hardware rules, 20 machine-checked | ✓ | rule lists vary | tribal knowledge |
| Multi-vendor BOM USD + INR, 3 build modes | ✓ | single-vendor BOMs | manual spreadsheets |
| Zero-dependency MCP server + unified CLI | ✓ (stdlib) | usually pip packages | n/a |

---

## 📁 Repository layout

```
forgebot_core/            engines (stdlib-only): anatomy, CAD, URDF,
                          IPC-2221, KiCad, physics, sim exporter,
                          pipeline, doctor, rules auditor, BOM,
                          dashboard, MCP server, unified CLI
examples/                 4 flagship robots, each with pipeline_out/
references/               hardware_rules_100.md (MECH/EDA/PHYS/SIM)
tests/                    all stage suites (285+ tests)
.github/workflows/ci.yml  Python 3.10–3.12 matrix + CLI smoke test
forgebot_cli.py           thin root wrapper (`python3 forgebot_cli.py ...`)
pyproject.toml            v11.0.0 packaging, zero runtime dependencies
```

## 🔍 Honest scope & verification notes

- **Automated vs advisory:** of the 100 hardware rules, **20 are
  machine-checked** against pipeline evidence on every run; the other
  **80 require manual design review** and are reported as advisory —
  never silently counted as passed.
- **Optional external toolchains** (probed by `forgebot doctor`, never
  required): `kicad-cli`, `mujoco`, `blender`, `pio` (PlatformIO),
  `ros2`, `pytest`, `git`. Sim artifacts are validated as XML/AST and
  by internal text-parity audits; a live MuJoCo step test runs only
  when `mujoco` is installed. **Native KiCad 10 DRC/ERC re-verification and real
  `arm-none-eabi-gcc` firmware compilation gates are not yet in CI**
  — generated PCB/firmware files must be treated
  as conceptual until those gates pass.
- **BOM prices are deterministic estimates** from fixed unit-price
  tables (LCSC/DigiKey/Mouser USD; Robu.in/Evelta INR via FX) — exact
  arithmetic, but **re-verify live prices before ordering**.
- **Thresholds are gates, not knobs:** if a design fails SF/DRC/ZMP/
  parity, ForgeBot reports FAIL. Fixes belong in the design or spec.
- CI (`.github/workflows/ci.yml`) runs the full suite on Python
  3.10/3.11/3.12 plus `doctor --json` and a one-command CLI smoke run.

## 🧪 Develop

```bash
pip install -e ".[dev]"
pytest -q
python3 -m forgebot_core.doctor --json
forgebot run cobot_6x_pro -o out/cobot --with-dashboard
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for adding robots and the
stdlib-only / never-weaken-thresholds rules. Licensed under the
[MIT License](LICENSE).
