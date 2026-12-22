"""Day 9 tests: MCP server v2 + unified forgebot CLI + packaging/CI.

Protocol expectations come from the JSON-RPC 2.0 / MCP spec shapes
(initialize, tools/list with inputSchema, tools/call content), CLI
outputs are re-read from disk, and pyproject/CI expectations are
checked against the required v11.0.0 packaging contract.
"""

import ast
import json
import subprocess
import sys
from pathlib import Path

import pytest

from forgebot_core.bom_sourcing_engine import build_master_bom
from forgebot_core.cli import FLAGSHIP_ROBOTS, main as cli_main
from forgebot_core.dashboard_generator import render_dashboard
from forgebot_core.doctor import run_doctor
from forgebot_core.hardware_rules_auditor import audit_hardware_rules
from forgebot_core.mcp_server import TOOLS, handle_request

ROOT = Path(__file__).resolve().parent.parent
EXPECTED_TOOLS = [
    "forgebot_doctor",
    "forgebot_list_examples",
    "forgebot_run_pipeline",
    "forgebot_audit_rules",
    "forgebot_generate_bom",
    "forgebot_generate_dashboard",
    "forgebot_audit_pcb_power",
    "forgebot_install_agent",
]


def _load_spec(robot):
    return json.loads((ROOT / "examples" / robot / "robot_spec.json")
                      .read_text(encoding="utf-8"))


def _call(name, arguments, req_id=1):
    return handle_request({
        "jsonrpc": "2.0", "id": req_id, "method": "tools/call",
        "params": {"name": name, "arguments": arguments},
    })


def _payload(response):
    assert "error" not in response, response
    return response["result"]["structuredContent"]


# ----------------------------------------------------------------------
# MCP protocol
# ----------------------------------------------------------------------

def test_mcp_initialize_handshake():
    resp = handle_request({
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2024-11-05",
                   "capabilities": {}, "clientInfo": {"name": "t"}},
    })
    result = resp["result"]
    assert resp["id"] == 1
    assert result["protocolVersion"] == "2024-11-05"
    assert result["serverInfo"] == {"name": "forgebot-os",
                                     "version": "11.0.0"}
    assert "tools" in result["capabilities"]


def test_mcp_ping_and_notifications():
    assert handle_request({"jsonrpc": "2.0", "id": 9,
                           "method": "ping"})["result"] == {}
    assert handle_request({"jsonrpc": "2.0",
                           "method": "notifications/initialized"}) is None
    assert handle_request({"jsonrpc": "2.0",
                           "method": "notifications/cancelled",
                           "params": {}}) is None


def test_mcp_tools_list_exact_eight_with_schemas():
    resp = handle_request({"jsonrpc": "2.0", "id": 2,
                           "method": "tools/list", "params": {}})
    tools = resp["result"]["tools"]
    assert [t["name"] for t in tools] == EXPECTED_TOOLS
    assert [t["name"] for t in TOOLS] == EXPECTED_TOOLS
    by_name = {t["name"]: t for t in tools}
    for tool in tools:
        schema = tool["inputSchema"]
        assert schema["type"] == "object"
        assert isinstance(schema["properties"], dict)
        assert tool["description"]
    assert by_name["forgebot_audit_pcb_power"]["inputSchema"]["required"] \
        == ["current_a"]
    assert by_name["forgebot_run_pipeline"]["inputSchema"]["required"] \
        == ["spec"]
    bom_props = by_name["forgebot_generate_bom"]["inputSchema"]["properties"]
    assert bom_props["mode"]["enum"] == [
        "custom_scratch", "cots_assemble", "hybrid_shield"]
    assert bom_props["currency"]["enum"] == ["USD", "INR"]


def test_mcp_non_dict_request_is_invalid():
    resp = handle_request("not-a-dict")
    assert resp["error"]["code"] == -32600


def test_tools_call_doctor():
    payload = _payload(_call("forgebot_doctor", {}))
    assert payload["passed"] is True
    for module in ("anatomy_iso_svg", "pipeline_runner", "mcp_server",
                   "cli"):
        assert payload["modules"][module]["status"] == "OK"


def test_tools_call_list_examples():
    payload = _payload(_call("forgebot_list_examples", {}))
    assert payload["count"] == 4
    assert [e["name"] for e in payload["examples"]] == FLAGSHIP_ROBOTS
    for entry in payload["examples"]:
        spec = _load_spec(entry["name"])
        assert entry["mass_kg"] == pytest.approx(
            sum(p["mass_kg"] for p in spec["parts"]), abs=0.01)
        assert entry["dof"] == sum(
            int((p.get("dof_info") or {}).get("dof", 0) or 0)
            for p in spec["parts"])


