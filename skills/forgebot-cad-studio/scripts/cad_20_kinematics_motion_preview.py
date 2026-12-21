"""Step 2.0: SolidWorks-Grade Studio Shaded CAD Preview PNG + True FK Moving-Parts Animation GIF."""
import io, math, os, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from cad_21_connectivity_engine import validate_and_heal_assembly
from cad_22_parametric_primitives import tessellate_part_triangles
from cad_23_archetype_builders import build_cobot_arm_spec

STYLE_RGB = {
    "chassis": (0.20, 0.23, 0.27),
    "torso": (0.30, 0.33, 0.37),
    "head": (0.75, 0.79, 0.84),
    "motor": (0.90, 0.40, 0.12),
    "wheel": (0.12, 0.14, 0.17),
    "sensor": (0.08, 0.62, 0.90),
    "pcb": (0.10, 0.52, 0.25),
    "battery": (0.85, 0.16, 0.16),
    "limb": (0.26, 0.28, 0.32),
}


def _part_rgb(p):
    if isinstance(p.get("color"), (list, tuple)) and len(p["color"]) == 3:
        return tuple(float(v) for v in p["color"])
    if str(p.get("shape", "")).lower() == "propeller" or "prop" in str(p.get("id", "")).lower():
        return (0.22, 0.74, 0.97)
    st = str(p.get("style", "chassis")).lower()
    for k, v in STYLE_RGB.items():
        if k in st:
            return v
    return (0.28, 0.31, 0.36)


def _norm3(v):
    l = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]) or 1.0
    return (v[0] / l, v[1] / l, v[2] / l)


def _shade_triangles(tris, base_rgb, view_dir=(0.6, -0.6, 0.5), pbr=None):
    """View-dependent Blinn-Phong metallic specular + key/rim studio lighting for SolidWorks-style sheen."""
    pbr = pbr or {}
    metallic = float(pbr.get("metallic", 0.55))
    roughness = max(0.10, min(0.95, float(pbr.get("roughness", 0.30))))
    shininess = max(8.0, 96.0 * ((1.0 - roughness) ** 1.8))
    spec_strength = (0.16 + 0.52 * metallic) * (1.15 - 0.75 * roughness)

    vx, vy, vz = _norm3(view_dir)
    # Primary overhead studio softbox key light + cool secondary rim light
    k1x, k1y, k1z = _norm3((0.42, -0.52, 0.75))
    k2x, k2y, k2z = _norm3((-0.65, 0.45, 0.60))
    # Halfway vectors for Blinn-Phong specular highlights
    h1x, h1y, h1z = _norm3((k1x + vx, k1y + vy, k1z + vz))
    h2x, h2y, h2z = _norm3((k2x + vx, k2y + vy, k2z + vz))

    # Metallic surfaces tint specular highlights slightly toward base albedo
    sr = 0.65 + 0.35 * (base_rgb[0] * metallic + (1.0 - metallic))
    sg = 0.65 + 0.35 * (base_rgb[1] * metallic + (1.0 - metallic))
    sb = 0.65 + 0.35 * (base_rgb[2] * metallic + (1.0 - metallic))

    cols = []
    for p0, p1, p2 in tris:
        ux, uy, uz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
        wx, wy, wz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
        nx, ny, nz = uy * wz - uz * wy, uz * wx - ux * wz, ux * wy - uy * wx
        nl = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
        nx, ny, nz = nx / nl, ny / nl, nz / nl
        # Orient normal toward viewer so two-sided meshes shade consistently
        if nx * vx + ny * vy + nz * vz < 0.0:
            nx, ny, nz = -nx, -ny, -nz

        diff1 = max(0.0, nx * k1x + ny * k1y + nz * k1z)
        diff2 = max(0.0, nx * k2x + ny * k2y + nz * k2z)
        ndoth1 = max(0.0, nx * h1x + ny * h1y + nz * h1z)
        ndoth2 = max(0.0, nx * h2x + ny * h2y + nz * h2z)
        ndotv = max(0.0, nx * vx + ny * vy + nz * vz)

        spec = ((ndoth1 ** shininess) * 1.0 + (ndoth2 ** (shininess * 0.6)) * 0.38) * spec_strength
        fresnel = ((1.0 - ndotv) ** 3.2) * (0.14 * metallic)
        gain = 0.32 + 0.62 * diff1 + 0.22 * diff2

        r = min(1.0, base_rgb[0] * gain + spec * sr + fresnel)
        g = min(1.0, base_rgb[1] * gain + spec * sg + fresnel)
        b = min(1.0, base_rgb[2] * gain + spec * sb + fresnel)
        cols.append((r, g, b, 1.0))
    return cols


def _scene_bounds_from_tris(all_tris):
    xs, ys, zs = [], [], []
    for tri in all_tris:
        for pt in tri:
            xs.append(pt[0]); ys.append(pt[1]); zs.append(pt[2])
    if not xs:
        return (-100, 100), (-100, 100), (0, 200)
    cx, cy, cz = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2
    span = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs), 80.0) * 0.54
    return (cx - span, cx + span), (cy - span, cy + span), (max(-10, cz - span), cz + span)


def _view_vec(elev_deg, azim_deg):
    el, az = math.radians(elev_deg), math.radians(azim_deg)
    return (math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el))


