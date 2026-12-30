"""Le camera.json e cria a camera do Blender com keyframes identicos ao rascunho.

Contrato (campo "_doc" do camera.json): interpolacao por quadro entre chaves vizinhas;
o "ease" de uma chave vale para o trecho que TERMINA nela:
  ausente = linear, "in" = u^2, "inout" = 3u^2 - 2u^3, com u = (f - f0) / (f1 - f0).
Metros, Z para cima, pessoa na origem olhando para -Y.

A parte de amostragem (load/sample) e Python puro (testavel fora do Blender);
build_camera() usa bpy.
"""
import json
import math
import os


def load(path):
    with open(path, "r", encoding="utf-8") as fh:
        cam = json.load(fh)
    keys = sorted(cam["keys"], key=lambda k: k["f"])
    if keys[0]["f"] != 0:
        raise ValueError("camera.json: primeira chave precisa ser o quadro 0")
    if keys[-1]["f"] > cam["frames"] - 1:
        raise ValueError("camera.json: chave alem do ultimo quadro")
    cam["keys"] = keys
    return cam


def _ease(u, mode):
    u = min(max(u, 0.0), 1.0)
    if mode is None or mode == "linear":
        return u
    if mode == "in":
        return u * u
    if mode == "inout":
        return u * u * (3.0 - 2.0 * u)
    raise ValueError("ease desconhecido: %r" % (mode,))


def _lerp(a, b, u):
    return a + (b - a) * u


def sample(cam, f):
    """Retorna dict(pos, target, lens_mm, focus_m) no quadro f (int ou float)."""
    keys = cam["keys"]
    if f <= keys[0]["f"]:
        k0 = k1 = keys[0]
        u = 0.0
    elif f >= keys[-1]["f"]:
        k0 = k1 = keys[-1]
        u = 0.0
    else:
        for i in range(len(keys) - 1):
            if keys[i]["f"] <= f <= keys[i + 1]["f"]:
                k0, k1 = keys[i], keys[i + 1]
                break
        u = _ease((f - k0["f"]) / float(k1["f"] - k0["f"]), k1.get("ease"))
    lens0 = k0.get("lens_mm", cam["lens_mm"])
    lens1 = k1.get("lens_mm", cam["lens_mm"])
    foc0 = k0.get("focus_m", 3.0)
    foc1 = k1.get("focus_m", foc0)
    return {
        "pos": [_lerp(a, b, u) for a, b in zip(k0["pos"], k1["pos"])],
        "target": [_lerp(a, b, u) for a, b in zip(k0["target"], k1["target"])],
        "lens_mm": _lerp(lens0, lens1, u),
        "focus_m": _lerp(foc0, foc1, u),
    }


def frame_range(cam):
    """Quadros do filme: 0 .. frames-1 (camera.json usa indice 0, igual ao previs)."""
    return 0, int(cam["frames"]) - 1


def build_camera(scene, cam, name="CAM_aceno"):
    """Cria camera com keyframe em TODOS os quadros (pos, rotacao, lente, foco).

    Keys por quadro garantem igualdade numerica com o previs em todo quadro inteiro;
    a interpolacao entre quadros (so usada pelo motion blur) e linear.
    """
    import bpy
    from mathutils import Vector

    data = bpy.data.cameras.new(name)
    data.sensor_fit = "HORIZONTAL" if cam.get("sensor_fit", "horizontal") == "horizontal" else "AUTO"
    data.sensor_width = float(cam["sensor_mm"])
    data.lens_unit = "MILLIMETERS"
    data.clip_start = 0.05
    data.clip_end = 2000.0
    data.dof.use_dof = True
    data.dof.aperture_fstop = float(cam["fstop"])
    data.dof.aperture_blades = 9          # lente 50 mm tipica: 9 laminas -> bokeh quase redondo
    data.dof.aperture_rotation = math.radians(10.0)
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.rotation_mode = "QUATERNION"
    scene.camera = obj

    f_start, f_end = frame_range(cam)
    for f in range(f_start, f_end + 1):
        s = sample(cam, f)
        pos = Vector(s["pos"])
        direction = Vector(s["target"]) - pos
        obj.location = pos
        obj.rotation_quaternion = direction.to_track_quat("-Z", "Y")
        data.lens = s["lens_mm"]
        data.dof.focus_distance = s["focus_m"]
        obj.keyframe_insert("location", frame=f)
        obj.keyframe_insert("rotation_quaternion", frame=f)
        data.keyframe_insert("lens", frame=f)
        data.dof.keyframe_insert("focus_distance", frame=f)
    _set_linear(obj)
    _set_linear(data)
    return obj


def _set_linear(idblock):
    """Interpolacao linear em todas as chaves (API de action em camadas do 4.4+/5.x com fallback)."""
    ad = getattr(idblock, "animation_data", None)
    if not ad or not ad.action:
        return
    fcurves = []
    act = ad.action
    try:  # Blender 4.4+ (slotted actions)
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    fcurves.extend(bag.fcurves)
    except AttributeError:
        pass
    if not fcurves:
        fcurves = list(getattr(act, "fcurves", []))
    for fc in fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


def check_against_json(scene, cam):
    """Falha cedo se a cena nao usa exatamente o nr de quadros/fps do camera.json."""
    f_start, f_end = frame_range(cam)
    assert scene.frame_start == f_start, (scene.frame_start, f_start)
    assert scene.frame_end == f_end, (scene.frame_end, f_end)
    assert scene.render.fps == int(cam["fps"]) and abs(scene.render.fps_base - 1.0) < 1e-9
    assert tuple(cam["resolution"]) == (1920, 1080)


if __name__ == "__main__":  # autoteste sem Blender: python3 camera_io.py ../../camera.json
    import sys
    c = load(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "..", "camera.json"))
    for f in (0, 108, 204, 210, 222, 239):
        s = sample(c, f)
        print(f, [round(v, 4) for v in s["pos"]], round(s["focus_m"], 4))