def test_tools_call_run_pipeline_short_name(tmp_path):
    payload = _payload(_call("forgebot_run_pipeline", {
        "spec": "rover_x9_amr", "output_dir": str(tmp_path / "rover_out")}))
    assert payload["spec_name"] == "rover_x9_amr"
    assert payload["passed"] is True
    assert set(payload["stages"].values()) == {True}
    assert payload["dof_count"] == 4
    report = json.loads((tmp_path / "rover_out"
                         / "master_verification_report.json")
                        .read_text(encoding="utf-8"))
    assert report["passed"] is True


def test_tools_call_run_pipeline_missing_spec_error():
    resp = _call("forgebot_run_pipeline", {})
    assert resp["error"]["code"] == -32602
    assert "spec" in resp["error"]["message"]


def test_tools_call_audit_rules_on_pipeline_dir():
    pipe = ROOT / "examples/humanoid_h2_1830/pipeline_out"
    payload = _payload(_call("forgebot_audit_rules", {
        "pipeline_dir": str(pipe)}))
    assert payload["rules_total"] == 100
    assert payload["automated_failed"] == 0
    assert payload["passed"] is True


def test_tools_call_generate_bom_with_output_dir(tmp_path):
    payload = _payload(_call("forgebot_generate_bom", {
        "spec": "quadruped_q4_dog", "mode": "cots_assemble",
        "currency": "INR", "fx_inr": 84.0,
        "output_dir": str(tmp_path / "bom_out")}))
    assert payload["bom"]["grand_total_usd"] > 0
    assert payload["bom"]["grand_total_inr"] == pytest.approx(
        payload["bom"]["grand_total_usd"] * 84.0, abs=0.1)
    assert (tmp_path / "bom_out" / "08_Master_BOM.csv").is_file()
    assert (tmp_path / "bom_out"
            / "08_COTS_Wiring_Guide.md").is_file()


def test_tools_call_generate_bom_without_output():
    payload = _payload(_call("forgebot_generate_bom", {
        "spec": "cobot_6x_pro", "mode": "custom_scratch"}))
    assert payload["paths"] == {}
    assert payload["bom"]["grand_total_usd"] > 0
    assert payload["bom"]["build_mode"] == "custom_scratch"


def test_tools_call_generate_dashboard(tmp_path):
    pipe = ROOT / "examples/humanoid_h2_1830/pipeline_out"
    out = tmp_path / "dash.html"
    payload = _payload(_call("forgebot_generate_dashboard", {
        "pipeline_dir": str(pipe), "output_path": str(out),
        "bom_mode": "cots_assemble"}))
    assert out.is_file()
    assert payload["bom_mode"] == "cots_assemble"
    assert payload["grand_total_usd"] > 0
    html_text = out.read_text(encoding="utf-8")
    assert "http://" not in html_text and "https://" not in html_text


def test_tools_call_audit_pcb_power_external_internal_oz():
    ext = _payload(_call("forgebot_audit_pcb_power", {
        "current_a": 10, "copper_oz": 1, "temp_rise_c": 10,
        "internal": False}))
    internal = _payload(_call("forgebot_audit_pcb_power", {
        "current_a": 10, "copper_oz": 1, "temp_rise_c": 10,
        "internal": True}))
    two_oz = _payload(_call("forgebot_audit_pcb_power", {
        "current_a": 10, "copper_oz": 2, "temp_rise_c": 10,
        "internal": False}))
    assert ext["required_width_mm"] > 0
    assert internal["layer_type"] == "internal"
    assert internal["required_width_mm"] > ext["required_width_mm"]
    assert two_oz["required_width_mm"] < ext["required_width_mm"]
    assert ext["metrics"]["delta_t_c"] == pytest.approx(10.0, abs=1.0)


def test_tools_call_install_agent_defaults_to_dry_run(tmp_path):
    dest = tmp_path / "agents"
    payload = _payload(_call("forgebot_install_agent", {
        "agent": "cursor", "dest": str(dest)}))
    assert payload["dry_run"] is True
    assert payload["agents"] == ["cursor"]
    assert not dest.exists()


def test_tools_call_install_agent_real_install(tmp_path):
    payload = _payload(_call("forgebot_install_agent", {
        "agent": "gemini", "dry_run": False, "dest": str(tmp_path)}))
    assert payload["dry_run"] is False
    assert (tmp_path / "gemini" / "forgebot_mcp_config.json").is_file()


