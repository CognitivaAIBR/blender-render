"""Ficha da pessoa: frente, lado, costas (pose do quadro 0) e close rosto+mao (pose do quadro 108).

Luz neutra (softbox + preenchimento + recorte), fundo cinza 18 %, grade 2x2 -> <out>/ficha_pessoa.png
(1920x1080) + os 4 quadrantes separados. Preset 'ficha' (960x540, 64 spp + OIDN por quadrante).

  blender -b --python-exit-code 1 -P blender/fichas/pessoa.py -- --out out/frames
"""
import argparse
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER_DIR = os.path.dirname(HERE)
if BLENDER_DIR not in sys.path:
    sys.path.insert(0, BLENDER_DIR)

from lib import materials as M, render_cfg  # noqa: E402
from assets import pessoa  # noqa: E402

GRAY = 0.18
# (nome, quadro da pose, posicao da camera, alvo, lente mm)
VIEWS = [
    ("frente", 0, (0.0, -5.2, 1.0), (0.0, 0.0, 0.9), 50),
    ("lado", 0, (-5.2, 0.0, 1.0), (0.0, 0.0, 0.9), 50),
    ("costas", 0, (0.0, 5.2, 1.0), (0.0, 0.0, 0.9), 50),
    ("close_rosto_mao", 108, (-0.22, -1.25, 1.64), (-0.22, -0.05, 1.63), 50),
]


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(prog="fichas/pessoa.py")
    ap.add_argument("--out", default=os.path.join(BLENDER_DIR, "renders", "fichas"))
    ap.add_argument("--assets", default=os.environ.get("ASSETS_DIR", os.path.join(BLENDER_DIR, "_assets")))
    return ap.parse_args(argv)


def neutral_studio(scene):
    world = bpy.data.worlds.new("WORLD_cinza18")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (GRAY, GRAY, GRAY, 1.0)
    bg.inputs["Strength"].default_value = 1.0
    nt.links.new(bg.outputs["Background"], nt.nodes.new("ShaderNodeOutputWorld").inputs["Surface"])
    # chao cinza 18 %
    me = bpy.data.meshes.new("CHAO")
    me.from_pydata([(-15, -15, 0), (15, -15, 0), (15, 15, 0), (-15, 15, 0)], [], [(0, 1, 2, 3)])
    floor = bpy.data.objects.new("CHAO", me)
    scene.collection.objects.link(floor)
    floor.data.materials.append(M.neutral_gray())

    def area(name, loc, target, size, power, color=(1, 1, 1)):
        d = bpy.data.lights.new(name, "AREA")
        d.size, d.energy, d.color = size, power, color
        o = bpy.data.objects.new(name, d)
        scene.collection.objects.link(o)
        o.location = loc
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y")
        o.visible_camera = False
        return o
    area("KEY_softbox", (-2.0, -2.6, 2.6), (0, 0, 1.4), 1.6, 220.0)
    area("FILL", (2.4, -2.2, 1.6), (0, 0, 1.2), 2.0, 70.0)
    area("RIM", (0.8, 2.8, 2.4), (0, 0, 1.5), 1.2, 120.0)


def compose_grid(paths, out_path, tile=(960, 540)):
    tw, th = tile
    grid = np.zeros((th * 2, tw * 2, 4), dtype=np.float32)
    grid[..., 3] = 1.0
    for i, p in enumerate(paths):
        img = bpy.data.images.load(p)
        px = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        px = px.reshape(img.size[1], img.size[0], 4)[:th, :tw]
        col, row = i % 2, i // 2
        y0 = th * (1 - row)  # pixels do Blender comecam embaixo: linha 0 da grade fica em cima
        grid[y0:y0 + th, col * tw:(col + 1) * tw] = px
        bpy.data.images.remove(img)
    out = bpy.data.images.new("ficha_grade", tw * 2, th * 2, alpha=False)
    out.pixels.foreach_set(grid.ravel())
    out.filepath_raw = out_path
    out.file_format = "PNG"
    out.save()


def main():
    args = parse_args()
    t0 = time.time()
    pessoa.clear_scene()
    scene = bpy.context.scene
    render_cfg.apply(scene, "ficha", fps=24, frame_start=0, frame_end=239, color_grade=False)
    scene.render.use_motion_blur = False
    scene.render.image_settings.color_depth = "8"   # grade montada com valores sRGB crus (byte)
    neutral_studio(scene)
    person = pessoa.build(args.assets, with_hair=True)
    anim = pessoa.load_anim()
    look = Vector((0.0, -3.0, 1.55))   # olhar para a frente (lente do filme)
    pessoa.animate(person, anim, lambda f: look, fps=24)
    pessoa.animate_face(person, n_frames=240)

    cam_data = bpy.data.cameras.new("CAM_ficha")
    cam_data.sensor_fit, cam_data.sensor_width = "HORIZONTAL", 36.0
    cam = bpy.data.objects.new("CAM_ficha", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.rotation_mode = "QUATERNION"

    os.makedirs(args.out, exist_ok=True)
    parts = []
    for name, frame, pos, target, lens in VIEWS:
        scene.frame_set(frame)
        cam.location = pos
        cam.rotation_quaternion = (Vector(target) - Vector(pos)).to_track_quat("-Z", "Y")
        cam_data.lens = lens
        path = os.path.join(os.path.abspath(args.out), "ficha_%s" % name)
        scene.render.filepath = path
        t = time.time()
        bpy.ops.render.render(write_still=True)
        parts.append(path + ".png")
        print("FICHA %s (quadro %d): %.1f s" % (name, frame, time.time() - t), flush=True)
    compose_grid(parts, os.path.join(os.path.abspath(args.out), "ficha_pessoa.png"))
    print("[ficha] ok em %.1f s -> %s" % (time.time() - t0, args.out))


if __name__ == "__main__":
    main()
