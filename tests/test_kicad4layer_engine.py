"""Day 3 tests: IPC-2221 power audit + 4-layer KiCad board engine.

Covers the classic IPC-2221 reference values, the humanoid current
budget derived from the Day-1/2 robot spec, the designed power
segments, the robot<->PCB fit audit, and the generated main-controller
board: component/pad counts, the geometric DRC (which must pass with
zero shorts, zero clearance violations and zero non-45-degree bends),
zones/keepouts/mounting holes, and the KiCad/BOM/CPL/preview exports.
"""

import csv
import io
import json
import math
from pathlib import Path

import pytest

from forgebot_core.ipc2221_power_audit import (
    audit_pcb_power_integrity,
    audit_robot_pcb_fit_and_power,
    design_power_segments,
    estimate_robot_current_budget,
    max_current_a,
    required_trace_width_mm,
    temperature_rise_c,
    trace_metrics,
    voltage_drop_v,
)
from forgebot_core.kicad4layer_engine import (
    build_board_design,
    generate_bom_csv,
    generate_cpl_csv,
    generate_fab_pack,
    generate_kicad_pcb,
    generate_kicad_schematic,
    generate_preview_html,
    run_geometric_drc,
)

ROOT = Path(__file__).resolve().parent.parent
SPEC_PATH = ROOT / "examples" / "humanoid_h2_1830" / "robot_spec.json"


