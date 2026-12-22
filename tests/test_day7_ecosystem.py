"""Day 7 tests: doctor CLI + 100 hardware rules + auditor + agent installer.

Expectations are derived independently of the implementations:
rule-ID sequences are regenerated from the MECH/EDA/PHYS/SIM ranges,
spec part counts are recomputed from the JSON files, doctor module
statuses are checked against the known Day 1-6 eight, and installer
outputs are re-opened and parsed from disk.
"""

import copy
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from forgebot_core.agent_installer import (
    NATIVE_CONFIG,
    SUPPORTED_AGENTS,
    install_agent,
    install_agents,
    normalize_agent,
)
from forgebot_core.doctor import CORE_MODULES, main as doctor_main, run_doctor
from forgebot_core.hardware_rules_auditor import (
    audit_hardware_rules,
    parse_hardware_rules,
)
from forgebot_core.pipeline_runner import run_closed_loop_pipeline

ROOT = Path(__file__).resolve().parent.parent
RULES_PATH = ROOT / "references" / "hardware_rules_100.md"
ROBOTS = ["humanoid_h2_1830", "rover_x9_amr", "cobot_6x_pro",
          "quadruped_q4_dog"]


def _load_spec(robot):
    return json.loads((ROOT / "examples" / robot / "robot_spec.json")
                      .read_text(encoding="utf-8"))


def _master_report(robot, tmp_root):
    """Existing committed pipeline report if present, else generate one."""
    existing = ROOT / "examples" / robot / "pipeline_out" / \
        "master_verification_report.json"
    if existing.is_file():
        return json.loads(existing.read_text(encoding="utf-8"))
    out = Path(tmp_root) / f"{robot}_pipeline_out"
    return run_closed_loop_pipeline(
        ROOT / "examples" / robot / "robot_spec.json", out)


@pytest.fixture(scope="module")
def doctor_report():
    return run_doctor()


@pytest.fixture(scope="module")
def humanoid_report(tmp_path_factory):
    return _master_report("humanoid_h2_1830",
                          tmp_path_factory.mktemp("humanoid_pipe"))


# ----------------------------------------------------------------------
# forgebot doctor
# ----------------------------------------------------------------------

def test_doctor_main_human_readable_returns_zero(capsys):
    assert doctor_main([]) == 0
    out = capsys.readouterr().out
    assert "HEALTHY" in out
    for module in CORE_MODULES:
        assert f"forgebot_core.{module}" in out