def _render_studio_axis(ax, part_meshes, xb, yb, zb, elev, azim, title=""):
    ax.set_facecolor("#3C3F46")
    vdir = _view_vec(elev, azim)
    for p, tris in part_meshes:
        if not tris:
            continue
        fcols = _shade_triangles(tris, _part_rgb(p), view_dir=vdir, pbr=p.get("pbr"))
        poly = Poly3DCollection(tris, facecolors=fcols, edgecolors="none", linewidths=0.0, antialiased=True)
        ax.add_collection3d(poly)
    ax.set_xlim(*xb); ax.set_ylim(*yb); ax.set_zlim(*zb)
    ax.view_init(elev=elev, azim=azim)
    ax.set_axis_off()
    if title:
        ax.set_title(title, color="#E2E8F0", fontsize=9.5, fontweight="bold", pad=2)


def render_step2_multiview_png(cad_spec, out_png):
    os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
    healed = validate_and_heal_assembly(cad_spec)
    parts = healed.get("parts", [])
    conn = healed.get("connectivity_report", {})
    rname = healed.get("name", "ForgeBot")

    part_meshes = [(p, tessellate_part_triangles(p)) for p in parts]
    all_tris = [t for _, ts in part_meshes for t in ts]
    xb, yb, zb = _scene_bounds_from_tris(all_tris)

    fig = plt.figure(figsize=(12.4, 7.0), dpi=160, facecolor="#2B2E34")
    gs = fig.add_gridspec(2, 3, width_ratios=[1.65, 1.0, 1.0], wspace=0.05, hspace=0.10, left=0.02, right=0.98, top=0.87, bottom=0.03)

    fig.text(0.025, 0.94, f"STEP 2 SOLIDWORKS-GRADE CAD STUDIO PREVIEW  |  {rname}", color="#F8FAFC", fontsize=14.5, fontweight="bold")
    conn_txt = f"Connectivity: {conn.get('status', 'PASS')} ({conn.get('floating_after', 0)} floating parts)"
    fig.text(0.025, 0.90, f"{len(parts)} B-Rep Solids  |  {conn_txt}  |  Metallic PBR Specular Studio Render  |  STEP + GLB Ready", color="#38BDF8", fontsize=9.5, fontweight="bold")

    ax_hero = fig.add_subplot(gs[:, 0], projection="3d")
    _render_studio_axis(ax_hero, part_meshes, xb, yb, zb, elev=24, azim=-46, title="Hero Metallic Studio 3D Render")

    _render_studio_axis(fig.add_subplot(gs[0, 1], projection="3d"), part_meshes, xb, yb, zb, elev=6, azim=-90, title="Front Elevation")
    _render_studio_axis(fig.add_subplot(gs[0, 2], projection="3d"), part_meshes, xb, yb, zb, elev=6, azim=0, title="Side Profile")
    _render_studio_axis(fig.add_subplot(gs[1, 1], projection="3d"), part_meshes, xb, yb, zb, elev=86, azim=-90, title="Top Plan View")
    _render_studio_axis(fig.add_subplot(gs[1, 2], projection="3d"), part_meshes, xb, yb, zb, elev=20, azim=132, title="Rear 3/4 View")

    fig.savefig(out_png, dpi=160, facecolor=fig.get_facecolor())
    plt.close(fig)
    return out_png


def render_moving_parts_gif(cad_spec, out_gif, n_frames=16):
    os.makedirs(os.path.dirname(os.path.abspath(out_gif)), exist_ok=True)
    is_cobot = str(cad_spec.get("archetype", "")).lower() == "cobot_arm"
    rname = cad_spec.get("name", "ForgeBot")
    base_spec = validate_and_heal_assembly(cad_spec)
    base_tris = [t for p in base_spec.get("parts", []) for t in tessellate_part_triangles(p)]
    xb, yb, zb = _scene_bounds_from_tris(base_tris)
    frames = []

    for f_idx in range(n_frames):
        phase = 2.0 * math.pi * f_idx / n_frames
        if is_cobot:
            j1 = 22.0 * math.sin(phase)
            j2 = -22.0 + 10.0 * math.sin(phase)
            j3 = 96.0 - 14.0 * math.sin(phase)
            frame_spec = build_cobot_arm_spec(name=rname, j1_deg=j1, j2_deg=j2, j3_deg=j3)
            part_meshes = [(p, tessellate_part_triangles(p)) for p in frame_spec["parts"]]
            subtitle = f"True FK Motion: J1={j1:+.0f} deg  J2={j2:+.0f} deg  J3={j3:+.0f} deg"
        else:
            part_meshes = []
            for p in base_spec.get("parts", []):
                p2 = dict(p)
                pid = str(p2.get("id", "")).lower()
                sh = str(p2.get("shape", "")).lower()
                if p2.get("movable") or sh == "propeller" or "prop" in pid:
                    rot = list(p2.get("rot", [0, 0, 0]))
                    if sh == "propeller" or "prop" in pid:
                        rot[2] = (float(rot[2]) + (1 if sum(ord(c) for c in pid) % 2 == 0 else -1) * math.degrees(phase)) % 360.0
                    else:
                        rot[1] = float(rot[1]) + 20.0 * math.sin(phase)
                    p2["rot"] = rot
                part_meshes.append((p2, tessellate_part_triangles(p2)))
            subtitle = f"Kinematics Sweep Frame {f_idx+1}/{n_frames}"

        fig = plt.figure(figsize=(6.8, 5.6), dpi=115, facecolor="#2B2E34")
        ax = fig.add_subplot(111, projection="3d")
        _render_studio_axis(ax, part_meshes, xb, yb, zb, elev=24, azim=-46 + 10 * math.sin(phase * 0.5),
                            title=f"{rname}  |  {subtitle}")
        plt.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=115, facecolor=fig.get_facecolor())
        plt.close(fig)
        buf.seek(0)
        frames.append(Image.open(buf).convert("P", palette=Image.ADAPTIVE))

    frames[0].save(out_gif, save_all=True, append_images=frames[1:], duration=100, loop=0)
    return out_gif
