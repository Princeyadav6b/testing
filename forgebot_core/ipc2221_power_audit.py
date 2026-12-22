"""ForgeBot-OS IPC-2221 copper / power-integrity audit (Day 3).

Pure Python 3 standard library only.  This module closes the loop the
Day-2 CAD audit opened: mechanical actuators draw current, current
heats copper, and copper necks (undersized traces) are where robot
PCBs fail.  Three layers, all deterministic and unit-tested:

1. **IPC-2221 trace physics** — the classic IPC-2221 relation
   ``I = k * dT^0.44 * A^0.725`` (``A`` = cross-section in mil^2,
   ``k = 0.048`` external layers, ``k = 0.024`` internal layers) solved
   both ways (required width for a current, and temperature rise of a
   given trace), plus resistance and voltage drop with the copper
   temperature coefficient.  Copper weights: 1 oz = 35 um, 2 oz = 70 um.

2. **Copper-neck scanner** — :func:`audit_pcb_power_integrity` audits
   every power segment on all four layers (F.Cu / In1.Cu / In2.Cu /
   B.Cu) and flags bottlenecks: temperature rise above 20 C, current
   density above 80 A/mm^2, or more than 10 A per mm of trace width.

3. **Cross-domain robot audit** — :func:`estimate_robot_current_budget`
   derives a plausible 48 V bus budget from the actuator torque specs
   in a ``robot_spec.json`` (mechanical power = torque x joint speed,
   referred through gearbox efficiency, with a simultaneity diversity
   factor for peaks), and :func:`audit_robot_pcb_fit_and_power`
   checks (a) that the generated controller board outline physically
   fits the spec's ``chest_pcb`` envelope with mounting clearance, and
   (b) that every rail (48 V / 12 V / 5 V / 3V3) is sized with a
   >= 1.25x current margin at a 10 C design rise.

All assumptions (torque constants, speeds, efficiencies, aux loads)
are explicit parameters with documented defaults, and every returned
report is plain JSON-serialisable data.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

__all__ = [
    "K_EXTERNAL",
    "K_INTERNAL",
    "COPPER_THICKNESS_UM",
    "DEFAULT_BOARD_WIDTH_MM",
    "DEFAULT_BOARD_HEIGHT_MM",
    "DEFAULT_CURRENT_BUDGET_A",
    "required_trace_width_mm",
    "temperature_rise_c",
    "max_current_a",
    "voltage_drop_v",
    "trace_metrics",
    "estimate_robot_current_budget",
    "design_power_segments",
    "audit_pcb_power_integrity",
    "audit_robot_pcb_fit_and_power",
]

K_EXTERNAL = 0.048
K_INTERNAL = 0.024
COPPER_THICKNESS_UM = {1: 35.0, 2: 70.0}
COPPER_RESISTIVITY_20C = 1.724e-8  # ohm*m
COPPER_ALPHA_PER_C = 0.00393
MIL_MM = 0.0254

DEFAULT_BOARD_WIDTH_MM = 150.0
DEFAULT_BOARD_HEIGHT_MM = 100.0

# Board-level rail loads for a humanoid-class controller when no robot
# spec is supplied (motors dominate the 48 V bus; see budget estimator).
DEFAULT_CURRENT_BUDGET_A = {
    "48V_cont": 16.0,
    "48V_peak": 24.0,
    "12V": 6.0,
    "5V": 4.0,
    "3V3": 2.5,
}
_DEFAULT_AUX_LOADS_A = {"12V": 6.0, "5V": 4.0, "3V3": 2.5}  # rail output currents

_INTERNAL_LAYER_TOKENS = {"in1", "in2", "in3", "in4", "internal", "inner"}


# ---------------------------------------------------------------------------
# IPC-2221 primitives
# ---------------------------------------------------------------------------

def _finite_positive(name, value):
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(float(value)):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    if float(value) <= 0:
        raise ValueError(f"{name} must be > 0, got {value!r}")
    return float(value)


def _layer_kind(layer_type):
    token = str(layer_type or "external").strip().lower().replace(" ", "_")
    if token in ("external", "outer", "f.cu", "b.cu"):
        return "external", K_EXTERNAL
    if token in _INTERNAL_LAYER_TOKENS or token.startswith("in"):
        return "internal", K_INTERNAL
    raise ValueError(
        f"unsupported layer_type {layer_type!r}; expected 'external'/'F.Cu'/'B.Cu' or "
        f"'internal'/'In1.Cu'/'In2.Cu'")


def _copper_oz(value):
    if isinstance(value, str):
        token = value.strip().lower().replace(" ", "")
        mapping = {"1": 1, "1oz": 1, "35": 1, "35um": 1, "2": 2, "2oz": 2, "70": 2, "70um": 2}
        if token in mapping:
            return mapping[token]
        raise ValueError(f"unsupported copper weight {value!r}; expected 1 oz (35 um) or 2 oz (70 um)")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if float(value) == 1.0:
            return 1
        if float(value) == 2.0:
            return 2
        if float(value) == 35.0:
            return 1
        if float(value) == 70.0:
            return 2
    raise ValueError(f"unsupported copper weight {value!r}; expected 1 oz (35 um) or 2 oz (70 um)")


def _area_mil2(width_mm, copper_oz):
    thickness_um = COPPER_THICKNESS_UM[copper_oz]
    width_mil = width_mm / MIL_MM
    thickness_mil = thickness_um / 1000.0 / MIL_MM
    return width_mil * thickness_mil


def required_trace_width_mm(current_a, temp_rise_c=10.0, layer_type="external", copper_oz=1):
    """IPC-2221 required width: A = (I / (k * dT^0.44))^(1/0.725)."""
    current = _finite_positive("current_a", current_a)
    delta_t = _finite_positive("temp_rise_c", temp_rise_c)
    kind, k = _layer_kind(layer_type)
    oz = _copper_oz(copper_oz)
    area_mil2 = (current / (k * delta_t ** 0.44)) ** (1.0 / 0.725)
    area_mm2 = area_mil2 * MIL_MM ** 2
    thickness_mm = COPPER_THICKNESS_UM[oz] / 1000.0
    width_mm = area_mm2 / thickness_mm
    return {
        "current_a": current,
        "target_temp_rise_c": delta_t,
        "layer_type": kind,
        "k": k,
        "copper_oz": oz,
        "thickness_um": COPPER_THICKNESS_UM[oz],
        "required_area_mil2": area_mil2,
        "required_area_mm2": area_mm2,
        "required_width_mm": width_mm,
        # rho*L/A per mm at 20 C, expressed in mOhm/mm (0.01724 / A[mm^2]).
        "resistance_mohm_per_mm_20c": 0.01724 / area_mm2,
    }


def temperature_rise_c(current_a, width_mm, copper_oz=1, layer_type="external"):
    """Inverted IPC-2221: dT = (I / (k * A^0.725))^(1/0.44)."""
    current = _finite_positive("current_a", current_a)
    width = _finite_positive("width_mm", width_mm)
    _kind, k = _layer_kind(layer_type)
    oz = _copper_oz(copper_oz)
    area_mil2 = _area_mil2(width, oz)
    return (current / (k * area_mil2 ** 0.725)) ** (1.0 / 0.44)


def max_current_a(width_mm, temp_rise_c=10.0, copper_oz=1, layer_type="external"):
    """IPC-2221 current capacity of a given trace at a given rise."""
    width = _finite_positive("width_mm", width_mm)
    delta_t = _finite_positive("temp_rise_c", temp_rise_c)
    _kind, k = _layer_kind(layer_type)
    oz = _copper_oz(copper_oz)
    return k * delta_t ** 0.44 * _area_mil2(width, oz) ** 0.725


def voltage_drop_v(current_a, width_mm, length_mm, copper_oz=1, layer_type="external", ambient_c=25.0):
    """Voltage drop along a trace, resistance corrected to operating temp."""
    current = _finite_positive("current_a", current_a)
    width = _finite_positive("width_mm", width_mm)
    length = _finite_positive("length_mm", length_mm)
    oz = _copper_oz(copper_oz)
    delta_t = temperature_rise_c(current, width, oz, layer_type)
    temp_c = float(ambient_c) + delta_t
    rho = COPPER_RESISTIVITY_20C * (1.0 + COPPER_ALPHA_PER_C * (temp_c - 20.0))
    area_m2 = width * (COPPER_THICKNESS_UM[oz] / 1000.0) * 1e-6
    resistance_ohm = rho * (length / 1000.0) / area_m2
    return current * resistance_ohm


def trace_metrics(current_a, width_mm, length_mm=50.0, copper_oz=1, layer_type="external"):
    """Full per-trace report used by the scanner (all SI/mm units explicit)."""
    current = _finite_positive("current_a", current_a)
    width = _finite_positive("width_mm", width_mm)
    oz = _copper_oz(copper_oz)
    kind, _k = _layer_kind(layer_type)
    thickness_mm = COPPER_THICKNESS_UM[oz] / 1000.0
    area_mm2 = width * thickness_mm
    delta_t = temperature_rise_c(current, width, oz, layer_type)
    return {
        "current_a": current,
        "width_mm": width,
        "thickness_mm": thickness_mm,
        "copper_oz": oz,
        "layer_type": kind,
        "area_mm2": area_mm2,
        "delta_t_c": delta_t,
        "current_density_a_per_mm2": current / area_mm2,
        "current_per_mm_width_a_per_mm": current / width,
        "resistance_mohm_per_mm_20c": 0.01724 / area_mm2,
        "length_mm": float(length_mm),
        "voltage_drop_v": voltage_drop_v(current, width, float(length_mm), oz, layer_type),
        "capacity_at_10c_a": max_current_a(width, 10.0, oz, layer_type),
    }


# ---------------------------------------------------------------------------
# Robot current budget (cross-domain: torque specs -> bus currents)
# ---------------------------------------------------------------------------

def _load_spec(spec):
    if isinstance(spec, (str, Path)):
        with Path(spec).open("r", encoding="utf-8") as fh:
            spec = json.load(fh)
    if spec is None:
        return None
    if not isinstance(spec, dict) or not isinstance(spec.get("parts"), list):
        raise ValueError("robot spec must be a dict (or JSON path) with a 'parts' list")
    return spec


def estimate_robot_current_budget(spec=None, bus_voltage=48.0,
                                  omega_rated_rad_s=0.6, omega_peak_rad_s=1.2,
                                  efficiency=0.65, peak_diversity=0.45,
                                  aux_loads_a=None):
    """Estimate 48 V bus currents from actuator torque specs in the spec.

    Model (explicit, tunable): joint mechanical power ~= torque x joint
    speed.  Continuous bus current sums rated torques at walking speed;
    peak bus current sums peak torques at burst speed scaled by a
    simultaneity diversity factor (not every joint peaks at once).
    Electrical power divides by drivetrain efficiency, then by bus
    voltage.  Board aux rails (12 V / 5 V / 3V3 loads, default
    6 A / 4 A / 2.5 A at their outputs) are referred back to the 48 V
    input through 90% buck stages.  With no spec, a humanoid-class
    default budget is returned.
    """
    loads = dict(_DEFAULT_AUX_LOADS_A)
    if aux_loads_a:
        loads.update({str(k): float(v) for k, v in aux_loads_a.items()})
    aux_input_a = (12.0 * loads.get("12V", 0.0) + 5.0 * loads.get("5V", 0.0)) / (float(bus_voltage) * 0.90) \
        + (3.3 * loads.get("3V3", 0.0)) / (float(bus_voltage) * 0.81)

    spec = _load_spec(spec)
    if spec is None:
        currents = dict(DEFAULT_CURRENT_BUDGET_A)
        currents.update({k: loads[k] for k in loads})
        return {
            "source": "default_humanoid_class_budget",
            "rail_currents_a": currents,
            "torque_sums_nm": {"peak": 0.0, "rated": 0.0},
            "actuators_with_torque_specs": 0,
            "assumptions": {"bus_voltage": float(bus_voltage), "aux_loads_a": loads},
        }

    torque_peak_total = 0.0
    torque_rated_total = 0.0
    actuator_count = 0
    for part in spec["parts"]:
        dof_info = part.get("dof_info") or {}
        peak = dof_info.get("torque_nm_peak")
        rated = dof_info.get("torque_nm_rated")
        if peak is None and rated is None:
            continue
        actuator_count += 1
        torque_peak_total += float(peak or 0.0)
        torque_rated_total += float(rated or peak or 0.0)

    cont_mech_w = torque_rated_total * float(omega_rated_rad_s)
    peak_mech_w = torque_peak_total * float(omega_peak_rad_s) * float(peak_diversity)
    i48_cont = cont_mech_w / (float(efficiency) * float(bus_voltage)) + aux_input_a
    i48_peak = peak_mech_w / (float(efficiency) * float(bus_voltage)) + aux_input_a
    currents = {
        "48V_cont": i48_cont,
        "48V_peak": i48_peak,
        "12V": float(loads.get("12V", 0.0)),
        "5V": float(loads.get("5V", 0.0)),
        "3V3": float(loads.get("3V3", 0.0)),
    }
    return {
        "source": "robot_spec_torque_model",
        "rail_currents_a": currents,
        "torque_sums_nm": {"peak": torque_peak_total, "rated": torque_rated_total},
        "actuators_with_torque_specs": actuator_count,
        "mechanical_power_w": {"continuous": cont_mech_w, "peak_diversity_scaled": peak_mech_w},
        "aux_input_current_48v_a": aux_input_a,
        "assumptions": {
            "bus_voltage": float(bus_voltage),
            "omega_rated_rad_s": float(omega_rated_rad_s),
            "omega_peak_rad_s": float(omega_peak_rad_s),
            "efficiency": float(efficiency),
            "peak_diversity": float(peak_diversity),
            "aux_loads_a": loads,
        },
    }


def _budget_currents(budget):
    """Accept an estimate_robot_current_budget() report or a flat dict."""
    if budget is None:
        return dict(DEFAULT_CURRENT_BUDGET_A), "default"
    if isinstance(budget, dict) and isinstance(budget.get("rail_currents_a"), dict):
        merged = dict(DEFAULT_CURRENT_BUDGET_A)
        merged.update({k: float(v) for k, v in budget["rail_currents_a"].items()})
        return merged, str(budget.get("source", "budget_report"))
    if isinstance(budget, dict):
        merged = dict(DEFAULT_CURRENT_BUDGET_A)
        for key in merged:
            if key in budget:
                merged[key] = float(budget[key])
        return merged, "flat_budget_dict"
    raise ValueError("budget must be None, a flat current dict, or an estimate_robot_current_budget() report")


def design_power_segments(budget=None, margin=1.25, target_delta_t_c=10.0,
                          board_width_mm=DEFAULT_BOARD_WIDTH_MM):
    """Size every power segment so capacity >= margin x operating current.

    Widths come straight from :func:`required_trace_width_mm` at the
    design rise, so the scanner, KiCad geometry and this design table
    can never silently disagree.  The 48 V trunk is split across F.Cu
    and B.Cu pours (real boards parallel layers for >15 A), and the
    GND return rides the In1.Cu solid plane (modelled as a
    board-width plane segment).
    """
    currents, _source = _budget_currents(budget)
    margin = _finite_positive("margin", margin)
    half_peak = currents["48V_peak"] / 2.0
    plan = [
        # name, net, layer, oz, operating current, length mm
        ("48V_trunk_F", "+48V", "F.Cu", 2, half_peak, 70.0),
        ("48V_trunk_B", "+48V", "B.Cu", 2, half_peak, 70.0),
        ("12V_rail_F", "+12V", "F.Cu", 2, currents["12V"], 80.0),
        ("5V_rail_F", "+5V", "F.Cu", 1, currents["5V"], 70.0),
        ("3V3_rail_B", "+3V3", "B.Cu", 1, currents["3V3"], 60.0),
    ]
    segments = []
    for name, net, layer, oz, current, length in plan:
        sizing = required_trace_width_mm(current * margin, target_delta_t_c, layer, oz)
        segments.append({
            "name": name, "net": net, "layer": layer,
            "layer_type": sizing["layer_type"], "copper_oz": oz,
            "current_a": float(current), "design_current_a": float(current * margin),
            "margin": margin, "target_delta_t_c": float(target_delta_t_c),
            "length_mm": float(length), "width_mm": sizing["required_width_mm"],
        })
    segments.append({
        "name": "GND_plane_In1", "net": "GND", "layer": "In1.Cu",
        "layer_type": "internal", "copper_oz": 1,
        "current_a": float(currents["48V_peak"]),
        "design_current_a": float(currents["48V_peak"] * margin),
        "margin": margin, "target_delta_t_c": float(target_delta_t_c),
        "length_mm": float(board_width_mm), "width_mm": float(board_width_mm),
    })
    return segments


# ---------------------------------------------------------------------------
# Copper-neck / power-integrity scanner
# ---------------------------------------------------------------------------

def _segment_fields(segment, index):
    if not isinstance(segment, dict):
        raise ValueError(f"segments[{index}] must be an object")
    name = str(segment.get("name") or segment.get("id") or f"segment_{index}")
    current = segment.get("current_a", segment.get("current", segment.get("amps")))
    width = segment.get("width_mm", segment.get("width"))
    if current is None or width is None:
        raise ValueError(f"segment {name!r} needs current_a and width_mm")
    layer = str(segment.get("layer") or "F.Cu")
    return {
        "name": name,
        "net": str(segment.get("net") or ""),
        "layer": layer,
        "current_a": _finite_positive(f"{name}.current_a", current),
        "width_mm": _finite_positive(f"{name}.width_mm", width),
        "length_mm": float(segment.get("length_mm", 50.0)),
        "copper_oz": _copper_oz(segment.get("copper_oz", 1)),
    }


def audit_pcb_power_integrity(segments=None, spec=None, budget=None,
                              max_temp_rise_c=20.0,
                              max_current_density_a_per_mm2=80.0,
                              max_current_per_mm_width_a_per_mm=10.0):
    """Audit power segments for copper bottlenecks (dT, density, A/mm).

    With no ``segments`` argument, the properly-sized default/humanoid
    bus design (:func:`design_power_segments`) is audited, so a bare
    call is the regression gate for the shipped controller.
    """
    if segments is None:
        if budget is None and spec is not None:
            budget = estimate_robot_current_budget(spec)
        segments = design_power_segments(budget)
    if not isinstance(segments, (list, tuple)) or not segments:
        raise ValueError("segments must be a non-empty list (or None for the designed bus)")

    checks = []
    bottlenecks = []
    for idx, segment in enumerate(segments):
        fields = _segment_fields(segment, idx)
        try:
            kind, _k = _layer_kind(fields["layer"])
        except ValueError:
            kind = _layer_kind(segment.get("layer_type", "external"))[0]
        metrics = trace_metrics(fields["current_a"], fields["width_mm"],
                                fields["length_mm"], fields["copper_oz"], kind)
        reasons = []
        if metrics["delta_t_c"] > max_temp_rise_c:
            reasons.append(f"temperature rise {metrics['delta_t_c']:.1f} C > {max_temp_rise_c:.1f} C limit")
        if metrics["current_density_a_per_mm2"] > max_current_density_a_per_mm2:
            reasons.append(
                f"current density {metrics['current_density_a_per_mm2']:.1f} A/mm2 "
                f"> {max_current_density_a_per_mm2:.1f} A/mm2 safe limit")
        if metrics["current_per_mm_width_a_per_mm"] > max_current_per_mm_width_a_per_mm:
            reasons.append(
                f"{metrics['current_per_mm_width_a_per_mm']:.1f} A/mm of copper width "
                f"> {max_current_per_mm_width_a_per_mm:.1f} A/mm safe limit")
        passed = not reasons
        if not passed:
            bottlenecks.append(fields["name"])
        checks.append({
            "name": fields["name"], "net": fields["net"], "layer": fields["layer"],
            "layer_type": kind, "copper_oz": fields["copper_oz"],
            "current_a": fields["current_a"], "width_mm": fields["width_mm"],
            "length_mm": fields["length_mm"],
            "area_mm2": metrics["area_mm2"],
            "delta_t_c": metrics["delta_t_c"],
            "current_density_a_per_mm2": metrics["current_density_a_per_mm2"],
            "current_per_mm_width_a_per_mm": metrics["current_per_mm_width_a_per_mm"],
            "resistance_mohm_per_mm_20c": metrics["resistance_mohm_per_mm_20c"],
            "voltage_drop_v": metrics["voltage_drop_v"],
            "capacity_at_10c_a": metrics["capacity_at_10c_a"],
            "passed": passed, "reasons": reasons,
        })
    return {
        "passed": not bottlenecks,
        "segment_count": len(checks),
        "thresholds": {
            "max_temp_rise_c": float(max_temp_rise_c),
            "max_current_density_a_per_mm2": float(max_current_density_a_per_mm2),
            "max_current_per_mm_width_a_per_mm": float(max_current_per_mm_width_a_per_mm),
        },
        "bottlenecks": bottlenecks,
        "checks": checks,
    }


# ---------------------------------------------------------------------------
# Cross-domain robot <-> PCB fit + power audit
# ---------------------------------------------------------------------------

def audit_robot_pcb_fit_and_power(spec, board_width_mm=DEFAULT_BOARD_WIDTH_MM,
                                  board_height_mm=DEFAULT_BOARD_HEIGHT_MM,
                                  mounting_clearance_mm=5.0,
                                  component_height_mm=10.0,
                                  min_margin=1.25, target_delta_t_c=10.0):
    """Check the controller board against the robot spec, end to end.

    Board outline must fit the spec's ``chest_pcb`` part (its X/Z size
    is the board plane in the Day-1 frame: X lateral, Z vertical, Y is
    stack thickness for components) with at least
    ``mounting_clearance_mm`` per edge, and every designed power
    segment must carry the robot's derived current budget with
    >= ``min_margin`` capacity at the design temperature rise.
    """
    spec = _load_spec(spec)
    if spec is None:
        raise ValueError("audit_robot_pcb_fit_and_power requires a robot spec")
    parts = spec["parts"]
    pcb_parts = [p for p in parts if "pcb" in str(p.get("name", "")).lower()]
    if not pcb_parts:
        board_fit = {
            "passed": False, "pcb_part": None,
            "warnings": ["no chest_pcb part found in robot spec"],
        }
        envelope = None
    else:
        pcb = max(pcb_parts, key=lambda p: float(p["size_mm"][0]) * float(p["size_mm"][2]))
        envelope_x = float(pcb["size_mm"][0])
        envelope_z = float(pcb["size_mm"][2])
        envelope_y = float(pcb["size_mm"][1])
        margin_x_each = (envelope_x - float(board_width_mm)) / 2.0
        margin_z_each = (envelope_z - float(board_height_mm)) / 2.0
        stack_ok = float(component_height_mm) <= envelope_y
        fit_ok = (margin_x_each >= float(mounting_clearance_mm)
                  and margin_z_each >= float(mounting_clearance_mm) and stack_ok)
        board_fit = {
            "passed": bool(fit_ok),
            "pcb_part": str(pcb.get("name")),
            "envelope_mm": {"x": envelope_x, "y_stack": envelope_y, "z": envelope_z},
            "board_mm": {"width": float(board_width_mm), "height": float(board_height_mm)},
            "margin_each_edge_mm": {"x": margin_x_each, "z": margin_z_each},
            "required_mounting_clearance_mm": float(mounting_clearance_mm),
            "component_height_mm": float(component_height_mm),
            "stack_fits": bool(stack_ok),
            "warnings": [] if fit_ok else ["board outline + mounting clearance exceeds the chest_pcb envelope"],
        }
        envelope = pcb

    budget = estimate_robot_current_budget(spec)
    segments = design_power_segments(budget, margin=float(min_margin),
                                     target_delta_t_c=float(target_delta_t_c),
                                     board_width_mm=float(board_width_mm))
    scan = audit_pcb_power_integrity(segments)
    margin_checks = []
    for seg in segments:
        capacity = max_current_a(seg["width_mm"], float(target_delta_t_c),
                                 seg["copper_oz"], seg["layer_type"])
        ratio = capacity / seg["current_a"] if seg["current_a"] > 0 else math.inf
        margin_checks.append({
            "segment": seg["name"], "net": seg["net"],
            "operating_current_a": seg["current_a"],
            "capacity_at_design_rise_a": capacity,
            "margin_ratio": ratio,
            "required_margin": float(min_margin),
            "passed": ratio >= float(min_margin) - 1e-9,
        })
    margins_ok = all(m["passed"] for m in margin_checks)
    return {
        "passed": bool(board_fit["passed"] and scan["passed"] and margins_ok),
        "spec_name": str(spec.get("name", "")),
        "board_fit": board_fit,
        "current_budget": budget,
        "power_integrity": scan,
        "margin_checks": margin_checks,
        "required_margin": float(min_margin),
        "envelope_part": str(envelope.get("name")) if envelope else None,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="ForgeBot-OS IPC-2221 copper audit: robot current budget -> bus sizing -> bottleneck scan.")
    parser.add_argument("input", nargs="?", default=None,
                        help="Optional robot spec JSON (omit for the default humanoid-class budget).")
    parser.add_argument("--board-width", type=float, default=DEFAULT_BOARD_WIDTH_MM)
    parser.add_argument("--board-height", type=float, default=DEFAULT_BOARD_HEIGHT_MM)
    args = parser.parse_args(argv)
    if args.input:
        report = audit_robot_pcb_fit_and_power(args.input, args.board_width, args.board_height)
        budget = report["current_budget"]
        print(f"robot={report['spec_name']} passed={report['passed']}")
        print(f"board_fit={report['board_fit']['passed']} pcb_part={report['board_fit'].get('pcb_part')}")
    else:
        budget = estimate_robot_current_budget(None)
        report = audit_pcb_power_integrity(budget=budget)
        print(f"default budget passed={report['passed']}")
    currents = budget["rail_currents_a"]
    print("currents_a=" + json.dumps({k: round(v, 3) for k, v in currents.items()}, sort_keys=True))
    scan = report.get("power_integrity", report)
    print(f"segments={scan['segment_count']} bottlenecks={scan['bottlenecks']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
