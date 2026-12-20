"""Stage 0.1: User Build-Mode Intake Classifier (COTS Assemble vs Custom Scratch vs Hybrid)."""

VALID_MODES = ("cots_assemble", "custom_scratch", "hybrid_shield")

COTS_HINTS = (
    "assemble", "online", "kharid", "buy", "ready-made", "readymade", "off-the-shelf",
    "cots", "module", "breakout", "3d print body", "sirf assemble", "jumper", "no soldering"
)
HYBRID_HINTS = ("hybrid", "carrier board", "breakout shield", "motherboard shield")
CUSTOM_HINTS = ("custom pcb", "from scratch", "khud se", "jlcpcb", "smd", "bare ic", "production pcb")


def classify_build_mode(user_prompt="", explicit_mode=None):
    if explicit_mode in VALID_MODES:
        return explicit_mode
    txt = str(user_prompt or "").lower()
    if any(h in txt for h in HYBRID_HINTS):
        return "hybrid_shield"
    if any(h in txt for h in COTS_HINTS):
        return "cots_assemble"
    if any(h in txt for h in CUSTOM_HINTS):
        return "custom_scratch"
    return "custom_scratch"


def get_intake_options():
    return [
        {
            "mode": "cots_assemble",
            "label": "Online Buy & Assemble (3D-Print Body + Ready-Made Online Modules)",
            "summary": "Buy all electronics as ready-made online modules (DevKits, motor driver boards, buck modules, sensor breakouts), 3D-print only the frame/body, and connect via plug-and-play jumper/JST harnesses. Zero SMD soldering!",
        },
        {
            "mode": "custom_scratch",
            "label": "Full Custom Scratch Build (Custom Bare-IC KiCad PCB + CNC/3D CAD)",
            "summary": "Design a brand-new production SMD PCB from scratch (KiCad 9/10, 45-deg traces, JLCPCB CPL, ENIG stackup) with custom mechanical enclosure and Creo FEA.",
        },
        {
            "mode": "hybrid_shield",
            "label": "Hybrid Carrier Shield (Online Modules + Simple Plug-In Carrier PCB)",
            "summary": "Buy core DevKit/driver/sensor modules online and plug them cleanly onto one simple custom header-only carrier PCB (no messy jumper wires, no tiny SMD soldering).",
        },
    ]
