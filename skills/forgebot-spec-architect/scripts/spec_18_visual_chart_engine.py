#!/usr/bin/env python3
"""Stage 1.8: High-DPI Engineering Visual Chart Engine (Architecture + Cost Distribution)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from spec_17_live_market_bom import parse_price

def generate_cost_chart(bom, currency_sym, out_png):
    items = []
    for row in (bom or []):
        qty = parse_price(row.get("qty", 1)) or 1.0
        unit = parse_price(row.get("unit_price", row.get("price", row.get("unit_usd", 0))))
        sub = parse_price(row.get("subtotal", row.get("total", 0))) or (qty * unit)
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
    labels, vals = [x[0] for x in top], [x[1] for x in top]
    palette = ["#0284C7", "#0EA5E9", "#14B8A6", "#10B981", "#F59E0B", "#EA580C", "#6366F1", "#8B5CF6", "#64748B"]

    fig, ax = plt.subplots(figsize=(6.8, 2.8), dpi=200)
    fig.patch.set_facecolor("#F8FAFC")
    ax.set_facecolor("#F8FAFC")
    bars = ax.barh(labels, vals, color=[palette[i % len(palette)] for i in range(len(vals))], height=0.62)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.tick_params(axis="both", labelsize=7.5, colors="#1E293B")
    ax.set_xlabel(f"Estimated Cost ({currency_sym.strip()})", fontsize=8, fontweight="bold", color="#0F172A")
    ax.set_title("BOM Cost Distribution by Subsystem", fontsize=9.5, fontweight="bold", color="#0F172A", pad=8)
    ax.grid(axis="x", linestyle="--", alpha=0.4, color="#94A3B8")
    max_v = max(vals) if vals else 1.0
    ax.set_xlim(0, max_v * 1.24)
    for bar, v in zip(bars, vals):
        ax.text(v + max_v * 0.02, bar.get_y() + bar.get_height() / 2.0,
                f"{currency_sym}{v:,.0f}" if v >= 10 else f"{currency_sym}{v:.2f}",
                va="center", ha="left", fontsize=7.2, fontweight="bold", color="#0F172A")
    plt.tight_layout()
    plt.savefig(out_png, dpi=200, facecolor=fig.get_facecolor())
    plt.close(fig)
    return out_png

def generate_arch_diagram(spec, out_png):
    fig, ax = plt.subplots(figsize=(6.8, 2.2), dpi=200)
    fig.patch.set_facecolor("#0F172A")
    ax.set_facecolor("#0F172A")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 32)
    ax.axis("off")
    blocks = [
        (3, 8, 20, 16, "#D97706", "POWER & SAFETY", "Battery / USB-C PD\nFuse + TVS + Bucks"),
        (28, 8, 20, 16, "#0284C7", "COMPUTE CORE", "MCU / SoC Control\n100 Hz + Watchdog"),
        (53, 8, 20, 16, "#10B981", "SENSORS & I/O", "IMU / Mic / INA226\nI2C / SPI / CAN / USB"),
        (78, 8, 19, 16, "#8B5CF6", "ACTUATION / OUT", "Servos / Motors / Amp\nProtected High-Current"),
    ]
    for x, y, w, h, col, title, sub in blocks:
        box = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.6,rounding_size=1.8",
                             facecolor="#1E293B", edgecolor=col, linewidth=1.6)
        ax.add_patch(box)
        ax.text(x + w / 2.0, y + h - 4.0, title, ha="center", va="center", fontsize=7.2, fontweight="bold", color=col)
        ax.text(x + w / 2.0, y + 6.0, sub, ha="center", va="center", fontsize=6.2, color="#E2E8F0", linespacing=1.35)
    for x1, x2 in [(23.8, 27.2), (48.8, 52.2), (73.8, 77.2)]:
        ax.annotate("", xy=(x2, 16), xytext=(x1, 16), arrowprops=dict(arrowstyle="->", color="#38BDF8", lw=1.6))
    ax.text(50, 28.5, f"{str(spec.get('name', 'ForgeBot-OS System'))[:50].upper()} - SYSTEM ARCHITECTURE",
            ha="center", va="center", fontsize=8.2, fontweight="bold", color="#F8FAFC")
    ax.text(50, 3.0, "ForgeBot-OS v8.0  |  45-Module Suite  |  CAD + Pro-EDA + Firmware + Manufacturing QA",
            ha="center", va="center", fontsize=6.3, color="#94A3B8")
    plt.tight_layout(pad=0.2)
    plt.savefig(out_png, dpi=200, facecolor=fig.get_facecolor())
    plt.close(fig)
    return out_png
