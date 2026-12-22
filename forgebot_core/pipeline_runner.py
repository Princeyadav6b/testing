"""Day 6 — Master closed-loop pipeline runner.

One command runs the entire ForgeBot-OS Day 1–5 verification chain
on ANY valid ``robot_spec.json`` (humanoid, rover, cobot arm,
quadruped, ...):

  Day 1  Isometric cutaway HTML            -> 01_anatomy.html
  Day 2  Mechanical audit + OBJ/STL/URDF   -> 02_mechanical_audit.json,
                                              02_<robot>.obj/.stl/.urdf
  Day 3  IPC-2221 audit + 4-layer KiCad    -> 03_eda/ (pcb/sch/bom/cpl/
                                              preview) + geometric DRC
  Day 4  Physics/thermal/battery/FEA/ZMP   -> 04_physics/ (dashboard +
                                              physics_audit.json)
  Day 5  MJCF + Isaac Lab 3.0 + STM32H7    -> 05_sim_twin/ (5 artifacts
         firmware + ROS 2 + parity gate       + parity_audit.json)

Every stage is isolated: a stage failure is recorded in the unified
``master_verification_report.json`` (with the exception text) and
never aborts the remaining stages.  The master report aggregates
pass/fail per domain plus total mass, DOF count, battery runtime,
worst gated torque safety factor, DRC violation count and the
cross-domain parity score.

    python3 -m forgebot_core.pipeline_runner \\
        examples/humanoid_h2_1830/robot_spec.json \\
        -o examples/humanoid_h2_1830/pipeline_out
"""

import json
import time
from pathlib import Path


def _load_spec(spec_source):
    if isinstance(spec_source, (str, Path)):
        return json.loads(Path(spec_source).read_text(encoding="utf-8"))
    return spec_source


def _stage_day1_anatomy(spec, out_dir):
    from forgebot_core.anatomy_iso_svg import render_html

    html = render_html(spec)
    path = Path(out_dir) / "01_anatomy.html"
    path.write_text(html, encoding="utf-8")
    external = html.count("http://") + html.count("https://")
    nan_count = html.count("NaN")
    return {
        "passed": bool(html) and external == 0 and nan_count == 0,
        "artifact": path.name,
        "bytes": len(html.encode("utf-8")),
        "external_urls": external,
        "nan_count": nan_count,
    }


def _stage_day2_mechanical(spec, out_dir):
    from forgebot_core.cad_urdf_exporter import (
        export_obj, export_stl, export_urdf)
    from forgebot_core.parametric_cad_engine import audit_mechanical_assembly

    out_dir = Path(out_dir)
    audit = audit_mechanical_assembly(spec)
    audit_path = out_dir / "02_mechanical_audit.json"
    audit_path.write_text(json.dumps(audit, indent=1, sort_keys=True),
                          encoding="utf-8")
    stem = str(spec.get("name", "robot")).replace(" ", "_")
    obj_path = out_dir / f"02_{stem}.obj"
    stl_path = out_dir / f"02_{stem}.stl"
    urdf_path = out_dir / f"02_{stem}.urdf"
    export_obj(spec, obj_path)
    export_stl(spec, stl_path, binary=True)
    urdf_text = export_urdf(spec, urdf_path)

    components = audit["connectivity"]["components"]
    return {
        "passed": bool(audit["passed"]
                       and obj_path.is_file() and stl_path.is_file()
                       and urdf_path.is_file()),
        "artifacts": [audit_path.name, obj_path.name, stl_path.name,
                      urdf_path.name],
        "part_count": audit["part_count"],
        "connected_components": len(components),
        "floating_parts": audit["summary"]["floating_parts"],
        "severe_interference_count":
            audit["summary"]["severe_interference_count"],
        "total_fasteners": audit["summary"]["total_fasteners"],
    }, urdf_text


def _stage_day3_eda(spec, out_dir):
    from forgebot_core.ipc2221_power_audit import (
        audit_robot_pcb_fit_and_power)
    from forgebot_core.kicad4layer_engine import (
        build_board_design, generate_fab_pack, run_geometric_drc)

    eda_dir = Path(out_dir) / "03_eda"
    design = build_board_design(spec)
    drc = run_geometric_drc(design)
    fit = audit_robot_pcb_fit_and_power(spec)
    paths = generate_fab_pack(spec, eda_dir)
    checked = sum(drc["checked_pairs"].values())
    return {
        "passed": bool(drc["passed"] and fit["passed"]),
        "artifacts": sorted(paths.keys()),
        "drc_passed": drc["passed"],
        "drc_violations": drc["violation_count"],
        "drc_shorts": drc["short_count"],
        "drc_angle_violations": len(drc["angle_violations"]),
        "drc_checked_pairs": checked,
        "components": len(design["components"]),
        "fit_passed": fit["passed"],
        "pcb_envelope_part": fit["board_fit"].get("pcb_part"),
    }


def _stage_day4_physics(spec, out_dir):
    from forgebot_core.physics_dynamics_engine import write_day4_pack

    phys_dir = Path(out_dir) / "04_physics"
    paths, report = write_day4_pack(spec, phys_dir)
    torques = report["torques"]
    gated_sfs = [info["sf"] for info in torques["worst_case_per_joint"].values()
                 if info.get("gated") and info.get("sf") is not None]
    battery = report["battery"]
    thermals = report["thermals"]
    return {
        "passed": bool(report["passed"]),
        "artifacts": sorted(paths.keys()),
        "robot_type": torques["robot_type"],
        "worst_torque_safety_factor":
            round(min(gated_sfs), 3) if gated_sfs else None,
        "battery_runtime_h": battery["runtime_h"],
        "battery_peak_sag_v": battery["peak_sag_v"],
        "worst_motor": thermals["worst_actuator"],
        "worst_motor_temp_ss_c": thermals["worst_temp_ss_c"],
        "fea_passed": report["fea"]["passed"],
        "zmp_passed": report["zmp"]["passed"],
        "zmp_contact_kind": report["zmp"].get("contact_kind"),
    }


