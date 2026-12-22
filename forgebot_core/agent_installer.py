"""Day 7 — Universal AI-agent installer for ForgeBot-OS.

Generates each AI coding agent's native MCP configuration plus a
universal ``forgebot_mcp_config.json`` snippet and a ForgeBot skill
file, for six agents: antigravity, claude-code, codex, cursor,
opencode, gemini (or ``all``).

    python3 -m forgebot_core.agent_installer --agent cursor --dest ~
    python3 -m forgebot_core.agent_installer --agent all --dry-run
    python3 -m forgebot_core.agent_installer --agent codex --dest /tmp/x

Layout written per agent.  With a custom ``--dest`` root (e.g. a
test tmp dir) files go under ``<dest>/<agent>/``.  When ``--dest``
is the user's home directory (the default), files go to the REAL
tool locations — ``~/.cursor/mcp.json``, ``~/.codex/config.toml``,
``~/.claude/settings.json``, ``~/.gemini/settings.json``,
``~/.gemini/antigravity/mcp_config.json``,
``~/.config/opencode/opencode.json`` — with the universal snippet
and skill under ``~/.forgebot/agents/<agent>/`` (Fix Sprint 1:
previously home installs nested an extra agent directory).
  forgebot_mcp_config.json   universal snippet for FastMCP clients
  FORGEBOT_SKILL.md          agent instructions (doctor, rules, pipeline)
  <agent-native config>      merged with any existing config if present:
    antigravity  antigravity/mcp_config.json       (mcpServers)
    claude-code  .claude/settings.json             (mcpServers)
    codex        .codex/config.toml                ([mcp_servers.forgebot])
    cursor       .cursor/mcp.json                  (mcpServers)
    opencode     opencode.json                     (mcp, local server)
    gemini       .gemini/settings.json             (mcpServers)

``--dry-run`` prints the plan and writes nothing.  ``--dest`` lets
tests (and cautious humans) install into a scratch root instead of
touching $HOME.
"""

import argparse
import json
from pathlib import Path

SUPPORTED_AGENTS = (
    "antigravity",
    "claude-code",
    "codex",
    "cursor",
    "opencode",
    "gemini",
)

MCP_COMMAND = "python3"
MCP_ARGS = ["-m", "forgebot_core.mcp_server"]
MCP_ENV = {
    "FORGEBOT_REPO_ROOT": ".",
    "FORGEBOT_DOCTOR": "python3 -m forgebot_core.doctor --json",
}

# Agent-native config location, relative to <dest>/<agent>/
# (custom-dest installs, e.g. tests in tmp_path).
NATIVE_CONFIG = {
    "antigravity": "antigravity/mcp_config.json",
    "claude-code": ".claude/settings.json",
    "codex": ".codex/config.toml",
    "cursor": ".cursor/mcp.json",
    "opencode": "opencode.json",
    "gemini": ".gemini/settings.json",
}

# Real per-tool config locations relative to $HOME, used when the
# destination IS the home directory (Fix Sprint 1).
HOME_NATIVE_CONFIG = {
    "antigravity": ".gemini/antigravity/mcp_config.json",
    "claude-code": ".claude/settings.json",
    "codex": ".codex/config.toml",
    "cursor": ".cursor/mcp.json",
    "opencode": ".config/opencode/opencode.json",
    "gemini": ".gemini/settings.json",
}


def _is_home_dest(dest_root) -> bool:
    try:
        return Path(dest_root).expanduser().resolve() == Path.home().resolve()
    except Exception:
        return False


def normalize_agent(name) -> str:
    key = str(name).strip().lower().replace("_", "-")
    aliases = {
        "claude": "claude-code",
        "claudecode": "claude-code",
        "open-code": "opencode",
        "google-gemini": "gemini",
    }
    key = aliases.get(key, key)
    if key == "all":
        return key
    if key not in SUPPORTED_AGENTS:
        raise ValueError(
            f"unknown agent {name!r}; supported: "
            f"{', '.join(SUPPORTED_AGENTS)}, all")
    return key


def resolve_agents(agent) -> list:
    normalized = normalize_agent(agent)
    if normalized == "all":
        return list(SUPPORTED_AGENTS)
    return [normalized]


