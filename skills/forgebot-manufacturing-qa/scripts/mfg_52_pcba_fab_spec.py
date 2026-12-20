"""Stage 5.2: JLCPCB / PCBWay Fabrication & SMT Spec (Adapts for COTS Assemble Mode)."""

def build_pcba_spec(circuit_spec):
    mode = str(circuit_spec.get("build_mode", "custom_scratch")).lower()
    if mode == "cots_assemble":
        return {
            "build_mode": "Online Buy & Assemble (Zero Custom PCB Fabrication Required)",
            "electronics_source": "100% Off-the-Shelf Ready-Made Modules (DevKit, Buck, Motor Driver, Sensor Breakouts)",
            "soldering_required": "Minimal / None (Plug-and-Play Dupont, JST-XH, XT60 & Screw Terminals)",
            "wiring_reference": "Follow 03_COTS_Module_Wiring_Guide.md + 03_Master_Wiring_Harness.csv",
            "frame_fabrication": "FDM 3D Print Only (PLA+ / PETG, 0.20 mm layer height, 25-35% Gyroid infill)",
            "pre_assembly_check": "Verify buck module output voltage (5.00 V / 3.30 V) with multimeter before connecting MCU",
        }
    boards = circuit_spec.get("boards", [])
    n_boards = max(1, len(boards))
    return {
        "build_mode": "Hybrid Carrier Shield" if mode == "hybrid_shield" else "Full Custom Scratch PCBA",
        "board_count": n_boards,
        "layers": "2-Layer (F.Cu + B.Cu GND Pours)" if n_boards == 1 else "2-to-4 Layer Modular",
        "material": "FR-4 Tg150, 1.6 mm thickness",
        "copper_weight": "1 oz (2 oz recommended for >10 A motor buses)",
        "surface_finish": "ENIG (Electroless Nickel Immersion Gold) - Lead-Free RoHS",
        "solder_mask": "Matte Black (or Emerald Green) + White Silkscreen",
        "min_trace_space": "0.15 mm / 0.15 mm (6 mil), 0.30 mm via drill",
        "smt_assembly": "Through-hole headers only (hand solder)" if mode == "hybrid_shield" else "JLCPCB Standard PCBA using exported *_CPL.csv + BOM",
        "reflow_profile": "Hand Solder 350 C Lead-Free" if mode == "hybrid_shield" else "SAC305 Lead-Free Peak 245 C (60 s above 217 C)",
    }
