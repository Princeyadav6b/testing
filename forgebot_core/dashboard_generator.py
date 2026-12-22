"""Day 8 — Master Engineering Cockpit Dashboard generator.

Reads a pipeline output directory (``master_verification_report.json``),
the matching ``robot_spec.json``, the Day 7 hardware-rules audit and
the Day 8 Master BOM, and renders ONE self-contained, zero-CDN,
offline HTML dashboard (``00_ForgeBot_Master_Dashboard.html``):

  * executive KPI strip — mass, DOF, battery runtime, worst torque
    safety factor, DRC violations, parity score, 100-rule compliance,
    BOM totals in USD and INR;
  * tabbed views — Domain Gates (Day 1-5), 100-Rule Audit Breakdown,
    Interactive Master BOM (USD/INR currency toggle + category
    filter), and an Interactive Bench Smoke-Test Bring-Up Checklist
    (clickable checkboxes with a live progress counter).

Zero external URLs, zero ``NaN``, everything HTML-escaped, all CSS
and JS inline.

    python3 -m forgebot_core.dashboard_generator \\
        examples/humanoid_h2_1830/pipeline_out \\
        -o examples/humanoid_h2_1830/pipeline_out/00_ForgeBot_Master_Dashboard.html
"""

import argparse
import html
import json
from pathlib import Path


def _esc(value) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _fmt(value, suffix=""):
    if value is None or value == "":
        return "—"
    return f"{value}{suffix}"


def _status_pill(passed) -> str:
    if passed:
        return '<span class="pill pass">PASS</span>'
    return '<span class="pill fail">FAIL</span>'


def _load_json_source(source):
    if isinstance(source, (str, Path)):
        return json.loads(Path(source).read_text(encoding="utf-8"))
    return source


def _find_spec_path(pipeline_dir, report):
    pipeline_dir = Path(pipeline_dir)
    candidates = [
        pipeline_dir / "robot_spec.json",
        pipeline_dir.parent / "robot_spec.json",
    ]
    spec_name = (report or {}).get("spec_name")
    if spec_name:
        candidates.append(
            pipeline_dir.parent.parent / "examples" / str(spec_name)
            / "robot_spec.json")
        candidates.append(
            Path.cwd() / "examples" / str(spec_name) / "robot_spec.json")
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def _domain_rows(report):
    stages = (report or {}).get("stages") or {}

    def stage(name):
        return stages.get(name) or {}

    d1, d2, d3, d4, d5 = (stage("day1_anatomy"), stage("day2_mechanical"),
                          stage("day3_eda"), stage("day4_physics"),
                          stage("day5_sim_twin"))

    def artifacts(entry):
        items = entry.get("artifacts") or (
            [entry["artifact"]] if entry.get("artifact") else [])
        return ", ".join(str(a) for a in items)

    rows = [
        ("Day 1 — Anatomy", d1.get("passed"),
         f"bytes={_fmt(d1.get('bytes'))}, external URLs="
         f"{_fmt(d1.get('external_urls'))}, missing-value count="
         f"{_fmt(d1.get('nan_count'))}", artifacts(d1)),
        ("Day 2 — Mechanical CAD", d2.get("passed"),
         f"parts={_fmt(d2.get('part_count'))}, components="
         f"{_fmt(d2.get('connected_components'))}, floating="
         f"{_fmt(d2.get('floating_parts'))}, severe interference="
         f"{_fmt(d2.get('severe_interference_count'))}, fasteners="
         f"{_fmt(d2.get('total_fasteners'))}", artifacts(d2)),
        ("Day 3 — EDA / 4-Layer PCB", d3.get("passed"),
         f"DRC violations={_fmt(d3.get('drc_violations'))}, shorts="
         f"{_fmt(d3.get('drc_shorts'))}, angle violations="
         f"{_fmt(d3.get('drc_angle_violations'))}, fit="
         f"{_fmt(d3.get('fit_passed'))}, envelope="
         f"{_fmt(d3.get('pcb_envelope_part'))}", artifacts(d3)),
        ("Day 4 — Physics / Thermal / FEA", d4.get("passed"),
         f"robot type={_fmt(d4.get('robot_type'))}, worst torque SF="
         f"{_fmt(d4.get('worst_torque_safety_factor'))}, runtime="
         f"{_fmt(d4.get('battery_runtime_h'))} h, peak sag="
         f"{_fmt(d4.get('battery_peak_sag_v'))} V, worst motor "
         f"{_fmt(d4.get('worst_motor'))} {_fmt(d4.get('worst_motor_temp_ss_c'))} C, "
         f"FEA={_fmt(d4.get('fea_passed'))}, ZMP={_fmt(d4.get('zmp_passed'))} "
         f"({_fmt(d4.get('zmp_contact_kind'))})", artifacts(d4)),
        ("Day 5 — Sim Twin / Firmware", d5.get("passed"),
         f"joints={_fmt(d5.get('revolute_joints'))}, parity="
         f"{_fmt(d5.get('parity_score'))}, pins="
         f"{_fmt(d5.get('pin_parity_passed'))}, safety="
         f"{_fmt(d5.get('safety_guards_passed'))}", artifacts(d5)),
    ]
    rendered = []
    for name, passed, detail, arts in rows:
        rendered.append(
            f"<tr><td>{_esc(name)}</td>"
            f"<td>{_status_pill(bool(passed))}</td>"
            f"<td>{_esc(detail)}</td>"
            f"<td class=\"mono small\">{_esc(arts)}</td></tr>")
    return "\n".join(rendered)


