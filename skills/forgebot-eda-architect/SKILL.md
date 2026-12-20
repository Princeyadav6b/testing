---
name: forgebot-eda-architect
description: Stage 3 ForgeBot-OS v7.0 9-Stage Pro-EDA electrical architect (Stages 3.1 to 3.9) that decides optimal PCB count (1 unified board for compact hubs/SBCs/small bots, 2 for rovers/arms, 3+ for humanoids), synthesizes dense production SMD sub-circuits, aligns all external I/O connectors flush on PCB perimeter edges with 100% verified official KiCad 9/10 3D STEP models, pours dual-layer F.Cu+B.Cu GND planes with EMI stitching vias, routes 45-degree 0-short traces, and outputs partitioned A3 Schematics, JLCPCB CPL CSV, Master Harness CSV, and 03_Electrical_Architecture_and_Working.pdf. Never generates HTML or web apps.
---
# ForgeBot-OS Pro-EDA Architect v7.0 (9-Stage Modular Pipeline: 3.1 -> 3.9)

Generates commercial-grade, high-density, perimeter-aligned KiCad 9/10 PCBs and partitioned A3 Schematics with ZERO web app wrapper.

## The 9 Modular Sub-Engines (`scripts/eda_31_*.py` -> `scripts/eda_39_*.py`)

- **Stage 3.1 (`eda_31_architecture.py`):** Adaptive board-count decision (`1` unified PCB for compact hubs/SBCs/small bots `< 20` parts & `<= 60W`, `2` boards for rovers/arms, `3+` for complex humanoids) + compact commercial board sizing + 3 mm rounded corners + M3 grounded mounting holes.
- **Stage 3.2 (`eda_32_subcircuit_synthesizer.py`):** Auto-expands every IC and power rail into real SMD support circuits (USB-C `5.1k` CC pull-downs, Buck `MP2315S` controller + `22uF/100nF` + `47k/10k` feedback divider, MCU `16 MHz` crystal + `22pF` load caps + `100nF` decoupling + `4.7k` I2C pull-ups, 4-LED status strip, `SW_RST`/`SW_BOOT`, gold Test Points).
- **Stage 3.3 (`eda_33_footprint_3d_lib.py`):** 100% verified official KiCad 9 `kicad-packages3D` `.step` filenames (`RJ45_Amphenol_RJHSE538X.step`, `USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal.step`, `USB_Mini-B_Lumberg_2486_01_Horizontal.step`, `microSD_HC_Hirose_DM3D-SF.step`, `ESP32-S3-WROOM-1.step`, `LQFP-48`, `HTSSOP-28`, `SOIC-8`, `L_Bourns_SRR1260`, `TO-252-2`, `JST_XH`, `0805` passives) so ZERO footprints ever render as empty flat pads.
- **Stage 3.4 (`eda_34_perimeter_placer.py`):** Flush perimeter-edge placement for all external I/O (`USB-C`, `USB-A`, `RJ45` on left I/O edge; `ESP32-S3` antenna on top edge; `microSD`/`JST-XH` on bottom edge; `SW_RST`/`SW_BOOT` on right edge) + tight functional interior clustering.
- **Stage 3.5 (`eda_35_copper_zones.py`):** Dual-layer `F.Cu` + `B.Cu` GND copper pours + perimeter EMI GND stitching via fence.
- **Stage 3.6 (`eda_36_router_45deg.py`):** Staggered SMD outward fanout + 45-degree chamfered 0-short routing.
- **Stage 3.7 (`eda_37_schematic_partitioner.py`):** Multi-block bordered A3 schematic (`.kicad_sch`) with bidirectional global net labels.
- **Stage 3.8 (`eda_38_drc_erc_verifier.py`):** Hard `0-short` DRC & balanced S-expression audit gate.
- **Stage 3.9 (`eda_39_fab_and_docs.py`):** Factory-ready JLCPCB Pick-and-Place (`_JLCPCB_CPL.csv`), `03_Master_Wiring_Harness.csv`, and `03_Electrical_Architecture_and_Working.pdf`.

## Execution

If `scripts/export_kicad.py` and `scripts/eda_31_*.py..eda_39_*.py` are not on disk, fetch all of them via `get_skill_resources` into the same folder, then run `export_kicad.py` (which chains Stages 3.1 -> 3.9 automatically).