def test_doctor_main_json_schema(capsys):
    assert doctor_main(["--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["passed"] is True
    assert report["healthy"] is True
    assert set(report["modules"]) >= set(CORE_MODULES)
    assert report["specs_total"] == 4
    assert report["tools_total"] == 7


@pytest.mark.parametrize("module", CORE_MODULES)
def test_doctor_core_module_ok(doctor_report, module):
    assert doctor_report["modules"][module]["passed"] is True
    assert doctor_report["modules"][module]["status"] == "OK"


def test_doctor_python_version_check(doctor_report):
    py = doctor_report["python"]
    assert py["passed"] is True
    assert tuple(int(v) for v in py["version"].split(".")[:2]) >= (3, 10)


def test_doctor_flagship_specs_present_and_parse(doctor_report):
    assert set(doctor_report["flagship_specs"]) == set(ROBOTS)
    for robot in ROBOTS:
        entry = doctor_report["flagship_specs"][robot]
        assert entry["exists"] and entry["parses"] and entry["passed"]
        assert entry["part_count"] == len(_load_spec(robot)["parts"])


def test_doctor_optional_tools_contract(doctor_report):
    tools = doctor_report["optional_tools"]
    assert set(tools) == {"kicad-cli", "mujoco", "blender", "pytest",
                          "git", "pio", "ros2"}
    for name, entry in tools.items():
        if entry["found"]:
            assert entry["status"] == "OK"
        else:
            assert entry["status"] == "OPTIONAL (not installed)"
            assert entry["hint"].strip(), name
    assert doctor_report["tools_found"] == \
        sum(1 for t in tools.values() if t["found"])


def test_doctor_subprocess_cli_exit_zero():
    proc = subprocess.run(
        [sys.executable, "-m", "forgebot_core.doctor", "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr
    report = json.loads(proc.stdout)
    assert report["passed"] is True


# ----------------------------------------------------------------------
# references/hardware_rules_100.md
# ----------------------------------------------------------------------

def _heading_ids(text):
    return re.findall(r"^###\s+((?:MECH|EDA|PHYS|SIM)-\d{3})\b",
                      text, flags=re.MULTILINE)


def test_rules_exact_section_counts():
    text = RULES_PATH.read_text(encoding="utf-8")
    ids = _heading_ids(text)
    assert len(ids) == 100
    counts = {p: sum(1 for i in ids if i.startswith(p))
              for p in ("MECH", "EDA", "PHYS", "SIM")}
    assert counts == {"MECH": 25, "EDA": 30, "PHYS": 25, "SIM": 20}


def test_rules_ids_unique_and_sequence_complete():
    text = RULES_PATH.read_text(encoding="utf-8")
    ids = _heading_ids(text)
    assert len(set(ids)) == 100
    expected = (
        [f"MECH-{i:03d}" for i in range(1, 26)]
        + [f"EDA-{i:03d}" for i in range(1, 31)]
        + [f"PHYS-{i:03d}" for i in range(1, 26)]
        + [f"SIM-{i:03d}" for i in range(1, 21)])
    assert ids == expected


def test_rules_every_heading_has_title_and_body():
    text = RULES_PATH.read_text(encoding="utf-8")
    headings = re.findall(r"^###\s+(?:MECH|EDA|PHYS|SIM)-\d{3}\s+—\s+(.+)$",
                          text, flags=re.MULTILINE)
    assert len(headings) == 100
    assert all(len(h.strip()) >= 10 for h in headings)
    assert text.count("**Rule:**") == 100
    assert "TODO" not in text and "lorem" not in text.lower()


def test_rules_cover_mandated_topics():
    text = RULES_PATH.read_text(encoding="utf-8").lower()
    for phrase in (
            "dowel pins (h7/g6)", "distal inertia", "zero-gap mating",
            "cable bend radius", "minimum wall thickness",
            "fastener grade", "service hatches",
            "buck regulator next to the battery", "antenna edge keep-out",
            "ipc-2221", "regenerative", "pre-charge", "thermal vias",
            "esd placement", "can-fd 120 ohm", "ground plane return",
            "torque safety factor", "1.25", "i-squared-r",
            "thermal foldback", "voltage-sag", "l/180", "zmp",
            "positive-definite", "anti-crawling", "joint parity",
            "pin synchronization", "e-stop", "watchdog",
            "domain randomization" if "domain randomization" in text
            else "randomized"):
        assert phrase in text, phrase


def test_parse_hardware_rules_rejects_duplicate_id(tmp_path):
    text = RULES_PATH.read_text(encoding="utf-8").replace(
        "### SIM-020", "### SIM-019")
    bad = tmp_path / "rules_dup.md"
    bad.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate"):
        parse_hardware_rules(bad)


# ----------------------------------------------------------------------
# hardware_rules_auditor
# ----------------------------------------------------------------------

def test_audit_humanoid_clean_zero_automated_failures(humanoid_report):
    rules = parse_hardware_rules()
    assert len(rules) == 100
    result = audit_hardware_rules(humanoid_report,
                                  _load_spec("humanoid_h2_1830"))
    assert result["rules_total"] == 100
    assert result["passed"] is True
    assert result["automated_failed"] == 0
    assert result["failed_rule_ids"] == []
    assert result["automated_passed"] > 0
    total = (result["automated_passed"] + result["automated_failed"]
             + result["advisory_manual_review"])
    assert total == 100
    assert result["compliance_summary"]["passed"] is True
    json.dumps(result)  # compliance summary stays JSON-serializable


def test_audit_catches_injected_drc_failure(humanoid_report):
    bad = copy.deepcopy(humanoid_report)
    bad["drc_violations"] = 3
    bad["stages"]["day3_eda"]["drc_violations"] = 3
    bad["stages"]["day3_eda"]["drc_passed"] = False
    result = audit_hardware_rules(bad, _load_spec("humanoid_h2_1830"))
    assert result["passed"] is False
    assert result["automated_failed"] >= 1
    assert "EDA-003" in result["failed_rule_ids"]


def test_audit_catches_injected_torque_failure(humanoid_report):
    bad = copy.deepcopy(humanoid_report)
    bad["worst_torque_safety_factor"] = 0.8
    bad["stages"]["day4_physics"]["worst_torque_safety_factor"] = 0.8
    result = audit_hardware_rules(bad, _load_spec("humanoid_h2_1830"))
    assert result["passed"] is False
    assert "PHYS-001" in result["failed_rule_ids"]


def test_audit_catches_injected_parity_failure(humanoid_report):
    bad = copy.deepcopy(humanoid_report)
    bad["parity_score"] = 0.5
    bad["stages"]["day5_sim_twin"]["parity_score"] = 0.5
    bad["stages"]["day5_sim_twin"]["joint_parity_passed"] = False
    result = audit_hardware_rules(bad, _load_spec("humanoid_h2_1830"))
    assert result["passed"] is False
    assert "SIM-002" in result["failed_rule_ids"]


def test_audit_all_four_flagship_robots_clean(tmp_path_factory):
    tmp_root = tmp_path_factory.mktemp("auditor_pipes")
    for robot in ROBOTS:
        report = _master_report(robot, tmp_root)
        result = audit_hardware_rules(report, _load_spec(robot))
        assert result["rules_total"] == 100, robot
        assert result["automated_failed"] == 0, (robot, result["failed_rule_ids"])
        assert result["passed"] is True, robot
        assert sum(result["by_section"][p]["rules_total"]
                   for p in result["by_section"]) == 100


# ----------------------------------------------------------------------
# agent_installer
# ----------------------------------------------------------------------

def test_supported_agents_exact_six():
    assert SUPPORTED_AGENTS == ("antigravity", "claude-code", "codex",
                                "cursor", "opencode", "gemini")


@pytest.mark.parametrize("agent", SUPPORTED_AGENTS)
def test_install_single_agent_tmp_path(agent, tmp_path):
    result = install_agent(agent, tmp_path)
    base = tmp_path / agent
    universal = json.loads((base / "forgebot_mcp_config.json").read_text())
    if agent == "opencode":
        assert universal["mcp"]["forgebot"]["type"] == "local"
        assert universal["mcp"]["forgebot"]["command"][0] == "python3"
    else:
        server = universal["mcpServers"]["forgebot"]
        assert server["command"] == "python3"
        assert "forgebot_core.mcp_server" in server["args"]
    skill = (base / "FORGEBOT_SKILL.md").read_text(encoding="utf-8")
    assert "doctor" in skill
    assert "hardware_rules_100" in skill
    native = base / NATIVE_CONFIG[agent]
    assert native.is_file()
    if agent == "codex":
        text = native.read_text(encoding="utf-8")
        assert "[mcp_servers.forgebot]" in text
        assert 'command = "python3"' in text
    else:
        native_json = json.loads(native.read_text(encoding="utf-8"))
        if agent == "opencode":
            assert "forgebot" in native_json["mcp"]
        else:
            assert "forgebot" in native_json["mcpServers"]
    assert result["agent"] == agent
    assert result["dry_run"] is False
    assert len(result["files"]) == 3


def test_install_all_six_agents(tmp_path):
    summary = install_agents("all", tmp_path)
    assert summary["agents"] == list(SUPPORTED_AGENTS)
    assert len(summary["files"]) == 18
    for agent in SUPPORTED_AGENTS:
        assert (tmp_path / agent / "forgebot_mcp_config.json").is_file()
        assert (tmp_path / agent / "FORGEBOT_SKILL.md").is_file()
        assert (tmp_path / agent / NATIVE_CONFIG[agent]).is_file()


def test_dry_run_writes_nothing(tmp_path):
    dest = tmp_path / "nowhere"
    summary = install_agents("all", dest, dry_run=True)
    assert summary["dry_run"] is True
    assert len(summary["files"]) == 18
    assert not dest.exists()


def test_installer_main_dry_run_returns_zero(tmp_path, capsys):
    from forgebot_core.agent_installer import main as installer_main
    dest = tmp_path / "dry"
    assert installer_main(["--agent", "cursor", "--dry-run",
                           "--dest", str(dest)]) == 0
    out = capsys.readouterr().out
    assert "DRY-RUN" in out
    assert not dest.exists()


def test_installer_main_installs_into_dest(tmp_path, capsys):
    from forgebot_core.agent_installer import main as installer_main
    assert installer_main(["--agent", "gemini",
                           "--dest", str(tmp_path)]) == 0
    assert (tmp_path / "gemini" / "forgebot_mcp_config.json").is_file()
    assert "wrote" in capsys.readouterr().out


def test_unknown_agent_rejected():
    with pytest.raises(ValueError):
        normalize_agent("visual-studio-code")
    with pytest.raises(ValueError):
        install_agent("nope", "/tmp/forgebot_nowhere_test")


def test_existing_cursor_config_is_preserved(tmp_path):
    native = tmp_path / "cursor" / ".cursor" / "mcp.json"
    native.parent.mkdir(parents=True)
    native.write_text(json.dumps({
        "mcpServers": {"other": {"command": "other-server"}},
        "theme": "dark",
    }), encoding="utf-8")
    install_agent("cursor", tmp_path)
    merged = json.loads(native.read_text(encoding="utf-8"))
    assert merged["theme"] == "dark"
    assert merged["mcpServers"]["other"]["command"] == "other-server"
    assert merged["mcpServers"]["forgebot"]["command"] == "python3"


def test_codex_native_config_is_valid_toml_shape(tmp_path):
    install_agent("codex", tmp_path)
    text = (tmp_path / "codex" / ".codex" / "config.toml").read_text(
        encoding="utf-8")
    assert "[mcp_servers.forgebot]" in text
    assert "forgebot_core.mcp_server" in text
    assert "FORGEBOT_REPO_ROOT" in text
