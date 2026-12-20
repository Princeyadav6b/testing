"""Stage 5.9: Manufacturing, Bring-Up & QA Playbook PDF Compiler."""
import os
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle


def _tbl(data, col_widths):
    t = Table(data, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return t


def compile_manufacturing_pdf(robot_name, fab_rows, pcba_spec, fasteners, sop_steps, smoke_steps, calib_steps, fmea_rows, out_pdf):
    os.makedirs(os.path.dirname(os.path.abspath(out_pdf)), exist_ok=True)
    doc = SimpleDocTemplate(out_pdf, pagesize=A4, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("H1", parent=styles["Heading1"], textColor=colors.HexColor("#0F172A"), fontSize=16, spaceAfter=6)
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], textColor=colors.HexColor("#0284C7"), fontSize=11.5, spaceBefore=10, spaceAfter=4)
    body = ParagraphStyle("B", parent=styles["BodyText"], fontSize=8.8, leading=12)

    story = [
        Paragraph(f"{robot_name} - Manufacturing, Bring-Up & QA Playbook", h1),
        Paragraph("ForgeBot-OS v8.0 Stage 5 (Sub-stages 5.1 to 5.9): 3D-Print/CNC Slicing, PCBA Fab Spec, Fastener Kit, Assembly SOP, Bench PSU Smoke-Test, Calibration & FMEA.", body),
        Spacer(1, 8),
        Paragraph("1. Mechanical Fabrication & 3D-Print / CNC Plan (Stage 5.1)", h2),
    ]
    fab_data = [["Part ID", "Process", "Material", "Infill / Walls", "Est. Mass"]] + [
        [r["part"], r["process"], r["material"], f"{r['infill']} / {r['walls']}", f"{r['est_mass_g']} g"] for r in fab_rows[:18]
    ]
    story.append(_tbl(fab_data, [90, 125, 110, 130, 65]))

    story.append(Paragraph("2. PCBA Fabrication & SMT Assembly Specification (Stage 5.2)", h2))
    pcba_data = [["Parameter", "Production Requirement"]] + [[k.replace("_", " ").title(), str(v)] for k, v in pcba_spec.items()]
    story.append(_tbl(pcba_data, [150, 370]))

    story.append(Paragraph("3. Fastener, Insert & Harness Hardware Kit (Stage 5.3)", h2))
    f_data = [["Hardware Item", "Qty", "Application"]] + [[f["item"], str(f["qty"]), f["use"]] for f in fasteners]
    story.append(_tbl(f_data, [220, 45, 255]))

    story.append(Paragraph("4. Step-by-Step Assembly SOP (Stage 5.4)", h2))
    for s in sop_steps:
        story.append(Paragraph(f"- {s}", body))

    story.append(Paragraph("5. Current-Limited Bench PSU Smoke-Test Protocol (Stage 5.5)", h2))
    sm_data = [["Test Step", "Method", "Pass Criteria"]] + [[s["step"], s["method"], s["pass_criteria"]] for s in smoke_steps]
    story.append(_tbl(sm_data, [130, 175, 215]))

    story.append(Paragraph("6. Sensor & Control Calibration Procedure (Stage 5.6)", h2))
    for c in calib_steps:
        story.append(Paragraph(f"- {c}", body))

    story.append(Paragraph("7. FMEA Safety & Risk Matrix (Stage 5.7)", h2))
    fm_data = [["Failure Mode", "Effect", "S/O/D", "RPN", "Mitigation"]] + [
        [r["mode"], r["effect"], f"{r['sev']}/{r['occ']}/{r['det']}", str(r["rpn"]), r["mitigation"]] for r in fmea_rows
    ]
    story.append(_tbl(fm_data, [110, 110, 45, 35, 220]))

    doc.build(story)
    return os.path.getsize(out_pdf)
