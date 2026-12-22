"""Day 10 tests: v11.0.0 release readiness.

Verifies the shipped repository surface — README honesty (benchmark
numbers recomputed live from specs/pipeline/BOM engines), release
docs, pyproject metadata, CI indentation (the Day 9 eagle-eye
catch), and a final doctor pass over all 15 modules + 4 specs.
"""

import json
import re
import sys
from pathlib import Path

import pytest

from forgebot_core.bom_sourcing_engine import build_master_bom
from forgebot_core.doctor import run_doctor

ROOT = Path(__file__).resolve().parent.parent
ROBOTS = ["humanoid_h2_1830", "rover_x9_amr", "cobot_6x_pro",
          "quadruped_q4_dog"]
TOOLS = ["forgebot_doctor", "forgebot_list_examples",
         "forgebot_run_pipeline", "forgebot_audit_rules",
         "forgebot_generate_bom", "forgebot_generate_dashboard",
         "forgebot_audit_pcb_power", "forgebot_install_agent"]
AGENTS = ["antigravity", "claude-code", "codex", "cursor", "opencode",
          "gemini"]


def _read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def _load_spec(robot):
    return json.loads((ROOT / "examples" / robot / "robot_spec.json")
                      .read_text(encoding="utf-8"))


@pytest.mark.parametrize("rel", ["README.md", "CHANGELOG.md",
                                 "CONTRIBUTING.md", "LICENSE"])
def test_release_files_exist_and_nonempty(rel):
    path = ROOT / rel
    assert path.is_file(), rel
    text = path.read_text(encoding="utf-8")
    assert len(text) > 200, rel


def test_readme_hero_title_and_badges():
    text = _read("README.md")
    assert text.startswith("# ForgeBot-OS v11.0.0")
    assert "zero-dependency" in text
    assert "img.shields.io" in text
    for badge in ("Python", "ZERO", "285", "DRC", "MCP", "License"):
        assert badge in text


def test_readme_quickstart_commands():
    text = _read("README.md")
    assert "pip install -e ." in text
    assert "forgebot doctor" in text
    assert "forgebot run humanoid_h2_1830" in text
    assert "--mode cots_assemble" in text
    assert "--currency INR" in text
    assert "--with-dashboard" in text


def test_readme_mermaid_architecture():
    text = _read("README.md")
    assert "```mermaid" in text
    assert "flowchart TD" in text
    for stage in ("01 · Interactive Anatomy", "02 · Mechanical CAD",
                  "03 · 4-Layer PCB", "04 · Physics", "05 · Sim-to-Real",
                  "06 · Hardware Rules", "07 · Multi-Vendor BOM",
                  "robot_spec.json", "Master Engineering Cockpit"):
        assert stage in text


def test_readme_mentions_all_robots_tools_agents():
    text = _read("README.md")
    for robot in ROBOTS:
        assert robot in text
    for tool in TOOLS:
        assert tool in text
    for agent in AGENTS:
        assert agent in text
    assert "`all`" in text


def test_readme_mcp_tools_table_rows():
    text = _read("README.md")
    rows = re.findall(r"^\| `(forgebot_[a-z_]+)` \|", text, flags=re.M)
    assert rows == TOOLS


def test_readme_benchmark_numbers_match_live_engines():
    text = _read("README.md")
    for robot in ROBOTS:
        spec = _load_spec(robot)
        report = json.loads(
            (ROOT / "examples" / robot / "pipeline_out"
             / "master_verification_report.json")
            .read_text(encoding="utf-8"))
        custom = build_master_bom(spec, mode="custom_scratch")
        cots = build_master_bom(spec, mode="cots_assemble")
        for bom in (custom, cots):
            assert f"${bom['grand_total_usd']:,.2f}" in text, robot
            assert f"₹{bom['grand_total_inr']:,.2f}" in text, robot
        assert f"| {report['total_mass_kg']} |" in text or \
            f"| {report['total_mass_kg']:.1f} |" in text or \
            str(report["total_mass_kg"]) in text
        assert str(report["worst_torque_safety_factor"]) in text
        assert report["drc_violations"] == 0
        assert "| 0 | 1.0 |" in text


def test_readme_honest_scope_notes():
    text = _read("README.md").lower()
    assert "20 are" in text and "machine-checked" in text
    assert "80 require manual design review" in text
    for tool in ("mujoco", "kicad-cli", "blender", "platformio"):
        assert tool in text
    assert "deterministic estimates" in text
    assert "re-verify" in text


