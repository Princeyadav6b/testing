#!/usr/bin/env python3
"""Stage 1.9: Magazine-Grade Illustrated Engineering Dossier PDF Compiler."""
import os, tempfile
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image as RLImage
from spec_11_mission_requirements import analyze_mission
from spec_17_live_market_bom import parse_price, normalize_currency
from spec_18_visual_chart_engine import generate_cost_chart, generate_arch_diagram

def _esc(s):
    return str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def _draw_footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(colors.HexColor("#64748B"))
    canvas.drawString(14 * mm, 9 * mm, "ForgeBot-OS v8.0 Engineering Dossier  |  Live-Market Priced & Verified")
    canvas.drawRightString(A4[0] - 14 * mm, 9 * mm, f"Page {doc.page}")
    canvas.restoreState()

def compile_dossier_pdf(spec, out_pdf):
    os.makedirs(os.path.dirname(os.path.abspath(out_pdf)), exist_ok=True)
    mission = analyze_mission(spec)
    currency_sym = normalize_currency(spec.get("currency_symbol") or spec.get("currency") or "INR")
    country = str(spec.get("country") or spec.get("market_region") or "India (INR)")

    doc = SimpleDocTemplate(out_pdf, pagesize=A4, leftMargin=14*mm, rightMargin=14*mm, topMargin=14*mm, bottomMargin=16*mm)
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("H1", parent=styles["Heading1"], fontSize=16.5, leading=20, textColor=colors.white)
    sub = ParagraphStyle("Sub", parent=styles["Normal"], fontSize=9.0, leading=12, textColor=colors.HexColor("#CBD5E1"))
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], fontSize=11.5, leading=15, textColor=colors.HexColor("#0F172A"), spaceBefore=9, spaceAfter=4)
    body = ParagraphStyle("Body", parent=styles["Normal"], fontSize=8.6, leading=12.2, textColor=colors.HexColor("#1E293B"), spaceAfter=4)
    cell = ParagraphStyle("Cell", parent=styles["Normal"], fontSize=7.6, leading=10.2, textColor=colors.HexColor("#0F172A"))
    cell_b = ParagraphStyle("CellB", parent=cell, fontName="Helvetica-Bold")
    hdr_c = ParagraphStyle("HdrC", parent=cell, fontName="Helvetica-Bold", textColor=colors.white)
    kpi_lbl = ParagraphStyle("KpiL", parent=styles["Normal"], fontSize=7.0, leading=9, textColor=colors.HexColor("#64748B"))
    kpi_val = ParagraphStyle("KpiV", parent=styles["Normal"], fontSize=10.5, leading=13, fontName="Helvetica-Bold", textColor=colors.HexColor("#0F172A"))

    story = []
    title = _esc(spec.get("name", "ForgeBot-OS System"))
    subtitle = _esc(spec.get("subtitle") or spec.get("mission") or "Autonomous Robotics & Mechatronics Engineering Dossier")
    banner = Table([
        [Paragraph(title, h1)],
        [Paragraph(f"{subtitle}  |  Region: {_esc(country)}  |  Target IP: {mission['ip_rating']}  |  ForgeBot-OS v8.0", sub)],
    ], colWidths=[182 * mm])
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#0F172A")),
        ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (0, 0), 9), ("BOTTOMPADDING", (0, 1), (0, 1), 9),
        ("LINEBELOW", (0, 1), (-1, 1), 2.5, colors.HexColor("#0EA5E9")),
    ]))
    story.append(banner)
    story.append(Spacer(1, 3.5 * mm))
    if spec.get("summary"):
        story.append(Paragraph(_esc(spec["summary"]), body))

    kpis = spec.get("kpis") or []
    if kpis:
        kpi_cells = [[Paragraph(_esc(k.get("label", "")), kpi_lbl), Paragraph(_esc(k.get("value", "")), kpi_val)] for k in kpis[:4]]
        while len(kpi_cells) < 4:
            kpi_cells.append([Paragraph("", kpi_lbl), Paragraph("", kpi_val)])
        kt = Table([[Table([[c[0]], [c[1]]], colWidths=[42 * mm]) for c in kpi_cells]], colWidths=[45.5 * mm] * 4)
        kt.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F1F5F9")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(kt)
        story.append(Spacer(1, 3.5 * mm))

    tmp_dir = tempfile.mkdtemp(prefix="fb8_pdf_")
    arch_png = generate_arch_diagram(spec, os.path.join(tmp_dir, "arch.png"))
    if arch_png and os.path.exists(arch_png):
        story.append(RLImage(arch_png, width=180 * mm, height=58 * mm))
        story.append(Spacer(1, 3 * mm))

    calcs = spec.get("calculations") or spec.get("sizing_calculations") or []
    if calcs:
        story.append(Paragraph("Engineering Sizing & Verification Calculations", h2))
        rows = [[Paragraph(h, hdr_c) for h in ["Parameter / Metric", "Formula / Basis", "Result", "Status"]]]
        for c in calcs:
            rows.append([
                Paragraph(_esc(c.get("metric") or c.get("name", "")), cell_b),
                Paragraph(_esc(c.get("formula") or c.get("basis", "")), cell),
                Paragraph(_esc(c.get("result") or c.get("value", "")), cell_b),
                Paragraph(_esc(c.get("status", "PASS")), cell),
            ])
        t = Table(rows, colWidths=[44*mm, 66*mm, 46*mm, 26*mm], repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story.append(t)
        story.append(Spacer(1, 3 * mm))

    for sec_title, key, numbered in [("System Electrical & Control Working Flow", "circuit_working", True), ("Mechanical Envelope, Materials & DFM", "mechanical_dfm", False)]:
        vals = spec.get(key) or []
        if vals:
            story.append(Paragraph(sec_title, h2))
            for idx, v in enumerate(vals, 1):
                prefix = f"<b>{idx}.</b> " if numbered else "&bull; "
                story.append(Paragraph(f"{prefix}{_esc(v)}", body))

    bom = spec.get("bom") or []
    if bom:
        story.append(Paragraph(f"Live-Market Costed Bill of Materials ({_esc(country)})", h2))
        cost_png = generate_cost_chart(bom, currency_sym, os.path.join(tmp_dir, "cost.png"))
        if cost_png and os.path.exists(cost_png):
            story.append(RLImage(cost_png, width=180 * mm, height=74 * mm))
            story.append(Spacer(1, 3 * mm))
        rows = [[Paragraph(h, hdr_c) for h in ["Component / Part", "Qty", f"Unit ({currency_sym.strip()})", f"Subtotal ({currency_sym.strip()})", "Stock Status", "Vendor & Buy Link"]]]
        grand_total = 0.0
        for row in bom:
            qty = parse_price(row.get("qty", 1)) or 1.0
            unit = parse_price(row.get("unit_price", row.get("price", row.get("unit_usd", 0))))
            sub_val = parse_price(row.get("subtotal", row.get("total", 0))) or (qty * unit)
            grand_total += sub_val
            avail = str(row.get("availability") or row.get("stock") or "Check Stock").strip()
            al = avail.lower()
            avail_html = f'<font color="#15803D"><b>{_esc(avail)}</b></font>' if ("in stock" in al or "available" in al) else (f'<font color="#B91C1C"><b>{_esc(avail)}</b></font>' if "out" in al else f'<font color="#B45309"><b>{_esc(avail)}</b></font>')
            vendor = str(row.get("vendor") or row.get("supplier") or "Authorized Store").strip()
            url = str(row.get("buy_url") or row.get("url") or row.get("link") or "").strip()
            vendor_html = f'<a href="{_esc(url)}" color="#0284C7"><u>{_esc(vendor)}</u></a>' if url.startswith(("http://", "https://")) else _esc(vendor)
            rows.append([
                Paragraph(_esc(row.get("item") or row.get("part") or row.get("component", "")), cell_b),
                Paragraph(f"{int(qty) if qty.is_integer() else qty}", cell),
                Paragraph(f"{currency_sym}{unit:,.2f}" if unit < 100 else f"{currency_sym}{unit:,.0f}", cell),
                Paragraph(f"{currency_sym}{sub_val:,.2f}" if sub_val < 100 else f"{currency_sym}{sub_val:,.0f}", cell_b),
                Paragraph(avail_html, cell),
                Paragraph(vendor_html, cell),
            ])
        rows.append([Paragraph("<b>TOTAL ESTIMATED BOM</b>", cell_b), Paragraph("", cell), Paragraph("", cell), Paragraph(f"<b>{currency_sym}{grand_total:,.0f}</b>", cell_b), Paragraph("", cell), Paragraph(f"<i>Region: {_esc(country)}</i>", cell)])
        bt = Table(rows, colWidths=[56*mm, 11*mm, 24*mm, 26*mm, 25*mm, 40*mm], repeatRows=1)
        bt.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
            ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#E0F2FE")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, colors.HexColor("#F8FAFC")]),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story.append(bt)
    doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    return os.path.getsize(out_pdf)
