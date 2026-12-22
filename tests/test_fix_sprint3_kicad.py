"""Fix Sprint 3 regression tests: real KiCad 10.0.8 parse + DRC classes.

Antigravity ran the REAL kicad-cli 10.0.8 on the Sprint-2 rover pack
and reported 4 PCB parse blockers, 1 schematic parse blocker and 380
DRC violations (unconnected_items 129, solder_mask_bridge 122,
via_dangling 59, clearance 48, shorting_items 25, padstack_invalid
25, drill_out_of_range 25, items_not_allowed 10,
copper_edge_clearance 8, track_dangling 7, hole_to_hole 4,
holes_co_located 4, nonmirrored_text_on_back_layer 2).

These tests lock the generator side of every fixable class with
strict syntax + geometry assertions.  They are NOT a substitute for
the real kicad-cli run (that proof is re-captured on Antigravity's
machine with KiCad installed); they guarantee the emitted files
obey the KiCad 10 grammar and the internal geometric DRC — now
extended to via-track clearance, keep-out intrusion, >= 1.0 mm edge
clearance, hole-to-hole spacing, co-located holes, dangling vias
and the >= 0.16 mm solder-mask web — reports zero.
"""

import json
import math
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from forgebot_core.kicad4layer_engine import (
    _THRU_DRILL_BY_KIND, _THRU_REFS, BOARD_H2, BOARD_W2,
    build_board_design, generate_kicad_pcb, generate_kicad_schematic,
    run_geometric_drc,
)

ROOT = Path(__file__).resolve().parent.parent
ROBOTS = ("humanoid_h2_1830", "rover_x9_amr", "cobot_6x_pro",
          "quadruped_q4_dog")
LEGACY_SETUP_KEYS = (
    "allow_solder_mask_bridges_in_footprints", "min_track_width",
    "min_via_diameter", "min_via_drill", "min_microvia_diameter",
    "min_microvia_drill", "min_hole_to_hole", "trace_clearance",
    "zone_45_only", "min_segment_length",
)


