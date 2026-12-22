"""Day 8 tests: multi-vendor BOM sourcing engine + master dashboard.

Expectations are recomputed independently: fastener quantities are
re-audited with the Day 2 engine, subtotal/grand-total sums are
re-added from the emitted lines, USD<->INR conversion is checked
against the FX rate, and dashboard HTML is re-read from disk.
"""

import csv
import html as _html
import io
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from forgebot_core.bom_sourcing_engine import (
    CATEGORIES,
    MODES,
    bom_to_csv,
    build_master_bom,
    main as bom_main,
    write_day8_pack,
)
from forgebot_core.dashboard_generator import (
    generate_dashboard,
    main as dashboard_main,
    render_dashboard,
)
from forgebot_core.hardware_rules_auditor import audit_hardware_rules
from forgebot_core.parametric_cad_engine import audit_mechanical_assembly
from forgebot_core.pipeline_runner import run_closed_loop_pipeline

ROOT = Path(__file__).resolve().parent.parent
ROBOTS = ["humanoid_h2_1830", "rover_x9_amr", "cobot_6x_pro",
          "quadruped_q4_dog"]


def _load_spec(robot):
    return json.loads((ROOT / "examples" / robot / "robot_spec.json")
                      .read_text(encoding="utf-8"))


def _close(a, b):
    return abs(a - b) <= 0.02


# ----------------------------------------------------------------------
# BOM sourcing engine
# ----------------------------------------------------------------------

@pytest.mark.parametrize("mode", MODES)
def test_bom_three_modes_positive_totals(mode):
    bom = build_master_bom(_load_spec("humanoid_h2_1830"), mode=mode)
    assert bom["build_mode"] == mode
    assert bom["grand_total_usd"] > 0
    assert bom["grand_total_inr"] > 0
    assert len(bom["lines"]) > 10
    assert list(bom["categories"]) == CATEGORIES
    assert all(e["quantity"] > 0 for e in bom["lines"])
    assert all(e["unit_price_usd"] > 0 for e in bom["lines"])
    assert all(e["line_total_usd"] > 0 for e in bom["lines"])


def test_bom_subtotal_and_grand_sums_exact():
    bom = build_master_bom(_load_spec("humanoid_h2_1830"),
                           mode="custom_scratch")
    for currency in ("usd", "inr"):
        line_total = sum(e[f"line_total_{currency}"] for e in bom["lines"])
        cat_total = sum(bom[f"subtotals_{currency}"].values())
        assert _close(line_total, bom[f"grand_total_{currency}"])
        assert _close(cat_total, bom[f"grand_total_{currency}"])
        for category in CATEGORIES:
            member_sum = sum(e[f"line_total_{currency}"] for e in bom["lines"]
                             if e["category"] == category)
            assert _close(member_sum,
                          bom["categories"][category][f"subtotal_{currency}"])


def test_bom_usd_inr_conversion_matches_fx():
    spec = _load_spec("rover_x9_amr")
    for fx in (84.0, 90.0):
        bom = build_master_bom(spec, mode="cots_assemble", fx_inr=fx)
        assert bom["grand_total_inr"] == pytest.approx(
            bom["grand_total_usd"] * fx, abs=0.1)
        for entry in bom["lines"]:
            assert entry["unit_price_inr"] == pytest.approx(
                entry["unit_price_usd"] * fx, abs=0.01)


def test_bom_primary_currency_selects_vendor_region():
    spec = _load_spec("humanoid_h2_1830")
    usd = build_master_bom(spec, currency="USD")
    inr = build_master_bom(spec, currency="INR")
    lcsc_line_usd = next(e for e in usd["lines"] if e["lcsc"])
    lcsc_line_inr = next(e for e in inr["lines"] if e["lcsc"])
    assert lcsc_line_usd["vendor"] == "LCSC"
    assert "LCSC" in lcsc_line_inr["vendor"]
    assert any(e["vendor"] in ("Robu.in", "Evelta") for e in inr["lines"])
    assert any(e["vendor"] in ("DigiKey", "Mouser", "LCSC")
               for e in usd["lines"])


