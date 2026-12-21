# ForgeBot-OS v10.0.0

**Open-Source Modular Robotics Engineering Pipeline, Agent Skills Suite & MCP Server**

ForgeBot-OS turns structured robot specifications into verified, CAD-ready, KiCad-ready, and ROS 2-ready engineering packages in one deterministic Python pipeline—usable from the CLI, as an Agent Skills suite (Antigravity / Gemini / Claude), or as an official **Model Context Protocol (MCP)** server.

---

## Quickstart (Runs in < 60 Seconds)

```bash
git clone https://github.com/Princeyadav6b/testing.git forgebot-os
cd forgebot-os
pip install -r requirements.txt

# Run the complete end-to-end example robot (Stage 0 -> Stage 5 -> Verified ZIP)
python skills/forgebot-orchestrator/scripts/run_forgebot.py \
  --example rover_x9 \
  --mode custom_scratch \
  --out-zip out/rover_x9_package.zip
```

Want step-by-step confirmation gates in your terminal after each stage? Add `--interactive`:

```bash
python skills/forgebot-orchestrator/scripts/run_forgebot.py \
  --example rover_x9 --interactive --out-zip out/rover_x9_package.zip
```

Install as a Python CLI (`forgebot`) and install all **7** agent skills + dependencies:

```bash
pip install -e ".[mcp,dev]"
python install_skills.py --install-deps
```

---

## MCP Server Integration (Antigravity / Claude Desktop / Cursor)

ForgeBot-OS ships with a built-in MCP server (`mcp_server.py`) using the official `mcp` Python SDK (`FastMCP`).

- **Tools**: `resolve_build_mode`, `verify_robot_physics`, `generate_robot_cad`, `generate_kicad_pcb`, `run_full_pipeline`
- **Resources**: `forgebot://schemas/design`, `forgebot://schemas/cad`, `forgebot://schemas/circuit`, `forgebot://schemas/firmware`
- **Prompt**: `design_robot_step_by_step`

Add to your MCP client config (`claude_desktop_config.json` / Cursor MCP / Antigravity):

```json
{
  "mcpServers": {
    "forgebot-os": {
      "command": "python",
      "args": ["/path/to/forgebot-os/mcp_server.py", "--transport", "stdio"]
    }
  }
}
```

Or run over Streamable HTTP:

```bash
python mcp_server.py --transport streamable-http --port 8765
```

---

## Architecture & What Each Stage Produces

| Stage | Skill / Module | Verified Outputs |
|---|---|---|
| **Step 0** | `forgebot-build-mode-advisor` | Resolves `cots_assemble`, `custom_scratch`, or `hybrid_shield` policy & COTS wiring guide |
| **Step 1** | `forgebot-spec-architect` | Archetype physics gate (`rover`, `cobot_arm`, `humanoid`, `multirotor`), analytical Euler-Bernoulli beam stress estimate (7 materials), 2D convex-hull CoM stability, 5-panel Preview PNG & Spec/BOM PDF |
| **Step 2** | `forgebot-cad-studio` | Zero-gap B-Rep AP214 STEP (**Creo Z-Up** + **SOLIDWORKS Y-Up**), metallic PBR `.glb`, Blender Cycles render script, A3 2D Blueprint PDF, `.obj`, `.wrl`, `.dxf`, `.stl`, Studio PNG & FK GIF |
| **Step 3** | `forgebot-eda-architect` | 30+ verified KiCad 9/10 3D STEP footprints, smart component selector, collision-free net-wired SMD synthesis, 4-edge perimeter placer, 45-deg router, true 1-to-1 Preview PNG, `.kicad_pcb`, `.kicad_sch`, JLCPCB CPL CSV & Harness CSV |
| **Step 4** | `forgebot-firmware-twin` | Pin-synced C++ starter firmware (real `cut_all_actuators_safe()`, serial `CMD`/`PING` watchdog re-arm, E-Stop ISR), `platformio.ini`, SI-meter ROS 2 / Gazebo URDF & bring-up bridge |
| **Step 5** | `forgebot-manufacturing-qa` | Slicer plan, fastener kit, bench PSU smoke-test protocol, FMEA matrix & printable QA checklist |

---

## Engineering Honesty & Verification Scope

We deliberately avoid overclaiming what automated scripts can guarantee before physical fabrication:

- **Physics & Stress**: Step 1 computes closed-form analytical kinematics, tire-traction-capped gradeability, multirotor TWR/hover power, 2D convex-hull CoM tipping angles, and Euler-Bernoulli beam bending estimates. Always validate safety-critical structures in **SOLIDWORKS Simulation** or **PTC Creo Simulate** before machining.
- **PCB DRC**: The built-in Python verifier (`eda_38_drc_erc_verifier.py`) performs a geometric same-layer net-crossing and S-expression balance pre-check, and provides `run_kicad_cli_drc(pcb_path)` to invoke native `kicad-cli pcb drc`. Always run KiCad's native DRC and inspect clearances before ordering PCBs.
- **BOM Pricing**: BOM tables format and sum the component costs provided in your `design.json` (no hidden web scraping).
- **Firmware**: Generated `04_Firmware_Main.cpp` is a bench-testable starter skeleton with actuator safe-cutoff and serial watchdog re-arm; test on a current-limited bench PSU with wheels elevated before full power.

---

## Running Tests

```bash
pytest -v
```

Includes unit tests for the 7-skill installer, convex-hull physics & FEA, Creo + SolidWorks STEP & PBR GLB generation, 0-net-crossing KiCad PCB routing, firmware safe-cutoff/RX verification, and a full end-to-end `rover_x9` ZIP pipeline test.

---

## License

MIT License — see [LICENSE](LICENSE).
