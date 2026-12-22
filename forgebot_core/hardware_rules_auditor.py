"""Day 7 — Hardware rules auditor: 100 rules, machine-checked subset.

Parses ``references/hardware_rules_100.md`` (asserting exactly 100
unique rule IDs: 25 MECH + 30 EDA + 25 PHYS + 20 SIM) and maps the
automated Day 1-6 pipeline evidence onto specific rule IDs via
:func:`audit_hardware_rules`.

    from forgebot_core.hardware_rules_auditor import audit_hardware_rules
    result = audit_hardware_rules(master_report, spec)
    # result["rules_total"] == 100
    # result["automated_passed"] + result["automated_failed"]
    #     + result["advisory_manual_review"] == 100
    # result["passed"] is True iff no automated rule failed

Rules not covered by an automated Day 1-6 check are advisory: they
still need human design review, which is exactly what the count in
``advisory_manual_review`` reports.  Injected failures (DRC > 0,
torque SF < 1.25, parity < 1.0, ...) flip the mapped rule IDs to
FAIL with the offending evidence attached.
"""

import argparse
import json
import re
from pathlib import Path

EXPECTED_COUNTS = {"MECH": 25, "EDA": 30, "PHYS": 25, "SIM": 20}
RULE_HEADING_RE = re.compile(
    r"^###\s+((MECH|EDA|PHYS|SIM)-(\d{3}))\b[ \u2014\-:]*\s*(.*?)\s*$",
    flags=re.MULTILINE,
)
BROWNOUT_THRESHOLD_V = 42.0
MIN_TORQUE_SF = 1.25
MIN_WALL_MM = 2.0


def _repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def default_rules_path() -> Path:
    return _repo_root() / "references" / "hardware_rules_100.md"


def parse_hardware_rules(rules_path=None) -> list:
    """Parse the rules file; return [{id, section, number, title}].

    Raises ValueError unless the file contains exactly the expected
    100 unique rule IDs (25 MECH / 30 EDA / 25 PHYS / 20 SIM).
    """
    path = Path(rules_path) if rules_path is not None else default_rules_path()
    text = path.read_text(encoding="utf-8")
    rules = []
    seen = set()
    for match in RULE_HEADING_RE.finditer(text):
        rule_id, section, number, title = match.groups()
        if rule_id in seen:
            raise ValueError(f"duplicate rule ID in {path}: {rule_id}")
        seen.add(rule_id)
        rules.append({
            "id": rule_id,
            "section": section,
            "number": int(number),
            "title": title.strip(),
        })
    counts = {prefix: 0 for prefix in EXPECTED_COUNTS}
    for rule in rules:
        counts[rule["section"]] += 1
    if counts != EXPECTED_COUNTS or len(rules) != 100:
        raise ValueError(
            f"expected exactly 100 rules {EXPECTED_COUNTS}, "
            f"found {len(rules)} {counts} in {path}")
    return rules


def _load_json_source(source):
    if source is None:
        return None
    if isinstance(source, (str, Path)):
        return json.loads(Path(source).read_text(encoding="utf-8"))
    return source


def _stage(report, name):
    stages = (report or {}).get("stages") or {}
    return stages.get(name) or {}


def _worst_torque_sf(report):
    """Minimum gated SF evidence across top-level and Day-4 stage."""
    values = []
    top = (report or {}).get("worst_torque_safety_factor")
    if isinstance(top, (int, float)):
        values.append(float(top))
    stage_value = _stage(report, "day4_physics").get(
        "worst_torque_safety_factor")
    if isinstance(stage_value, (int, float)):
        values.append(float(stage_value))
    return min(values) if values else None


def _drc_violations(report):
    values = []
    top = (report or {}).get("drc_violations")
    if isinstance(top, (int, float)):
        values.append(int(top))
    stage_value = _stage(report, "day3_eda").get("drc_violations")
    if isinstance(stage_value, (int, float)):
        values.append(int(stage_value))
    return max(values) if values else None


def _min_task_wall_mm(spec):
    if not spec:
        return None
    mins = []
    for part in spec.get("parts", []):
        size = part.get("size_mm") or []
        if len(size) == 3:
            mins.append(min(float(v) for v in size))
    return min(mins) if mins else None


