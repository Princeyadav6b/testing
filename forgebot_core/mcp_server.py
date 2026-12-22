"""Day 9 — ForgeBot-OS MCP server v2 (pure stdlib JSON-RPC 2.0 / stdio).

Makes the whole ForgeBot-OS engine callable from any MCP client
(Claude Code, Cursor, Codex, Gemini, OpenCode, Antigravity) with
ZERO third-party packages — no ``mcp`` pip dependency required:

    python3 -m forgebot_core.mcp_server

Protocol: newline-delimited JSON-RPC 2.0 on stdio (Content-Length
framed messages are also accepted).  Methods: ``initialize``,
``notifications/initialized``, ``ping``, ``tools/list``,
``tools/call``.  The stdio loop never crashes: bad JSON, unknown
methods/tools and missing files become JSON-RPC errors.

Eight tools: forgebot_doctor, forgebot_list_examples,
forgebot_run_pipeline, forgebot_audit_rules, forgebot_generate_bom,
forgebot_generate_dashboard, forgebot_audit_pcb_power,
forgebot_install_agent (dry-run by default).
"""

import json
import sys
from pathlib import Path

SERVER_NAME = "forgebot-os"
SERVER_VERSION = "11.0.0"
DEFAULT_PROTOCOL = "2024-11-05"

FLAGSHIP_ROBOTS = [
    "humanoid_h2_1830",
    "rover_x9_amr",
    "cobot_6x_pro",
    "quadruped_q4_dog",
]


def _repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _spec_from_args(args):
    """Resolve a spec from spec/example/spec_path args (name or path)."""
    value = None
    for key in ("spec", "example", "spec_path", "robot", "input"):
        if args.get(key):
            value = args[key]
            break
    if not value:
        raise ValueError(
            "missing spec: pass a flagship robot name "
            f"({', '.join(FLAGSHIP_ROBOTS)}) or a robot_spec.json path")
    text = str(value)
    candidate = Path(text)
    if candidate.is_file():
        return candidate
    if text in FLAGSHIP_ROBOTS:
        path = _repo_root() / "examples" / text / "robot_spec.json"
        if path.is_file():
            return path
    raise FileNotFoundError(f"spec not found: {value}")


def _load_spec_dict(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _list_examples(args=None):
    examples = []
    for robot in FLAGSHIP_ROBOTS:
        rel = f"examples/{robot}/robot_spec.json"
        path = _repo_root() / rel
        if not path.is_file():
            continue
        spec = _load_spec_dict(path)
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
            "spec_path": rel,
        })
    return {"examples": examples, "count": len(examples)}


def _pipeline_summary(report, output_dir):
    stages = report.get("stages") or {}
    return {
        "spec_name": report.get("spec_name"),
        "archetype": report.get("archetype"),
        "passed": report.get("passed"),
        "total_mass_kg": report.get("total_mass_kg"),
        "dof_count": report.get("dof_count"),
        "battery_runtime_h": report.get("battery_runtime_h"),
        "worst_torque_safety_factor": report.get("worst_torque_safety_factor"),
        "drc_violations": report.get("drc_violations"),
        "parity_score": report.get("parity_score"),
        "pipeline_runtime_s": report.get("pipeline_runtime_s"),
        "stages": {name: bool(stage.get("passed"))
                   for name, stage in stages.items()},
        "output_dir": str(output_dir),
        "master_report_path": str(Path(output_dir)
                                  / "master_verification_report.json"),
    }


def _tool_doctor(args):
    from forgebot_core.doctor import run_doctor
    return run_doctor()


def _tool_run_pipeline(args):
    from forgebot_core.pipeline_runner import run_closed_loop_pipeline

    spec_path = _spec_from_args(args)
    output_dir = (args.get("output_dir") or args.get("out_dir")
                  or args.get("output"))
    if output_dir:
        out = Path(output_dir)
    elif spec_path.parent.name == "pipeline_out":
        out = spec_path.parent
    else:
        out = spec_path.parent / "pipeline_out"
    report = run_closed_loop_pipeline(spec_path, out)
    return _pipeline_summary(report, out)


