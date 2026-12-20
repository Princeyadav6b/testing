"""Stage 5.2: JLCPCB / PCBWay Fabrication & SMT Assembly Specification."""

def build_pcba_spec(circuit_spec):
    boards = circuit_spec.get("boards", [])
    n_boards = max(1, len(boards))
    return {
        "board_count": n_boards,
        "layers": "2-Layer (F.Cu + B.Cu GND Pours)" if n_boards == 1 else "2-to-4 Layer Modular",
        "material": "FR-4 Tg150, 1.6 mm thickness",
        "copper_weight": "1 oz (2 oz recommended for >10 A motor buses)",
        "surface_finish": "ENIG (Electroless Nickel Immersion Gold) - Lead-Free RoHS",
        "solder_mask": "Matte Black (or Emerald Green) + White Silkscreen",
        "min_trace_space": "0.15 mm / 0.15 mm (6 mil), 0.30 mm via drill",
        "smt_assembly": "JLCPCB Standard PCBA using exported *_CPL.csv + BOM",
        "reflow_profile": "SAC305 Lead-Free Peak 245 C (60 s above 217 C)",
    }