def test_custom_scratch_includes_verified_lcsc_codes():
    bom = build_master_bom(_load_spec("humanoid_h2_1830"),
                           mode="custom_scratch")
    codes = [e["lcsc"] for e in bom["lines"] if e["lcsc"]]
    assert codes
    assert all(re.fullmatch(r"C\d+", c) for c in codes)
    assert "C114409" in codes  # STM32H743VIT6, the Day 3 verified MCU
    csv_text = bom_to_csv(bom)
    assert "C114409" in csv_text


def test_custom_scratch_aggregates_day2_fasteners_and_day3_pcba():
    spec = _load_spec("humanoid_h2_1830")
    bom = build_master_bom(spec, mode="custom_scratch")
    sources = {e["source"] for e in bom["lines"]}
    assert "day2_fastener_bom" in sources
    assert "day3_pcba_bom" in sources
    audit = audit_mechanical_assembly(spec)
    expected_bolts = audit["fastener_bom"]["total_bolts"]
    bom_bolts = sum(e["quantity"] for e in bom["lines"]
                    if e["source"] == "day2_fastener_bom"
                    and "bolts" in e["name"])
    assert bom_bolts == expected_bolts


def test_cots_mode_wiring_guide_and_zero_smd_note(tmp_path):
    spec = _load_spec("humanoid_h2_1830")
    paths, bom = write_day8_pack(spec, tmp_path / "cots", mode="cots_assemble")
    assert bom["wiring_guide_required"] is True
    guide = paths["wiring_guide"].read_text(encoding="utf-8")
    assert "zero SMD soldering" in guide
    assert "| Channel |" in guide
    assert "CAN_H" in guide
    assert "XT60" in guide
    assert any("hip_actuator" in e["source"] for e in bom["lines"])
    assert not any(e["lcsc"] for e in bom["lines"])


def test_custom_pack_has_no_wiring_guide(tmp_path):
    spec = _load_spec("rover_x9_amr")
    paths, bom = write_day8_pack(spec, tmp_path / "custom",
                                 mode="custom_scratch")
    assert bom["wiring_guide_required"] is False
    assert set(paths) == {"csv", "json"}
    assert not (tmp_path / "custom" / "08_COTS_Wiring_Guide.md").exists()


def test_hybrid_shield_has_carrier_board_and_guide(tmp_path):
    spec = _load_spec("quadruped_q4_dog")
    paths, bom = write_day8_pack(spec, tmp_path / "hybrid",
                                 mode="hybrid_shield")
    assert bom["wiring_guide_required"] is True
    assert paths["wiring_guide"].is_file()
    names = " ".join(e["name"] for e in bom["lines"]).lower()
    assert "carrier" in names
    cots = build_master_bom(spec, mode="cots_assemble")
    assert bom["grand_total_usd"] > cots["grand_total_usd"]


@pytest.mark.parametrize("robot", ROBOTS)
def test_bom_all_four_flagship_robots(robot):
    bom = build_master_bom(_load_spec(robot), mode="custom_scratch")
    assert bom["spec_name"] == robot
    assert bom["grand_total_usd"] > 0
    assert bom["grand_total_inr"] > 0
    assert list(bom["categories"]) == CATEGORIES
    spec_total_mass = sum(p["mass_kg"] for p in _load_spec(robot)["parts"])
    assert bom["total_mass_kg"] == pytest.approx(spec_total_mass, abs=0.01)


def test_bom_csv_json_roundtrip(tmp_path):
    spec = _load_spec("cobot_6x_pro")
    paths, bom = write_day8_pack(spec, tmp_path / "pack",
                                 mode="cots_assemble", currency="INR")
    rows = list(csv.DictReader(io.StringIO(
        paths["csv"].read_text(encoding="utf-8"))))
    assert len(rows) == len(bom["lines"])
    assert rows[0]["line_id"] == "BOM-001"
    data = json.loads(paths["json"].read_text(encoding="utf-8"))
    assert data["grand_total_usd"] == bom["grand_total_usd"]
    assert data["currency"] == "INR"
    csv_total = sum(float(r["line_total_usd"]) for r in rows)
    assert _close(csv_total, bom["grand_total_usd"])