def _spec(robot):
    return json.loads((ROOT / "examples" / robot / "robot_spec.json")
                      .read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def design():
    return build_board_design(_spec("rover_x9_amr"))


@pytest.fixture(scope="module")
def pcb(design):
    return generate_kicad_pcb(design)


@pytest.fixture(scope="module")
def sch(design):
    return generate_kicad_schematic(design)


@pytest.fixture(scope="module")
def drc(design):
    return run_geometric_drc(design)


def _balance(text):
    depth = 0
    in_str = False
    esc = False
    for ch in text:
        if esc:
            esc = False
            continue
        if ch == "\\" and in_str:
            esc = True
            continue
        if ch == '"':
            in_str = not in_str
            continue
        if in_str:
            continue
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        assert depth >= 0
    return depth


def _lines(text, needle):
    return [l for l in text.splitlines() if needle in l]


# ----------------------------------------------------------------------
# PCB parse blockers (KiCad 10.0.8 must load with exit 0)
# ----------------------------------------------------------------------

def test_pcb_no_root_uuid(pcb):
    head = pcb.split("(general")[0]
    assert "(uuid" not in head.split("(generator_version")[-1]
    assert "kicad_pcb_root" not in pcb


def test_setup_is_clean_kicad10(pcb):
    setup = re.search(r"\(setup.*?\(pad_to_mask_clearance 0\)\n\t\)",
                      pcb, re.S).group(0)
    for key in LEGACY_SETUP_KEYS:
        assert key not in pcb, key
    assert "(stackup" in setup
    for layer in ('"F.Cu"', '"In1.Cu"', '"In2.Cu"', '"B.Cu"'):
        assert f"(layer {layer} (type" in setup
    assert "(pad_to_mask_clearance 0)" in setup
    assert "(pad_to_mask_clearance 0.05)" not in pcb


def test_segments_integer_net_only(pcb, design):
    segs = _lines(pcb, "(segment (start")
    assert len(segs) == len(design["segments"])
    for line in segs:
        assert re.search(r'\(net \d+\) \(uuid', line), line[:120]
        assert not re.search(r'\(net \d+ "', line), line[:120]


def test_vias_two_layer_integer_net(pcb, design):
    vias = _lines(pcb, "(via (at")
    assert len(vias) == len(design["vias"])
    for line in vias:
        assert '(layers "F.Cu" "B.Cu")' in line
        assert "In1.Cu" not in line and "In2.Cu" not in line
        assert re.search(r'\(net \d+\) \(uuid', line), line[:120]
        assert not re.search(r'\(net \d+ "', line), line[:120]


def test_pcb_sexpr_balanced(pcb):
    assert _balance(pcb) == 0


# ----------------------------------------------------------------------
# Padstacks: thru-hole drills, annular rings, NPTH mounting holes
# ----------------------------------------------------------------------

def test_thru_hole_padstacks_valid(pcb, design):
    thru = [l for l in _lines(pcb, "thru_hole") if "np_thru_hole" not in l]
    expected = sum(1 for p in design["pads"] if p["ref"] in _THRU_REFS)
    assert len(thru) == expected and expected >= 20
    for line in thru:
        size = re.search(r"\(size ([\d.]+) ([\d.]+)\)", line)
        drill = re.search(r"\(drill ([\d.]+)\)", line)
        assert size and drill, line[:160]
        w, h, d = (float(size.group(1)), float(size.group(2)),
                   float(drill.group(1)))
        assert d >= 0.30, line[:160]                      # drill_out_of_range
        assert min(w, h) - d >= 0.50, line[:160]          # annular ring >= 0.25/side
        assert '"*.Cu"' in line and '"*.Mask"' in line
        assert '"In1.Cu" "In2.Cu"' not in line


def test_thru_drills_match_kind_table(design):
    for kind, drill in _THRU_DRILL_BY_KIND.items():
        assert drill >= 0.30
    kinds = {c["kind"] for c in design["components"]
             if c["kind"] in _THRU_DRILL_BY_KIND}
    assert kinds == set(_THRU_DRILL_BY_KIND)


def test_mounting_holes_npth_size_equals_drill(pcb):
    mounts = _lines(pcb, "np_thru_hole")
    assert len(mounts) == 4
    for line in mounts:
        assert "(size 3.2 3.2) (drill 3.2)" in line
        assert '"*.Cu"' in line and '"*.Mask"' in line
    assert "(size 5.0 5.0)" not in pcb


def test_nc_pads_are_true_no_connect(design, pcb):
    assert all(p["net"] != "NC" for p in design["pads"])
    assert '"NC"' not in pcb


# ----------------------------------------------------------------------
# Schematic parse blocker + structure
# ----------------------------------------------------------------------

def test_schematic_lib_symbols_kicad10(sch):
    assert "(lib_symbol " not in sch
    assert '(lib_symbol"' not in sch
    lib = sch[sch.index("(lib_symbols"):
              sch.index("\n\t(symbol\n\t\t(lib_id")]
    assert "(uuid" not in lib  # no uuid on lib graphics/pins
    for lib_id in ("ForgeBot:STM32H743", "Device:R", "Device:C",
                   "ForgeBot:BMI088", "Connector:Power2"):
        assert f'(symbol "{lib_id}"' in lib, lib_id
        sub = lib_id.split(":", 1)[1]
        assert f'(symbol "{sub}_0_1"' in lib
        assert f'(symbol "{sub}_1_1"' in lib
    assert lib.count("(pin passive line") >= 100
    assert _balance(sch) == 0


def test_schematic_root_uuid_retained_for_sheet(sch):
    # Unlike the PCB root, the schematic root uuid is required:
    # sheet_instances references it by path.
    assert "(uuid" in sch.split("(lib_symbols")[0]


# ----------------------------------------------------------------------
# Geometry: edge, keep-out, holes, dangling, mask web (internal DRC)
# ----------------------------------------------------------------------

def test_extended_internal_drc_zero(drc):
    assert drc["passed"] is True
    assert drc["violation_count"] == 0
    assert drc["angle_violations"] == []
    assert drc["keepout_violations"] == 0
    assert drc["edge_violations"] == 0
    assert drc["hole_violations"] == 0
    assert drc["dangling_via_violations"] == 0
    assert drc["mask_web_violations"] == 0
    assert drc["checked_pairs"]["via_track"] > 8000


def test_copper_edge_clearance_at_least_1mm(design):
    worst = math.inf
    for p in design["pads"]:
        worst = min(worst, BOARD_W2 - (abs(p["x"]) + p["w"] / 2),
                    BOARD_H2 - (abs(p["y"]) + p["h"] / 2))
    for v in design["vias"]:
        worst = min(worst, BOARD_W2 - (abs(v["x"]) + 0.30),
                    BOARD_H2 - (abs(v["y"]) + 0.30))
    for s in design["segments"]:
        worst = min(worst,
                    BOARD_W2 - (max(abs(s["x1"]), abs(s["x2"])) + s["width_mm"] / 2),
                    BOARD_H2 - (max(abs(s["y1"]), abs(s["y2"])) + s["width_mm"] / 2))
    assert worst >= 1.0


def test_no_co_located_vias(design):
    pts = [(round(v["x"], 3), round(v["y"], 3)) for v in design["vias"]]
    assert len(pts) == len(set(pts))
    thru = [(p["x"], p["y"]) for p in design["pads"] if p["ref"] in _THRU_REFS]
    for v in design["vias"]:
        for tx, ty in thru:
            assert math.hypot(v["x"] - tx, v["y"] - ty) >= 0.6


def test_via_hole_spacing(design):
    vias = design["vias"]
    for i, a in enumerate(vias):
        for b in vias[i + 1:]:
            assert math.hypot(a["x"] - b["x"], a["y"] - b["y"]) >= 0.6
        for mx, my in design["mounting_holes"]:
            assert math.hypot(a["x"] - mx, a["y"] - my) >= 2.0


def test_no_vias_inside_keepouts(design):
    for v in design["vias"]:
        for ko in design["keepouts"]:
            xs = [pt[0] for pt in ko["polygon"]]
            ys = [pt[1] for pt in ko["polygon"]]
            inside = (min(xs) - 0.3 <= v["x"] <= max(xs) + 0.3
                      and min(ys) - 0.3 <= v["y"] <= max(ys) + 0.3)
            # rect-distance form: centre must be >= via radius outside
            dx = max(min(xs) - v["x"], 0.0, v["x"] - max(xs))
            dy = max(min(ys) - v["y"], 0.0, v["y"] - max(ys))
            assert math.hypot(dx, dy) >= 0.30 or not inside
            assert not (min(xs) <= v["x"] <= max(xs)
                        and min(ys) <= v["y"] <= max(ys))


def test_solder_mask_web_at_least_016(design):
    worst = math.inf
    pads = design["pads"]
    for i, a in enumerate(pads):
        for b in pads[i + 1:]:
            if a["ref"] != b["ref"] or a["layer"] != b["layer"]:
                continue
            dx = max((abs(a["x"] - b["x"]) - (a["w"] + b["w"]) / 2), 0.0)
            dy = max((abs(a["y"] - b["y"]) - (a["h"] + b["h"]) / 2), 0.0)
            # axis-aligned gap when projections overlap on the other axis
            overlap_x = abs(a["x"] - b["x"]) < (a["w"] + b["w"]) / 2
            overlap_y = abs(a["y"] - b["y"]) < (a["h"] + b["h"]) / 2
            gap = dx if overlap_y else dy if overlap_x else math.hypot(dx, dy)
            worst = min(worst, gap)
    assert worst >= 0.16


def test_bsilk_text_mirrored(pcb):
    # Text objects on B.SilkS (board text + any back-side properties),
    # excluding the layer-table declaration line.
    silk_b = [l for l in pcb.splitlines()
              if '"B.SilkS"' in l and ("gr_text" in l or "property" in l)]
    assert silk_b, "expected at least the B.SilkS board text"
    for line in silk_b:
        assert "(justify mirror)" in line, line[:160]


def test_properties_on_silk_layers(pcb):
    for line in _lines(pcb, "(property"):
        assert '(layer "F.SilkS")' in line or '(layer "B.SilkS")' in line, line[:160]
        assert '(layer "F.Cu")' not in line
        assert '(layer "B.Cu")' not in line


def test_no_thermal_grid_and_vias_are_connected(design):
    assert [v for v in design["vias"] if v["kind"] == "thermal"] == []
    kinds = {v["kind"] for v in design["vias"]}
    assert kinds <= {"transition", "plane"}
    # every plane via sits exactly on a same-net SMD pad inside its zone
    pad_keys = {(round(p["x"], 3), round(p["y"], 3), p["net"])
                for p in design["pads"]}
    for v in design["vias"]:
        if v["kind"] == "plane":
            assert (round(v["x"], 3), round(v["y"], 3), v["net"]) in pad_keys


def test_imu_on_front_layer(design):
    # U2 was B.Cu: KiCad mirrors back-side footprint pads, which silently
    # misaligned every SPI landing.  Front placement removes the class.
    u2 = next(c for c in design["components"] if c["ref"] == "U2")
    assert u2["layer"] == "F.Cu"


def test_gitignore_covers_kicad_prl():
    text = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "*.kicad_prl" in text


# ----------------------------------------------------------------------
# All four flagship robots emit the same clean grammar
# ----------------------------------------------------------------------

@pytest.mark.parametrize("robot", ROBOTS)
def test_all_robots_pcb_sch_parse_clean(robot):
    d = build_board_design(_spec(robot))
    p = generate_kicad_pcb(d)
    s = generate_kicad_schematic(d)
    assert "kicad_pcb_root" not in p
    assert "(stackup" in p and "(pad_to_mask_clearance 0)" in p
    for key in LEGACY_SETUP_KEYS:
        assert key not in p, (robot, key)
    assert '(layers "F.Cu" "In1.Cu" "In2.Cu" "B.Cu")' not in p
    assert _balance(p) == 0 and _balance(s) == 0
    assert "(lib_symbol " not in s and '(lib_symbol"' not in s
    report = run_geometric_drc(d)
    assert report["passed"] is True, (robot, report["violation_count"])
    assert report["violation_count"] == 0, robot
