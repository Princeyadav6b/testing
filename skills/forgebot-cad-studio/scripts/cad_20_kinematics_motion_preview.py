"""Step 2.0: Multi-View CAD Preview PNG + Moving-Parts Kinematics Animation GIF."""
import io, math, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from PIL import Image

STYLE_HEX = {
    "chassis": "#64748B",
    "torso": "#94A3B8",
    "head": "#CBD5E1",
    "visor": "#0284C7",
    "limb": "#E2E8F0",
    "joint": "#EA580C",
    "motor": "#D97706",
    "wheel": "#1E293B",
    "foot": "#334155",
    "sensor": "#0EA5E9",
    "pcb": "#15803D",
    "battery": "#DC2626",
}


def _part_color(p):
    st = str(p.get("style", "chassis")).lower()
    pid = str(p.get("id", "")).lower()
    for k, v in STYLE_HEX.items():
        if k in st or k in pid:
            return v
    return "#64748B"


def _is_movable(p):
    if p.get("movable") is True or p.get("joint"):
        return True
    pid = str(p.get("id", "")).lower()
    st = str(p.get("style", "")).lower()
    return any(k in pid or k in st for k in ("arm", "elbow", "shoulder", "hand", "leg", "knee", "hip", "wheel", "head", "neck", "gripper", "turret"))


def _rot_pt(x, y, z, rx, ry, rz):
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    y, z = y * cx - z * sx, y * sx + z * cx
    x, z = x * cy + z * sy, -x * sy + z * cy
    x, y = x * cz - y * sz, x * sz + y * cz
    return x, y, z


def _box_faces(p, extra_angle_deg=0.0):
    dims = [float(v) for v in p.get("dims", [40, 40, 40])]
    shape = str(p.get("shape", "box")).lower()
    if shape == "cylinder":
        dx = dy = dims[0]
        dz = dims[1] if len(dims) > 1 else 20.0
    else:
        dx = dims[0]
        dy = dims[1] if len(dims) > 1 else dims[0]
        dz = dims[2] if len(dims) > 2 else 20.0
    px, py, pz = [float(v) for v in p.get("pos", [0, 0, 0])]
    rx, ry, rz = [math.radians(float(v)) for v in p.get("rot", [0, 0, 0])]
    if extra_angle_deg != 0.0:
        pid = str(p.get("id", "")).lower()
        if "head" in pid or "neck" in pid or "turret" in pid:
            rz += math.radians(extra_angle_deg)
        else:
            ry += math.radians(extra_angle_deg)
    hx, hy, hz = dx / 2.0, dy / 2.0, dz / 2.0
    corners = [
        (-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
        (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz),
    ]
    pts = []
    for vx, vy, vz in corners:
        tx, ty, tz = _rot_pt(vx, vy, vz, rx, ry, rz)
        pts.append((tx + px, ty + py, tz + pz))
    idx = [
        [0, 1, 2, 3], [4, 5, 6, 7],
        [0, 1, 5, 4], [2, 3, 7, 6],
        [1, 2, 6, 5], [3, 0, 4, 7],
    ]
    return [[pts[i] for i in f] for f in idx], (px, py, pz)


def _scene_bounds(parts):
    xs, ys, zs = [], [], []
    for p in parts:
        px, py, pz = [float(v) for v in p.get("pos", [0, 0, 0])]
        dims = [float(v) for v in p.get("dims", [40, 40, 40])]
        r = max(dims) * 0.6
        xs.extend([px - r, px + r])
        ys.extend([py - r, py + r])
        zs.extend([pz - r, pz + r])
    if not xs:
        return (-100, 100), (-100, 100), (0, 200)
    cx, cy, cz = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2
    span = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs), 80.0) * 0.58
    return (cx - span, cx + span), (cy - span, cy + span), (max(-20, cz - span), cz + span)


