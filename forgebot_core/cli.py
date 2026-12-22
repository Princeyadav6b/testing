"""Day 9 — Unified ``forgebot`` CLI.

One command for the whole ForgeBot-OS v11.0.0 ecosystem.  Every
subcommand accepts either a flagship example short name
(``humanoid_h2_1830``) or a full path to a ``robot_spec.json``:

    forgebot --version
    forgebot doctor [--json]
    forgebot examples [--json]
    forgebot run <spec_or_example> [-o DIR] [--mode ...]
                  [--currency USD|INR] [--fx-inr 84] [--with-dashboard]
    forgebot bom <spec_or_example> [-o DIR] [--mode ...] ...
    forgebot audit <pipeline_dir> [--spec ...] [--json]
    forgebot dashboard <pipeline_dir> [-o FILE] [--bom-mode ...] ...
    forgebot install --agent <name|all> [--dry-run] [--config-dir DIR]
    forgebot mcp

``run`` is the one-command closed loop: Day 1-5 pipeline + Day 7
100-rule audit + Day 8 BOM + the offline master dashboard.
Pure stdlib; the console entry point is wired in pyproject.toml.
"""

import argparse
import json
import sys
from pathlib import Path

VERSION = "11.0.0"
FLAGSHIP_ROBOTS = [
    "humanoid_h2_1830",
    "rover_x9_amr",
    "cobot_6x_pro",
    "quadruped_q4_dog",
]
BOM_MODES = ["custom_scratch", "cots_assemble", "hybrid_shield"]


def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def resolve_spec(value) -> Path:
    """Resolve a flagship short name or a JSON path to a spec file."""
    text = str(value)
    candidate = Path(text)
    if candidate.is_file():
        return candidate
    if text in FLAGSHIP_ROBOTS:
        path = repo_root() / "examples" / text / "robot_spec.json"
        if path.is_file():
            return path
    raise FileNotFoundError(
        f"spec not found: {value!r} (expected a flagship name "
        f"{FLAGSHIP_ROBOTS} or a robot_spec.json path)")


def list_examples() -> list:
    examples = []
    for robot in FLAGSHIP_ROBOTS:
        path = repo_root() / "examples" / robot / "robot_spec.json"
        if not path.is_file():
            continue
        spec = json.loads(path.read_text(encoding="utf-8"))
        parts = spec.get("parts", [])
        dof = sum(int((p.get("dof_info") or {}).get("dof", 0) or 0)
                  for p in parts)
        examples.append({
            "name": robot,
            "archetype": str(spec.get("archetype", "")),
            "mass_kg": round(sum(float(p.get("mass_kg", 0) or 0)
                                 for p in parts), 3),
            "dof": dof,
            "part_count": len(parts),
            "spec_path": f"examples/{robot}/robot_spec.json",
        })
    return examples


def _find_spec_for_pipeline(pipeline_dir, report):
    base = Path(pipeline_dir)
    candidates = [base / "robot_spec.json", base.parent / "robot_spec.json"]
    spec_name = (report or {}).get("spec_name")
    if spec_name:
        candidates.append(repo_root() / "examples" / str(spec_name)
                          / "robot_spec.json")
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def _cmd_examples(args) -> int:
    examples = list_examples()
    if args.json:
        print(json.dumps({"examples": examples, "count": len(examples)},
                         indent=2, sort_keys=True))
    else:
        for entry in examples:
            print(f"{entry['name']:<20} archetype={entry['archetype']:<12} "
                  f"mass={entry['mass_kg']}kg dof={entry['dof']} "
                  f"parts={entry['part_count']} spec={entry['spec_path']}")
    return 0