def test_bom_invalid_mode_and_currency_rejected():
    spec = _load_spec("humanoid_h2_1830")
    with pytest.raises(ValueError):
        build_master_bom(spec, mode="magic_scratch")
    with pytest.raises(ValueError):
        build_master_bom(spec, currency="EUR")


def test_bom_is_deterministic():
    spec = _load_spec("quadruped_q4_dog")
    first = build_master_bom(spec, mode="hybrid_shield", fx_inr=83.5)
    second = build_master_bom(spec, mode="hybrid_shield", fx_inr=83.5)
    assert json.dumps(first, sort_keys=True) == \
        json.dumps(second, sort_keys=True)


def test_bom_cli_main_writes_pack_and_returns_zero(tmp_path, capsys):
    out = tmp_path / "cli_out"
    rc = bom_main([str(ROOT / "examples/humanoid_h2_1830/robot_spec.json"),
                   "-o", str(out), "--mode", "cots_assemble",
                   "--currency", "INR", "--fx-inr", "84"])
    assert rc == 0
    assert (out / "08_Master_BOM.csv").is_file()
    assert (out / "08_Master_BOM.json").is_file()
    assert (out / "08_COTS_Wiring_Guide.md").is_file()
    out_text = capsys.readouterr().out
    assert "grand_total_usd=" in out_text


# ----------------------------------------------------------------------
# Master dashboard
# ----------------------------------------------------------------------

def _pipeline_dir(robot, tmp_root):
    """Committed pipeline_out if present, else a fresh generated run."""
    existing = ROOT / "examples" / robot / "pipeline_out"
    if (existing / "master_verification_report.json").is_file():
        return existing, None
    out = Path(tmp_root) / f"{robot}_pipeline_out"
    run_closed_loop_pipeline(ROOT / "examples" / robot / "robot_spec.json", out)
    return out, ROOT / "examples" / robot / "robot_spec.json"


@pytest.fixture(scope="module")
def humanoid_dashboard(tmp_path_factory):
    pipe_dir, spec_arg = _pipeline_dir(
        "humanoid_h2_1830", tmp_path_factory.mktemp("dash_humanoid"))
    out = Path(tmp_path_factory.mktemp("dash_out")) / \
        "00_ForgeBot_Master_Dashboard.html"
    path, context = generate_dashboard(pipe_dir, spec_path=spec_arg,
                                       output_path=out)
    return path, context


def test_dashboard_generates_clean_humanoid(humanoid_dashboard):
    path, context = humanoid_dashboard
    html_text = path.read_text(encoding="utf-8")
    assert html_text.startswith("<!DOCTYPE html>")
    assert "http://" not in html_text and "https://" not in html_text
    assert "NaN" not in html_text
    bom = context["bom"]
    assert f"${bom['grand_total_usd']}" in html_text
    assert f"Rs{bom['grand_total_inr']}" in html_text
    for label in ("Mass", "DOF", "Battery runtime", "Worst torque SF",
                  "DRC violations", "Parity score", "100-rule compliance"):
        assert label in html_text


def test_dashboard_all_five_domain_statuses(humanoid_dashboard):
    html_text = humanoid_dashboard[0].read_text(encoding="utf-8")
    for day in ("Day 1", "Day 2", "Day 3", "Day 4", "Day 5"):
        assert day in html_text
    assert html_text.count("PASS") >= 5
    for tab in ("tab-gates", "tab-rules", "tab-bom", "tab-smoke"):
        assert f'id="{tab}"' in html_text


def test_dashboard_bom_toggle_and_category_filter_markup(humanoid_dashboard):
    html_text = humanoid_dashboard[0].read_text(encoding="utf-8")
    assert "setCurrency('USD')" in html_text
    assert "setCurrency('INR')" in html_text
    assert "filterBom(this.value)" in html_text
    categories = {_html.unescape(c) for c in
                  re.findall(r'data-category="([^"]+)"', html_text)}
    assert categories == set(CATEGORIES)


