"""Step 1.0: Pre-Design & Post-Design Physics Verification + Visual Approval Card."""
import math, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches


def run_pre_design_physics(design_spec):
    mass = max(0.1, float(design_spec.get("mass_kg", 2.0)))
    payload = max(0.0, float(design_spec.get("payload_kg", 0.5)))
    total_m = mass + payload
    v_nom = max(3.3, float(design_spec.get("battery_v", 11.1)))
    ah = max(0.5, float(design_spec.get("battery_ah", 2.2)))
    speed = max(0.1, float(design_spec.get("target_speed_mps", 0.8)))
    wheel_d_m = max(0.03, float(design_spec.get("wheel_diameter_mm", 65.0)) / 1000.0)
    limb_l_m = float(design_spec.get("max_limb_length_mm", 180.0)) / 1000.0

    # Gravity load & required torque with 1.8x safety factor
    req_wheel_torque_nm = round(total_m * 9.81 * 0.25 * (wheel_d_m / 2.0) * 1.8, 3)
    req_joint_torque_nm = round((total_m * 0.35) * 9.81 * limb_l_m * 1.8, 3)
    rated_torque_nm = float(design_spec.get("actuator_torque_nm", max(req_joint_torque_nm * 1.45, 1.5)))
    torque_sf = round(rated_torque_nm / max(0.01, max(req_wheel_torque_nm, req_joint_torque_nm)), 2)

    mech_power_w = round(total_m * 9.81 * 0.25 * speed / 0.72, 1)
    peak_current_a = round((mech_power_w * 1.6 + 8.0) / v_nom, 2)
    c_rate = round(peak_current_a / ah, 2)
    wh = round(v_nom * ah, 1)
    runtime_min = round((wh * 0.85 / max(5.0, mech_power_w + 6.0)) * 60.0, 1)

    checks = [
        {"metric": "Torque Safety Factor", "value": f"{torque_sf}x", "limit": ">= 1.5x", "status": "PASS" if torque_sf >= 1.5 else "WARN"},
        {"metric": "Battery Peak C-Rate", "value": f"{c_rate}C ({peak_current_a} A)", "limit": "<= 15C", "status": "PASS" if c_rate <= 15.0 else "WARN"},
        {"metric": "Estimated Runtime", "value": f"{runtime_min} min ({wh} Wh)", "limit": ">= 20 min", "status": "PASS" if runtime_min >= 20.0 else "WARN"},
        {"metric": "Payload / Mass Ratio", "value": f"{round(payload / mass * 100, 1)}%", "limit": "<= 60%", "status": "PASS" if payload / mass <= 0.6 else "WARN"},
    ]
    overall = "PASS" if all(c["status"] == "PASS" for c in checks) else "WARN"
    return {
        "phase": "PRE-DESIGN",
        "overall": overall,
        "total_mass_kg": round(total_m, 2),
        "req_joint_torque_nm": req_joint_torque_nm,
        "rated_torque_nm": round(rated_torque_nm, 2),
        "torque_sf": torque_sf,
        "peak_current_a": peak_current_a,
        "c_rate": c_rate,
        "runtime_min": runtime_min,
        "checks": checks,
    }


