#!/usr/bin/env python3
"""Step 2.9b: 1-Click Blender Cycles Photorealistic Dark-Studio PBR Renderer for ForgeBot-OS v9.5.
Usage:
    blender --background --python cad_29_blender_studio_render.py -- <input.glb> <output.png>
"""
import math
import os
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if len(argv) < 2:
    print("Usage: blender --background --python cad_29_blender_studio_render.py -- <input.glb> <output.png>")
    sys.exit(1)

GLB_PATH, OUT_PNG = os.path.abspath(argv[0]), os.path.abspath(argv[1])
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"

# Auto-enable RTX OptiX / CUDA GPU if available, otherwise CPU
gpu_ok = False
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            devs = [d for d in prefs.devices if d.type == backend]
            if devs:
                for d in prefs.devices:
                    d.use = (d.type == backend)
                scene.cycles.device = "GPU"
                gpu_ok = True
                break
        except Exception:
            pass
except Exception:
    pass
if not gpu_ok:
    scene.cycles.device = "CPU"

scene.cycles.samples = 96 if gpu_ok else 40
scene.cycles.use_denoising = True
scene.render.resolution_x = 1920
scene.render.resolution_y = 1080
scene.render.image_settings.file_format = "PNG"
scene.view_settings.view_transform = "AgX"
scene.view_settings.exposure = 0.25

bpy.ops.import_scene.gltf(filepath=GLB_PATH)
mesh_objs = [o for o in scene.objects if o.type == "MESH"]

mins = [float("inf")] * 3
maxs = [float("-inf")] * 3
for o in mesh_objs:
    for poly in o.data.polygons:
        poly.use_smooth = True
    try:
        es = o.modifiers.new(name="MachinedEdgeSplit", type="EDGE_SPLIT")
        es.use_edge_angle = True
        es.split_angle = math.radians(32.0)
    except Exception:
        pass
    for c in o.bound_box:
        wc = o.matrix_world @ Vector(c)
        for i in range(3):
            mins[i] = min(mins[i], wc[i])
            maxs[i] = max(maxs[i], wc[i])

center = Vector([(mins[i] + maxs[i]) * 0.5 for i in range(3)])
span = Vector([maxs[i] - mins[i] for i in range(3)])
d = max(span.x, span.y, span.z, 0.2)

# Dark charcoal studio world (#3C3F46)
world = bpy.data.worlds.new("ForgeBotStudioWorld")
scene.world = world
wn = world.node_tree.nodes
wl = world.node_tree.links
wn.clear()
w_out = wn.new("ShaderNodeOutputWorld")
bg = wn.new("ShaderNodeBackground")
bg.inputs["Color"].default_value = (0.045, 0.050, 0.061, 1.0)
bg.inputs["Strength"].default_value = 1.0
wl.new(bg.outputs["Background"], w_out.inputs["Surface"])

# Soft dark shadow-catcher floor
bpy.ops.mesh.primitive_circle_add(vertices=64, radius=d * 2.5, fill_type="NGON", location=(center.x, center.y, mins[2] - 0.0005))
floor = bpy.context.active_object
fmat = bpy.data.materials.new("StudioFloor")
fbsdf = fmat.node_tree.nodes.get("Principled BSDF")
if fbsdf:
    fbsdf.inputs["Base Color"].default_value = (0.020, 0.022, 0.026, 1.0)
    fbsdf.inputs["Roughness"].default_value = 0.36
floor.data.materials.append(fmat)

def aim_at(obj, target):
    obj.rotation_euler = (target - obj.location).to_track_quat("-Z", "Y").to_euler()

def add_light(name, loc, energy, color, sx, sy):
    ld = bpy.data.lights.new(name, type="AREA")
    ld.shape = "RECTANGLE"
    ld.size, ld.size_y, ld.energy, ld.color = sx, sy, energy, color
    lo = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(lo)
    lo.location = loc
    aim_at(lo, center)

az, el = math.radians(-42.0), math.radians(22.0)
cdir = Vector((math.cos(az), math.sin(az), 0.0))
rdir = Vector((-math.sin(az), math.cos(az), 0.0))
pwr = (d / 0.85) ** 2
add_light("KeySoftbox", center + cdir * d * 1.4 + rdir * d * 1.3 + Vector((0, 0, d * 1.3)), 55 * pwr, (1.0, 0.96, 0.91), d * 1.0, d * 0.7)
add_light("FillSoftbox", center + cdir * d * 1.0 - rdir * d * 1.6 + Vector((0, 0, d * 0.85)), 22 * pwr, (0.82, 0.90, 1.0), d * 1.2, d * 0.8)
add_light("RimStrip", center - cdir * d * 1.6 + Vector((0, 0, d * 1.2)), 65 * pwr, (1.0, 0.98, 0.95), d * 1.5, d * 0.3)

cam_d = bpy.data.cameras.new("StudioCam")
cam_d.lens = 55.0
cam_o = bpy.data.objects.new("StudioCam", cam_d)
scene.collection.objects.link(cam_o)
scene.camera = cam_o
cam_vec = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
cam_o.location = center + cam_vec * (d * 2.1)
aim_at(cam_o, center)

os.makedirs(os.path.dirname(OUT_PNG), exist_ok=True)
scene.render.filepath = OUT_PNG
bpy.ops.render.render(write_still=True)
print(f"[OK] Rendered Photorealistic Studio PNG: {OUT_PNG}")