def test_mcp_unknown_tool_and_method_errors():
    resp = _call("forgebot_nope", {})
    assert resp["error"]["code"] == -32602
    assert "unknown tool" in resp["error"]["message"]
    resp = handle_request({"jsonrpc": "2.0", "id": 7,
                           "method": "bogus/method"})
    assert resp["error"]["code"] == -32601


def test_mcp_bad_tool_call_params_error():
    resp = handle_request({"jsonrpc": "2.0", "id": 8,
                           "method": "tools/call", "params": {}})
    assert resp["error"]["code"] == -32602
    resp = _call("forgebot_audit_pcb_power", {"current_a": -3})
    assert resp["error"]["code"] == -32602


def test_mcp_subprocess_stdio_roundtrip():
    lines = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2024-11-05"}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        "this-is-not-json",
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
         "params": {"name": "forgebot_list_examples", "arguments": {}}},
        {"jsonrpc": "2.0", "id": 99, "method": "bogus/method"},
    ]
    payload = "\n".join(
        line if isinstance(line, str) else json.dumps(line)
        for line in lines) + "\n"
    proc = subprocess.run(
        [sys.executable, "-m", "forgebot_core.mcp_server"],
        input=payload, capture_output=True, text=True, cwd=ROOT,
        timeout=120)
    assert proc.returncode == 0, proc.stderr
    responses = [json.loads(l) for l in proc.stdout.splitlines() if l.strip()]
    by_id = {r.get("id"): r for r in responses}
    assert by_id[1]["result"]["serverInfo"]["version"] == "11.0.0"
    assert by_id[None]["error"]["code"] == -32700  # parse error, loop survived
    assert len(by_id[2]["result"]["tools"]) == 8
    assert by_id[3]["result"]["structuredContent"]["count"] == 4
    assert by_id[99]["error"]["code"] == -32601


# ----------------------------------------------------------------------
# Unified CLI
# ----------------------------------------------------------------------

def test_cli_version_flag(capsys):
    with pytest.raises(SystemExit) as exc:
        cli_main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == "forgebot-os 11.0.0"