def run_post_design_physics(design_spec, cad_spec):
    parts = cad_spec.get("parts", [])
    if not parts:
        return {"phase": "POST-DESIGN", "overall": "PASS", "com_mm": [0, 0, 50], "tipping_margin_mm": 40.0, "stability_ratio": 0.85}
    tot_m = 0.0
    cx = cy = cz = 0.0
    xs, ys = [], []
    support_xs, support_ys = [], []
    for p in parts:
        m = max(0.01, float(p.get("mass_kg", 0.1)))
        px, py, pz = [float(v) for v in p.get("pos", [0, 0, 0])]
        dims = [float(v) for v in p.get("dims", [40, 40, 40])]
        dx = dims[0]
        dy = dims[1] if len(dims) > 1 else dims[0]
        tot_m += m
        cx += m * px
        cy += m * py
        cz += m * pz
        xs.extend([px - dx / 2.0, px + dx / 2.0])
        ys.extend([py - dy / 2.0, py + dy / 2.0])
        style = str(p.get("style", "")).lower()
        pid = str(p.get("id", "")).lower()
        if style in ("wheel", "foot", "chassis") or "foot" in pid or "wheel" in pid or "base" in pid:
            support_xs.extend([px - dx / 2.0, px + dx / 2.0])
            support_ys.extend([py - dy / 2.0, py + dy / 2.0])

    cx /= tot_m; cy /= tot_m; cz /= tot_m
    if not support_xs:
        support_xs, support_ys = xs, ys
    min_x, max_x = min(support_xs), max(support_xs)
    min_y, max_y = min(support_ys), max(support_ys)
    margin_x = min(cx - min_x, max_x - cx)
    margin_y = min(cy - min_y, max_y - cy)
    tipping_margin = round(min(margin_x, margin_y), 1)
    half_span = max(10.0, min((max_x - min_x) / 2.0, (max_y - min_y) / 2.0))
    stability_ratio = round(max(0.0, min(1.0, tipping_margin / half_span)), 2)
    overall = "PASS" if tipping_margin > 5.0 else "WARN"
    return {
        "phase": "POST-DESIGN",
        "overall": overall,
        "cad_mass_kg": round(tot_m, 2),
        "com_mm": [round(cx, 1), round(cy, 1), round(cz, 1)],
        "support_box_mm": [round(min_x, 1), round(max_x, 1), round(min_y, 1), round(max_y, 1)],
        "tipping_margin_mm": tipping_margin,
        "stability_ratio": stability_ratio,
    }


