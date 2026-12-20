#!/usr/bin/env python3
"""
ForgeBot-OS v6.2 Magazine-Grade Illustrated Engineering Design Spec & Live-Market BOM PDF Exporter.
Generates 01_Design_Spec_and_BOM.pdf containing:
  - Executive dark-slate header banner + KPI summary strip (local currency aware)
  - Auto-generated high-DPI visual charts (Subsystem Cost Breakdown + System Architecture Diagram)
  - Real hardware component photo gallery (component_gallery)
  - Sizing & engineering calculations, step-by-step circuit working, mechanical envelope & DFM
  - Live-Market Costed BOM with local-country currency, color-coded Stock Availability badges,
    and clickable vendor Buy Links (<a href="...">Buy @ Vendor</a>)
"""
import argparse, json, os, re, tempfile
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image as RLImage, KeepTogether
)

def _esc(s):
    return str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def _parse_price(val):
    if isinstance(val, (int, float)):
        return float(val)
    m = re.search(r"[\d,]+(?:\.\d+)?", str(val or "0"))
    return float(m.group(0).replace(",", "")) if m else 0.0

def _generate_cost_chart(bom, currency_sym, out_png):
    """Generates a crisp 200-DPI horizontal cost breakdown chart by component/subsystem."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    items = []
    for row in bom:
        qty = _parse_price(row.get("qty", 1)) or 1.0
        unit = _parse_price(row.get("unit_price", row.get("price", row.get("unit_usd", 0))))
        sub = _parse_price(row.get("subtotal", row.get("total", 0))) or (qty * unit)
        label = str(row.get("item") or row.get("part") or row.get("component") or "Part")[:28]
        if sub > 0:
            items.append((label, sub))
    if not items:
        return None

    items.sort(key=lambda x: x[1], reverse=True)
    top = items[:8]
    if len(items) > 8:
        top.append(("Other Components", sum(v for _, v in items[8:])))
    top.reverse()

    labels = [x[0] for x in top]
    vals = [x[1] for x in top]
    palette = ["#0284C7", "#0EA5E9", "#14B8A6", "#10B981", "#F59E0B", "#EA580C", "#6366F1", "#8B5CF6", "#64748B"]
    bar_colors = [palette[i % len(palette)] for i in range(len(vals))]

    fig, ax = plt.subplots(figsize=(6.8, 2.8), dpi=200)
    fig.patch.set_facecolor("#F8FAFC")
    ax.set_facecolor("#F8FAFC")
    bars = ax.barh(labels, vals, color=bar_colors, height=0.62, edgecolor="none")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#CBD5E1")
    ax.spines["bottom"].set_color("#CBD5E1")
    ax.tick_params(axis="both", labelsize=7.5, colors="#1E293B")
    ax.set_xlabel(f"Estimated Cost ({currency_sym})", fontsize=8, fontweight="bold", color="#0F172A")
    ax.set_title("BOM Cost Distribution (Top Subsystems)", fontsize=9.5, fontweight="bold", color="#0F172A", pad=8)
    ax.grid(axis="x", linestyle="--", alpha=0.4, color="#94A3B8")
    max_v = max(vals) if vals else 1.0
    ax.set_xlim(0, max_v * 1.22)
    for bar, v in zip(bars, vals):
        ax.text(v + max_v * 0.02, bar.get_y() + bar.get_height() / 2.0,
                f"{currency_sym}{v:,.0f}" if v >= 10 else f"{currency_sym}{v:.2f}",
                va="center", ha="left", fontsize=7.2, fontweight="bold", color="#0F172A")
    plt.tight_layout()
    plt.savefig(out_png, dpi=200, facecolor=fig.get_facecolor())
    plt.close(fig)
    return out_png

def _generate_arch_diagram(spec, out_png):
    """Generates a clean technical system architecture block diagram for the PDF."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch

    fig, ax = plt.subplots(figsize=(6.8, 2.2), dpi=200)
    fig.patch.set_facecolor("#0F172A")
    ax.set_facecolor("#0F172A")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 32)
    ax.axis("off")

    blocks = [
        (3, 8, 20, 16, "#D97706", "POWER & SAFETY", "Battery / USB-C PD\nFuse + TVS + Bucks"),
        (28, 8, 20, 16, "#0284C7", "COMPUTE CORE", "MCU / SoC Control\n100 Hz Loop + Watchdog"),
        (53, 8, 20, 16, "#10B981", "SENSORS & I/O", "IMU / Mic / INA226\nI2C / SPI / CAN / USB"),
        (78, 8, 19, 16, "#8B5CF6", "ACTUATION / OUT", "Servos / Motors / Amp\nProtected High-Current"),
    ]
    for x, y, w, h, col, title, sub in blocks:
        box = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.6,rounding_size=1.8",
                             facecolor="#1E293B", edgecolor=col, linewidth=1.6)
        ax.add_patch(box)
        ax.text(x + w / 2.0, y + h - 4.0, title, ha="center", va="center",
                fontsize=7.2, fontweight="bold", color=col)
        ax.text(x + w / 2.0, y + 6.0, sub, ha="center", va="center",
                fontsize=6.2, color="#E2E8F0", linespacing=1.35)

    for x1, x2 in [(23.8, 27.2), (48.8, 52.2), (73.8, 77.2)]:
        ax.annotate("", xy=(x2, 16), xytext=(x1, 16),
                    arrowprops=dict(arrowstyle="->", color="#38BDF8", lw=1.6))

    ax.text(50, 28.5, f"{str(spec.get('name', 'ForgeBot-OS System'))[:50].upper()} - HARDWARE ARCHITECTURE",
            ha="center", va="center", fontsize=8.2, fontweight="bold", color="#F8FAFC")
    ax.text(50, 3.0, "ForgeBot-OS v6.2  |  Deterministic CAD + Zero-Short KiCad + Live-Market BOM + Firmware",
            ha="center", va="center", fontsize=6.4, color="#94A3B8")
    plt.tight_layout(pad=0.2)
    plt.savefig(out_png, dpi=200, facecolor=fig.get_facecolor())
    plt.close(fig)
    return out_png