def _tool_audit_rules(args):
    from forgebot_core.hardware_rules_auditor import audit_hardware_rules

    pipeline_dir = args.get("pipeline_dir")
    master_report = args.get("master_report")
    spec_path = None
    report = None
    if master_report:
        report = json.loads(Path(master_report).read_text(encoding="utf-8"))
    elif pipeline_dir:
        report_path = Path(pipeline_dir) / "master_verification_report.json"
        if not report_path.is_file():
            raise FileNotFoundError(
                f"master_verification_report.json not found in {pipeline_dir}")
        report = json.loads(report_path.read_text(encoding="utf-8"))

    if args.get("spec") or args.get("example") or args.get("robot") \
            or args.get("spec_path"):
        spec_path = _spec_from_args(args)
    elif report is not None:
        spec_name = report.get("spec_name")
        candidates = []
        if pipeline_dir:
            base = Path(pipeline_dir)
            candidates += [base / "robot_spec.json",
                           base.parent / "robot_spec.json"]
        if spec_name:
            candidates.append(_repo_root() / "examples" / str(spec_name)
                              / "robot_spec.json")
        for candidate in candidates:
            if candidate.is_file():
                spec_path = candidate
                break

    if report is None:
        # Robot given but no pipeline yet: generate one beside the spec.
        if spec_path is None:
            raise ValueError(
                "forgebot_audit_rules needs pipeline_dir, master_report, "
                "or a spec/example to audit")
        from forgebot_core.pipeline_runner import run_closed_loop_pipeline

        out = spec_path.parent / "pipeline_out"
        if not (out / "master_verification_report.json").is_file():
            report = run_closed_loop_pipeline(spec_path, out)
        else:
            report = json.loads((out / "master_verification_report.json")
                                .read_text(encoding="utf-8"))
    spec = _load_spec_dict(spec_path) if spec_path else None
    return audit_hardware_rules(report, spec)


def _tool_generate_bom(args):
    from forgebot_core.bom_sourcing_engine import (
        build_master_bom, write_day8_pack)

    spec_path = _spec_from_args(args)
    spec = _load_spec_dict(spec_path)
    mode = args.get("mode", "custom_scratch")
    currency = args.get("currency", "USD")
    fx_inr = float(args.get("fx_inr", 84.0))
    output_dir = args.get("output_dir") or args.get("out_dir")
    if output_dir:
        paths, bom = write_day8_pack(spec, output_dir, mode=mode,
                                     currency=currency, fx_inr=fx_inr)
        return {"bom": bom, "paths": {k: str(v) for k, v in paths.items()}}
    bom = build_master_bom(spec, mode=mode, currency=currency, fx_inr=fx_inr)
    return {"bom": bom, "paths": {}}


def _tool_generate_dashboard(args):
    from forgebot_core.dashboard_generator import generate_dashboard
    from forgebot_core.pipeline_runner import run_closed_loop_pipeline

    pipeline_dir = args.get("pipeline_dir")
    spec_path = None
    if args.get("spec") or args.get("example") or args.get("robot") \
            or args.get("spec_path"):
        spec_path = _spec_from_args(args)
    if pipeline_dir:
        base = Path(pipeline_dir)
    elif spec_path is not None:
        base = spec_path.parent / "pipeline_out"
        if not (base / "master_verification_report.json").is_file():
            run_closed_loop_pipeline(spec_path, base)
    else:
        raise ValueError(
            "forgebot_generate_dashboard needs pipeline_dir or spec/example")
    output_path = args.get("output_path") or args.get("output")
    path, context = generate_dashboard(
        base, spec_path=spec_path, output_path=output_path,
        bom_mode=args.get("bom_mode", args.get("mode", "custom_scratch")),
        currency=args.get("currency", "USD"),
        fx_inr=float(args.get("fx_inr", 84.0)))
    bom = context["bom"]
    return {
        "output_path": str(path),
        "spec_name": context["master_report"].get("spec_name"),
        "passed": context["master_report"].get("passed"),
        "bom_mode": bom.get("build_mode"),
        "grand_total_usd": bom.get("grand_total_usd"),
        "grand_total_inr": bom.get("grand_total_inr"),
        "rules_passed": context["rules_audit"].get("automated_passed"),
        "rules_failed": context["rules_audit"].get("automated_failed"),
    }


def _tool_audit_pcb_power(args):
    from forgebot_core.ipc2221_power_audit import (
        required_trace_width_mm, trace_metrics)

    if args.get("current_a") is None:
        raise ValueError("forgebot_audit_pcb_power requires current_a")
    current = float(args["current_a"])
    if current <= 0:
        raise ValueError("current_a must be positive")
    copper_oz = args.get("copper_oz", 1)
    temp_rise = float(args.get("temp_rise_c", 10.0))
    internal = bool(args.get("internal", False))
    layer_type = "internal" if internal else "external"
    required = required_trace_width_mm(current, temp_rise, layer_type,
                                       copper_oz)
    width = float(required["required_width_mm"])
    metrics = trace_metrics(current, width, float(args.get("length_mm", 50.0)),
                            copper_oz, layer_type)
    return {
        "current_a": current,
        "copper_oz": copper_oz,
        "temp_rise_c": temp_rise,
        "internal": internal,
        "layer_type": layer_type,
        "required_width_mm": width,
        "metrics": metrics,
    }