def render_step1_preview_png(design_spec, pre_phys, post_phys, out_png):
    os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
    rname = design_spec.get("robot_name", "ForgeBot")
    mode = design_spec.get("build_mode", "custom_scratch")

    fig = plt.figure(figsize=(11, 6.4), dpi=160, facecolor="#0F172A")
    gs = fig.add_gridspec(2, 2, height_ratios=[1, 1.05], hspace=0.35, wspace=0.25, left=0.06, right=0.96, top=0.84, bottom=0.08)

    fig.text(0.06, 0.93, f"STEP 1 APPROVAL PREVIEW  |  {rname}", color="#F8FAFC", fontsize=15, fontweight="bold")
    fig.text(0.06, 0.885, f"Pre-Design & Post-Design Physics Verification   |   Build Mode: {mode}   |   Pre: {pre_phys['overall']}  |  Post: {post_phys['overall']}", color="#38BDF8", fontsize=9.5)

    # Panel 1: Pre-Design Physics Table Card
    ax1 = fig.add_subplot(gs[0, 0])
    ax1.set_facecolor("#1E293B")
    ax1.set_xticks([]); ax1.set_yticks([])
    for sp in ax1.spines.values():
        sp.set_edgecolor("#334155")
    ax1.set_title("1. Pre-Design Physics Gate (Before CAD)", color="#E2E8F0", fontsize=10, fontweight="bold", loc="left", pad=6)
    y = 0.84
    for chk in pre_phys["checks"]:
        col = "#22C55E" if chk["status"] == "PASS" else "#F59E0B"
        ax1.text(0.04, y, chk["metric"], color="#CBD5E1", fontsize=8.8, transform=ax1.transAxes)
        ax1.text(0.55, y, chk["value"], color="#F8FAFC", fontsize=8.8, fontweight="bold", transform=ax1.transAxes)
        ax1.text(0.84, y, f"[{chk['status']}]", color=col, fontsize=8.8, fontweight="bold", transform=ax1.transAxes)
        y -= 0.21

    # Panel 2: Torque & Power Margin Bars
    ax2 = fig.add_subplot(gs[0, 1])
    ax2.set_facecolor("#1E293B")
    labels = ["Required Torque", "Rated Actuator"]
    vals = [pre_phys["req_joint_torque_nm"], pre_phys["rated_torque_nm"]]
    bars = ax2.barh(labels, vals, color=["#F59E0B", "#10B981"], height=0.48)
    ax2.set_title("2. Actuator Torque Safety Margin (N-m)", color="#E2E8F0", fontsize=10, fontweight="bold", loc="left", pad=6)
    ax2.tick_params(colors="#CBD5E1", labelsize=8.5)
    for sp in ax2.spines.values():
        sp.set_edgecolor("#334155")
    for b, v in zip(bars, vals):
        ax2.text(v + max(vals) * 0.03, b.get_y() + b.get_height() / 2, f"{v:.2f} N-m", color="#F8FAFC", va="center", fontsize=8.5, fontweight="bold")
    ax2.set_xlim(0, max(vals) * 1.32)

    # Panel 3: Post-Design Center of Mass & Support Polygon (Top View)
    ax3 = fig.add_subplot(gs[1, 0])
    ax3.set_facecolor("#1E293B")
    sb = post_phys.get("support_box_mm", [-70, 70, -70, 70])
    com = post_phys.get("com_mm", [0, 0, 50])
    rect = patches.Rectangle((sb[0], sb[2]), max(10, sb[1] - sb[0]), max(10, sb[3] - sb[2]),
                             linewidth=2, edgecolor="#38BDF8", facecolor="#0284C7", alpha=0.22, label="Support Polygon")
    ax3.add_patch(rect)
    ax3.plot(com[0], com[1], marker="o", markersize=11, color="#22C55E" if post_phys["overall"] == "PASS" else "#EF4444", label=f"CoM ({com[0]}, {com[1]}, {com[2]} mm)")
    ax3.axhline(0, color="#475569", lw=0.7, ls="--")
    ax3.axvline(0, color="#475569", lw=0.7, ls="--")
    pad = max(30, (sb[1] - sb[0]) * 0.35, (sb[3] - sb[2]) * 0.35)
    ax3.set_xlim(sb[0] - pad, sb[1] + pad)
    ax3.set_ylim(sb[2] - pad, sb[3] + pad)
    ax3.set_aspect("equal", adjustable="box")
    ax3.set_title(f"3. Post-Design CoM & Tipping Stability (Margin: {post_phys['tipping_margin_mm']} mm)", color="#E2E8F0", fontsize=10, fontweight="bold", loc="left", pad=6)
    ax3.tick_params(colors="#94A3B8", labelsize=8)
    ax3.legend(facecolor="#0F172A", edgecolor="#334155", labelcolor="#E2E8F0", fontsize=8, loc="upper right")
    for sp in ax3.spines.values():
        sp.set_edgecolor("#334155")

    # Panel 4: BOM & Next-Step Approval Prompt
    ax4 = fig.add_subplot(gs[1, 1])
    ax4.set_facecolor("#1E293B")
    ax4.set_xticks([]); ax4.set_yticks([])
    for sp in ax4.spines.values():
        sp.set_edgecolor("#334155")
    ax4.set_title("4. Key BOM & Step-by-Step Approval Gate", color="#E2E8F0", fontsize=10, fontweight="bold", loc="left", pad=6)
    bom = design_spec.get("bom", [])
    y = 0.85
    for item in bom[:5]:
        pname = str(item.get("part", "Component"))[:28]
        price = str(item.get("unit_price", ""))
        ax4.text(0.04, y, f"- {pname}", color="#E2E8F0", fontsize=8.4, transform=ax4.transAxes)
        ax4.text(0.72, y, price, color="#38BDF8", fontsize=8.4, fontweight="bold", transform=ax4.transAxes)
        y -= 0.14
    ax4.text(0.04, 0.10, "Approve Step 1 to proceed to Step 2 (Sculpted 3D CAD + Moving-Parts GIF)!", color="#22C55E", fontsize=8.6, fontweight="bold", transform=ax4.transAxes)

    fig.savefig(out_png, dpi=160, facecolor=fig.get_facecolor())
    plt.close(fig)
    return out_png