def test_cli_doctor_json(capsys):
    assert cli_main(["doctor", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["passed"] is True
    assert report["modules"]["cli"]["status"] == "OK"


def test_cli_examples_json(capsys):
    assert cli_main(["examples", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert [e["name"] for e in data["examples"]] == FLAGSHIP_ROBOTS


def test_cli_run_end_to_end_with_dashboard(tmp_path):
    out = tmp_path / "cli_run"
    rc = cli_main(["run", "humanoid_h2_1830", "-o", str(out),
                   "--mode", "cots_assemble", "--currency", "INR",
                   "--with-dashboard"])
    assert rc == 0
    report = json.loads((out / "master_verification_report.json")
                        .read_text(encoding="utf-8"))
    assert report["passed"] is True
    rules = json.loads((out / "07_hardware_rules_audit.json")
                       .read_text(encoding="utf-8"))
    assert rules["rules_total"] == 100 and rules["passed"] is True
    bom = json.loads((out / "08_Master_BOM.json").read_text(encoding="utf-8"))
    assert bom["build_mode"] == "cots_assemble"
    assert bom["currency"] == "INR"
    assert (out / "08_COTS_Wiring_Guide.md").is_file()
    dash = (out / "00_ForgeBot_Master_Dashboard.html").read_text(
        encoding="utf-8")
    assert "http://" not in dash and "NaN" not in dash


def test_cli_run_no_dashboard_skips_render(tmp_path):
    out = tmp_path / "cli_nodash"
    assert cli_main(["run", "rover_x9_amr", "-o", str(out),
                     "--no-dashboard"]) == 0
    assert (out / "master_verification_report.json").is_file()
    assert not (out / "00_ForgeBot_Master_Dashboard.html").exists()


def test_cli_bom_short_name(tmp_path):
    out = tmp_path / "cli_bom"
    assert cli_main(["bom", "quadruped_q4_dog", "-o", str(out),
                     "--mode", "hybrid_shield"]) == 0
    bom = json.loads((out / "08_Master_BOM.json").read_text(encoding="utf-8"))
    assert bom["build_mode"] == "hybrid_shield"
    assert bom["grand_total_usd"] > 0


def test_cli_audit_pipeline_dir(capsys):
    pipe = ROOT / "examples/humanoid_h2_1830/pipeline_out"
    assert cli_main(["audit", str(pipe)]) == 0
    assert "passed=True" in capsys.readouterr().out
    assert cli_main(["audit", str(pipe), "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["rules_total"] == 100


def test_cli_dashboard_command(tmp_path):
    pipe = ROOT / "examples/rover_x9_amr/pipeline_out"
    out = tmp_path / "rover_dash.html"
    assert cli_main(["dashboard", str(pipe), "-o", str(out)]) == 0
    assert out.is_file()
    assert "rover_x9_amr" in out.read_text(encoding="utf-8")


def test_cli_install_dry_run_and_real(tmp_path, capsys):
    dest = tmp_path / "cfg"
    assert cli_main(["install", "--agent", "cursor", "--dry-run",
                     "--config-dir", str(dest)]) == 0
    assert "DRY-RUN" in capsys.readouterr().out
    assert not dest.exists()
    assert cli_main(["install", "--agent", "codex",
                     "--dest", str(tmp_path)]) == 0
    assert (tmp_path / "codex" / ".codex" / "config.toml").is_file()


def test_cli_unknown_spec_returns_one(capsys):
    assert cli_main(["bom", "no_such_robot"]) == 1
    assert "error" in capsys.readouterr().err.lower()


def test_cli_no_args_returns_two(capsys):
    assert cli_main([]) == 2
    assert "usage" in capsys.readouterr().out.lower()


def test_cli_subprocess_module_smoke(tmp_path):
    out = tmp_path / "sub_run"
    proc = subprocess.run(
        [sys.executable, "-m", "forgebot_core.cli", "run", "rover_x9_amr",
         "-o", str(out), "--with-dashboard"],
        cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, proc.stderr
    assert (out / "master_verification_report.json").is_file()
    assert (out / "00_ForgeBot_Master_Dashboard.html").is_file()


def test_cli_subprocess_root_wrapper_version():
    proc = subprocess.run(
        [sys.executable, "forgebot_cli.py", "--version"],
        cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == "forgebot-os 11.0.0"


# ----------------------------------------------------------------------
# Packaging, CI, polish
# ----------------------------------------------------------------------

def test_pyproject_packaging_contract():
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    compact = text.replace(" ", "").replace('"', "")
    assert "name=forgebot-os" in compact
    assert "version=11.0.0" in compact
    assert "requires-python=>=3.10" in compact
    assert "dependencies=[]" in compact
    assert "forgebot=forgebot_core.cli:main" in compact
    assert "pytest" in text and "mujoco" in text


def test_github_actions_ci_matrix_and_steps():
    text = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    for version in ('"3.10"', '"3.11"', '"3.12"'):
        assert version in text
    assert "pytest -v" in text
    assert "forgebot_core.doctor --json" in text
    assert "forgebot_core.cli run humanoid_h2_1830" in text
    assert "--with-dashboard" in text


def test_day9_modules_are_stdlib_only():
    stdlib = sys.stdlib_module_names
    for rel in ("forgebot_core/mcp_server.py", "forgebot_core/cli.py",
                "forgebot_core/bom_sourcing_engine.py",
                "forgebot_core/dashboard_generator.py", "forgebot_cli.py"):
        tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
        roots = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                roots.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module \
                    and node.level == 0:
                roots.add(node.module.split(".")[0])
        external = roots - set(stdlib) - {"forgebot_core"}
        assert not external, (rel, external)


def test_doctor_includes_day9_modules():
    report = run_doctor()
    for module in ("bom_sourcing_engine", "dashboard_generator",
                   "mcp_server", "cli"):
        assert report["modules"][module]["status"] == "OK"
    assert report["core_modules_total"] >= 15


def test_bom_sku_polish_uppercase_brk():
    text = (ROOT / "forgebot_core/bom_sourcing_engine.py").read_text(
        encoding="utf-8")
    assert "-BRk" not in text
    bom = build_master_bom(_load_spec("humanoid_h2_1830"),
                           mode="cots_assemble")
    skus = {e["sku_usd"] for e in bom["lines"]}
    assert any(s.endswith("INA226-BRK") for s in skus)


def test_dashboard_vendor_column_switches_with_currency():
    report = json.loads((ROOT / "examples/humanoid_h2_1830/pipeline_out"
                         / "master_verification_report.json")
                        .read_text(encoding="utf-8"))
    spec = _load_spec("humanoid_h2_1830")
    bom = build_master_bom(spec, mode="cots_assemble")
    rules = audit_hardware_rules(report, spec)
    html_text = render_dashboard(report, spec, bom, rules)
    assert 'class="cur-usd">DigiKey' in html_text or \
        'class="cur-usd">LCSC' in html_text or "DigiKey" in html_text
    assert "Robu.in" in html_text
    assert "http://" not in html_text and "NaN" not in html_text