def audit_hardware_rules(master_report, spec=None, rules_path=None) -> dict:
    """Map pipeline evidence onto hardware rule IDs.

    ``master_report`` and ``spec`` may each be a dict or a path to a
    JSON file.  Returns the compliance summary dict described in the
    module docstring; never raises on bad evidence — bad evidence
    becomes a FAIL with the offending value quoted.
    """
    report = _load_json_source(master_report) or {}
    spec_data = _load_json_source(spec)
    rules = parse_hardware_rules(rules_path)
    known_ids = {r["id"] for r in rules}

    day1 = _stage(report, "day1_anatomy")
    day2 = _stage(report, "day2_mechanical")
    day3 = _stage(report, "day3_eda")
    day4 = _stage(report, "day4_physics")
    day5 = _stage(report, "day5_sim_twin")

    torque_sf = _worst_torque_sf(report)
    drc_violations = _drc_violations(report)
    parity = report.get("parity_score")
    if not isinstance(parity, (int, float)):
        parity = day5.get("parity_score")
    min_wall = _min_task_wall_mm(spec_data)

    # (rule_id, passed_or_None_if_unverifiable, evidence_string)
    checks = [
        ("MECH-002",
         day2.get("connected_components") == 1
         and not day2.get("floating_parts")
         and bool(day2.get("passed")),
         "Day2 connectivity: components="
         f"{day2.get('connected_components')}, floating="
         f"{day2.get('floating_parts')}, passed={day2.get('passed')}"),
        ("MECH-005",
         (min_wall >= MIN_WALL_MM) if min_wall is not None
         else bool(day2.get("passed")),
         f"min part dimension={min_wall} mm (spec), Day2 passed="
         f"{day2.get('passed')}"),
        ("MECH-009",
         day2.get("severe_interference_count") == 0
         and bool(day2.get("passed")),
         "Day2 severe_interference_count="
         f"{day2.get('severe_interference_count')}"),
        ("EDA-002",
         bool(day3.get("drc_passed"))
         and (drc_violations or 0) == 0,
         "Day3 DRC (ground-return proxy): drc_passed="
         f"{day3.get('drc_passed')}, violations={drc_violations}"),
        ("EDA-003",
         (drc_violations == 0) and bool(day3.get("drc_passed")),
         f"Day3 DRC violations={drc_violations} (IPC-2221 copper/DRC gate)"),
        ("EDA-018",
         bool(day3.get("drc_passed")) and (drc_violations or 0) == 0,
         "Day3 geometric DRC incl. shorts/clearance (mounting keep-out proxy): "
         f"violations={drc_violations}"),
        ("EDA-025",
         bool(day3.get("fit_passed")) and bool(day3.get("passed")),
         "Day3 board fit + artifacts (test-point/envelope proxy): fit_passed="
         f"{day3.get('fit_passed')}"),
        ("PHYS-001",
         torque_sf is not None and torque_sf >= MIN_TORQUE_SF,
         f"worst gated torque SF={torque_sf} (required >= {MIN_TORQUE_SF})"),
        ("PHYS-002",
         day4.get("worst_motor_temp_ss_c") is not None
         and float(day4.get("worst_motor_temp_ss_c")) <= 105.0
         and bool(day4.get("passed")),
         "Day4 worst motor steady-state temp="
         f"{day4.get('worst_motor_temp_ss_c')} C (limit 105 C)"),
        ("PHYS-004",
         day4.get("battery_peak_sag_v") is not None
         and float(day4.get("battery_peak_sag_v")) >= BROWNOUT_THRESHOLD_V,
         "Day4 peak sag voltage="
         f"{day4.get('battery_peak_sag_v')} V (brownout threshold "
         f"{BROWNOUT_THRESHOLD_V} V)"),
        ("PHYS-005",
         (day4.get("battery_runtime_h") or 0) > 0 and bool(day4.get("passed")),
         "Day4 battery runtime_h="
         f"{day4.get('battery_runtime_h')}"),
        ("PHYS-006",
         bool(day4.get("fea_passed")),
         f"Day4 FEA passed={day4.get('fea_passed')} (deflection <= L/180 gate)"),
        ("PHYS-007",
         bool(day4.get("fea_passed")),
         f"Day4 FEA passed={day4.get('fea_passed')} (yield SF>=2 + buckling)"),
        ("PHYS-008",
         bool(day4.get("zmp_passed")),
         f"Day4 ZMP passed={day4.get('zmp_passed')}"),
        ("PHYS-009",
         bool(day4.get("zmp_passed")) and bool(day4.get("passed")),
         "Day4 ZMP/CoM gate (tipping proxy): zmp_passed="
         f"{day4.get('zmp_passed')}"),
        ("SIM-001",
         bool(day5.get("passed")),
         "Day5 generation enforces positive diaginertia floor; day5 passed="
         f"{day5.get('passed')}"),
        ("SIM-002",
         parity == 1.0 and bool(day5.get("joint_parity_passed")),
         f"parity_score={parity}, joint_parity_passed="
         f"{day5.get('joint_parity_passed')}"),
        ("SIM-007",
         bool(day5.get("pin_parity_passed")),
         "Day5 pin_parity_passed="
         f"{day5.get('pin_parity_passed')} (PCB<->firmware 1-to-1 sync)"),
        ("SIM-008",
         bool(day5.get("safety_guards_passed")),
         "Day5 safety_guards_passed="
         f"{day5.get('safety_guards_passed')} (E-Stop ISR + watchdog tokens)"),
        ("SIM-019",
         bool(day5.get("passed")) and bool(day1.get("passed")),
         "Day1+Day5 gates passed (artifact version/parity proxy): "
         f"day1={day1.get('passed')}, day5={day5.get('passed')}"),
    ]

    automated = []
    for rule_id, passed, evidence in checks:
        assert rule_id in known_ids, f"check maps to unknown rule {rule_id}"
        automated.append({
            "id": rule_id,
            "status": "PASS" if passed else "FAIL",
            "passed": bool(passed),
            "evidence": evidence,
        })

    passed_ids = [c["id"] for c in automated if c["passed"]]
    failed_ids = [c["id"] for c in automated if not c["passed"]]
    automated_ids = {c["id"] for c in automated}
    advisory_ids = [r["id"] for r in rules if r["id"] not in automated_ids]

    by_section = {}
    for prefix, total in EXPECTED_COUNTS.items():
        by_section[prefix] = {
            "rules_total": total,
            "automated_passed": sum(
                1 for i in passed_ids if i.startswith(prefix)),
            "automated_failed": sum(
                1 for i in failed_ids if i.startswith(prefix)),
            "advisory_manual_review": sum(
                1 for i in advisory_ids if i.startswith(prefix)),
        }

    return {
        "spec_name": report.get("spec_name", ""),
        "archetype": report.get("archetype", ""),
        "rules_total": len(rules),
        "automated_passed": len(passed_ids),
        "automated_failed": len(failed_ids),
        "advisory_manual_review": len(advisory_ids),
        "passed_rule_ids": passed_ids,
        "failed_rule_ids": failed_ids,
        "advisory_rule_ids": advisory_ids,
        "automated_checks": automated,
        "by_section": by_section,
        "compliance_summary": {
            "passed": len(failed_ids) == 0,
            "automated_coverage": len(automated),
            "automated_coverage_pct": round(100.0 * len(automated) / len(rules), 1),
            "summary": (
                f"{len(passed_ids)} automated rules passed, "
                f"{len(failed_ids)} failed, "
                f"{len(advisory_ids)} rules require manual review "
                f"out of {len(rules)} total."),
        },
        "passed": len(failed_ids) == 0,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="hardware_rules_auditor",
        description="Map a master verification report onto the "
                    "100 hardware rules.")
    parser.add_argument("master_report",
                        help="master_verification_report.json (or any "
                             "pipeline report dict JSON file)")
    parser.add_argument("spec", nargs="?", default=None,
                        help="optional robot_spec.json for spec-level checks")
    args = parser.parse_args(argv)
    result = audit_hardware_rules(args.master_report, args.spec)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
