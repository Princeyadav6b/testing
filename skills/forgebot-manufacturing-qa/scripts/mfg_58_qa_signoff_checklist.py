"""Stage 5.8: Printable Smoke-Test & QA Sign-Off Checklist Exporter."""

def write_qa_checklist_md(robot_name, smoke_steps, out_md):
    lines = [
        f"# {robot_name} - Manufacturing Bring-Up & Smoke-Test Checklist",
        "",
        "Complete every item in order before connecting the full battery pack.",
        "",
        "## Pre-Power & Bring-Up Sign-Off",
    ]
    for s in smoke_steps:
        lines.append(f"- [ ] **{s['step']}** | Method: {s['method']} | Pass: `{s['pass_criteria']}` | Measured: `________`")
    lines += [
        "",
        "## Final QA Approval",
        "- [ ] All fasteners torqued & threadlocked",
        "- [ ] E-Stop ISR verified (< 10 ms cutoff)",
        "- [ ] 300 ms host watchdog verified",
        "- [ ] Signed off by: `____________________`  Date: `____-__-__`",
    ]
    with open(out_md, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return out_md
