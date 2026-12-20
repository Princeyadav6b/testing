"""Stage 0.5: Downstream Pipeline Policy Router (Stages 1 -> 5)."""

def build_mode_policy(build_mode):
    if build_mode == "cots_assemble":
        return {
            "build_mode": "cots_assemble",
            "title": "Online Buy & Assemble (3D-Print Body + Ready-Made Online Modules)",
            "bom_strategy": "Source 100% ready-made online breakout modules, DevKits, buck boards, and jumper harnesses (zero bare SMD ICs).",
            "cad_strategy": "3D-printable frame/enclosure with M3 standoffs & slots sized for bought online modules.",
            "eda_strategy": "Generate Plug-and-Play COTS Module Wiring Guide (03_COTS_Module_Wiring_Guide.md) + reference interconnect schematic/carrier layout.",
            "mfg_strategy": "FDM 3D-printing slicing plan + plug-and-play module assembly SOP (skip SMT reflow).",
        }
    if build_mode == "hybrid_shield":
        return {
            "build_mode": "hybrid_shield",
            "title": "Hybrid Carrier Shield (Online Modules + Simple Plug-In Carrier PCB)",
            "bom_strategy": "Source ready-made DevKit/driver/sensor modules + female pin headers & screw terminals.",
            "cad_strategy": "3D-printable chassis sized around unified carrier shield.",
            "eda_strategy": "Simple 2-layer header-only carrier PCB + COTS Module Wiring Guide.",
            "mfg_strategy": "3D-print body + hand-solder through-hole headers on carrier PCB.",
        }
    return {
        "build_mode": "custom_scratch",
        "title": "Full Custom Scratch Build (Custom Bare-IC KiCad PCB + CNC/3D CAD)",
        "bom_strategy": "Full bare-IC + passive SMD + mechanical BOM with live local-country pricing.",
        "cad_strategy": "Full Creo FEA B-Rep Solid STEP + CNC/3D-print enclosure.",
        "eda_strategy": "Full 9-Stage Pro-EDA custom SMD KiCad 9/10 PCB + JLCPCB CPL.",
        "mfg_strategy": "Full JLCPCB/PCBWay PCBA SMT reflow spec + CNC/3D-print SOP + bench PSU smoke-test.",
    }