def _rules_rows(rules_audit):
    by_section = (rules_audit or {}).get("by_section") or {}
    lines = []
    for prefix in ("MECH", "EDA", "PHYS", "SIM"):
        entry = by_section.get(prefix) or {}
        lines.append(
            f"<tr><td>{_esc(prefix)}</td>"
            f"<td>{_esc(entry.get('rules_total', '—'))}</td>"
            f"<td>{_esc(entry.get('automated_passed', '—'))}</td>"
            f"<td>{_esc(entry.get('automated_failed', '—'))}</td>"
            f"<td>{_esc(entry.get('advisory_manual_review', '—'))}</td></tr>")
    checks = []
    for check in (rules_audit or {}).get("automated_checks") or []:
        checks.append(
            f"<tr><td class=\"mono\">{_esc(check.get('id'))}</td>"
            f"<td>{_status_pill(bool(check.get('passed')))}</td>"
            f"<td>{_esc(check.get('evidence'))}</td></tr>")
    return "\n".join(lines), "\n".join(checks)


def _bom_rows(bom):
    rows = []
    for entry in (bom or {}).get("lines") or []:
        rows.append(
            f'<tr data-category="{_esc(entry.get("category"))}">'
            f"<td class=\"mono\">{_esc(entry.get('line_id'))}</td>"
            f"<td>{_esc(entry.get('category'))}</td>"
            f"<td>{_esc(entry.get('name'))}"
            f"<div class=\"small dim\">{_esc(entry.get('description'))}</div></td>"
            f"<td>{_esc(entry.get('quantity'))}</td>"
            f'<td><span class="cur-usd">{_esc(entry.get("vendor_usd"))} <span class="mono small">{_esc(entry.get("sku_usd"))}</span></span><span class="cur-inr">{_esc(entry.get("vendor_inr"))} <span class="mono small">{_esc(entry.get("sku_inr"))}</span></span>' 
            f"<span class=\"mono small\">{_esc(entry.get('vendor_sku'))}</span></td>"
            f'<td><span class="cur-usd">${_esc(entry.get("unit_price_usd"))}</span>'
            f'<span class="cur-inr">Rs{_esc(entry.get("unit_price_inr"))}</span></td>'
            f'<td><span class="cur-usd">${_esc(entry.get("line_total_usd"))}</span>'
            f'<span class="cur-inr">Rs{_esc(entry.get("line_total_inr"))}</span></td>'
            f"</tr>")
    return "\n".join(rows)


def _smoke_steps(spec, report):
    dof = (report or {}).get("dof_count")
    return [
        "Visual inspection: structure, harness routing, strain relief, "
        "no pinched cables at rotating joints",
        "E-Stop proof test: pressing E-Stop cuts actuator power "
        "independently of the controller and planner",
        "First power from a current-limited bench PSU (start 0.2 A "
        "limit), battery disconnected",
        "Rail check unloaded: 48 V / 12 V / 5 V / 3V3 measured at the "
        "distribution point, polarity verified",
        "Raise PSU limit in steps (0.2 A -> 1 A -> full) watching "
        "current telemetry for unexpected draw",
        "Firmware flashed; watchdog heartbeat alive; releasing the "
        "heartbeat forces the safe braked state",
        f"Joint jog test: all {dof if dof is not None else '—'} DOF moved "
        "± small angle inside hard stops, direction verified per joint",
        "CAN-FD bus scan: every actuator/driver node answers at its "
        "configured ID, terminations at both ends only",
        "IMU stationary check: bias/noise sane, axes match silkscreen",
        "Current-limited torque click test: one joint at low current "
        "limit, direction and sign verified",
        "Sim-twin replay smoke: commanded vs measured logs diffed "
        "against MJCF/URDF parity expectations",
        "Thermal soak: 10 min representative duty, motor temperatures "
        "logged against the 105 C firmware cutoff",
        "Fastener witness-mark inspection after first motion: re-torque "
        "anything that moved",
        "Re-run the master pipeline and confirm the verification "
        "report is still all PASS before untethered operation",
    ]