def test_dashboard_smoke_checklist_interactive(humanoid_dashboard):
    html_text = humanoid_dashboard[0].read_text(encoding="utf-8")
    assert html_text.count('class="smoke-check"') >= 10
    assert 'id="smoke-progress"' in html_text
    assert "updateProgress" in html_text
    assert "E-Stop" in html_text
    assert "current-limited bench PSU" in html_text


def test_dashboard_escapes_html_injection():
    report = json.loads((ROOT / "examples/humanoid_h2_1830/pipeline_out"
                         / "master_verification_report.json")
                        .read_text(encoding="utf-8"))
    spec = _load_spec("humanoid_h2_1830")
    evil = "<script>alert('xss')</script>"
    report = dict(report, spec_name=evil)
    spec = dict(spec, name=evil)
    bom = build_master_bom(_load_spec("humanoid_h2_1830"))
    rules = audit_hardware_rules(report, spec)
    html_text = render_dashboard(report, spec, bom, rules)
    assert "<script>alert" not in html_text
    assert "&lt;script&gt;" in html_text


@pytest.mark.parametrize("robot", ROBOTS)
def test_dashboard_all_four_robots(robot, tmp_path):
    pipe_dir, spec_arg = _pipeline_dir(robot, tmp_path)
    out = tmp_path / f"{robot}_dashboard.html"
    path, context = generate_dashboard(pipe_dir, spec_path=spec_arg,
                                       output_path=out)
    html_text = path.read_text(encoding="utf-8")
    assert "http://" not in html_text and "https://" not in html_text
    assert "NaN" not in html_text
    assert context["master_report"]["spec_name"] == robot
    assert context["bom"]["grand_total_usd"] > 0
    assert context["rules_audit"]["rules_total"] == 100
    assert context["rules_audit"]["automated_failed"] == 0


def test_dashboard_default_output_inside_pipeline_dir(tmp_path):
    robot_dir = tmp_path / "humanoid_h2_1830"
    pipe_dir = robot_dir / "pipeline_out"
    pipe_dir.mkdir(parents=True)
    report_src = ROOT / "examples/humanoid_h2_1830/pipeline_out" / \
        "master_verification_report.json"
    (pipe_dir / "master_verification_report.json").write_text(
        report_src.read_text(encoding="utf-8"), encoding="utf-8")
    (robot_dir / "robot_spec.json").write_text(
        (ROOT / "examples/humanoid_h2_1830/robot_spec.json")
        .read_text(encoding="utf-8"), encoding="utf-8")
    path, _ = generate_dashboard(pipe_dir)
    assert path == pipe_dir / "00_ForgeBot_Master_Dashboard.html"
    assert path.is_file()


def test_dashboard_missing_report_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        generate_dashboard(tmp_path / "empty_pipeline")


def test_dashboard_cli_main_returns_zero(tmp_path, capsys):
    pipe_dir, spec_arg = _pipeline_dir("rover_x9_amr", tmp_path)
    out = tmp_path / "rover_dash.html"
    argv = [str(pipe_dir), "-o", str(out)]
    if spec_arg is not None:
        argv += ["--spec", str(spec_arg)]
    assert dashboard_main(argv) == 0
    assert out.is_file()
    assert "dashboard=" in capsys.readouterr().out


def test_dashboard_subprocess_cli_exit_zero(tmp_path):
    pipe_dir, spec_arg = _pipeline_dir("cobot_6x_pro", tmp_path)
    out = tmp_path / "cobot_dash.html"
    cmd = [sys.executable, "-m", "forgebot_core.dashboard_generator",
           str(pipe_dir), "-o", str(out)]
    if spec_arg is not None:
        cmd += ["--spec", str(spec_arg)]
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                          timeout=120)
    assert proc.returncode == 0, proc.stderr
    assert out.is_file()
    assert "NaN" not in out.read_text(encoding="utf-8")