def _mcp_server_entry() -> dict:
    return {
        "command": MCP_COMMAND,
        "args": list(MCP_ARGS),
        "env": dict(MCP_ENV),
        "description": "ForgeBot-OS robotics pipeline MCP server "
                       "(doctor, pipeline runner, hardware-rules auditor)",
    }


def build_mcp_config(agent) -> dict:
    """Universal ``forgebot_mcp_config.json`` snippet for one agent.

    JSON-native agents use the mcpServers envelope; opencode uses its
    ``mcp`` envelope; codex receives the equivalent TOML text via
    :func:`build_codex_config` and this JSON is kept as the canonical
    reference copy of the same server definition.
    """
    agent = normalize_agent(agent)
    if agent == "all":
        raise ValueError("build_mcp_config needs a single agent, not 'all'")
    server = _mcp_server_entry()
    if agent == "opencode":
        return {
            "$schema": "https://opencode.ai/config.json",
            "mcp": {
                "forgebot": {
                    "type": "local",
                    "command": [MCP_COMMAND, *MCP_ARGS],
                    "environment": dict(MCP_ENV),
                    "enabled": True,
                }
            },
        }
    return {"mcpServers": {"forgebot": server}}


def build_codex_config() -> str:
    env_lines = "\n".join(
        f'  {key} = "{value}"' for key, value in MCP_ENV.items())
    return (
        "# ForgeBot-OS MCP server for Codex\n"
        '[mcp_servers.forgebot]\n'
        f'command = "{MCP_COMMAND}"\n'
        f'args = {json.dumps(MCP_ARGS)}\n'
        "env = {\n"
        f"{env_lines}\n"
        "}\n"
    )


def skill_markdown(agent) -> str:
    agent = normalize_agent(agent)
    return f"""# ForgeBot-OS skill for {agent}

This repository is ForgeBot-OS: a stdlib-only, five-domain robotics
verification pipeline (anatomy -> CAD -> 4-layer PCB -> physics ->
sim-to-real) with a 100-rule hardware knowledge base.

## First things first

1. Run the doctor before anything else:
   `python3 -m forgebot_core.doctor` (add `--json` for CI/MCP).
   Exit code 0 means the core engines and flagship specs are healthy;
   optional toolchains (kicad-cli, mujoco, blender, pio, ros2) are
   reported, never required.
2. Run the test suite: `python3 -m pytest tests/ -q`.

## Run the closed-loop pipeline (one command, any robot spec)

`python3 -m forgebot_core.pipeline_runner examples/humanoid_h2_1830/robot_spec.json -o pipeline_out`

Flagship specs: `humanoid_h2_1830` (31 DOF), `rover_x9_amr` (4 DOF),
`cobot_6x_pro` (6 DOF), `quadruped_q4_dog` (12 DOF). Every run writes
`master_verification_report.json` with pass/fail per domain.

## Hardware rules

`references/hardware_rules_100.md` holds 100 hard-won engineering
rules (MECH 1-25, EDA 1-30, PHYS 1-25, SIM 1-20). Before changing
geometry, copper, torque budgets, or sim artifacts, check the
relevant rules, then verify with:

`python3 -m forgebot_core.hardware_rules_auditor <master_report.json> <robot_spec.json>`

## MCP client

Point your MCP client at `forgebot_mcp_config.json` next to this
file (server: `python3 -m forgebot_core.mcp_server`). The doctor
report in `--json` form is the fastest way to confirm the
environment the server will run in.

## Hard rules of engagement

- Never weaken an audit threshold to make a design pass; fix the design.
- Stage failures are facts: record them in the master report, do not hide them.
- URDF <-> MJCF <-> Isaac joint parity and PCB <-> firmware pin sync are gates, not aspirations.
"""


def agent_plan(agent, dest_root) -> list:
    """Files that installing ``agent`` under ``dest_root`` would write.

    Home destinations use the real tool paths (see module docstring);
    any other destination root keeps the ``<dest>/<agent>/`` layout.
    """
    agent = normalize_agent(agent)
    dest = Path(dest_root)
    if _is_home_dest(dest):
        base = dest / ".forgebot" / "agents" / agent
        native_path = dest / HOME_NATIVE_CONFIG[agent]
    else:
        base = dest / agent
        native_path = base / NATIVE_CONFIG[agent]
    return [
        {"agent": agent, "path": str(base / "forgebot_mcp_config.json"),
         "kind": "universal-mcp-config"},
        {"agent": agent, "path": str(base / "FORGEBOT_SKILL.md"),
         "kind": "skill"},
        {"agent": agent, "path": str(native_path),
         "kind": "native-mcp-config"},
    ]


