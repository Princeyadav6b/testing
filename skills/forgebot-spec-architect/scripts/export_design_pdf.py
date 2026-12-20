#!/usr/bin/env python3
"""
ForgeBot-OS v6.0 - Illustrated Multi-Page Engineering Design Spec & BOM PDF Generator.
Supports real component hardware photos (downloaded or local), detailed engineering calculations,
full circuit-working narrative, 1:1 mm dimensional envelope, materials/DFM, and costed BOM.
"""
import argparse, json, os
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image as RLImage, PageBreak

DARK_BG = colors.HexColor("#0F172A")
AMBER = colors.HexColor("#D97706")
SLATE = colors.HexColor("#1E293B")
LIGHT_ROW = colors.HexColor("#F8FAFC")
BORDER = colors.HexColor("#CBD5E1")
ACCENT_BG = colors.HexColor("#FEF3C7")

def safe_load_image(path, max_w_mm=34, max_h_mm=26):
    if not path or not os.path.isfile(path):
        return None
    try:
        from PIL import Image as PILImage
        with PILImage.open(path) as im:
            iw, ih = im.size
        if iw <= 0 or ih <= 0:
            return None
        scale = min((max_w_mm * mm) / iw, (max_h_mm * mm) / ih)
        return RLImage(path, width=iw * scale, height=ih * scale)
    except Exception:
        return None