def test_readme_no_placeholders():
    text = _read("README.md")
    assert "lorem" not in text.lower()
    assert "TODO" not in text
    assert "TBD" not in text


def test_changelog_v11_and_v10_baseline():
    text = _read("CHANGELOG.md")
    assert "v11.0.0" in text
    assert "v10.0.0" in text
    for day in ("Day 7", "Day 8", "Day 9", "Day 10"):
        assert day in text
    for day in ("Day 1", "Day 2", "Day 3", "Day 4", "Day 5", "Day 6"):
        assert day in text


def test_contributing_ground_rules():
    text = _read("CONTRIBUTING.md").lower()
    assert "pytest" in text
    assert "stdlib" in text
    assert "never weaken" in text
    assert "robot_spec.json" in text


def test_license_is_mit_prince():
    text = _read("LICENSE")
    assert "MIT License" in text
    assert "Prince Kumar Yadav" in text
    assert "Permission is hereby granted" in text


def test_pyproject_release_metadata():
    text = _read("pyproject.toml")
    compact = text.replace(" ", "").replace('"', "")
    assert 'readme="README.md"' in text or "readme=README.md" in compact
    assert "MIT" in text
    assert "Princeyadav6b/testing" in text
    assert "version=11.0.0" in compact
    assert "dependencies=[]" in compact
    assert (ROOT / "README.md").is_file()
    try:
        import tomllib
    except ModuleNotFoundError:  # Python 3.10 fallback: text checks above
        tomllib = None
    if tomllib is not None:
        data = tomllib.loads(text)
        project = data["project"]
        assert project["version"] == "11.0.0"
        assert project["readme"] == "README.md"
        assert project["license"] == {"text": "MIT"}
        assert project["dependencies"] == []
        assert project["scripts"]["forgebot"] == "forgebot_core.cli:main"
        assert project["urls"]["Repository"] == \
            "https://github.com/Princeyadav6b/testing"
        assert project["keywords"]


def test_ci_yaml_step_indentation_locked():
    text = _read(".github/workflows/ci.yml")
    assert "\t" not in text
    lines = text.splitlines()
    # Zero column-0 step items anywhere in the file.
    for line in lines:
        assert not line.startswith(("- uses:", "- name:")), repr(line)
    # Every step item under `steps:` is indented by exactly 6 spaces.
    in_steps = False
    step_indents = []
    for line in lines:
        if line.strip() == "steps:":
            in_steps = True
            continue
        if in_steps and line.strip():
            indent = len(line) - len(line.lstrip(" "))
            if line.strip().startswith("- "):
                step_indents.append(indent)
            assert indent >= 4, repr(line)
    assert len(step_indents) >= 6
    assert set(step_indents) == {6}


def test_ci_yaml_matrix_and_commands():
    text = _read(".github/workflows/ci.yml")
    for version in ('"3.10"', '"3.11"', '"3.12"'):
        assert version in text
    assert "pytest -v" in text
    assert "doctor --json" in text
    assert "forgebot_core.cli run humanoid_h2_1830" in text


def test_doctor_final_pass_15_modules_4_specs():
    report = run_doctor()
    assert report["passed"] is True
    assert report["core_modules_total"] >= 15
    for module in ("anatomy_iso_svg", "parametric_cad_engine",
                   "cad_urdf_exporter", "ipc2221_power_audit",
                   "kicad4layer_engine", "physics_dynamics_engine",
                   "sim_to_real_exporter", "pipeline_runner",
                   "doctor", "hardware_rules_auditor",
                   "agent_installer", "bom_sourcing_engine",
                   "dashboard_generator", "mcp_server", "cli"):
        assert report["modules"][module]["status"] == "OK", module
    for robot in ROBOTS:
        entry = report["flagship_specs"][robot]
        assert entry["passed"] is True
        assert entry["part_count"] == len(_load_spec(robot)["parts"])


def test_readme_benchmark_table_header():
    text = _read("README.md")
    for column in ("Robot", "Archetype", "Mass", "DOF", "Battery",
                   "Worst torque SF", "DRC", "Parity", "audit",
                   "Custom BOM", "COTS BOM"):
        assert column in text


def test_version_consistency_across_release_surface():
    version = "11.0.0"
    assert f"ForgeBot-OS v{version}" in _read("README.md")
    assert f"v{version}" in _read("CHANGELOG.md")
    assert f'version = "{version}"' in _read("pyproject.toml")
    sys.path.insert(0, str(ROOT))
    from forgebot_core.cli import VERSION
    from forgebot_core.mcp_server import SERVER_VERSION
    assert VERSION == version
    assert SERVER_VERSION == version