def _stage_day5_sim_twin(spec, out_dir, urdf_text):
    from forgebot_core.sim_to_real_exporter import write_day5_pack

    twin_dir = Path(out_dir) / "05_sim_twin"
    paths, audit = write_day5_pack(spec, twin_dir, urdf_text)
    jp = audit["joint_parity"]
    urdf_count = jp["urdf_revolute_count"]
    matched = urdf_count - len(jp["missing_in_mjcf"])
    parity_score = round(matched / urdf_count, 4) if urdf_count else 0.0
    return {
        "passed": bool(audit["passed"]),
        "artifacts": sorted(paths.keys()),
        "joint_parity_passed": jp["passed"],
        "pin_parity_passed": audit["pin_parity"]["passed"],
        "safety_guards_passed": audit["safety_guards"]["passed"],
        "revolute_joints": urdf_count,
        "parity_score": parity_score,
    }


def run_closed_loop_pipeline(spec_path, output_dir):
    """Run all five Day 1–5 stages on one spec; write the unified
    master report; return it as a dict."""
    started = time.monotonic()
    spec = _load_spec(spec_path)
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    stages = {}
    urdf_text = None

    def guarded(name, fn):
        try:
            result = fn()
            stages[name] = result[0] if isinstance(result, tuple) else result
            return result
        except Exception as exc:  # never abort the whole pipeline
            stages[name] = {
                "passed": False,
                "error": f"{type(exc).__name__}: {exc}",
            }
            return None

    guarded("day1_anatomy", lambda: _stage_day1_anatomy(spec, out_dir))

    day2 = guarded("day2_mechanical",
                   lambda: _stage_day2_mechanical(spec, out_dir))
    if isinstance(day2, tuple):
        urdf_text = day2[1]

    guarded("day3_eda", lambda: _stage_day3_eda(spec, out_dir))
    guarded("day4_physics", lambda: _stage_day4_physics(spec, out_dir))
    guarded("day5_sim_twin",
            lambda: _stage_day5_sim_twin(spec, out_dir, urdf_text))

    parts = spec["parts"]
    total_mass = sum(float(p["mass_kg"]) for p in parts)
    dof_count = sum(int((p.get("dof_info") or {}).get("dof", 0) or 0)
                    for p in parts)
    day4 = stages.get("day4_physics", {})
    day5 = stages.get("day5_sim_twin", {})
    day3 = stages.get("day3_eda", {})

    report = {
        "spec_name": str(spec.get("name", "")),
        "archetype": str(spec.get("archetype", "")),
        "robot_type": day4.get("robot_type", ""),
        "part_count": len(parts),
        "total_mass_kg": round(total_mass, 3),
        "dof_count": dof_count,
        "battery_runtime_h": day4.get("battery_runtime_h"),
        "worst_torque_safety_factor":
            day4.get("worst_torque_safety_factor"),
        "drc_violations": day3.get("drc_violations"),
        "parity_score": day5.get("parity_score"),
        "pipeline_runtime_s": round(time.monotonic() - started, 3),
        "stages": stages,
        "passed": all(s.get("passed") for s in stages.values())
        and len(stages) == 5,
    }
    report_path = out_dir / "master_verification_report.json"
    report_path.write_text(json.dumps(report, indent=1, sort_keys=True),
                           encoding="utf-8")
    return report


def main(argv=None) -> int:
    import argparse

    parser = argparse.ArgumentParser(
        description="ForgeBot-OS master closed-loop pipeline "
                    "(Day 1 anatomy -> Day 5 sim twin).")
    parser.add_argument(
        "input", nargs="?",
        default="examples/humanoid_h2_1830/robot_spec.json",
        help="Robot spec JSON (default: humanoid H2 example).")
    parser.add_argument(
        "-o", "--output-dir", default=None,
        help="Output directory (default: <spec dir>/pipeline_out).")
    args = parser.parse_args(argv)
    spec_path = Path(args.input)
    if not spec_path.is_file():
        parser.error(f"spec not found: {spec_path}")
    output_dir = (Path(args.output_dir) if args.output_dir
                  else spec_path.parent / "pipeline_out")
    report = run_closed_loop_pipeline(spec_path, output_dir)
    print(f"robot={report['spec_name']} archetype={report['archetype']} "
          f"mass={report['total_mass_kg']}kg dof={report['dof_count']}")
    for name, stage in report["stages"].items():
        status = "PASS" if stage.get("passed") else "FAIL"
        detail = stage.get("error", "")
        print(f"  {name}: {status}" + (f"  ({detail})" if detail else ""))
    print(f"master_passed={report['passed']} "
          f"runtime_s={report['pipeline_runtime_s']} "
          f"battery_h={report['battery_runtime_h']} "
          f"worst_sf={report['worst_torque_safety_factor']} "
          f"drc_violations={report['drc_violations']} "
          f"parity={report['parity_score']}")
    print(f"wrote {output_dir / 'master_verification_report.json'}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