def _tool_install_agent(args):
    from forgebot_core.agent_installer import install_agents

    agent = args.get("agent", "all")
    dry_run = bool(args.get("dry_run", True))  # safe by default
    dest = (args.get("dest") or args.get("config_dir")
            or args.get("output_dir") or str(Path.home()))
    return install_agents(agent, Path(dest), dry_run=dry_run)


_TOOL_HANDLERS = {
    "forgebot_doctor": _tool_doctor,
    "forgebot_list_examples": _list_examples,
    "forgebot_run_pipeline": _tool_run_pipeline,
    "forgebot_audit_rules": _tool_audit_rules,
    "forgebot_generate_bom": _tool_generate_bom,
    "forgebot_generate_dashboard": _tool_generate_dashboard,
    "forgebot_audit_pcb_power": _tool_audit_pcb_power,
    "forgebot_install_agent": _tool_install_agent,
}


def _schema(properties, required=None):
    return {
        "type": "object",
        "properties": properties,
        "required": required or [],
        "additionalProperties": True,
    }


_SPEC_PROP = {
    "type": "string",
    "description": "Flagship example name (e.g. humanoid_h2_1830) "
                   "or path to robot_spec.json",
}

TOOLS = [
    {
        "name": "forgebot_doctor",
        "description": "Run the ForgeBot-OS environment health check "
                       "(Python version, core module imports, flagship "
                       "specs, optional toolchains).",
        "inputSchema": _schema({}),
    },
    {
        "name": "forgebot_list_examples",
        "description": "List the four flagship robots with archetype, "
                       "mass, DOF, part count and spec path.",
        "inputSchema": _schema({}),
    },
    {
        "name": "forgebot_run_pipeline",
        "description": "Run the full Day 1-5 closed-loop pipeline on a "
                       "spec and return the master verification summary.",
        "inputSchema": _schema({
            "spec": _SPEC_PROP,
            "output_dir": {"type": "string",
                           "description": "Output directory for pipeline "
                                          "artifacts (default: "
                                          "<spec dir>/pipeline_out)"},
        }, required=["spec"]),
    },
    {
        "name": "forgebot_audit_rules",
        "description": "Run the Day 7 100-hardware-rules audit on a "
                       "pipeline report (automated checks mapped to "
                       "rule IDs plus manual-review advisory count).",
        "inputSchema": _schema({
            "pipeline_dir": {"type": "string"},
            "master_report": {"type": "string"},
            "spec": _SPEC_PROP,
            "example": _SPEC_PROP,
        }),
    },
    {
        "name": "forgebot_generate_bom",
        "description": "Build the Day 8 multi-vendor Master BOM "
                       "(USD + INR) for a spec; optionally writes "
                       "08_Master_BOM.csv/json (+ COTS wiring guide).",
        "inputSchema": _schema({
            "spec": _SPEC_PROP,
            "mode": {"type": "string",
                     "enum": ["custom_scratch", "cots_assemble",
                              "hybrid_shield"]},
            "currency": {"type": "string", "enum": ["USD", "INR"]},
            "fx_inr": {"type": "number",
                       "description": "INR per USD (default 84.0)"},
            "output_dir": {"type": "string"},
        }, required=["spec"]),
    },
    {
        "name": "forgebot_generate_dashboard",
        "description": "Generate the offline Master Engineering "
                       "Cockpit HTML dashboard for a pipeline run.",
        "inputSchema": _schema({
            "pipeline_dir": {"type": "string"},
            "spec": _SPEC_PROP,
            "output_path": {"type": "string"},
            "bom_mode": {"type": "string",
                         "enum": ["custom_scratch", "cots_assemble",
                                  "hybrid_shield"]},
            "currency": {"type": "string", "enum": ["USD", "INR"]},
            "fx_inr": {"type": "number"},
        }, required=["pipeline_dir"]),
    },
    {
        "name": "forgebot_audit_pcb_power",
        "description": "IPC-2221 trace sizing: required copper width "
                       "for a current, copper weight and temperature "
                       "rise (external or internal layer).",
        "inputSchema": _schema({
            "current_a": {"type": "number"},
            "copper_oz": {"type": "number"},
            "temp_rise_c": {"type": "number"},
            "internal": {"type": "boolean",
                         "description": "True for inner-layer routing"},
            "length_mm": {"type": "number"},
        }, required=["current_a"]),
    },
    {
        "name": "forgebot_install_agent",
        "description": "Install ForgeBot skill + MCP configs for AI "
                       "coding agents. Dry-run by default for safety.",
        "inputSchema": _schema({
            "agent": {"type": "string",
                      "enum": ["antigravity", "claude-code", "codex",
                               "cursor", "opencode", "gemini", "all"]},
            "dry_run": {"type": "boolean"},
            "dest": {"type": "string",
                     "description": "Destination root (alias: "
                                    "config_dir)"},
        }),
    },
]


