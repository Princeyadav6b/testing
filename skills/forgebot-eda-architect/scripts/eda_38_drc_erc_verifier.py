#!/usr/bin/env python3
"""Stage 3.8: Automated DRC, ERC & S-Expression Audit Gate."""

def verify_zero_shorts(segs):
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
    shorts = verify_zero_shorts(segs)
    balanced = pcb_text.count("(") == pcb_text.count(")")
    return {"shorts": shorts, "balanced_sexpr": balanced, "passed": (shorts == 0 and balanced)}
