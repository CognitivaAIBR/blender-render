"""Cena final do aceno-praia (240 quadros, 24 fps — lidos do camera.json).

Uso (Linux/Actions ou Mac):
  blender -b --python-exit-code 1 -P blender/scene.py -- --preset still --frames 108 --out out/frames
  blender -b --python-exit-code 1 -P blender/scene.py -- --preset final --frames 0-11 --out out/frames
Quadros no indice do camera.json/previs: 0 .. 239. Saida: <out>/%05d.png (PNG 16 bits).
Assets (HDRI, MPFB, packs CC0): $ASSETS_DIR ou blender/_assets (baixe com blender/fetch_assets.sh).
"""
import argparse
import os
import sys
import time

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from lib import beach, camera_io, render_cfg  # noqa: E402
from assets import pessoa  # noqa: E402


def parse_frames(spec, f_min, f_max):
    spec = str(spec).strip()
    if "-" in spec:
        a, b = [int(x) for x in spec.split("-", 1)]
    else:
        a = b = int(spec)
    if a > b or a < f_min or b > f_max:
        raise SystemExit("--frames %s fora de %d-%d (indice do camera.json, comeca em 0)" % (spec, f_min, f_max))
    return list(range(a, b + 1))


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(prog="scene.py")
    ap.add_argument("--preset", choices=["still", "low", "final"], required=True)
    ap.add_argument("--frames", default=None, help="A-B ou N (padrao: filme inteiro)")
    ap.add_argument("--out", default=None, help="pasta de saida (padrao: blender/renders/<preset>)")
    ap.add_argument("--assets", default=os.environ.get("ASSETS_DIR", os.path.join(HERE, "_assets")))
    ap.add_argument("--no-hair", action="store_true", help="debug: sem fios de cabelo/barba")
    ap.add_argument("--save-blend", default=None, help="debug: salva o .blend montado")
    return ap.parse_args(argv)


def build_scene(args):
    cam = camera_io.load(os.path.join(PROJECT_DIR, "camera.json"))
    f0, f1 = camera_io.frame_range(cam)
    pessoa.clear_scene()
    scene = bpy.context.scene
    render_cfg.apply(scene, args.preset, fps=cam["fps"], frame_start=f0, frame_end=f1)
    camera_io.build_camera(scene, cam)
    camera_io.check_against_json(scene, cam)

    beach.build(scene, args.assets)
    person = pessoa.build(args.assets, with_hair=not args.no_hair)
    anim = pessoa.load_anim()
    if int(anim["fps"]) != int(cam["fps"]) or int(anim["frames"]) != int(cam["frames"]):
        raise SystemExit("anim.json (%s q, %s fps) difere do camera.json (%s q, %s fps)" %
                         (anim["frames"], anim["fps"], cam["frames"], cam["fps"]))
    pessoa.animate(person, anim, lambda f: Vector(camera_io.sample(cam, f)["pos"]), fps=cam["fps"])
    pessoa.animate_face(person, n_frames=int(cam["frames"]))
    return scene, cam, person


def main():
    args = parse_args()
    t0 = time.time()
    scene, cam, _ = build_scene(args)
    f0, f1 = camera_io.frame_range(cam)
    frames = parse_frames(args.frames, f0, f1) if args.frames else list(range(f0, f1 + 1))
    out = os.path.abspath(args.out or os.path.join(HERE, "renders", args.preset))
    os.makedirs(out, exist_ok=True)
    if args.save_blend:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.save_blend))
    print("[scene] montagem: %.1f s; preset %s; quadros %d-%d -> %s" %
          (time.time() - t0, args.preset, frames[0], frames[-1], out))
    for f in frames:
        t = time.time()
        scene.frame_set(f)
        scene.render.filepath = os.path.join(out, "%05d" % f)
        bpy.ops.render.render(write_still=True)
        print("FRAME %d: %.1f s" % (f, time.time() - t), flush=True)
    print("[scene] total: %.1f s" % (time.time() - t0))


if __name__ == "__main__":
    main()