def export_design_pdf(design_spec, out_pdf):
    os.makedirs(os.path.dirname(os.path.abspath(out_pdf)), exist_ok=True)
    doc = SimpleDocTemplate(
        out_pdf, pagesize=A4,
        leftMargin=15*mm, rightMargin=15*mm, topMargin=15*mm, bottomMargin=15*mm,
        title=f"{design_spec.get('name', 'Robot')} - ForgeBot-OS v6.0 Engineering Dossier"
    )
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("H1", parent=styles["Heading1"], fontSize=18, leading=22, textColor=colors.white, spaceAfter=2)
    sub = ParagraphStyle("Sub", parent=styles["Normal"], fontSize=9.5, leading=13, textColor=colors.HexColor("#E2E8F0"))
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], fontSize=11.5, leading=15, textColor=DARK_BG, spaceBefore=10, spaceAfter=4)
    body = ParagraphStyle("Body", parent=styles["Normal"], fontSize=9, leading=13, textColor=colors.HexColor("#1E293B"), spaceAfter=4)
    cell = ParagraphStyle("Cell", parent=styles["Normal"], fontSize=8.3, leading=11, textColor=colors.HexColor("#0F172A"))
    cell_b = ParagraphStyle("CellB", parent=cell, fontName="Helvetica-Bold")
    hdr_c = ParagraphStyle("HdrC", parent=cell, fontName="Helvetica-Bold", textColor=colors.white)

    story = []
    name = design_spec.get("name", "Custom Robot")
    rclass = design_spec.get("robot_class", "Autonomous Robotics Platform")
    env = design_spec.get("environment", "Indoor / Lab")

    # Hero Banner
    banner = Table(
        [[Paragraph(name, h1)], [Paragraph(f"{rclass}  |  {env}  |  ForgeBot-OS v6.0 Engineering Dossier", sub)]],
        colWidths=[180*mm]
    )
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), DARK_BG),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (0, 0), 10),
        ("BOTTOMPADDING", (0, 1), (0, 1), 10),
        ("LINEBELOW", (0, 1), (-1, 1), 2.8, AMBER),
    ]))
    story.append(banner)
    story.append(Spacer(1, 4*mm))

    # Executive Summary
    if design_spec.get("summary"):
        story.append(Paragraph(str(design_spec["summary"]), body))
        story.append(Spacer(1, 2*mm))

    # KPI Summary Cards
    kpis = design_spec.get("kpis") or []
    if kpis:
        cols = min(4, len(kpis))
        cw = 180*mm / cols
        row_cells = []
        for k in kpis[:cols]:
            txt = f"<b><font size='7.5' color='#64748B'>{str(k.get('label','')).upper()}</font></b><br/>" \
                  f"<b><font size='12' color='#B45309'>{k.get('value','')}</font></b><br/>" \
                  f"<font size='7.5' color='#475569'>{k.get('sub','')}</font>"
            row_cells.append(Paragraph(txt, cell))
        kt = Table([row_cells], colWidths=[cw]*cols)
        kt.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), LIGHT_ROW),
            ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
            ("INNERGRID", (0, 0), (-1, -1), 0.6, BORDER),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(kt)
        story.append(Spacer(1, 3*mm))

    def add_table(title, headers, rows, widths):
        story.append(Paragraph(title, h2))
        data = [[Paragraph(h, hdr_c) for h in headers]]
        for r in rows:
            data.append([Paragraph(str(v), cell_b if i == 0 else cell) for i, v in enumerate(r)])
        t = Table(data, colWidths=widths, repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), SLATE),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_ROW]),
            ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(t)
        story.append(Spacer(1, 2.5*mm))

    # Visual Hardware Component Gallery (Real Component Photos!)
    gallery = design_spec.get("component_gallery") or []
    if gallery:
        story.append(Paragraph("1. Hardware Component Visual Showcase", h2))
        g_rows = []
        for i in range(0, len(gallery), 2):
            pair = gallery[i:i+2]
            row_cards = []
            for item in pair:
                img = safe_load_image(item.get("image_path"), max_w_mm=30, max_h_mm=24)
                info_txt = (
                    f"<b><font size='9' color='#0F172A'>{item.get('name','')}</font></b><br/>"
                    f"<font size='7.8' color='#B45309'><b>{item.get('role','Hardware Component')}</b></font><br/>"
                    f"<font size='7.8' color='#334155'>{item.get('specs','')}</font>"
                )
                if img:
                    inner = Table([[img, Paragraph(info_txt, cell)]], colWidths=[33*mm, 54*mm])
                else:
                    badge = Paragraph(f"<b><font size='7.5' color='#475569'>[{str(item.get('category','PART')).upper()}]</font></b>", cell)
                    inner = Table([[badge, Paragraph(info_txt, cell)]], colWidths=[24*mm, 63*mm])
                inner.setStyle(TableStyle([
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]))
                row_cards.append(inner)
            while len(row_cards) < 2:
                row_cards.append("")
            g_rows.append(row_cards)
        gt = Table(g_rows, colWidths=[90*mm, 90*mm])
        gt.setStyle(TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
            ("BACKGROUND", (0, 0), (-1, -1), LIGHT_ROW),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]))
        story.append(gt)
        story.append(Spacer(1, 3*mm))

    # Engineering Calculations
    calcs = design_spec.get("calculations") or []
    if calcs:
        calc_rows = [[c.get("parameter",""), c.get("formula",""), c.get("result",""), c.get("margin","")] for c in calcs]
        add_table("2. Engineering Calculations (Torque, Power & Stability)", ["Calculation", "Formula / Method", "Result", "Safety Margin"], calc_rows, [40*mm, 66*mm, 38*mm, 36*mm])

    # Circuit Working & System Architecture Explanation
    cw_steps = design_spec.get("circuit_working") or []
    if cw_steps:
        story.append(Paragraph("3. How the Complete Electrical & Actuator System Works", h2))
        for idx, step in enumerate(cw_steps, 1):
            if isinstance(step, dict):
                story.append(Paragraph(f"<b>{idx}. {step.get('stage','Subsystem')}:</b> {step.get('explanation','')}", body))
            else:
                story.append(Paragraph(f"<b>{idx}.</b> {step}", body))
        story.append(Spacer(1, 2*mm))

    # Dimensional Envelope
    env_rows = [[e.get("param",""), e.get("value",""), e.get("notes","")] for e in (design_spec.get("envelope") or [])]
    if env_rows:
        add_table("4. Dimensional Envelope (1:1 mm)", ["Parameter", "Value", "Engineering Notes"], env_rows, [52*mm, 38*mm, 90*mm])

    # Subsystem Packaging Zones
    sub_rows = [[s.get("zone",""), s.get("details","")] for s in (design_spec.get("subsystems") or [])]
    if sub_rows:
        add_table("5. Subsystem Packaging Zones", ["Zone", "Allocation & Clearance Details"], sub_rows, [48*mm, 132*mm])

    # Materials & DFM
    mat_rows = [[m.get("part",""), m.get("material",""), m.get("process",""), m.get("rationale","")] for m in (design_spec.get("materials") or [])]
    if mat_rows:
        add_table("6. Material Selection & DFM Strategy", ["Subsystem / Part", "Material", "Process", "Engineering Rationale"], mat_rows, [38*mm, 36*mm, 32*mm, 74*mm])

    # Costed BOM
    bom = design_spec.get("bom") or []
    if bom:
        total_usd = sum(float(b.get("est_usd", 0) or 0) for b in bom)
        bom_rows = [[b.get("item",""), b.get("category",""), str(b.get("qty",1)), b.get("spec",""), f"${float(b.get('est_usd',0) or 0):,.2f}"] for b in bom]
        bom_rows.append(["TOTAL ESTIMATED BOM COST", "", "", "", f"${total_usd:,.2f}"])
        add_table("7. Complete Bill of Materials (BOM)", ["Component", "Category", "Qty", "Specification", "Est. USD"], bom_rows, [46*mm, 26*mm, 14*mm, 70*mm, 24*mm])

    doc.build(story)
    return os.path.getsize(out_pdf)

def main():
    ap = argparse.ArgumentParser(description="Generate ForgeBot-OS v6.0 Illustrated Design Spec & BOM PDF.")
    ap.add_argument("--design", required=True, help="Input design.json")
    ap.add_argument("--pdf", required=True, help="Output .pdf path")
    args = ap.parse_args()
    spec = json.loads(open(args.design, "r", encoding="utf-8").read())
    sz = export_design_pdf(spec, args.pdf)
    print(f"[OK] Exported ForgeBot Design Dossier PDF: {args.pdf} ({sz:,} bytes)")

if __name__ == "__main__":
    main()
