#!/usr/bin/env python3
"""
Stage 3.8 (v10.0.0): Net-Crossing & S-Expression Pre-Check + Optional Native kicad-cli DRC Hook.
Note: The built-in Python verifier checks same-layer cross-net trace intersections and balanced
KiCad S-expressions. For full pad/clearance/courtyard/edge-cut DRC prior to fabrication, use
run_kicad_cli_drc(pcb_path) (requires KiCad 9/10 installed) or run DRC inside KiCad PCB Editor.
"""
import json
import os
import shutil
import subprocess
import tempfile


def verify_zero_shorts(segs):
    """Checks same-layer, different-net copper segment crossings (geometric net-crossing pre-check)."""
    def intersect(s1, s2):
        x1, y1, x2, y2 = s1
        x3, y3, x4, y4 = s2
        if max(x1, x2) < min(x3, x4) - 0.04 or max(x3, x4) < min(x1, x2) - 0.04:
            return False
        if max(y1, y2) < min(y3, y4) - 0.04 or max(y3, y4) < min(y1, y2) - 0.04:
            return False
        def ccw(ax, ay, bx, by, cx, cy):
            return (cy - ay) * (bx - ax) - (by - ay) * (cx - ax)
        d1, d2 = ccw(x1, y1, x2, y2, x3, y3), ccw(x1, y1, x2, y2, x4, y4)
        d3, d4 = ccw(x3, y3, x4, y4, x1, y1), ccw(x3, y3, x4, y4, x2, y2)
        if ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and ((d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0)):
            return True
        if abs(d1) < 1e-6 and abs(d2) < 1e-6 and abs(d3) < 1e-6 and abs(d4) < 1e-6:
            return True
        return False

    shorts = 0
    for i in range(len(segs)):
        for j in range(i + 1, len(segs)):
            if segs[i][5] == segs[j][5] and segs[i][6] != segs[j][6]:
                if intersect(segs[i][:4], segs[j][:4]):
                    shorts += 1
    return shorts


def audit_kicad_output(pcb_text, segs):
    """Built-in geometric net-crossing & S-expression balance pre-check."""
    shorts = verify_zero_shorts(segs)
    balanced = pcb_text.count("(") == pcb_text.count(")")
    return {
        "check_type": "net_crossing_and_sexpr_precheck",
        "shorts": shorts,
        "balanced_sexpr": balanced,
        "passed": (shorts == 0 and balanced),
    }


def run_kicad_cli_drc(pcb_path):
    """Runs native kicad-cli pcb drc when KiCad 9/10 is installed on the host."""
    cli = shutil.which("kicad-cli")
    if not cli:
        return {"available": False, "note": "kicad-cli not found in PATH; open .kicad_pcb in KiCad 9/10 to run full DRC."}
    with tempfile.TemporaryDirectory(prefix="forgebot_drc_") as td:
        rep = os.path.join(td, "drc_report.json")
        proc = subprocess.run(
            [cli, "pcb", "drc", "--format", "json", "--output", rep, pcb_path],
            capture_output=True, text=True, check=False,
        )
        data = json.loads(open(rep, encoding="utf-8").read()) if os.path.isfile(rep) else {}
        return {
            "available": True,
            "returncode": proc.returncode,
            "violation_count": len(data.get("violations", [])),
            "unconnected_count": len(data.get("unconnected_items", [])),
        }