def _cmd_run(args) -> int:
    from forgebot_core.hardware_rules_auditor import audit_hardware_rules
    from forgebot_core.bom_sourcing_engine import write_day8_pack
    from forgebot_core.pipeline_runner import run_closed_loop_pipeline

    spec_path = resolve_spec(args.spec)
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    out_dir = Path(args.output_dir) if args.output_dir else \
        spec_path.parent / "pipeline_out"

    report = run_closed_loop_pipeline(spec_path, out_dir)
    print(f"robot={report['spec_name']} archetype={report['archetype']} "
          f"mass={report['total_mass_kg']}kg dof={report['dof_count']}")
    for name, stage in report["stages"].items():
        status = "PASS" if stage.get("passed") else "FAIL"
        print(f"  {name}: {status}")

    rules = audit_hardware_rules(report, spec)
    rules_path = out_dir / "07_hardware_rules_audit.json"
    rules_path.write_text(json.dumps(rules, indent=2, sort_keys=True),
                          encoding="utf-8")
    print(f"  hardware_rules: {'PASS' if rules['passed'] else 'FAIL'} "
          f"({rules['automated_passed']} passed, "
          f"{rules['automated_failed']} failed, "
          f"{rules['advisory_manual_review']} advisory)")

    paths, bom = write_day8_pack(spec, out_dir, mode=args.mode,
                                 currency=args.currency, fx_inr=args.fx_inr)
    print(f"  bom[{args.mode}]: ${bom['grand_total_usd']} / "
          f"Rs{bom['grand_total_inr']} ({len(bom['lines'])} lines)")

    dashboard_path = None
    if args.with_dashboard:
        from forgebot_core.dashboard_generator import generate_dashboard
        dashboard_path, _ctx = generate_dashboard(
            out_dir, spec_path=spec_path, bom_mode=args.mode,
            currency=args.currency, fx_inr=args.fx_inr)
        print(f"  dashboard: {dashboard_path}")

    print(f"master_passed={report['passed']} "
          f"rules_passed={rules['passed']} "
          f"out={out_dir}")
    return 0 if (report["passed"] and rules["passed"]) else 1


def _cmd_bom(args) -> int:
    from forgebot_core.bom_sourcing_engine import write_day8_pack

    spec_path = resolve_spec(args.spec)
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    out_dir = Path(args.output_dir) if args.output_dir else \
        spec_path.parent / "day8_bom"
    paths, bom = write_day8_pack(spec, out_dir, mode=args.mode,
                                 currency=args.currency, fx_inr=args.fx_inr)
    print(f"robot={bom['spec_name']} mode={bom['build_mode']} "
          f"lines={len(bom['lines'])}")
    print(f"grand_total_usd={bom['grand_total_usd']} "
          f"grand_total_inr={bom['grand_total_inr']} fx={bom['fx_inr']}")
    for kind in sorted(paths):
        print(f"wrote {kind}: {paths[kind]}")
    return 0


def _cmd_audit(args) -> int:
    from forgebot_core.hardware_rules_auditor import audit_hardware_rules

    pipeline_path = Path(args.pipeline_dir)
    report_path = pipeline_path if pipeline_path.is_file() else \
        pipeline_path / "master_verification_report.json"
    if not report_path.is_file():
        print(f"master report not found: {report_path}", file=sys.stderr)
        return 1
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if args.spec:
        spec_path = resolve_spec(args.spec)
    else:
        spec_path = _find_spec_for_pipeline(report_path.parent, report)
    spec = json.loads(spec_path.read_text(encoding="utf-8")) \
        if spec_path else None
    result = audit_hardware_rules(report, spec)
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"robot={result['spec_name']} passed={result['passed']}")
        print(result["compliance_summary"]["summary"])
        for check in result["automated_checks"]:
            status = "PASS" if check["passed"] else "FAIL"
            print(f"  {check['id']}: {status}  {check['evidence']}")
    return 0 if result["passed"] else 1


def _cmd_dashboard(args) -> int:
    from forgebot_core.dashboard_generator import generate_dashboard

    spec_path = resolve_spec(args.spec) if args.spec else None
    out_path, context = generate_dashboard(
        args.pipeline_dir, spec_path=spec_path, output_path=args.output,
        bom_mode=args.bom_mode, currency=args.currency, fx_inr=args.fx_inr)
    bom = context["bom"]
    print(f"dashboard={out_path}")
    print(f"robot={context['master_report'].get('spec_name')} "
          f"bom_mode={bom['build_mode']} total_usd={bom['grand_total_usd']} "
          f"total_inr={bom['grand_total_inr']}")
    return 0


def _cmd_install(args) -> int:
    from forgebot_core.agent_installer import main as installer_main

    argv = ["--agent", args.agent]
    if args.dry_run:
        argv.append("--dry-run")
    dest = args.config_dir or args.dest
    if dest:
        argv += ["--dest", str(dest)]
    return installer_main(argv)