_CSS = """
:root{--bg:#0f141b;--panel:#171e29;--ink:#e8eef7;--dim:#9fb0c3;
--accent:#4cc38a;--warn:#f5a623;--bad:#f2555a;--line:#2a3648}
*{box-sizing:border-box}body{margin:0;font-family:system-ui,-apple-system,
"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--ink)}
header{padding:22px 28px;border-bottom:1px solid var(--line)}
h1{margin:0 0 6px;font-size:24px}header p{margin:0;color:var(--dim)}
.kpis{display:flex;flex-wrap:wrap;gap:10px;padding:16px 28px}
.kpi{background:var(--panel);border:1px solid var(--line);border-radius:10px;
padding:10px 14px;min-width:140px}.kpi .v{font-size:19px;font-weight:700}
.kpi .k{font-size:11px;color:var(--dim);text-transform:uppercase;
letter-spacing:.06em}
nav.tabs{display:flex;gap:8px;padding:0 28px;flex-wrap:wrap}
nav.tabs button{background:var(--panel);color:var(--ink);border:1px solid
var(--line);border-radius:8px 8px 0 0;padding:9px 14px;cursor:pointer}
nav.tabs button.active{border-bottom-color:var(--panel);color:var(--accent)}
main{padding:0 28px 28px}.tabpage{display:none;background:var(--panel);
border:1px solid var(--line);border-radius:0 10px 10px 10px;padding:18px}
.tabpage.active{display:block}
table{border-collapse:collapse;width:100%;margin:10px 0}
th,td{border-bottom:1px solid var(--line);padding:7px 9px;text-align:left;
vertical-align:top;font-size:14px}th{color:var(--dim);font-size:12px;
text-transform:uppercase;letter-spacing:.05em}
.pill{border-radius:999px;padding:2px 9px;font-size:12px;font-weight:700}
.pill.pass{background:#12352a;color:var(--accent)}
.pill.fail{background:#3a1518;color:var(--bad)}
.mono{font-family:ui-monospace,Menlo,Consolas,monospace}.small{font-size:12px}
.dim{color:var(--dim)}.ok{color:var(--accent);font-weight:700}
.controls{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:8px 0}
.controls button,.controls select{background:#0f141b;color:var(--ink);
border:1px solid var(--line);border-radius:8px;padding:7px 12px;cursor:pointer}
body[data-cur="USD"] .cur-inr{display:none}
body[data-cur="INR"] .cur-usd{display:none}
.check{list-style:none;padding:0}.check li{padding:7px 4px;
border-bottom:1px solid var(--line)}
.check label{cursor:pointer}.check input{margin-right:10px;transform:scale(1.25)}
.progress{font-weight:700;color:var(--accent)}
""".strip()

_JS = """
function showTab(id){
  document.querySelectorAll('.tabpage').forEach(function(el){
    el.classList.toggle('active', el.id === 'tab-' + id);});
  document.querySelectorAll('nav.tabs button').forEach(function(el){
    el.classList.toggle('active', el.dataset.tab === id);});
}
function setCurrency(cur){
  document.body.dataset.cur = cur;
  document.querySelectorAll('[data-cur-btn]').forEach(function(el){
    el.classList.toggle('active', el.dataset.curBtn === cur);});
}
function filterBom(cat){
  document.querySelectorAll('#bom-table tbody tr').forEach(function(row){
    row.style.display = (cat === 'ALL' || row.dataset.category === cat)
      ? '' : 'none';});
}
function updateProgress(){
  var boxes = document.querySelectorAll('.smoke-check');
  var done = 0;
  boxes.forEach(function(b){ if (b.checked) done++; });
  document.getElementById('smoke-progress').textContent =
    done + ' / ' + boxes.length + ' checks passed';
}
document.querySelectorAll('.smoke-check').forEach(function(b){
  b.addEventListener('change', updateProgress);});
updateProgress();
""".strip()


