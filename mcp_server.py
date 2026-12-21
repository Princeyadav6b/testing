#!/usr/bin/env python3
"""
ForgeBot-OS v10.0.0 Model Context Protocol (MCP) Server.
Exposes ForgeBot-OS robotics engineering stages as native MCP tools, JSON Schema
resources, and a step-by-step approval workflow prompt for Antigravity, Claude Desktop,
Cursor, and VS Code.

Install & Run:
    pip install -e ".[mcp]"
    forgebot-mcp                        # stdio transport (default)
    forgebot-mcp --transport streamable-http --port 8765
"""
import argparse
import json
import os
import subprocess
import sys

__version__ = "10.0.0"

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
SKILLS_ROOT = os.path.join(REPO_ROOT, "skills")
SCHEMAS_ROOT = os.path.join(REPO_ROOT, "schemas")
EXAMPLES_ROOT = os.path.join(REPO_ROOT, "examples")

for _rel in (
    "forgebot-build-mode-advisor/scripts",
    "forgebot-spec-architect/scripts",
    "forgebot-cad-studio/scripts",
    "forgebot-eda-architect/scripts",
    "forgebot-firmware-twin/scripts",
    "forgebot-manufacturing-qa/scripts",
    "forgebot-orchestrator/scripts",
):
    _p = os.path.join(SKILLS_ROOT, _rel)
    if _p not in sys.path:
        sys.path.insert(0, _p)


