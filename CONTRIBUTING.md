# Contributing to ForgeBot-OS

Thanks for helping build verified robotics tooling. ForgeBot-OS is
a **pure Python 3 standard-library** project: the runtime engines
must never gain a mandatory third-party dependency.

## Setup

```bash
pip install -e ".[dev]"
python3 -m forgebot_core.doctor
pytest -q
```

`forgebot doctor` must exit 0 before you start: it verifies the
Python version, every `forgebot_core` module import, and the
flagship specs. Optional toolchains (kicad-cli, mujoco, blender,
pio, ros2) are probed, never required.

## Ground rules (non-negotiable)

1. **Stdlib-only core.** New runtime code uses only the Python
   standard library. Genuinely optional integrations (e.g. a live
   MuJoCo step) must degrade to `skip`/`OPTIONAL` when absent,
   never to an import error.
2. **Never weaken audit thresholds.** If a design fails a torque
   safety factor, DRC, ZMP, DFM or parity gate, fix the design or
   the spec — do not lower the gate, widen a tolerance, or special-
   case the failing robot. Fault-injection tests exist to prove
   the gates still bite; keep them passing.
3. **Honest numbers.** README/benchmark figures must come from
   live pipeline runs, not estimates. BOM prices are deterministic
   tables — label them as estimates to re-verify before ordering.
4. **Deterministic output.** No randomness, wall-clock timestamps
   in artifacts, or dict-ordering surprises in generated files.

## Adding a new robot

1. Create `examples/<robot_name>/robot_spec.json` with
   `schema: forgebot-os.robot_spec.v1`, parts with
   `name/category/subsystem/layer/shape/material/pos_mm/size_mm/
   mass_kg/dof_info`, and physically sane dimensions (every part
   ≥ 2 mm in all axes; cables ≥ 8 mm cross-section).
2. Recompute `expected` from the parts (height, total mass, DOF,
   part count) — never hand-type numbers you can sum.
3. Ensure the Day 2 audit passes with **1 connected component and
   0 floating parts**, the PCB part (name contains `pcb`) fits the
   Day 3 board envelope, and Day 4 physics passes with gated
   torque SF ≥ 1.25.
4. Run the full loop and inspect every artifact:

   ```bash
   forgebot run <robot_name> -o examples/<robot_name>/pipeline_out --with-dashboard
   forgebot audit examples/<robot_name>/pipeline_out
   forgebot bom <robot_name> --mode cots_assemble --currency INR
   ```

5. Add the robot to the flagship list in `doctor.py`,
   `mcp_server.py`, `cli.py` — and to the README benchmark table
   using the numbers the run actually produced.
6. Add tests in the Day-appropriate `tests/test_day<N>_*.py` file;
   run the **full** suite (`pytest -q`) and confirm zero
   regressions before opening a PR.

## Pull-request checklist

- [ ] `pytest -q` green (note the exact passed/skipped counts)
- [ ] `python3 -m forgebot_core.doctor --json` passes
- [ ] No new runtime dependencies; new imports are stdlib
- [ ] No audit threshold changed (or, if genuinely correcting a
      modelling bug, fault-injection tests updated and justified)
- [ ] Generated artifacts regenerated, not hand-edited
- [ ] README/CHANGELOG updated if behaviour or numbers changed

## Style

- Engines are plain functions over dicts: `build_*` / `audit_*` /
  `generate_*` / `write_*_pack`, CLI `main(argv=None) -> int`.
- Errors are values: stage failures are recorded in reports with
  evidence, not raised through the pipeline.
- Keep modules importable with zero side effects; heavy work
  happens inside functions called by CLIs/tests.