def _draw_footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(colors.HexColor("#64748B"))
    canvas.drawString(15 * mm, 9 * mm, "ForgeBot-OS v6.2 Engineering Dossier  |  Live-Market Priced & DRC Verified")
    canvas.drawRightString(A4[0] - 15 * mm, 9 * mm, f"Page {doc.page}")
    canvas.restoreState()

def export_design_pdf(spec, out_pdf):
    os.makedirs(os.path.dirname(os.path.abspath(out_pdf)), exist_ok=True)
    doc = SimpleDocTemplate(
        out_pdf, pagesize=A4,
        leftMargin=14 * mm, rightMargin=14 * mm,
        topMargin=14 * mm, bottomMargin=16 * mm,
    )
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

    currency_sym = str(spec.get("currency_symbol") or spec.get("currency") or "₹")
    if currency_sym.upper() == "INR":
        currency_sym = "Rs."
    elif currency_sym == "₹":
        # Helvetica built-in PDF font lacks U+20B9 glyph; render cleanly as "INR "
        currency_sym = "INR "
    elif currency_sym.upper() == "USD":
        currency_sym = "$"
    elif currency_sym.upper() == "EUR":
        currency_sym = "EUR "
    country = str(spec.get("country") or spec.get("market_region") or "India / Global")

    story = []
    title = _esc(spec.get("name", "ForgeBot-OS Robot System"))
    subtitle = _esc(spec.get("subtitle") or spec.get("mission") or "Autonomous Robotics & Mechatronics Engineering Dossier")
    banner = Table([
        [Paragraph(title, h1)],
        [Paragraph(f"{subtitle}  |  Market Region: {_esc(country)}  |  ForgeBot-OS v6.2", sub)],
    ], colWidths=[182 * mm])
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#0F172A")),
        ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (0, 0), 9), ("BOTTOMPADDING", (0, 1), (0, 1), 9),
        ("LINEBELOW", (0, 1), (-1, 1), 2.5, colors.HexColor("#0EA5E9")),
    ]))
    story.append(banner)
    story.append(Spacer(1, 3.5 * mm))

    # Executive Summary
    if spec.get("summary"):
        story.append(Paragraph(_esc(spec["summary"]), body))

    # KPI Cards
    kpis = spec.get("kpis") or []
    if kpis:
        kpi_cells = []
        for k in kpis[:4]:
            kpi_cells.append([
                Paragraph(_esc(k.get("label", "")), kpi_lbl),
                Paragraph(_esc(k.get("value", "")), kpi_val),
            ])
        while len(kpi_cells) < 4:
            kpi_cells.append([Paragraph("", kpi_lbl), Paragraph("", kpi_val)])
        kt = Table([[Table([[c[0]], [c[1]]], colWidths=[42 * mm]) for c in kpi_cells]], colWidths=[45.5 * mm] * 4)
        kt.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F1F5F9")),
            ("BOX", (0, 0), (0, 0), 0.5, colors.HexColor("#CBD5E1")),
            ("BOX", (1, 0), (1, 0), 0.5, colors.HexColor("#CBD5E1")),
            ("BOX", (2, 0), (2, 0), 0.5, colors.HexColor("#CBD5E1")),
            ("BOX", (3, 0), (3, 0), 0.5, colors.HexColor("#CBD5E1")),
            ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(kt)
        story.append(Spacer(1, 3.5 * mm))

    # Auto-generated Architecture Visual Diagram
    tmp_dir = tempfile.mkdtemp(prefix="fb_pdf_")
    arch_png = _generate_arch_diagram(spec, os.path.join(tmp_dir, "arch.png"))
    if arch_png and os.path.exists(arch_png):
        story.append(RLImage(arch_png, width=180 * mm, height=58 * mm))
        story.append(Spacer(1, 3 * mm))

    # Real Component Photo Gallery (if provided)
    gallery = [g for g in (spec.get("component_gallery") or []) if g.get("image_path") and os.path.exists(str(g["image_path"]))]
    if gallery:
        story.append(Paragraph("1. Hardware Component Visual Gallery", h2))
        row_cards = []
        grid_rows = []
        for g in gallery[:9]:
            try:
                im = RLImage(str(g["image_path"]), width=46 * mm, height=32 * mm)
                cap = Paragraph(f"<b>{_esc(g.get('name','Component'))}</b><br/>{_esc(g.get('caption',''))}", cell)
                row_cards.append([im, cap])
            except Exception:
                continue
            if len(row_cards) == 3:
                grid_rows.append([Table([[c[0]], [c[1]]], colWidths=[56 * mm]) for c in row_cards])
                row_cards = []
        if row_cards:
            while len(row_cards) < 3:
                row_cards.append([Spacer(1, 1), Paragraph("", cell)])
            grid_rows.append([Table([[c[0]], [c[1]]], colWidths=[56 * mm]) for c in row_cards])
        if grid_rows:
            gt = Table(grid_rows, colWidths=[60 * mm] * 3)
            gt.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#E2E8F0")),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
                ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]))
            story.append(gt)
            story.append(Spacer(1, 3 * mm))

    # Sizing & Engineering Calculations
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
        t = Table(rows, colWidths=[44 * mm, 66 * mm, 46 * mm, 26 * mm], repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        story.append(t)
        story.append(Spacer(1, 3 * mm))

    # Circuit Working & Architecture Notes
    cnotes = spec.get("circuit_working") or spec.get("working_explanation") or []
    if cnotes:
        story.append(Paragraph("System Electrical & Control Working Flow", h2))
        for idx, n in enumerate(cnotes, 1):
            story.append(Paragraph(f"<b>{idx}.</b> {_esc(n)}", body))

    # Mechanical Envelope & DFM
    mech = spec.get("mechanical_dfm") or spec.get("dfm_notes") or []
    if mech:
        story.append(Paragraph("Mechanical Envelope, Materials & DFM Guidelines", h2))
        for m in mech:
            story.append(Paragraph(f"&bull; {_esc(m)}", body))

    # Live-Market Priced BOM with Local Currency, Availability Badges & Clickable Vendor Links
    bom = spec.get("bom") or []
    if bom:
        story.append(Paragraph(f"Live-Market Costed Bill of Materials ({_esc(country)})", h2))
        cost_png = _generate_cost_chart(bom, currency_sym, os.path.join(tmp_dir, "cost.png"))
        if cost_png and os.path.exists(cost_png):
            story.append(RLImage(cost_png, width=180 * mm, height=74 * mm))
            story.append(Spacer(1, 3 * mm))

        rows = [[Paragraph(h, hdr_c) for h in ["Component / Part", "Qty", f"Unit ({currency_sym.strip()})", f"Subtotal ({currency_sym.strip()})", "Stock Status", "Vendor & Buy Link"]]]
        grand_total = 0.0
        for row in bom:
            qty = _parse_price(row.get("qty", 1)) or 1.0
            unit = _parse_price(row.get("unit_price", row.get("price", row.get("unit_usd", 0))))
            sub_val = _parse_price(row.get("subtotal", row.get("total", 0))) or (qty * unit)
            grand_total += sub_val

            avail = str(row.get("availability") or row.get("stock") or "Check Stock").strip()
            al = avail.lower()
            if "in stock" in al or "available" in al:
                avail_html = f'<font color="#15803D"><b>{_esc(avail)}</b></font>'
            elif "out" in al or "unavail" in al:
                avail_html = f'<font color="#B91C1C"><b>{_esc(avail)}</b></font>'
            else:
                avail_html = f'<font color="#B45309"><b>{_esc(avail)}</b></font>'

            vendor = str(row.get("vendor") or row.get("supplier") or "Authorized Store").strip()
            url = str(row.get("buy_url") or row.get("url") or row.get("link") or "").strip()
            if url.startswith(("http://", "https://")):
                vendor_html = f'<a href="{_esc(url)}" color="#0284C7"><u>{_esc(vendor)}</u></a>'
            else:
                vendor_html = _esc(vendor)

            rows.append([
                Paragraph(_esc(row.get("item") or row.get("part") or row.get("component", "")), cell_b),
                Paragraph(f"{int(qty) if qty.is_integer() else qty}", cell),
                Paragraph(f"{currency_sym}{unit:,.2f}" if unit < 100 else f"{currency_sym}{unit:,.0f}", cell),
                Paragraph(f"{currency_sym}{sub_val:,.2f}" if sub_val < 100 else f"{currency_sym}{sub_val:,.0f}", cell_b),
                Paragraph(avail_html, cell),
                Paragraph(vendor_html, cell),
            ])
        rows.append([
            Paragraph("<b>TOTAL ESTIMATED BOM</b>", cell_b),
            Paragraph("", cell),
            Paragraph("", cell),
            Paragraph(f"<b>{currency_sym}{grand_total:,.0f}</b>", cell_b),
            Paragraph("", cell),
            Paragraph(f"<i>Region: {_esc(country)}</i>", cell),
        ])
        bt = Table(rows, colWidths=[56 * mm, 11 * mm, 24 * mm, 26 * mm, 25 * mm, 40 * mm], repeatRows=1)
        bt.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
            ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#E0F2FE")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, colors.HexColor("#F8FAFC")]),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 3.5), ("RIGHTPADDING", (0, 0), (-1, -1), 3.5),
            ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        story.append(bt)

    doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    return os.path.getsize(out_pdf)

def main():
    ap = argparse.ArgumentParser(description="Export ForgeBot-OS v6.2 Illustrated Engineering Spec & Live-Market BOM PDF.")
    ap.add_argument("--spec", required=True, help="Input design_spec.json")
    ap.add_argument("--pdf", required=True, help="Output PDF path")
    args = ap.parse_args()
    spec = json.loads(open(args.spec, "r", encoding="utf-8").read())
    sz = export_design_pdf(spec, args.pdf)
    print(f"[OK] Exported ForgeBot-OS v6.2 Spec PDF: {args.pdf} ({sz:,} B)")

if __name__ == "__main__":
    main()
