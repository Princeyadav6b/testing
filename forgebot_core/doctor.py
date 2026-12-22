"""Day 7 — ``forgebot doctor``: zero-friction environment health check.

One command answers "is ForgeBot-OS healthy on this machine?":

    python3 -m forgebot_core.doctor          # human-readable report
    python3 -m forgebot_core.doctor --json   # machine-readable (CI/MCP)

Checks (core — failures make the exit code 1):
  * Python >= 3.10
  * every ``forgebot_core`` module imports cleanly (the original
    Day 1-6 eight, plus the Day 7 ecosystem modules)
  * all four flagship ``examples/<robot>/robot_spec.json`` files
    exist and parse

Probes (optional — never affect the exit code):
  * local toolchains: kicad-cli, mujoco, blender, pytest, git,
    pio (PlatformIO), ros2 — reported as ``OK`` or
    ``OPTIONAL (not installed)`` with a one-line install hint.

Exit code is 0 whenever core ForgeBot-OS is healthy, even if every
optional binary is missing.
"""

import argparse
import importlib
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

MIN_PYTHON = (3, 10)

# The original Day 1-6 core modules (doctor must report all 8 OK).
CORE_MODULES = [
    "anatomy_iso_svg",
    "parametric_cad_engine",
    "cad_urdf_exporter",
    "ipc2221_power_audit",
    "kicad4layer_engine",
    "physics_dynamics_engine",
    "sim_to_real_exporter",
    "pipeline_runner",
]

# Day 7 ecosystem modules shipped alongside this doctor.
ECOSYSTEM_MODULES = [
    "doctor",
    "hardware_rules_auditor",
    "agent_installer",
    "bom_sourcing_engine",
    "dashboard_generator",
    "mcp_server",
    "cli",
]

ALL_MODULES = CORE_MODULES + ECOSYSTEM_MODULES

FLAGSHIP_ROBOTS = [
    "humanoid_h2_1830",
    "rover_x9_amr",
    "cobot_6x_pro",
    "quadruped_q4_dog",
]

# Optional toolchains: name -> (probe kind, command, one-line hint).
# probe kind "binary" uses shutil.which; "module" uses find_spec.
OPTIONAL_TOOLS = {
    "kicad-cli": (
        "binary", "kicad-cli",
        "Install KiCad 8/9 from https://www.kicad.org/download/ (provides kicad-cli).",
    ),
    "mujoco": (
        "module", "mujoco",
        "pip install mujoco",
    ),
    "blender": (
        "binary", "blender",
        "Install Blender from https://www.blender.org/download/ (optional mesh preview).",
    ),
    "pytest": (
        "binary", "pytest",
        "pip install pytest",
    ),
    "git": (
        "binary", "git",
        "Install Git from https://git-scm.com/downloads",
    ),
    "pio": (
        "binary", "pio",
        "pip install platformio  (provides the `pio` command for STM32H7 firmware).",
    ),
    "ros2": (
        "binary", "ros2",
        "Install ROS 2 Jazzy: https://docs.ros.org/en/jazzy/Installation.html",
    ),
}


def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _check_python() -> dict:
    version = ".".join(str(v) for v in sys.version_info[:3])
    return {
        "version": version,
        "required": ">=3.10",
        "passed": tuple(sys.version_info[:2]) >= MIN_PYTHON,
    }


def _check_modules() -> dict:
    results = {}
    for name in ALL_MODULES:
        fqname = f"forgebot_core.{name}"
        try:
            importlib.import_module(fqname)
            results[name] = {"passed": True, "status": "OK"}
        except Exception as exc:  # broken core must be loud, not swallowed
            results[name] = {
                "passed": False,
                "status": "FAIL",
                "error": f"{type(exc).__name__}: {exc}",
            }
    return results


def _check_flagship_specs(root=None) -> dict:
    root = Path(root) if root is not None else repo_root()
    results = {}
    for robot in FLAGSHIP_ROBOTS:
        rel = f"examples/{robot}/robot_spec.json"
        path = root / rel
        entry = {"path": rel, "exists": path.is_file(), "parses": False,
                 "passed": False, "part_count": None}
        if entry["exists"]:
            try:
                spec = json.loads(path.read_text(encoding="utf-8"))
                entry["parses"] = True
                entry["part_count"] = len(spec.get("parts", []))
                entry["passed"] = entry["part_count"] > 0
            except Exception as exc:
                entry["error"] = f"{type(exc).__name__}: {exc}"
        results[robot] = entry
    return results