def create_mcp_server():
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError as exc:
        raise RuntimeError("MCP SDK not installed. Run: pip install 'mcp>=1.2.0'") from exc

    mcp = FastMCP("ForgeBot-OS")

    @mcp.tool()
    def resolve_build_mode(robot_name: str, mode: str = "custom_scratch") -> dict:
        """Resolve Step 0 build mode policy: cots_assemble, custom_scratch, or hybrid_shield."""
        from resolve_build_mode import resolve_and_adapt
        d = {"name": robot_name, "robot_name": robot_name}
        c = {"name": robot_name, "parts": []}
        e = {"name": robot_name, "components": [], "wires": []}
        resolved_mode, policy, *_ = resolve_and_adapt(d, c, e, explicit_mode=mode)
        return {"version": __version__, "build_mode": resolved_mode, "policy": policy}

    @mcp.tool()
    def verify_robot_physics(
        robot_name: str,
        archetype: str = "rover",
        mass_kg: float = 11.5,
        payload_kg: float = 4.0,
        battery_v: float = 24.0,
        battery_ah: float = 10.0,
        out_png: str = "",
    ) -> dict:
        """Run Step 1 archetype-aware pre-design physics, analytical FEA beam stress, and post-design CoM stability."""
        from spec_10_physics_verifier import (
            run_pre_design_physics,
            run_post_design_physics,
            render_step1_preview_png,
        )
        from cad_23_archetype_builders import (
            build_rover_spec,
            build_cobot_arm_spec,
            build_humanoid_spec,
            build_multirotor_spec,
        )
        builders = {
            "rover": build_rover_spec,
            "cobot_arm": build_cobot_arm_spec,
            "humanoid": build_humanoid_spec,
            "multirotor": build_multirotor_spec,
        }
        dspec = {
            "robot_name": robot_name,
            "archetype": archetype,
            "mass_kg": mass_kg,
            "payload_kg": payload_kg,
            "battery_v": battery_v,
            "battery_ah": battery_ah,
        }
        cspec = builders.get(archetype, build_rover_spec)(robot_name)
        pre = run_pre_design_physics(dspec)
        post = run_post_design_physics(dspec, cspec)
        preview_path = None
        if out_png:
            preview_path = render_step1_preview_png(dspec, pre, post, out_png)
        return {"pre_design": pre, "post_design": post, "preview_png": preview_path}

    @mcp.tool()
    def generate_robot_cad(
        robot_name: str,
        archetype: str = "rover",
        out_dir: str = "./out/cad",
    ) -> dict:
        """Generate Step 2 zero-gap B-Rep STEP (Creo Z-Up + SolidWorks Y-Up), metallic PBR GLB, and Studio PNG."""
        from cad_23_archetype_builders import (
            build_rover_spec,
            build_cobot_arm_spec,
            build_humanoid_spec,
            build_multirotor_spec,
        )
        from export_cad import export_step_brep
        from cad_26_mesh_format_exporters import export_pbr_glb
        from cad_20_kinematics_motion_preview import render_step2_multiview_png

        os.makedirs(out_dir, exist_ok=True)
        builders = {
            "rover": build_rover_spec,
            "cobot_arm": build_cobot_arm_spec,
            "humanoid": build_humanoid_spec,
            "multirotor": build_multirotor_spec,
        }
        spec = builders.get(archetype, build_rover_spec)(robot_name)
        creo_step = os.path.join(out_dir, f"{archetype}_creo_zup.step")
        sw_step = os.path.join(out_dir, f"{archetype}_solidworks_yup.step")
        glb_path = os.path.join(out_dir, f"{archetype}_pbr.glb")
        png_path = os.path.join(out_dir, f"{archetype}_studio_preview.png")

        n_creo, sz_creo = export_step_brep(spec, creo_step, yup_for_solidworks=False)
        n_sw, sz_sw = export_step_brep(spec, sw_step, yup_for_solidworks=True)
        export_pbr_glb(spec, glb_path)
        render_step2_multiview_png(spec, png_path)
        return {
            "solids": n_creo,
            "creo_step": creo_step,
            "solidworks_step": sw_step,
            "glb": glb_path,
            "preview_png": png_path,
            "step_bytes": sz_creo,
            "sw_step_bytes": sz_sw,
        }

    @mcp.tool()
    def generate_kicad_pcb(
        robot_name: str,
        archetype: str = "rover",
        out_dir: str = "./out/eda",
    ) -> dict:
        """Generate Step 3 KiCad 9/10 PCB (.kicad_pcb), A3 Schematic (.kicad_sch), JLCPCB CPL CSV, and true 1-to-1 preview PNG."""
        from eda_31b_smart_component_selector import build_pro_circuit_spec
        from export_kicad import export_kicad_pcb, export_kicad_sch

        os.makedirs(out_dir, exist_ok=True)
        arch = "cobot_arm" if archetype == "cobot_arm" else "rover"
        spec = build_pro_circuit_spec(robot_name, arch)
        pcb_path = os.path.join(out_dir, f"{arch}.kicad_pcb")
        sch_path = os.path.join(out_dir, f"{arch}.kicad_sch")
        cpl_path = os.path.join(out_dir, f"{arch}_cpl.csv")
        png_path = os.path.join(out_dir, f"{arch}_pcb_preview.png")

        n_fp, n_seg, n_via, shorts = export_kicad_pcb(spec, pcb_path, cpl_path=cpl_path, preview_path=png_path)
        n_sym, n_lbl = export_kicad_sch(spec, sch_path)
        return {
            "footprints": n_fp,
            "segments": n_seg,
            "vias": n_via,
            "net_crossing_shorts": shorts,
            "schematic_symbols": n_sym,
            "schematic_labels": n_lbl,
            "pcb": pcb_path,
            "schematic": sch_path,
            "cpl_csv": cpl_path,
            "preview_png": png_path,
        }

    @mcp.tool()
    def run_full_pipeline(
        example: str = "rover_x9",
        mode: str = "custom_scratch",
        out_zip: str = "./out/forgebot_package.zip",
    ) -> dict:
        """Run the complete Step 0 -> Step 5 ForgeBot-OS pipeline on a bundled example and return the verified ZIP path."""
        runner = os.path.join(SKILLS_ROOT, "forgebot-orchestrator", "scripts", "run_forgebot.py")
        cmd = [sys.executable, runner, "--example", example, "--mode", mode, "--out-zip", out_zip]
        out = subprocess.check_output(cmd, text=True, stderr=subprocess.STDOUT)
        return {"status": "PASS", "out_zip": os.path.abspath(out_zip), "bytes": os.path.getsize(out_zip), "log": out.strip()}

    @mcp.resource("forgebot://schemas/{schema_name}")
    def get_schema(schema_name: str) -> str:
        """Return JSON Schema for design, cad, circuit, or firmware inputs."""
        safe = os.path.basename(schema_name).replace(".json", "")
        path = os.path.join(SCHEMAS_ROOT, f"{safe}.schema.json")
        if not os.path.isfile(path):
            return json.dumps({"error": f"Unknown schema: {schema_name}"})
        return open(path, "r", encoding="utf-8").read()

    @mcp.prompt()
    def design_robot_step_by_step(robot_goal: str) -> str:
        """Interactive Step 0 -> Step 5 ForgeBot-OS engineering workflow prompt."""
        return (
            f"Design '{robot_goal}' using ForgeBot-OS v{__version__} MCP tools in strict order:\n"
            "1. Call resolve_build_mode after asking the user for cots_assemble vs custom_scratch vs hybrid_shield.\n"
            "2. Call verify_robot_physics and show the physics + analytical FEA summary for approval.\n"
            "3. Call generate_robot_cad (Creo + SolidWorks STEP + PBR GLB) and ask approval.\n"
            "4. Call generate_kicad_pcb (KiCad 9/10 PCB + Schematic + CPL) and ask approval.\n"
            "5. Call run_full_pipeline to assemble the verified final ZIP package."
        )

    return mcp


def main():
    ap = argparse.ArgumentParser(description=f"ForgeBot-OS v{__version__} MCP Server")
    ap.add_argument("--transport", default="stdio", choices=["stdio", "streamable-http"], help="MCP transport")
    ap.add_argument("--port", type=int, default=8765, help="Port when using streamable-http")
    args = ap.parse_args()
    server = create_mcp_server()
    if args.transport == "streamable-http":
        server.run(transport="streamable-http")
    else:
        server.run(transport="stdio")


if __name__ == "__main__":
    main()