def _cmd_doctor(args) -> int:
    from forgebot_core.doctor import main as doctor_main

    argv = ["--json"] if args.json else []
    return doctor_main(argv)


def _cmd_mcp(args) -> int:
    from forgebot_core.mcp_server import main as mcp_main

    return mcp_main()


def build_parser():
    parser = argparse.ArgumentParser(
        prog="forgebot",
        description="ForgeBot-OS unified CLI (v11.0.0): robotics "
                    "pipeline, hardware rules, BOM, dashboard, MCP.")
    parser.add_argument("--version", action="version",
                        version=f"forgebot-os {VERSION}")
    sub = parser.add_subparsers(dest="command")

    p_doctor = sub.add_parser("doctor", help="environment health check")
    p_doctor.add_argument("--json", action="store_true")
    p_doctor.set_defaults(func=_cmd_doctor)

    p_examples = sub.add_parser("examples", help="list flagship robots")
    p_examples.add_argument("--json", action="store_true")
    p_examples.set_defaults(func=_cmd_examples)

    p_run = sub.add_parser(
        "run", help="pipeline + rules audit + BOM + dashboard in one command")
    p_run.add_argument("spec", help="flagship name or robot_spec.json path")
    p_run.add_argument("-o", "--output-dir", default=None)
    p_run.add_argument("--mode", default="custom_scratch", choices=BOM_MODES)
    p_run.add_argument("--currency", default="USD", choices=["USD", "INR"])
    p_run.add_argument("--fx-inr", type=float, default=84.0)
    p_run.add_argument("--with-dashboard", dest="with_dashboard",
                       action="store_true", default=True,
                       help="also render the master dashboard (default on)")
    p_run.add_argument("--no-dashboard", "--no-with-dashboard",
                       dest="with_dashboard", action="store_false",
                       help="skip the master dashboard render")
    p_run.set_defaults(func=_cmd_run)

    p_bom = sub.add_parser("bom", help="Day 8 Master BOM export")
    p_bom.add_argument("spec", help="flagship name or robot_spec.json path")
    p_bom.add_argument("-o", "--output-dir", default=None)
    p_bom.add_argument("--mode", default="custom_scratch", choices=BOM_MODES)
    p_bom.add_argument("--currency", default="USD", choices=["USD", "INR"])
    p_bom.add_argument("--fx-inr", type=float, default=84.0)
    p_bom.set_defaults(func=_cmd_bom)

    p_audit = sub.add_parser("audit", help="Day 7 100-rule audit")
    p_audit.add_argument("pipeline_dir",
                         help="pipeline output dir (or master report path)")
    p_audit.add_argument("--spec", default=None,
                         help="robot_spec.json or flagship name")
    p_audit.add_argument("--json", action="store_true")
    p_audit.set_defaults(func=_cmd_audit)

    p_dash = sub.add_parser("dashboard", help="Master Cockpit dashboard")
    p_dash.add_argument("pipeline_dir")
    p_dash.add_argument("-o", "--output", default=None)
    p_dash.add_argument("--spec", default=None)
    p_dash.add_argument("--bom-mode", default="custom_scratch",
                        choices=BOM_MODES)
    p_dash.add_argument("--currency", default="USD", choices=["USD", "INR"])
    p_dash.add_argument("--fx-inr", type=float, default=84.0)
    p_dash.set_defaults(func=_cmd_dashboard)

    p_install = sub.add_parser("install", help="AI-agent skill/MCP installer")
    p_install.add_argument(
        "--agent", default="all",
        choices=["antigravity", "claude-code", "codex", "cursor",
                 "opencode", "gemini", "all"])
    p_install.add_argument("--dry-run", action="store_true")
    p_install.add_argument("--config-dir", default=None,
                           help="destination root (alias: --dest)")
    p_install.add_argument("--dest", default=None)
    p_install.set_defaults(func=_cmd_install)

    p_mcp = sub.add_parser("mcp", help="run the MCP stdio server")
    p_mcp.set_defaults(func=_cmd_mcp)
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    func = getattr(args, "func", None)
    if func is None:
        parser.print_help()
        return 2
    try:
        return func(args)
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