def _read_existing_json(path):
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}
    return {}


def _write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8")


def _native_config_content(agent, native_path):
    """Return the merged native config text for ``agent``."""
    if agent == "codex":
        text = build_codex_config()
        if native_path.is_file():
            existing = native_path.read_text(encoding="utf-8")
            if "[mcp_servers.forgebot]" not in existing:
                return existing.rstrip() + "\n\n" + text
            return text
        return text
    if agent == "opencode":
        merged = _read_existing_json(native_path)
        snippet = build_mcp_config(agent)
        merged.setdefault("$schema", snippet["$schema"])
        mcp = merged.setdefault("mcp", {})
        mcp["forgebot"] = snippet["mcp"]["forgebot"]
        return json.dumps(merged, indent=2, sort_keys=True) + "\n"
    merged = _read_existing_json(native_path)
    servers = merged.setdefault("mcpServers", {})
    servers["forgebot"] = _mcp_server_entry()
    return json.dumps(merged, indent=2, sort_keys=True) + "\n"


def install_agent(agent, dest_root, dry_run=False) -> dict:
    agent = normalize_agent(agent)
    if agent == "all":
        raise ValueError("install_agent needs a single agent; use install_agents")
    plan = agent_plan(agent, dest_root)
    if dry_run:
        return {
            "agent": agent,
            "dry_run": True,
            "dest": str(dest_root),
            "files": [item["path"] for item in plan],
            "plan": plan,
        }
    by_kind = {item["kind"]: Path(item["path"]) for item in plan}
    universal_path = by_kind["universal-mcp-config"]
    skill_path = by_kind["skill"]
    native_path = by_kind["native-mcp-config"]

    _write_json(universal_path, build_mcp_config(agent))
    skill_path.parent.mkdir(parents=True, exist_ok=True)
    skill_path.write_text(skill_markdown(agent), encoding="utf-8")
    native_path.parent.mkdir(parents=True, exist_ok=True)
    native_path.write_text(_native_config_content(agent, native_path),
                           encoding="utf-8")
    return {
        "agent": agent,
        "dry_run": False,
        "dest": str(dest_root),
        "files": [item["path"] for item in plan],
        "plan": plan,
    }


def install_agents(agents, dest_root, dry_run=False) -> dict:
    """Install one agent name, ``all``, or an iterable of names."""
    if isinstance(agents, (str,)):
        names = resolve_agents(agents)
    else:
        names = []
        for item in agents:
            names.extend(resolve_agents(item))
    results = [install_agent(name, dest_root, dry_run=dry_run) for name in names]
    return {
        "dest": str(dest_root),
        "dry_run": bool(dry_run),
        "agents": [r["agent"] for r in results],
        "files": [path for r in results for path in r["files"]],
        "results": results,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="forgebot agent-installer",
        description="Install ForgeBot-OS skill + MCP configs for AI "
                    "coding agents.")
    parser.add_argument(
        "--agent", default="all",
        choices=[*SUPPORTED_AGENTS, "all"],
        help="target agent (default: all six)")
    parser.add_argument(
        "--dest", default=None,
        help="destination root (default: $HOME)")
    parser.add_argument(
        "--dry-run", action="store_true",
        help="print the plan without writing any files")
    args = parser.parse_args(argv)
    dest = Path(args.dest).expanduser() if args.dest else Path.home()
    summary = install_agents(args.agent, dest, dry_run=args.dry_run)
    mode = "DRY-RUN" if summary["dry_run"] else "installed"
    print(f"forgebot agent installer ({mode}): dest={dest}")
    for result in summary["results"]:
        print(f"  agent: {result['agent']}")
        for path in result["files"]:
            print(f"    {'would write' if summary['dry_run'] else 'wrote'} {path}")
    print(f"agents={len(summary['agents'])} files={len(summary['files'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
