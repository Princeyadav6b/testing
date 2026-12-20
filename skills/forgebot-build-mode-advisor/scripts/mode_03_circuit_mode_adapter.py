"""Stage 0.3: Circuit & Wiring Mode Adapter (COTS Plug-and-Play vs Custom SMD)."""
import os
from mode_02_cots_module_catalog import map_component_to_cots

WIRE_COLORS = {
    "VBUS": "Red (18 AWG)",
    "VCC": "Red (22 AWG)",
    "5V": "Red (20 AWG)",
    "3V3": "Orange (22 AWG)",
    "GND": "Black (18/22 AWG)",
    "SDA": "Blue (22 AWG)",
    "SCL": "Yellow (22 AWG)",
    "TX": "Green (22 AWG)",
    "RX": "White (22 AWG)",
    "PWM": "Purple (22 AWG)",
}


def _wire_color(net_name):
    u = str(net_name or "").upper()
    for k, v in WIRE_COLORS.items():
        if k in u:
            return v
    return "Grey (22 AWG Signal)"


def export_cots_wiring_guide(robot_name, build_mode, circuit_spec, out_md):
    os.makedirs(os.path.dirname(os.path.abspath(out_md)), exist_ok=True)
    mode_title = (
        "Online Buy & Assemble Mode (100% Off-the-Shelf Modules - Zero SMD Soldering)"
        if build_mode == "cots_assemble"
        else "Hybrid Carrier Shield Mode (Off-the-Shelf Modules + Simple Header Carrier PCB)"
    )
    lines = [
        f"# {robot_name} - {mode_title}",
        "",
        "Instead of fabricating bare-IC SMD circuits from scratch, buy the ready-made online modules below, 3D-print the chassis/enclosure from Stage 2, and wire them using keyed JST-XH / Dupont / XT60 harnesses.",
        "",
        "## 1. Ready-Made Online Modules to Buy (COTS Shopping Mapping)",
        "",
        "| Ref | Original Functional Block | Ready-Made Online Module to Buy | Mounting in 3D-Printed Frame |",
        "| :--- | :--- | :--- | :--- |",
    ]
    seen_refs = set()
    for b in circuit_spec.get("boards", [circuit_spec]):
        for c in b.get("components", []):
            ref = c.get("id") or c.get("ref") or "MOD"
            if ref in seen_refs:
                continue
            seen_refs.add(ref)
            cots = map_component_to_cots(c)
            lines.append(f"| `{ref}` | {c.get('name', ref)} | **{cots['module_name']}** | {cots['mount']} |")

    lines += [
        "",
        "## 2. Plug-and-Play Pin-to-Pin Jumper & Harness Wiring Table",
        "",
        "| From Module Pin | To Module Pin | Signal / Net | Recommended Wire Color & Gauge |",
        "| :--- | :--- | :--- | :--- |",
    ]
    conn_count = 0
    for b in circuit_spec.get("boards", [circuit_spec]):
        for cn in b.get("connections", []):
            net = cn.get("net", "SIG")
            lines.append(f"| `{cn.get('from', '')}` | `{cn.get('to', '')}` | `{net}` | {_wire_color(net)} |")
            conn_count += 1
    if conn_count == 0:
        lines.append("| `BATTERY_XT60` | `BUCK_IN+ / IN-` | `VBAT` | Red/Black (16 AWG Silicone) |")
        lines.append("| `BUCK_5V_OUT` | `DEVKIT_5V / GND` | `VCC_5V` | Red/Black (20 AWG) |")

    lines += [
        "",
        "## 3. Quick Assembly Tip",
        "- All mounting bosses in Stage 2 (`02_3D_Solid_Mesh.stl` & `02_3D_Solid_Creo_FEA.step`) are ready for 3D printing in PETG/PLA+.",
        "- Double-check buck converter output voltage with a multimeter (5.00 V) BEFORE plugging in your microcontroller DevKit!",
    ]
    with open(out_md, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return out_md