def _result(request_id, result):
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _error(request_id, code, message, data=None):
    error = {"code": code, "message": message}
    if data is not None:
        error["data"] = data
    return {"jsonrpc": "2.0", "id": request_id, "error": error}


def _call_tool(params):
    if not isinstance(params, dict):
        raise ValueError("tools/call params must be an object")
    name = params.get("name")
    if not name:
        raise ValueError("tools/call requires params.name")
    handler = _TOOL_HANDLERS.get(name)
    if handler is None:
        raise KeyError(f"unknown tool: {name}")
    arguments = params.get("arguments") or {}
    if not isinstance(arguments, dict):
        raise ValueError("tools/call arguments must be an object")
    payload = handler(arguments)
    return {
        "content": [{"type": "text", "text": json.dumps(payload)}],
        "structuredContent": payload,
        "isError": False,
    }


def handle_request(msg):
    """Handle one JSON-RPC message; return a response dict or None
    for notifications.  Never raises on protocol-level problems."""
    if not isinstance(msg, dict):
        return _error(None, -32600, "Invalid Request: expected an object")
    request_id = msg.get("id")
    method = msg.get("method")
    params = msg.get("params") or {}
    is_notification = request_id is None

    if method == "initialize":
        if is_notification:
            return None
        requested = params.get("protocolVersion", DEFAULT_PROTOCOL) \
            if isinstance(params, dict) else DEFAULT_PROTOCOL
        return _result(request_id, {
            "protocolVersion": requested,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            "instructions": "ForgeBot-OS robotics verification tools: "
                            "doctor, pipeline, 100-rule audit, BOM, "
                            "dashboard, PCB power, agent installer.",
        })
    if isinstance(method, str) and method.startswith("notifications/"):
        return None
    if method == "ping":
        return None if is_notification else _result(request_id, {})
    if method == "tools/list":
        if is_notification:
            return None
        return _result(request_id, {"tools": TOOLS})
    if method == "tools/call":
        if is_notification:
            return None
        try:
            return _result(request_id, _call_tool(params))
        except KeyError as exc:
            return _error(request_id, -32602, str(exc))
        except (ValueError, FileNotFoundError) as exc:
            return _error(request_id, -32602, f"{type(exc).__name__}: {exc}")
        except Exception as exc:  # keep the stdio loop alive
            return _error(request_id, -32603,
                          f"{type(exc).__name__}: {exc}")
    if is_notification:
        return None
    return _error(request_id, -32601, f"Method not found: {method}")


def _read_next_message(stream):
    """Read one NDJSON or Content-Length framed message.

    Returns (raw_text_or_None_at_eof, is_parse_error)."""
    line = stream.readline()
    if not line:
        return None, False
    if line.startswith(b"Content-Length:"):
        length = None
        current = line
        while current and current.strip():
            if current.startswith(b"Content-Length:"):
                try:
                    length = int(current.split(b":", 1)[1].strip())
                except ValueError:
                    length = None
            current = stream.readline()
        if length is None:
            return "", True
        body = stream.read(length)
        return body.decode("utf-8", errors="replace"), False
    return line.decode("utf-8", errors="replace"), False


def main() -> int:
    stream_in = sys.stdin.buffer
    stream_out = sys.stdout
    while True:
        try:
            raw, _ = _read_next_message(stream_in)
        except Exception:
            break
        if raw is None:
            break
        if not raw.strip():
            continue
        try:
            msg = json.loads(raw)
        except Exception:
            stream_out.write(json.dumps(_error(
                None, -32700, "Parse error: invalid JSON")) + "\n")
            stream_out.flush()
            continue
        try:
            response = handle_request(msg)
        except Exception as exc:  # belt and braces: loop must survive
            request_id = msg.get("id") if isinstance(msg, dict) else None
            response = _error(request_id, -32603,
                              f"{type(exc).__name__}: {exc}")
        if response is not None:
            stream_out.write(json.dumps(response) + "\n")
            stream_out.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