def render_dashboard(master_report, spec, bom, rules_audit) -> str:
    report = _load_json_source(master_report) or {}
    spec = _load_json_source(spec) or {}
    bom = bom or {}
    rules_audit = rules_audit or {}
    name = report.get("spec_name") or spec.get("name") or "robot"
    bom_usd = bom.get("grand_total_usd")
    bom_inr = bom.get("grand_total_inr")
    compliance = (
        f"{_fmt(rules_audit.get('automated_passed'))} passed / "
        f"{_fmt(rules_audit.get('automated_failed'))} failed / "
        f"{_fmt(rules_audit.get('advisory_manual_review'))} advisory")
    kpis = [
        ("Mass", _fmt(report.get("total_mass_kg"), " kg")),
        ("DOF", _fmt(report.get("dof_count"))),
        ("Battery runtime", _fmt(report.get("battery_runtime_h"), " h")),
        ("Worst torque SF", _fmt(report.get("worst_torque_safety_factor"))),
        ("DRC violations", _fmt(report.get("drc_violations"))),
        ("Parity score", _fmt(report.get("parity_score"))),
        ("100-rule compliance", compliance),
        ("Master BOM USD", _fmt(None if bom_usd is None else f"${bom_usd}")),
        ("Master BOM INR", _fmt(None if bom_inr is None else f"Rs{bom_inr}")),
    ]
    kpi_html = "".join(
        f'<div class="kpi"><div class="k">{_esc(label)}</div>'
        f'<div class="v">{_esc(value)}</div></div>' for label, value in kpis)
    section_rows, check_rows = _rules_rows(rules_audit)
    categories = list((bom.get("categories") or {}).keys()) or \
        list((bom.get("subtotals_usd") or {}).keys())
    filter_options = '<option value="ALL">All categories</option>' + "".join(
        f'<option value="{_esc(cat)}">{_esc(cat)}</option>' for cat in categories)
    subtotal_rows = "".join(
        f"<tr><td>{_esc(cat)}</td><td>${_esc(entry.get('subtotal_usd'))}</td>"
        f"<td>Rs{_esc(entry.get('subtotal_inr'))}</td>"
        f"<td>{_esc(entry.get('line_count'))}</td></tr>"
        for cat, entry in (bom.get("categories") or {}).items())
    smoke_html = "\n".join(
        f'<li><label><input type="checkbox" class="smoke-check">'
        f"{_esc(step)}</label></li>" for step in _smoke_steps(spec, report))
    master_status = "ALL GATES PASS" if report.get("passed") else "REVIEW GATES"
    return f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8">