def _probe_version(command, args=("--version",)) -> str:
    try:
        proc = subprocess.run(
            [command, *args], capture_output=True, text=True, timeout=3)
        out = (proc.stdout or proc.stderr or "").strip().splitlines()
        return out[0].strip() if out else ""
    except Exception:
        return ""


def _check_optional_tools() -> dict:
    results = {}
    for name, (kind, command, hint) in OPTIONAL_TOOLS.items():
        found = False
        location = None
        version = ""
        if kind == "binary":
            location = shutil.which(command)
            found = location is not None
            if found:
                version = _probe_version(command)
        else:  # python module probe (mujoco)
            spec = importlib.util.find_spec(command)
            found = spec is not None
            if found:
                location = spec.origin or "python module"
                try:
                    module = importlib.import_module(command)
                    version = str(getattr(module, "__version__", "") or "")
                except Exception:
                    version = ""
        results[name] = {
            "found": found,
            "status": "OK" if found else "OPTIONAL (not installed)",
            "path": location,
            "version": version,
            "hint": "" if found else hint,
        }
    return results


def run_doctor(root=None) -> dict:
    """Run every health check and return the report dict."""
    python_check = _check_python()
    modules = _check_modules()
    specs = _check_flagship_specs(root)
    tools = _check_optional_tools()
    core_passed = bool(
        python_check["passed"]
        and all(m["passed"] for m in modules.values())
        and all(s["passed"] for s in specs.values())
    )
    return {
        "passed": core_passed,
        "healthy": core_passed,
        "python": python_check,
        "modules": modules,
        "core_modules_ok": sum(1 for m in modules.values() if m["passed"]),
        "core_modules_total": len(modules),
        "flagship_specs": specs,
        "specs_ok": sum(1 for s in specs.values() if s["passed"]),
        "specs_total": len(specs),
        "optional_tools": tools,
        "tools_found": sum(1 for t in tools.values() if t["found"]),
        "tools_total": len(tools),
    }


def format_report(report) -> str:
    lines = ["ForgeBot-OS doctor", "=" * 60]
    py = report["python"]
    lines.append(
        f"Python        : {py['version']} (required {py['required']}) "
        f"[{'OK' if py['passed'] else 'FAIL'}]")
    lines.append("")
    lines.append("Core modules:")
    for name, entry in report["modules"].items():
        suffix = f"  ({entry['error']})" if entry.get("error") else ""
        lines.append(f"  forgebot_core.{name:<24} {entry['status']}{suffix}")
    lines.append("")
    lines.append("Flagship specs:")
    for robot, entry in report["flagship_specs"].items():
        if entry["passed"]:
            detail = f"OK ({entry['part_count']} parts)"
        elif not entry["exists"]:
            detail = "FAIL (missing)"
        else:
            detail = f"FAIL ({entry.get('error', 'unparseable')})"
        lines.append(f"  {robot:<24} {detail}")
    lines.append("")
    lines.append("Optional toolchains (not required for core):")
    for name, entry in report["optional_tools"].items():
        if entry["found"]:
            ver = f"  {entry['version']}" if entry["version"] else ""
            lines.append(f"  {name:<12} OK{ver}")
        else:
            lines.append(f"  {name:<12} OPTIONAL (not installed) — {entry['hint']}")
    lines.append("")
    lines.append(
        f"Result: core {'HEALTHY' if report['passed'] else 'BROKEN'} "
        f"(modules {report['core_modules_ok']}/{report['core_modules_total']}, "
        f"specs {report['specs_ok']}/{report['specs_total']}, "
        f"optional tools {report['tools_found']}/{report['tools_total']})")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="forgebot doctor",
        description="ForgeBot-OS environment health check.")
    parser.add_argument("--json", action="store_true",
                        help="emit the report as JSON (for CI / MCP tools)")
    args = parser.parse_args(argv)
    report = run_doctor()
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(format_report(report))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
