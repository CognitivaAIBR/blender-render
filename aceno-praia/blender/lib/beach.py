"""Praia: HDRI girado + Sol (lampada) + plano de areia em 3 escalas + rebatedor. Numeros: estilo.md secoes 1-2."""
import math
import os

import bpy

from . import materials as M

HDRI_FILE = "noordhoek_sunset_4k.hdr"
HDRI_ROT_Z_DEG = -161.1        # sol cai a 35 graus a esquerda de +Y; se sair espelhado: +161,1 (estilo.md)
HDRI_CLAMP = 50.0              # corta o disco do sol no HDRI (a lampada Sun substitui; sem dupla contagem)
WORLD_STRENGTH = 1.0

SUN = {
    "rot_deg": (-85.8, 0.0, 35.0),     # elevacao 4,2 graus, azimute 35 graus a esquerda de +Y
    "color": (1.000, 0.538, 0.161),    # integral do disco no HDRI (~2800 K)
    "strength": 8.2,
    "angle_deg": 0.53,
}

REFLECTOR = {
    "loc": (0.9, -1.6, 1.35),
    "target": (0.0, -0.09, 1.62),
    "size": 1.0,
    "color": (1.00, 0.86, 0.72),
    # [calibrar no still] alvo: bochecha +0,8 EV vs render sem rebatedor. Conta de partida:
    # E_frente ~1,15 -> precisa somar ~0,85; E ~ P*cos/(pi*d^2), d = 1,78 m, cos ~0,85 -> P ~ 10 W.
    "power_w": 10.0,
}

SAND_RADIUS = 14.0


def build_world(scene, assets_dir):
    path = os.path.join(assets_dir, HDRI_FILE)
    if not os.path.exists(path):
        raise FileNotFoundError("HDRI ausente: %s (rode blender/fetch_assets.sh)" % path)
    world = bpy.data.worlds.new("WORLD_noordhoek")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.vector_type = "POINT"
    mp.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(HDRI_ROT_Z_DEG))
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(path, check_existing=True)
    env.interpolation = "Linear"
    clamp = nt.nodes.new("ShaderNodeVectorMath")
    clamp.operation = "MINIMUM"
    clamp.inputs[1].default_value = (HDRI_CLAMP, HDRI_CLAMP, HDRI_CLAMP)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = WORLD_STRENGTH
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
    nt.links.new(env.outputs["Color"], clamp.inputs[0])
    nt.links.new(clamp.outputs["Vector"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    try:
        world.cycles.sampling_method = "MANUAL"
        world.cycles.sample_map_resolution = 2048   # importancia do HDRI 4k
    except AttributeError:
        pass
    return world


def build_sun(scene):
    data = bpy.data.lights.new("SUN_tarde", "SUN")
    data.energy = SUN["strength"]
    data.color = SUN["color"]
    data.angle = math.radians(SUN["angle_deg"])
    obj = bpy.data.objects.new("SUN_tarde", data)
    scene.collection.objects.link(obj)
    obj.rotation_mode = "XYZ"
    obj.rotation_euler = [math.radians(a) for a in SUN["rot_deg"]]
    return obj


def build_reflector(scene, power_w=None):
    from mathutils import Vector
    data = bpy.data.lights.new("REBATEDOR", "AREA")
    data.shape = "SQUARE"
    data.size = REFLECTOR["size"]
    data.energy = REFLECTOR["power_w"] if power_w is None else power_w
    data.color = REFLECTOR["color"]
    obj = bpy.data.objects.new("REBATEDOR", data)
    scene.collection.objects.link(obj)
    obj.location = REFLECTOR["loc"]
    d = Vector(REFLECTOR["target"]) - Vector(REFLECTOR["loc"])
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = d.to_track_quat("-Z", "Y")
    obj.visible_camera = False
    obj.visible_glossy = False   # sem reflexo quadrado no olho/pele: so o preenchimento difuso
    return obj


def build_sand(scene):
    """Disco de areia r = 14 m, subdividido, com ondulacao grande (Displace) e material em 3 escalas."""
    import bmesh
    me = bpy.data.meshes.new("AREIA")
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=280, y_segments=280, size=SAND_RADIUS)
    # 'size' e meia-largura ou largura conforme a versao: normaliza para meia-largura = SAND_RADIUS
    half = max(abs(v.co.x) for v in bm.verts) or 1.0
    for v in bm.verts:
        v.co *= SAND_RADIUS / half
    # tira o que esta atras da camera (y < -6 m) para poupar memoria
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.y < -6.0], context="VERTS")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new("AREIA", me)
    scene.collection.objects.link(obj)
    # ondulacao grande (1-3 m, +-2,5 cm), plana sob os pes (raio < 1,2 m)
    tex = bpy.data.textures.new("TEX_areia_grande", "CLOUDS")
    tex.noise_scale = 1.6
    tex.noise_depth = 2
    vg = obj.vertex_groups.new(name="ondula")
    for v in me.vertices:
        r = math.hypot(v.co.x, v.co.y)
        w = min(max((r - 1.2) / 2.0, 0.0), 1.0)
        vg.add([v.index], w, "REPLACE")
    disp = obj.modifiers.new("ondulacao", "DISPLACE")
    disp.texture = tex
    disp.texture_coords = "LOCAL"
    disp.strength = 0.05
    disp.mid_level = 0.5
    disp.vertex_group = "ondula"
    obj.data.materials.append(M.sand())
    return obj


def build(scene, assets_dir, reflector_w=None):
    build_world(scene, assets_dir)
    sun = build_sun(scene)
    refl = build_reflector(scene, reflector_w)
    sand = build_sand(scene)
    return {"sun": sun, "reflector": refl, "sand": sand}