@pytest.fixture(scope="module")
def spec():
    return json.loads(SPEC_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def budget(spec):
    return estimate_robot_current_budget(spec)


@pytest.fixture(scope="module")
def design(spec):
    return build_board_design(spec)


@pytest.fixture(scope="module")
def drc(design):
    return run_geometric_drc(design)


# ----------------------------------------------------------------------
# IPC-2221 core formulas (classic reference values)
# ----------------------------------------------------------------------

def test_ipc2221_width_10a_1oz_external():
    # IPC-2221 classic: 10 A, 10 degC rise, 1 oz external -> 7.194 mm.
    width = required_trace_width_mm(10.0, 10.0, "external", 1)["required_width_mm"]
    assert width == pytest.approx(7.194, abs=0.01)


def test_ipc2221_internal_needs_wider_trace():
    internal = required_trace_width_mm(10.0, 10.0, "internal", 1)["required_width_mm"]
    external = required_trace_width_mm(10.0, 10.0, "external", 1)["required_width_mm"]
    assert internal == pytest.approx(18.716, abs=0.02)
    assert internal > external


def test_ipc2221_2oz_halves_required_width():
    w1 = required_trace_width_mm(10.0, 10.0, "external", 1)["required_width_mm"]
    w2 = required_trace_width_mm(10.0, 10.0, "external", 2)["required_width_mm"]
    assert w2 == pytest.approx(3.597, abs=0.01)
    assert w2 == pytest.approx(w1 / 2.0, rel=0.01)


def test_ipc2221_round_trip_width_reproduces_delta_t():
    width = required_trace_width_mm(6.0, 8.0, "external", 2)["required_width_mm"]
    assert temperature_rise_c(6.0, width, 2, "external") == pytest.approx(8.0, rel=0.02)


def test_ipc2221_max_current_is_inverse_of_width():
    width = required_trace_width_mm(12.0, 15.0, "external", 1)["required_width_mm"]
    assert max_current_a(width, 15.0, 1, "external") == pytest.approx(12.0, rel=0.02)


def test_ipc2221_voltage_drop_positive_and_scales_with_length():
    short = voltage_drop_v(10.0, 7.194, 25.0, 1, "external")
    long = voltage_drop_v(10.0, 7.194, 100.0, 1, "external")
    assert short > 0.0
    assert long == pytest.approx(4.0 * short, rel=0.01)


def test_trace_metrics_reports_full_picture():
    m = trace_metrics(10.0, 7.194, 50.0, 1, "external")
    for key in ("delta_t_c", "current_density_a_per_mm2", "voltage_drop_v",
                "resistance_mohm_per_mm_20c", "capacity_at_10c_a"):
        assert key in m
    assert m["delta_t_c"] == pytest.approx(10.0, abs=0.1)
    assert m["current_density_a_per_mm2"] == pytest.approx(
        10.0 / m["area_mm2"], rel=0.001)


def test_ipc2221_rejects_nonpositive_inputs():
    with pytest.raises(ValueError):
        required_trace_width_mm(-1.0)
    with pytest.raises(ValueError):
        required_trace_width_mm(0.0)
    with pytest.raises(ValueError):
        temperature_rise_c(10.0, 0.0)
    with pytest.raises(ValueError):
        voltage_drop_v(10.0, 2.0, -5.0)


# ----------------------------------------------------------------------
# Robot current budget + designed power segments
# ----------------------------------------------------------------------

def test_budget_rails_from_torque_specs(budget):
    rails = budget["rail_currents_a"]
    # Torque sums grew with the Fix Sprint 1 ankle upsize
    # (rated 18->60 Nm, peak 28->105 Nm per ankle).
    assert rails["48V_cont"] == pytest.approx(18.361, rel=0.01)
    assert rails["48V_peak"] == pytest.approx(27.109, rel=0.01)
    assert rails["12V"] == pytest.approx(6.0)
    assert rails["5V"] == pytest.approx(4.0)
    assert rails["3V3"] == pytest.approx(2.5)
    assert budget["torque_sums_nm"]["peak"] == pytest.approx(1431.0)
    assert budget["torque_sums_nm"]["rated"] == pytest.approx(833.0)
    assert budget["actuators_with_torque_specs"] == 14


def test_designed_power_segments_sized_by_ipc2221(budget):
    segments = design_power_segments(budget)
    assert len(segments) == 6
    by_name = {s["name"]: s for s in segments}
    trunk = by_name["48V_trunk_F"]
    assert trunk["width_mm"] == pytest.approx(7.444, abs=0.01)
    assert trunk["copper_oz"] == 2
    assert trunk["current_a"] == pytest.approx(13.555, abs=0.01)
    # Each routed rail is sized so its DESIGN current gives ~10 degC rise.
    for name in ("48V_trunk_F", "48V_trunk_B", "12V_rail_F", "5V_rail_F", "3V3_rail_B"):
        seg = by_name[name]
        rise = temperature_rise_c(seg["design_current_a"], seg["width_mm"],
                                  seg["copper_oz"], seg["layer_type"])
        assert rise == pytest.approx(10.0, abs=0.05), name
    assert by_name["GND_plane_In1"]["width_mm"] == pytest.approx(150.0)


def test_designed_segments_pass_power_audit(budget):
    audit = audit_pcb_power_integrity(spec=None, budget=budget)
    assert audit["passed"] is True
    assert audit["bottlenecks"] == []
    assert audit["segment_count"] == 6


def test_undersized_trace_is_flagged_as_bottleneck(budget):
    # Classic fault injection: 1.0 mm / 20 A in 1 oz external copper.
    assert temperature_rise_c(20.0, 1.0, 1, "external") == pytest.approx(1248.09, abs=0.5)
    segments = design_power_segments(budget)
    bad = dict(segments[0])
    bad.update({  # force the fault into the 1 oz external 5V segment shape
        "name": "injected_fault", "width_mm": 1.0, "copper_oz": 1,
        "layer_type": "external", "layer": "F.Cu",
        "current_a": 20.0, "design_current_a": 20.0, "length_mm": 50.0,
    })
    audit = audit_pcb_power_integrity([bad], budget=budget)
    assert audit["passed"] is False
    assert audit["bottlenecks"] == ["injected_fault"]


def test_robot_pcb_fit_and_power_audit(spec):
    fit = audit_robot_pcb_fit_and_power(spec)
    assert fit["passed"] is True
    assert fit["envelope_part"] == "chest_pcb"
    board_fit = fit["board_fit"]
    assert board_fit["passed"] is True
    assert board_fit["margin_each_edge_mm"]["x"] == pytest.approx(47.5)
    assert board_fit["margin_each_edge_mm"]["z"] == pytest.approx(37.5)
    assert board_fit["envelope_mm"] == {"x": 245.0, "y_stack": 24.0, "z": 175.0}


# ----------------------------------------------------------------------
# Board design structure
# ----------------------------------------------------------------------

def test_board_geometry_and_population(design):
    assert design["board_width_mm"] == pytest.approx(150.0)
    assert design["board_height_mm"] == pytest.approx(100.0)
    assert len(design["components"]) == 37
    assert len(design["pads"]) == 179
    refs = {c["ref"] for c in design["components"]}
    for ref in ("U1", "U2", "U3", "U4", "U6", "J1", "J6", "L1", "F1"):
        assert ref in refs


def test_all_pads_stay_on_board(design):
    half_w = design["board_width_mm"] / 2.0
    half_h = design["board_height_mm"] / 2.0
    for pad in design["pads"]:
        assert abs(pad["x"]) <= half_w
        assert abs(pad["y"]) <= half_h


def test_four_layer_stack_zones_and_keepouts(design):
    zones = {(z["net"], z["layer"]) for z in design["zones"]}
    assert ("GND", "In1.Cu") in zones
    for net in ("+48V_FUSED", "+12V", "+5V", "+3V3"):
        assert (net, "In2.Cu") in zones
    keepout_names = {k["name"] for k in design["keepouts"]}
    assert "AntennaKeepout" in keepout_names
    assert len(design["mounting_holes"]) == 4


def test_power_segments_in_design_match_ipc2221(budget, design):
    designed = {s["name"]: s for s in design_power_segments(budget)}
    in_board = {s["name"]: s for s in design["power_segments"]}
    assert set(in_board) == set(designed)
    for name, seg in designed.items():
        assert in_board[name]["width_mm"] == pytest.approx(seg["width_mm"], rel=0.001)


def test_key_routes_exist_with_expected_layers(design):
    routes = {r["name"]: r for r in design["routes"]}
    assert routes["usb_dp"]["net"] == "USB_DP"
    assert routes["usb_dp"]["layer"] == "B.Cu"
    assert routes["usb_dm"]["net"] == "USB_DM"
    assert routes["usb_vbus"]["net"] == "+5V_USB"
    assert routes["usb_vbus"]["layer"] == "F.Cu"
    nets = {r["net"] for r in design["routes"]}
    for net in ("CAN_H", "CAN_L", "+48V_FUSED", "+12V", "SW", "I2C_SCL", "SPI_SCK"):
        assert net in nets


def test_thermal_and_transition_vias(design):
    # Sprint 3 (real KiCad 10.0.8 diagnostics): the decorative perimeter
    # thermal-via grid was removed — KiCad flagged all 51 vias as
    # via_dangling (connected on only the GND plane layer) and 6 landed
    # inside mounting keep-outs.  Plane stitch vias at zoned-net pads
    # (kind="plane") now provide the plane connections, and transition
    # vias are emitted only where a net genuinely crosses F.Cu<->B.Cu.
    vias = design["vias"]
    thermal = [v for v in vias if v["kind"] == "thermal"]
    transition = [v for v in vias if v["kind"] == "transition"]
    plane = [v for v in vias if v["kind"] == "plane"]
    assert thermal == []
    assert len(transition) == 34
    assert len(plane) == 32
    assert len(vias) == 66
    assert all(v["net"] for v in vias)


# ----------------------------------------------------------------------
# Geometric DRC — the board must be clean
# ----------------------------------------------------------------------

def test_drc_passes_with_zero_violations(drc):
    assert drc["passed"] is True
    assert drc["violation_count"] == 0
    assert drc["short_count"] == 0
    assert drc["angle_violations"] == []


def test_drc_actually_checked_everything(drc):
    checked = drc["checked_pairs"]
    assert checked["pad_pad"] == 11978
    assert checked["trace_trace"] == 4746
    assert checked["trace_pad"] == 12552
    assert checked["via_pad"] == 9446
    assert checked["via_track"] == 9076


def test_all_track_bends_are_45_degree(design):
    for seg in design["segments"]:
        dx = seg["x2"] - seg["x1"]
        dy = seg["y2"] - seg["y1"]
        angle = math.degrees(math.atan2(abs(dy), abs(dx)))
        assert angle == pytest.approx(0.0) or angle == pytest.approx(45.0) \
            or angle == pytest.approx(90.0), seg


# ----------------------------------------------------------------------
# Exports: KiCad PCB/schematic, JLCPCB BOM/CPL, preview, fab pack
# ----------------------------------------------------------------------

def test_kicad_pcb_text(design):
    text = generate_kicad_pcb(design)
    assert text.startswith("(kicad_pcb")
    for layer in ("F.Cu", "In1.Cu", "In2.Cu", "B.Cu"):
        assert layer in text
    for net in ("USB_DP", "USB_DM", "CAN_H", "CAN_L", "+48V_FUSED", "+5V_USB"):
        assert f'"{net}"' in text
    assert "STM32H743VIT6" in text


def test_kicad_schematic_text(design):
    text = generate_kicad_schematic(design)
    assert "(kicad_sch" in text
    assert "STM32H743VIT6" in text
    assert "TPS54560DDAR" in text


def test_bom_csv_has_verified_lcsc_parts(design):
    text = generate_bom_csv(design)
    reader = csv.DictReader(io.StringIO(text))
    rows = list(reader)
    assert len(rows) >= 28
    assert "LCSC Part #" in reader.fieldnames
    body = text
    # Web-verified LCSC codes for the main ICs (Day-3 research).
    for code in ("C114409", "C31966", "C49851", "C194919", "C2859133", "C7519"):
        assert code in body, code
    for mpn in ("STM32H743VIT6", "TPS54560DDAR", "INA226AIDGSR",
                "BMI088", "TJA1051T", "USBLC6-2SC6"):
        assert mpn in body, mpn


def test_cpl_csv_one_row_per_component(design):
    text = generate_cpl_csv(design)
    rows = list(csv.DictReader(io.StringIO(text)))
    assert len(rows) == 37
    refs = {r["Designator"] for r in rows}
    assert {"U1", "J6", "L1"} <= refs


def test_preview_html_renders_board(design):
    text = generate_preview_html(design)
    assert "<svg" in text
    assert "USB-C" in text  # component value labels (J6 connector)
    assert len(text) > 10000


def test_fab_pack_writes_all_files(design, tmp_path):
    spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    paths = generate_fab_pack(spec, tmp_path)
    expected = {
        "03_Main_Controller_4L.kicad_pcb",
        "03_Main_Controller.kicad_sch",
        "jlcpcb_bom.csv",
        "jlcpcb_cpl.csv",
        "03_PCB_4Layer_Preview.html",
    }
    assert set(paths) == expected
    for name in expected:
        path = tmp_path / name
        assert path.is_file()
        assert path.stat().st_size > 0


def test_board_fits_chest_envelope_from_spec(spec, design):
    envelope = next(
        p for p in spec["parts"] if p["name"] == "chest_pcb")
    size = envelope["size_mm"]
    assert (size[0] - design["board_width_mm"]) / 2.0 == pytest.approx(47.5)
    assert (size[2] - design["board_height_mm"]) / 2.0 == pytest.approx(37.5)