def render_step2_multiview_png(cad_spec, out_png):
    os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
    parts = cad_spec.get("parts", [])
    rname = cad_spec.get("name", "ForgeBot")
    xb, yb, zb = _scene_bounds(parts)
    mov_count = sum(1 for p in parts if _is_movable(p))

    fig = plt.figure(figsize=(11, 6.6), dpi=150, facecolor="#0F172A")
    fig.text(0.04, 0.94, f"STEP 2 CAD APPROVAL PREVIEW  |  {rname}", color="#F8FAFC", fontsize=14.5, fontweight="bold")
    fig.text(0.04, 0.90, f"{len(parts)} Sculpted B-Rep Parts  |  {mov_count} Moving/Articulated Parts (Orange Highlight)  |  Creo FEA STEP + STL Ready", color="#38BDF8", fontsize=9.5)

    views = [
        ("Isometric 3D View", 22, -45),
        ("Front Elevation", 0, -90),
        ("Side Profile", 0, 0),
        ("Top Plan View", 89, -90),
    ]
    for i, (title, elev, azim) in enumerate(views, 1):
        ax = fig.add_subplot(2, 2, i, projection="3d", facecolor="#1E293B")
        for p in parts:
            faces, center = _box_faces(p, 0.0)
            col = _part_color(p)
            ec = "#FB923C" if _is_movable(p) else "#0F172A"
            poly = Poly3DCollection(faces, facecolors=col, edgecolors=ec, linewidths=0.8 if _is_movable(p) else 0.45, alpha=0.92)
            ax.add_collection3d(poly)
            if _is_movable(p):
                ax.scatter([center[0]], [center[1]], [center[2]], color="#F97316", s=16)
        ax.set_xlim(*xb); ax.set_ylim(*yb); ax.set_zlim(*zb)
        ax.view_init(elev=elev, azim=azim)
        ax.set_title(title, color="#E2E8F0", fontsize=9.5, fontweight="bold", pad=2)
        ax.tick_params(colors="#64748B", labelsize=6.5)
        ax.xaxis.pane.fill = False; ax.yaxis.pane.fill = False; ax.zaxis.pane.fill = False

    plt.subplots_adjust(left=0.03, right=0.97, top=0.86, bottom=0.04, wspace=0.08, hspace=0.14)
    fig.savefig(out_png, dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)
    return out_png


def render_moving_parts_gif(cad_spec, out_gif, n_frames=18):
    os.makedirs(os.path.dirname(os.path.abspath(out_gif)), exist_ok=True)
    parts = cad_spec.get("parts", [])
    rname = cad_spec.get("name", "ForgeBot")
    xb, yb, zb = _scene_bounds(parts)
    frames = []

    for f_idx in range(n_frames):
        phase = 2.0 * math.pi * f_idx / n_frames
        swing_deg = 24.0 * math.sin(phase)
        azim = -48 + 18 * math.sin(phase * 0.5)

        fig = plt.figure(figsize=(6.4, 5.2), dpi=110, facecolor="#0F172A")
        ax = fig.add_subplot(111, projection="3d", facecolor="#1E293B")
        for p in parts:
            pid = str(p.get("id", "")).lower()
            ang = 0.0
            if _is_movable(p):
                sign = -1.0 if ("right" in pid or "_r" in pid) else 1.0
                ang = swing_deg * sign
            faces, center = _box_faces(p, ang)
            col = _part_color(p)
            ec = "#FB923C" if _is_movable(p) else "#0F172A"
            poly = Poly3DCollection(faces, facecolors=col, edgecolors=ec, linewidths=0.9 if _is_movable(p) else 0.45, alpha=0.93)
            ax.add_collection3d(poly)
            if _is_movable(p):
                ax.scatter([center[0]], [center[1]], [center[2]], color="#F97316", s=22)

        ax.set_xlim(*xb); ax.set_ylim(*yb); ax.set_zlim(*zb)
        ax.view_init(elev=20, azim=azim)
        ax.set_title(f"{rname} - Moving Parts Kinematics Preview (Joint Sweep: {swing_deg:+.1f} deg)", color="#F8FAFC", fontsize=9.5, fontweight="bold", pad=8)
        ax.tick_params(colors="#64748B", labelsize=7)
        ax.xaxis.pane.fill = False; ax.yaxis.pane.fill = False; ax.zaxis.pane.fill = False
        plt.tight_layout()

        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=110, facecolor=fig.get_facecolor())
        plt.close(fig)
        buf.seek(0)
        frames.append(Image.open(buf).convert("P", palette=Image.ADAPTIVE))

    frames[0].save(out_gif, save_all=True, append_images=frames[1:], duration=110, loop=0)
    return out_gif