<title>ForgeBot Master Dashboard — {_esc(name)}</title>
<style>{_CSS}</style>
</head>
<body data-cur="USD">
<header>
<h1>ForgeBot Master Engineering Cockpit — {_esc(name)}</h1>
<p>Archetype: {_esc(report.get('archetype') or spec.get('archetype'))} ·
Pipeline: <span class="ok">{_esc(master_status)}</span> ·
BOM mode: {_esc(bom.get('build_mode'))} · FX: Rs{_esc(bom.get('fx_inr'))} per USD ·
Offline single-file dashboard (no network resources).</p>
</header>
<section class="kpis">{kpi_html}</section>
<nav class="tabs">
<button data-tab="gates" class="active" onclick="showTab('gates')">Domain Gates (Day 1–5)</button>
<button data-tab="rules" onclick="showTab('rules')">100-Rule Audit</button>
<button data-tab="bom" onclick="showTab('bom')">Master BOM (USD/INR)</button>
<button data-tab="smoke" onclick="showTab('smoke')">Bench Smoke-Test Checklist</button>
</nav>
<main>
<section id="tab-gates" class="tabpage active">
<h2>Domain Gates Summary (Day 1–5)</h2>
<table><thead><tr><th>Domain</th><th>Status</th><th>Evidence</th><th>Artifacts</th></tr></thead>
<tbody>
{_domain_rows(report)}
</tbody></table>
</section>
<section id="tab-rules" class="tabpage">
<h2>100-Rule Audit Breakdown</h2>
<p>{_esc((rules_audit.get('compliance_summary') or {}).get('summary', ''))}</p>
<table><thead><tr><th>Section</th><th>Rules</th><th>Automated passed</th>
<th>Automated failed</th><th>Advisory (manual review)</th></tr></thead>
<tbody>{section_rows}</tbody></table>
<h3>Automated checks</h3>
<table><thead><tr><th>Rule</th><th>Status</th><th>Evidence</th></tr></thead>
<tbody>{check_rows}</tbody></table>
</section>
<section id="tab-bom" class="tabpage">
<h2>Interactive Master BOM — {_esc(bom.get('build_mode'))}</h2>
<div class="controls">
<button data-cur-btn="USD" class="active" onclick="setCurrency('USD')">USD</button>
<button data-cur-btn="INR" onclick="setCurrency('INR')">INR</button>
<select onchange="filterBom(this.value)">{filter_options}</select>
<span><span class="cur-usd">Grand total: <strong>${_esc(bom_usd)}</strong></span>
<span class="cur-inr">Grand total: <strong>Rs{_esc(bom_inr)}</strong></span></span>
</div>
<table><thead><tr><th>Category</th><th>Subtotal USD</th><th>Subtotal INR</th><th>Lines</th></tr></thead>
<tbody>{subtotal_rows}</tbody></table>
<table id="bom-table"><thead><tr><th>Line</th><th>Category</th><th>Item</th>
<th>Qty</th><th>Vendor / SKU</th><th>Unit price</th><th>Line total</th></tr></thead>
<tbody>
{_bom_rows(bom)}
</tbody></table>
</section>
<section id="tab-smoke" class="tabpage">
<h2>Interactive Bench Smoke-Test Bring-Up Checklist</h2>
<p class="progress" id="smoke-progress">0 checks passed</p>
<ul class="check">
{smoke_html}
</ul>
</section>
</main>
<script>{_JS}</script>
</body>
</html>
"""


def generate_dashboard(pipeline_dir, spec_path=None, output_path=None,
                       bom_mode="custom_scratch", currency="USD",
                       fx_inr=84.0):
    """Generate ``00_ForgeBot_Master_Dashboard.html`` for a pipeline run.

    Returns (output_path, context) where context carries the master
    report, spec, BOM and rules audit used for rendering.
    """
    from forgebot_core.bom_sourcing_engine import build_master_bom
    from forgebot_core.hardware_rules_auditor import audit_hardware_rules

    pipeline_path = Path(pipeline_dir)
    if pipeline_path.is_file():
        report_path = pipeline_path
        base_dir = pipeline_path.parent
    else:
        report_path = pipeline_path / "master_verification_report.json"
        base_dir = pipeline_path
    if not report_path.is_file():
        raise FileNotFoundError(
            f"master_verification_report.json not found in {pipeline_path}")
    report = json.loads(report_path.read_text(encoding="utf-8"))

    if spec_path is not None:
        resolved_spec = Path(spec_path)
    else:
        resolved_spec = _find_spec_path(base_dir, report)
    if resolved_spec is None or not Path(resolved_spec).is_file():
        raise FileNotFoundError(
            "robot_spec.json not found near the pipeline output; "
            "pass --spec explicitly")
    spec = json.loads(Path(resolved_spec).read_text(encoding="utf-8"))

    bom = build_master_bom(spec, mode=bom_mode, currency=currency,
                           fx_inr=fx_inr)
    rules_audit = audit_hardware_rules(report, spec)
    html_text = render_dashboard(report, spec, bom, rules_audit)
    out_path = Path(output_path) if output_path else \
        base_dir / "00_ForgeBot_Master_Dashboard.html"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html_text, encoding="utf-8")
    context = {
        "master_report": report,
        "spec": spec,
        "bom": bom,
        "rules_audit": rules_audit,
        "spec_path": str(resolved_spec),
    }
    return out_path, context


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="dashboard_generator",
        description="ForgeBot-OS Day 8 Master Engineering Cockpit "
                    "dashboard generator.")
    parser.add_argument("pipeline_dir",
                        help="pipeline output directory containing "
                             "master_verification_report.json")
    parser.add_argument("-o", "--output", default=None,
                        help="output HTML path (default: "
                             "<pipeline_dir>/00_ForgeBot_Master_Dashboard.html)")
    parser.add_argument("--spec", default=None,
                        help="robot_spec.json path (auto-detected by default)")
    parser.add_argument("--bom-mode", default="custom_scratch",
                        choices=["custom_scratch", "cots_assemble",
                                 "hybrid_shield"])
    parser.add_argument("--currency", default="USD", choices=["USD", "INR"])
    parser.add_argument("--fx-inr", type=float, default=84.0)
    args = parser.parse_args(argv)
    out_path, context = generate_dashboard(
        args.pipeline_dir, spec_path=args.spec, output_path=args.output,
        bom_mode=args.bom_mode, currency=args.currency, fx_inr=args.fx_inr)
    bom = context["bom"]
    print(f"dashboard={out_path}")
    print(f"robot={context['master_report'].get('spec_name')} "
          f"bom_mode={bom['build_mode']} total_usd={bom['grand_total_usd']} "
          f"total_inr={bom['grand_total_inr']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
