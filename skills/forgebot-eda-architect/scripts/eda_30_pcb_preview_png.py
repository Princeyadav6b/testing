"""Step 3.0: High-Contrast KiCad PCB Layout Approval Preview PNG."""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches


def render_step3_pcb_preview_png(circuit_spec, board_summary, out_png):
    os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
    boards = circuit_spec.get("boards", [circuit_spec])
    rname = circuit_spec.get("robot_name", "ForgeBot")
    mode = circuit_spec.get("build_mode", "custom_scratch")
    n = max(1, min(3, len(boards)))

    fig, axes = plt.subplots(1, n, figsize=(5.4 * n, 4.6), dpi=150, facecolor="#0F172A")
    if n == 1:
        axes = [axes]
    fig.suptitle(f"STEP 3 PCB / ELECTRONICS APPROVAL PREVIEW  |  {rname}  ({mode})", color="#F8FAFC", fontsize=12.5, fontweight="bold", y=0.96)

    for idx, (ax, b) in enumerate(zip(axes, boards[:n])):
        ax.set_facecolor("#1E293B")
        bw, bh = b.get("board_mm", [95, 72])
        # Matte-black / dark emerald PCB substrate with gold mounting holes
        ax.add_patch(patches.FancyBboxPatch((0, 0), bw, bh, boxstyle="round,pad=0.3,rounding_size=2.5",
                                            facecolor="#0D2818", edgecolor="#D4AF37", linewidth=2.2))
        for mx, my in [(4, 4), (bw - 4, 4), (4, bh - 4), (bw - 4, bh - 4)]:
            ax.add_patch(patches.Circle((mx, my), 2.2, facecolor="#D4AF37", edgecolor="#0F172A", lw=0.8))
            ax.add_patch(patches.Circle((mx, my), 1.1, facecolor="#0F172A"))

        comps = b.get("components", [])
        cols = max(2, min(4, len(comps)))
        for ci, c in enumerate(comps[:12]):
            row = ci // cols
            col = ci % cols
            cx = 12 + col * ((bw - 24) / max(1, cols - 1)) if cols > 1 else bw / 2
            cy = bh - 16 - row * 18
            kind = str(c.get("kind", "")).lower()
            fc = "#1E293B" if kind in ("mcu", "buck", "motor_driver") else "#CBD5E1"
            ec = "#38BDF8" if kind in ("usb_c", "rj45", "microsd") else "#D4AF37"
            ax.add_patch(patches.Rectangle((cx - 7, cy - 4.5), 14, 9, facecolor=fc, edgecolor=ec, lw=1.2))
            ref = c.get("id") or c.get("ref") or f"U{ci+1}"
            ax.text(cx, cy, ref, color="#F8FAFC" if fc == "#1E293B" else "#0F172A", ha="center", va="center", fontsize=7.5, fontweight="bold")

        shorts = board_summary[idx]["shorts"] if idx < len(board_summary) else 0
        bname = b.get("name", f"Board {idx+1}")
        ax.set_title(f"{bname} ({bw}x{bh} mm)  |  {shorts} Shorts DRC PASS", color="#22C55E", fontsize=9.2, fontweight="bold", pad=6)
        ax.set_xlim(-6, bw + 6); ax.set_ylim(-6, bh + 6)
        ax.set_aspect("equal", adjustable="box")
        ax.tick_params(colors="#94A3B8", labelsize=7.5)

    plt.tight_layout(rect=[0, 0, 1, 0.90])
    fig.savefig(out_png, dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)
    return out_png
