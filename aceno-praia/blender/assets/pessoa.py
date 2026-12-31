"""Pessoa realista do aceno-praia: homem ~35 anos, 1,76 m, pele morena clara, cabelo curto escuro,
barba de 3 dias, camiseta de linho azul-clara. 100 % por codigo, licencas livres para uso comercial:

  * Base humana, esqueleto "default" (dedos, olhos, mandibula), olhos, sobrancelhas, cilios, dentes,
    lingua, cabelo-malha de base e roupa: MPFB 2.0.18 (MakeHuman para Blender, codigo GPL-3.0 — so a
    ferramenta) + pacotes de assets MakeHuman "makehuman_system_assets_cc0", "faceunits01" (52 face
    units ARKit) e "visemes02" — todos CC0 (conferido nos packs/*.json em 2026-12-30).
    O personagem gerado (malha/rig/texturas) e CC0; nada do GPL vai para o render.
  * Por cima (deste arquivo + lib/materials.py): pele em 3 escalas com SSS random walk, mascaras por
    zona (zona T, bochecha, labio, barba, rubor, vincos), barba de 3 dias e cabelo em fios (sistema de
    particulas Hair -> curvas do Cycles), olho procedural com cornea/umidade, linho com trama e rugas.

API do MPFB usada (lida no codigo-fonte 2.0.18 nesta sessao; o comportamento headless e HIPOTESE a
confirmar no 1o run — ver COMANDOS.md):
  HumanService.deserialize_from_dict(human_info, settings), FaceService.load_targets(...),
  FaceService.interpolate_targets(basemesh), LocationService.get_user_data(), AssetService.update_all_asset_lists().
"""
import importlib
import json
import math
import os
import sys
import zipfile

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER_DIR = os.path.dirname(HERE)
PROJECT_DIR = os.path.dirname(BLENDER_DIR)
if BLENDER_DIR not in sys.path:
    sys.path.insert(0, BLENDER_DIR)

from lib import materials as M  # noqa: E402

MPFB_ZIP = "add-on-mpfb-v2.0.18.zip"
PACKS = ["makehuman_system_assets_cc0.zip", "faceunits01.zip", "visemes02.zip"]
PACK_MARKER = ".aceno_packs_v1"

# ------------------------------------------------------------------ ficha do personagem
PERSON = {
    "height_m": 1.76,
    # MakeHuman: idade 0,5 = 25 anos, 1,0 = 90 anos -> 35 anos = 0,5 + 10/65*0,5 = 0,577
    "phenotype": {"gender": 1.0, "age": 0.577, "muscle": 0.56, "weight": 0.52, "proportions": 0.62,
                  "height": 0.55, "cupsize": 0.5, "firmness": 0.5,
                  "race": {"caucasian": 0.55, "african": 0.25, "asian": 0.20}},   # morena clara (Brasil)
    "rig": "default",
    "eyes": "high-poly/high-poly.mhclo",
    "eyebrows": "eyebrow001/eyebrow001.mhclo",
    "eyelashes": "eyelashes01/eyelashes01.mhclo",
    "teeth": "teeth_base/teeth_base.mhclo",
    "tongue": "tongue01/tongue01.mhclo",
    "hair": "short02/short02.mhclo",              # carregado (helpers do MPFB), mas fora do render
    "clothes": ["male_casualsuit06/male_casualsuit06.mhclo"],   # camiseta manga curta + jeans
    "skin_detail": "middleage_caucasian_male/middleage_lightskinned_male_diffuse.png",
    "eyes_settings": {   # olho castanho; cornea IOR 1,376, lisa (umidade)
        "IrisMajorColor": [0.10, 0.045, 0.018, 1.0], "IrisMinorColor": [0.035, 0.016, 0.007, 1.0],
        "IrisSection4Color": [0.010, 0.006, 0.004, 1.0], "EyeWhiteColor": [0.80, 0.74, 0.70, 1.0],
        "OuterLayerIOR": 1.376, "OuterLayerRoughness": 0.0, "PupilSize": 0.28,
    },
}

HAIR = {   # estilo.md secao 4
    # "length" = comprimento REAL do fio no topo (m). "normal"/"align"/"random" sao so a DIRECAO
    # (espaco do objeto: frente = -Y, tras = +Y, cima = +Z); _add_hair converte em velocidades.
    # BUG do 1o run: ps.hair_length so grava normal_factor (= comprimento/4); o normal_factor=1,0
    # escrito depois dava fios de 4 m (+ align/random em m). Barba: so no shader (pedido de 3 dias).
    "scalp": {"count": 12000, "children": 10, "length": 0.022, "diam": 0.00007, "tip": 0.3,
              "normal": 1.0, "align": (0.0, 0.35, -0.45), "random": 0.05, "clump": 0.25,
              "rough": 0.0012, "rough_end": 0.0025, "melanin": 0.92, "red": 0.24},   # 0,85 saiu ruivo sob luz (ficha 2)
}
HAIR_LEN_K = 4.0   # Blender: hair_length = 4 x |velocidade| (rna_particle: normfac = length / 4)

FACE_KEYS = ["jawOpen", "mouthSmileLeft", "mouthSmileRight", "cheekSquintLeft", "cheekSquintRight",
             "eyeSquintLeft", "eyeSquintRight", "eyeBlinkLeft", "eyeBlinkRight", "browInnerUp",
             "browOuterUpLeft", "browOuterUpRight", "mouthDimpleLeft", "mouthDimpleRight",
             "viseme_O", "viseme_I"]


# ------------------------------------------------------------------ MPFB headless

def _find_mpfb_pkg():
    import addon_utils
    for mod in addon_utils.modules(refresh=True):
        n = mod.__name__
        if n == "mpfb" or n.endswith(".mpfb"):
            return n
    return None


def ensure_mpfb(assets_dir):
    """Habilita a extensao MPFB e instala os packs CC0 na pasta de dados do usuario do MPFB."""
    import addon_utils
    pkg = _find_mpfb_pkg()
    if pkg is None:
        zip_path = os.path.join(assets_dir, MPFB_ZIP)
        print("[pessoa] MPFB nao encontrado; instalando de", zip_path)
        bpy.ops.extensions.package_install_files(repo="user_default", filepath=zip_path, enable_on_install=True)
        pkg = _find_mpfb_pkg()
    if pkg is None:
        raise RuntimeError("MPFB nao instalado (ver passo 'Instalar MPFB' do workflow)")
    if pkg not in bpy.context.preferences.addons:
        addon_utils.enable(pkg, default_set=True, persistent=True)
    services = importlib.import_module(pkg + ".services")
    LS = services.LocationService
    data_dir = LS.get_user_data()
    os.makedirs(data_dir, exist_ok=True)
    marker = os.path.join(data_dir, PACK_MARKER)
    if not os.path.exists(marker):
        for z in PACKS:
            zp = os.path.join(assets_dir, z)
            print("[pessoa] extraindo", zp, "->", data_dir)
            with zipfile.ZipFile(zp) as zf:
                zf.extractall(data_dir)
        open(marker, "w").write("ok\n")
    AS = services.AssetService
    AS.update_all_asset_lists()
    if hasattr(AS, "rescan_pack_metadata"):
        AS.rescan_pack_metadata()
    mods = {
        "pkg": pkg,
        "data_dir": data_dir,
        "HumanService": importlib.import_module(pkg + ".services.humanservice").HumanService,
        "FaceService": importlib.import_module(pkg + ".services.faceservice").FaceService,
        "TargetService": importlib.import_module(pkg + ".services.targetservice").TargetService,
    }
    print("[pessoa] MPFB ok:", pkg, "dados em", data_dir)
    return mods


def clear_scene():
    for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.armatures, bpy.data.materials,
                 bpy.data.cameras, bpy.data.lights, bpy.data.particles, bpy.data.curves):
        for idb in list(coll):
            coll.remove(idb)


# ------------------------------------------------------------------ geometria auxiliar

def _smooth(e0, e1, t):
    x = np.clip((t - e0) / (e1 - e0), 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def _rest_coords(obj, rig):
    """Posicoes na pose de repouso COM shape keys de fenotipo, sem modificadores (mesmo nr de vertices)."""
    old_pose = rig.data.pose_position if rig else None
    if rig:
        rig.data.pose_position = "REST"
    states = [(md, md.show_viewport) for md in obj.modifiers]
    for md, _ in states:
        md.show_viewport = False
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    ev = obj.evaluated_get(dg)
    n = len(ev.data.vertices)
    co = np.empty(n * 3, dtype=np.float32)
    ev.data.vertices.foreach_get("co", co)
    for md, s in states:
        md.show_viewport = s
    if rig:
        rig.data.pose_position = old_pose
    co = co.reshape(-1, 3)
    if n != len(obj.data.vertices):
        raise RuntimeError("rest coords: nr de vertices mudou (%d vs %d)" % (n, len(obj.data.vertices)))
    return co


def _set_point_attr(obj, name, values):
    me = obj.data
    if name in me.attributes:
        me.attributes.remove(me.attributes[name])
    values = np.asarray(values, dtype=np.float32)
    if values.ndim == 2:
        a = me.attributes.new(name, "FLOAT_VECTOR", "POINT")
        a.data.foreach_set("vector", values.ravel())
    else:
        a = me.attributes.new(name, "FLOAT", "POINT")
        a.data.foreach_set("value", values)


def _pack_uv(obj, values):
    """Grava valores por vertice em mapas UV extras (M.UV_PACK: nome -> (mapa, componente)).
    Mapas UV sobrevivem a Mask/Subsurf/Armature e o Cycles sempre os le; o mapa original do MakeHuman
    continua ativo para textura e render."""
    me = obj.data
    orig = me.uv_layers.active_render if hasattr(me.uv_layers, "active_render") else None
    orig = orig or next((u for u in me.uv_layers if u.active_render), None) or me.uv_layers.active
    nl = len(me.loops)
    vidx = np.empty(nl, dtype=np.int32)
    me.loops.foreach_get("vertex_index", vidx)
    layers = {}
    for key, arr in values.items():
        layer, comp = M.UV_PACK[key]
        layers.setdefault(layer, np.zeros((nl, 2), dtype=np.float32))[:, comp] = np.asarray(arr, dtype=np.float32)[vidx]
    for layer, data in layers.items():
        uv = me.uv_layers.get(layer) or me.uv_layers.new(name=layer, do_init=False)
        if uv is None:
            print("[pessoa] AVISO: sem espaco para o mapa UV", layer, "em", obj.name)
            continue
        uv.data.foreach_set("uv", data.ravel())
    if orig is not None:
        orig.active_render = True
        me.uv_layers.active = orig
    print("[pessoa] mapas UV empacotados em %s: %s (render: %s)" %
          (obj.name, sorted(layers), orig.name if orig else "?"))


def _report_packed(obj):
    """Confere no objeto AVALIADO (apos modificadores) que os dados chegam ao render."""
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    ev = obj.evaluated_get(dg).data
    names = [u.name for u in ev.uv_layers]
    attrs = [a.name for a in ev.attributes if a.name in ("rest_co", "m_beard", "m_scalp")]
    msg = "[pessoa] avaliado %s: uv=%s attrs=%s" % (obj.name, names, attrs)
    lay = ev.uv_layers.get("AC_pack2")
    if lay is not None:
        a = np.empty(len(lay.data) * 2, dtype=np.float32)
        lay.data.foreach_get("uv", a)
        a = a.reshape(-1, 2)
        msg += " | rest_z %.3f..%.3f, m_beard max %.2f (>0,5 em %d cantos)" % (
            a[:, 0].min(), a[:, 0].max(), a[:, 1].max(), int((a[:, 1] > 0.5).sum()))
    print(msg)


def _set_vgroup(obj, name, weights):
    vg = obj.vertex_groups.get(name) or obj.vertex_groups.new(name=name)
    idx = np.nonzero(weights > 1e-3)[0]
    for i in idx:
        vg.add([int(i)], float(weights[i]), "REPLACE")
    return vg


def _group_indices(obj, name):
    vg = obj.vertex_groups.get(name)
    if vg is None:
        return None
    gi = vg.index
    return np.array([v.index for v in obj.data.vertices if any(g.group == gi and g.weight > 0.5 for g in v.groups)])


def _key_delta(obj, name):
    sk = obj.data.shape_keys
    if not sk or name not in sk.key_blocks:
        return None
    kb = sk.key_blocks[name]
    ref = kb.relative_key or sk.reference_key
    n = len(obj.data.vertices)
    a = np.empty(n * 3, dtype=np.float32)
    b = np.empty(n * 3, dtype=np.float32)
    kb.data.foreach_get("co", a)
    ref.data.foreach_get("co", b)
    return (a - b).reshape(-1, 3)


# ------------------------------------------------------------------ marcos faciais e mascaras

def landmarks(body, rig, co):
    """Marcos em espaco local da malha (metros, pose de repouso)."""
    to_local = body.matrix_world.inverted() @ rig.matrix_world
    bones = rig.data.bones

    def bh(n):
        return np.array(to_local @ bones[n].head_local)

    eyeL, eyeR = bh("eye.L"), bh("eye.R")
    E = (eyeL + eyeR) / 2
    body_idx = _group_indices(body, "body")
    if body_idx is None or len(body_idx) < 1000:
        body_idx = np.arange(len(co))
    B = co[body_idx]

    def argmax_key(name):
        d = _key_delta(body, name)
        if d is None:
            return None
        mag = np.linalg.norm(d, axis=1)
        return co[int(np.argmax(mag))], float(mag.max())

    cl = argmax_key("mouthSmileLeft")
    cr = argmax_key("mouthSmileRight")
    jw = argmax_key("jawOpen")
    if cl and cr:
        cornerL, cornerR = cl[0], cr[0]
    else:  # fallback antropometrico
        cornerL = E + np.array([0.025, -0.01, -0.072])
        cornerR = E + np.array([-0.025, -0.01, -0.072])
    Mz = (cornerL[2] + cornerR[2]) / 2
    mid = B[(np.abs(B[:, 0]) < 0.004)]
    lip_front = mid[np.abs(mid[:, 2] - Mz) < 0.006]
    My = lip_front[:, 1].min() if len(lip_front) else min(cornerL[1], cornerR[1]) - 0.01
    Mo = np.array([0.0, My, Mz])
    nose_band = mid[(mid[:, 2] > Mz + 0.012) & (mid[:, 2] < E[2] - 0.005)]
    nose = nose_band[np.argmin(nose_band[:, 1])] if len(nose_band) else E + np.array([0, -0.03, -0.035])
    # queixo: pogonio = ponto mais a frente da linha media abaixo da boca (o maximo do jawOpen cai no
    # labio inferior, conferido no base.obj); menton = ponto mais baixo do queixo
    chin_band = mid[(mid[:, 2] > Mz - 0.07) & (mid[:, 2] < Mz - 0.02)]
    chin = chin_band[np.argmin(chin_band[:, 1])] if len(chin_band) else E + np.array([0, -0.01, -0.115])
    low_band = mid[(mid[:, 2] > Mz - 0.09) & (mid[:, 2] < Mz - 0.02) & (mid[:, 1] < chin[1] + 0.035)]
    chin_low = low_band[np.argmin(low_band[:, 2])] if len(low_band) else chin - np.array([0, 0, 0.02])
    eye_band = B[np.abs(B[:, 2] - E[2]) < 0.02]
    back_y = eye_band[:, 1].max()
    ear_band = B[(np.abs(B[:, 2] - (E[2] - 0.01)) < 0.02) & (B[:, 1] > E[1] + 0.04) & (B[:, 1] < back_y - 0.04)]
    if len(ear_band):
        ear = ear_band[np.argmax(np.abs(ear_band[:, 0]))]
        ear_x, ear_y, ear_z = abs(ear[0]), ear[1], ear[2]
    else:
        ear_x, ear_y, ear_z = 0.075, E[1] + 0.09, E[2] - 0.01
    top_z = B[:, 2].max()
    lm = {"E": E, "eyeL": eyeL, "eyeR": eyeR, "cornerL": cornerL, "cornerR": cornerR, "M": Mo,
          "nose": nose, "chin": chin, "chin_low": chin_low, "back_y": float(back_y), "ear_x": float(ear_x), "ear_y": float(ear_y),
          "ear_z": float(ear_z), "top_z": float(top_z), "min_z": float(B[:, 2].min())}
    print("[pessoa] marcos:", {k: (np.round(v, 4).tolist() if isinstance(v, np.ndarray) else round(v, 4))
                               for k, v in lm.items()})
    return lm


def zone_masks(co, lm):
    """Mascaras por vertice (0..1) a partir das posicoes de repouso. Todas as medidas em metros."""
    x, y, z = co[:, 0], co[:, 1], co[:, 2]
    ax = np.abs(x)
    E, Mo, nose, chin = lm["E"], lm["M"], lm["nose"], lm["chin"]
    cz = lm.get("chin_low", chin - np.array([0, 0, 0.02]))[2]     # menton (base do queixo)
    Ez, Mz = E[2], Mo[2]
    hw = abs(lm["cornerL"][0] - lm["cornerR"][0]) / 2 + 0.002
    ear_x, ear_y, ear_z = lm["ear_x"], lm["ear_y"], lm["ear_z"]

    head = _smooth(cz - 0.05, cz - 0.01, z)
    # orelha (justa: centro +-3 cm na vertical, +-3 cm em y)
    ear = _smooth(ear_x - 0.022, ear_x - 0.010, ax) * _smooth(0.034, 0.024, np.abs(z - ear_z)) * \
        _smooth(0.036, 0.024, np.abs(y - ear_y))
    body = 1.0 - head
    front = _smooth(ear_y + 0.012, ear_y - 0.004, y)
    face_front = _smooth(E[1] + 0.04, E[1] + 0.02, y)

    # still 1: elipse de +-10,5 mm pintava pele acima/abaixo do labio (mancha clara + fenda escura =
    # "buraco"). Vermelhao real: superior ~8,5 mm, inferior ~10 mm a partir da fenda.
    d_lip = (x / hw) ** 2 + ((z - Mz) / np.where(z > Mz, 0.0085, 0.0100)) ** 2
    lips = _smooth(1.15, 0.85, d_lip) * _smooth(Mo[1] + 0.018, Mo[1] + 0.008, y)

    # barba: linha superior diagonal (do bigode ao costeleta), inferior no pescoco
    x0, x1 = 0.03, max(ear_x - 0.012, 0.045)
    t = np.clip((ax - x0) / (x1 - x0), 0.0, 1.0)
    zb = np.where(ax <= x0, Mz + 0.017, (Mz + 0.022) + t * ((Ez - 0.012) - (Mz + 0.022)))
    up = _smooth(zb + 0.004, zb - 0.004, z)
    low = _smooth(cz - 0.035, cz - 0.015, z)                      # barba desce ~2,5 cm no pescoco
    beard = up * low * front * (1.0 - lips) * head * (1.0 - ear) * _smooth(ear_x - 0.004, ear_x - 0.016, ax)

    # zona T (testa + dorso/ponta do nariz)
    forehead = _smooth(Ez + 0.015, Ez + 0.025, z) * _smooth(Ez + 0.075, Ez + 0.06, z) * _smooth(0.06, 0.045, ax) * face_front
    nose_m = _smooth(0.02, 0.012, ax) * _smooth(Mz + 0.012, Mz + 0.02, z) * _smooth(Ez + 0.025, Ez + 0.012, z) * face_front
    tzone = np.maximum(forehead, nose_m)
    fore_lines = _smooth(Ez + 0.025, Ez + 0.035, z) * _smooth(Ez + 0.065, Ez + 0.055, z) * _smooth(0.045, 0.03, ax) * face_front

    # bochechas: elipse no plano frontal
    dch = ((ax - 0.045) / 0.024) ** 2 + ((z - (Ez - 0.035)) / 0.022) ** 2
    cheek = _smooth(1.3, 0.4, dch) * face_front

    # rubor: ponta do nariz + orelhas
    dn = np.linalg.norm(co - nose, axis=1)
    flush = np.maximum(_smooth(0.022, 0.006, dn), ear)

    # vincos: palpebras (anel 13-24 mm do centro do olho) + sob o queixo
    crease = np.zeros_like(z)
    for eye in (lm["eyeL"], lm["eyeR"]):
        r = np.sqrt((x - eye[0]) ** 2 + (z - eye[2]) ** 2)
        ring = _smooth(0.026, 0.018, r) * _smooth(0.010, 0.014, r) * face_front
        crease = np.maximum(crease, ring * 0.6)
    under_chin = _smooth(cz + 0.006, cz - 0.002, z) * _smooth(cz - 0.045, cz - 0.03, z) * \
        _smooth(chin[1] + 0.012, chin[1] + 0.025, y) * _smooth(0.05, 0.035, ax)
    crease = np.maximum(crease, under_chin * 0.5)

    # couro cabeludo: linha do cabelo varia da frente (alta) para a nuca (baixa)
    back_y = lm["back_y"]
    tt = np.clip((y - E[1]) / max(back_y - E[1], 0.05), -0.2, 1.2)
    zh = np.interp(tt, [-0.2, 0.15, 0.5, 0.8, 1.0, 1.2],
                   [Ez + 0.09, Ez + 0.068, Ez + 0.035, Ez - 0.01, Ez - 0.075, Ez - 0.075])
    zh = zh + 0.012 * _smooth(0.03, 0.055, ax) * (tt < 0.4)          # entradas nas temporas
    # laterais (ficha 2: tempora e lateral acima da orelha saiam carecas): a linha desce na tempora,
    # forma a costeleta na frente da orelha (ate ~2 cm abaixo do olho), contorna a orelha por cima
    # (a mascara da orelha recorta) e desce para a nuca
    zh_side = np.interp(tt, [-0.2, 0.15, 0.30, 0.36, 0.42, 0.68, 0.80, 1.0, 1.2],
                        [Ez + 0.09, Ez + 0.06, Ez + 0.025, Ez - 0.022, Ez + 0.018, Ez + 0.018,
                         Ez - 0.02, Ez - 0.075, Ez - 0.075])
    w_side = _smooth(0.050, 0.068, ax)
    zh = zh * (1.0 - w_side) + np.minimum(zh, zh_side) * w_side
    scalp = _smooth(zh - 0.004, zh + 0.006, z) * (1.0 - ear) * head * _smooth(Ez - 0.11, Ez - 0.09, z)
    hair_len = (0.28 + 0.72 * _smooth(Ez + 0.045, Ez + 0.085, z)) * (scalp > 0.01)

    return {"m_beard": beard, "m_lips": lips, "m_tzone": tzone, "m_cheek": cheek, "m_flush": flush,
            "m_crease": crease, "m_scalp": scalp, "m_body": body, "m_forehead": fore_lines,
            "hair_len": hair_len}


# ------------------------------------------------------------------ construcao

def _find_rig(basemesh):
    p = basemesh.parent
    while p is not None:
        if p.type == "ARMATURE":
            return p
        p = p.parent
    for o in bpy.data.objects:
        if o.type == "ARMATURE":
            return o
    raise RuntimeError("MPFB nao criou o esqueleto")


def _human_objects(rig):
    out = []
    stack = list(rig.children)
    while stack:
        o = stack.pop()
        out.append(o)
        stack.extend(o.children)
    return out


def _load_face_targets(mods, basemesh):
    FS, TS = mods["FaceService"], mods["TargetService"]
    try:
        FS.load_targets(basemesh, load_microsoft_visemes=False, load_meta_visemes=True, load_arkit_faceunits=True)
    except Exception as exc:  # noqa: BLE001 — fallback alvo a alvo
        print("[pessoa] FaceService.load_targets falhou (%s); carregando alvo a alvo" % exc)
        for name in FACE_KEYS:
            path = TS.target_full_path(name)
            if path:
                TS.load_target(basemesh, path, weight=0.0, name=name)
    keys = basemesh.data.shape_keys.key_blocks if basemesh.data.shape_keys else {}
    missing = [k for k in FACE_KEYS if k not in keys]
    if missing:
        print("[pessoa] AVISO: shape keys faltando:", missing)
    try:
        FS.interpolate_targets(basemesh)
    except Exception as exc:  # noqa: BLE001
        print("[pessoa] AVISO: interpolate_targets falhou:", exc)


def _move_modifier_first(obj, md):
    idx = list(obj.modifiers).index(md)
    try:
        obj.modifiers.move(idx, 0)
    except (AttributeError, TypeError):
        with bpy.context.temp_override(object=obj, active_object=obj):
            bpy.ops.object.modifier_move_to_index(modifier=md.name, index=0)


def _add_hair(obj, name, vg_density, vg_length, mat, p, seed):
    try:
        md = obj.modifiers.new(name, "PARTICLE_SYSTEM")
    except Exception as exc:  # noqa: BLE001
        print("[pessoa] AVISO: sistema de particulas indisponivel (%s); %s ignorado" % (exc, name))
        return None
    psys = md.particle_system
    ps = psys.settings or bpy.data.particles.new(name)
    psys.settings = ps
    ps.name = name
    ps.type = "HAIR"
    ps.use_advanced_hair = True
    ps.count = p["count"]
    ps.hair_step = 5
    ps.emit_from = "FACE"
    ps.use_emit_random = True
    ps.use_even_distribution = True
    # direcao nominal no topo da cabeca (normal = +Z) -> escala para o fio do topo medir p["length"]
    top = Vector((0.0, 0.0, p["normal"])) + Vector(p["align"])
    k = p["length"] / (HAIR_LEN_K * top.length)
    ps.normal_factor = p["normal"] * k
    ps.object_align_factor = tuple(a * k for a in p["align"])
    ps.factor_random = p["random"] * k
    ps.tangent_factor = 0.0
    if p["children"]:
        ps.child_type = "INTERPOLATED"
        ps.rendered_child_count = p["children"]
        for attr_name in ("child_percent", "child_nbr"):
            if hasattr(ps, attr_name):
                setattr(ps, attr_name, 2)
        ps.clump_factor = p["clump"]
        ps.clump_shape = -0.2
        ps.roughness_1 = p["rough"]
        ps.roughness_1_size = 1.0
        ps.roughness_endpoint = p["rough_end"]
        ps.roughness_end_shape = 1.0
    else:
        ps.child_type = "NONE"
        ps.roughness_1 = p["rough"]
    ps.render_type = "PATH"
    ps.display_step = 2
    ps.render_step = 3
    ps.display_percentage = 10
    ps.root_radius = 1.0
    ps.tip_radius = p["tip"]
    ps.radius_scale = p["diam"]
    ps.use_close_tip = True
    mats = list(obj.data.materials)
    if mat.name not in [m.name for m in mats if m]:
        obj.data.materials.append(mat)
    ps.material = [m.name if m else "" for m in obj.data.materials].index(mat.name) + 1
    psys.vertex_group_density = vg_density
    if vg_length:
        psys.vertex_group_length = vg_length
    psys.seed = seed
    _check_hair_length(obj, md.name, ps, p["length"])
    return psys


def _hair_lengths(obj, md_name):
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    ev = obj.evaluated_get(dg)
    ps = ev.modifiers[md_name].particle_system
    parts = ps.particles
    n = len(parts)
    out = []
    for i in range(0, n, max(1, n // 400)):
        hk = parts[i].hair_keys
        if len(hk) >= 2:
            out.append((Vector(hk[-1].co) - Vector(hk[0].co)).length)
    return np.array(out)


def _check_hair_length(obj, md_name, ps, target):
    """Mede o fio gerado (hair_keys) e corrige a escala se a conversao velocidade->comprimento mudar."""
    try:
        L = _hair_lengths(obj, md_name)
        if len(L) < 20:
            print("[pessoa] AVISO: nao medi o cabelo (%d fios com chaves)" % len(L))
            return
        p90 = float(np.percentile(L, 90))
        print("[pessoa] cabelo medido: mediana %.1f mm, p90 %.1f mm, max %.1f mm (alvo topo %.1f mm)" %
              (1000 * np.median(L), 1000 * p90, 1000 * L.max(), 1000 * target))
        r = target / max(p90, 1e-6)
        if r < 0.7 or r > 1.4:
            ps.normal_factor *= r
            ps.object_align_factor = tuple(a * r for a in ps.object_align_factor)
            ps.factor_random *= r
            L = _hair_lengths(obj, md_name)
            print("[pessoa] AVISO: cabelo reescalado x%.3f -> p90 %.1f mm, max %.1f mm" %
                  (r, 1000 * np.percentile(L, 90), 1000 * L.max()))
        if L.max() > 0.08:
            raise RuntimeError("cabelo com fio de %.0f mm (> 80 mm): abortando a ficha" % (1000 * L.max()))
    except RuntimeError:
        raise
    except Exception as exc:  # noqa: BLE001
        print("[pessoa] AVISO: medicao do cabelo falhou:", exc)


def build(assets_dir, with_hair=True):
    """Cria a pessoa. Retorna dict com rig, body, objs, landmarks, C (canonico->armature), escala."""
    mods = ensure_mpfb(assets_dir)
    HS = mods["HumanService"]

    info = HS._create_default_human_info_dict()
    info.update({k: PERSON[k] for k in ("rig", "eyes", "eyebrows", "eyelashes", "teeth", "tongue", "hair", "clothes")})
    info["phenotype"] = PERSON["phenotype"]
    info["name"] = "aceno"
    info["skin_material_type"] = "NONE"
    info["eyes_material_type"] = "PROCEDURAL_EYES"
    info["eyes_material_settings"] = PERSON["eyes_settings"]
    info["clothes_material_type"] = "MAKESKIN"
    settings = HS.get_default_deserialization_settings()
    settings.update({"subdiv_levels": 1, "load_clothes": True, "feet_on_ground": True, "scale": 0.1})
    body = HS.deserialize_from_dict(info, settings)
    rig = _find_rig(body)
    print("[pessoa] criado:", body.name, "rig", rig.name, "verts", len(body.data.vertices))

    _load_face_targets(mods, body)

    # orientacao canonica: pessoa olha para -Y, direita dela em -X
    bones = rig.data.bones
    head_y = bones["head"].head_local.y
    eye_y = (bones["eye.L"].head_local.y + bones["eye.R"].head_local.y) / 2
    fwd = Vector((0, -1, 0)) if eye_y < head_y else Vector((0, 1, 0))
    right = Vector((-1, 0, 0)) if bones["upperarm01.R"].head_local.x < 0 else Vector((1, 0, 0))
    C = Matrix(((-right.x, -fwd.x, 0), (-right.y, -fwd.y, 0), (0, 0, 1)))   # canonico -> armature
    if any(abs(C[r][c] - (1.0 if r == c else 0.0)) > 1e-6 for r in range(3) for c in range(3)):
        print("[pessoa] AVISO: MPFB fora da orientacao canonica; aplicando C =", C)

    co = _rest_coords(body, rig)
    lm = landmarks(body, rig, co)
    height_local = lm["top_z"] - lm["min_z"]
    s = PERSON["height_m"] / height_local
    print("[pessoa] altura MPFB %.4f m -> escala %.4f" % (height_local, s))

    masks = zone_masks(co, lm)
    # fios so na pele visivel (o basemesh tem geometria auxiliar escondida, ex.: helper de cabelo)
    body_idx = _group_indices(body, "body")
    if body_idx is not None and len(body_idx) > 1000:
        bw = np.zeros(len(co), dtype=np.float32)
        bw[body_idx] = 1.0
        for k in ("m_beard", "m_scalp", "hair_len"):
            masks[k] = masks[k] * bw
    _set_point_attr(body, "rest_co", co)
    for k, v in masks.items():
        if k.startswith("m_"):
            _set_point_attr(body, k, v)
    pack = {"rest_x": co[:, 0], "rest_y": co[:, 1], "rest_z": co[:, 2]}
    pack.update({k: v for k, v in masks.items() if k.startswith("m_")})
    _pack_uv(body, pack)
    _set_vgroup(body, "barba", masks["m_beard"])
    _set_vgroup(body, "couro", masks["m_scalp"])
    _set_vgroup(body, "comprimento", masks["hair_len"])

    objs = _human_objects(rig)
    _materials(body, objs, mods, lm)

    _report_packed(body)
    if with_hair:
        hp = HAIR["scalp"]
        _add_hair(body, "CABELO", "couro", "comprimento",
                  M.hair("MAT_cabelo", hp["melanin"], hp["red"], 0.30, 0.30), hp, seed=11)
        # barba de 3 dias (1,0-1,5 mm) fica no shader da pele (sombra + pontos + bump), sem fios

    # mundo: escala para 1,76 m e orientacao canonica
    rig.matrix_world = Matrix.Translation((0, 0, 0)) @ (C.transposed().to_4x4()) @ Matrix.Scale(s, 4)
    bpy.context.view_layer.update()
    return {"rig": rig, "body": body, "objs": objs, "lm": lm, "C": C, "scale": s, "mods": mods}


def _materials(body, objs, mods, lm):
    detail_img, detail_mean = None, None
    for root in (mods["data_dir"],):
        p = os.path.join(root, "skins", PERSON["skin_detail"])
        if os.path.exists(p):
            detail_img = bpy.data.images.load(p, check_existing=True)
            px = np.empty(detail_img.size[0] * detail_img.size[1] * 4, dtype=np.float32)
            detail_img.pixels.foreach_get(px)
            px = px.reshape(-1, 4)[::7]
            ok = px[:, 3] > 0.5
            lum = px[ok, :3] @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
            detail_mean = float(lum.mean()) if len(lum) else 0.5
            print("[pessoa] textura de detalhe:", p, "media", round(detail_mean, 3))
    skin = M.skin(lm, detail_img, detail_mean)
    me = body.data
    if len(me.materials) == 0:
        me.materials.append(skin)
    for i in range(len(me.materials)):
        me.materials[i] = skin

    for o in objs:
        if o.type != "MESH" or o == body:
            continue
        n = o.name.lower()
        mats = [ms.material for ms in o.material_slots if ms.material]
        if "high-poly" in n or n.endswith(".eyes"):
            # olho proprio: o PROCEDURAL_EYES do MPFB quebra no 5.3 (sockets) e a cornea com
            # Transmission bloqueia a luz direta (caustics off) -> esclera escura e sem reflexo
            eye_mat = M.eye()
            if len(o.data.materials) == 0:
                o.data.materials.append(eye_mat)
            for i in range(len(o.data.materials)):
                o.data.materials[i] = eye_mat
            print("[pessoa] olho procedural proprio em", o.name)
        elif "eyebrow" in n:
            for m in mats:
                M.tint_existing(m, (0.45, 0.40, 0.38), 0.5)
        elif "eyelash" in n:
            for m in mats:
                M.tint_existing(m, (0.35, 0.32, 0.30), 0.45)
        elif "teeth" in n:
            for m in mats:
                M.tint_existing(m, (0.92, 0.88, 0.80), 0.25)
        elif "short02" in n or ".hair" in n or n.endswith("hair"):
            for m in mats:
                M.tint_existing(m, (0.22, 0.18, 0.16), 0.70)
            # ficha 1: a malha short02 (~1-2 cm acima do couro, franja baixa) virava capacete e
            # escondia os fios -> fora do render. Base escura = couro tingido (m_scalp) no shader da pele.
            o.hide_render = True
        elif "casualsuit" in n or "clothes" in n:
            imgs = {}
            for m in mats:
                if not m.use_nodes:
                    continue
                for nd in m.node_tree.nodes:
                    if nd.type == "TEX_IMAGE" and nd.image:
                        key = nd.image.name.lower()
                        if "normal" in key:
                            imgs["normal"] = nd.image
                        elif "_ao" in key:
                            continue
                        else:
                            imgs.setdefault("diffuse", nd.image)
            cloth = M.linen_and_denim(imgs)
            for i in range(len(o.data.materials)):
                o.data.materials[i] = cloth
            try:
                rc = _rest_coords(o, _find_rig(body))
                _set_point_attr(o, "rest_co", rc)
                _pack_uv(o, {"rest_x": rc[:, 0], "rest_y": rc[:, 1], "rest_z": rc[:, 2]})
            except RuntimeError as exc:
                print("[pessoa] AVISO roupa sem rest_co:", exc)
            # rugas grandes do linho: comprimento de onda 8-15 cm, amplitude 5-15 mm, para fora do corpo
            tex = bpy.data.textures.new("TEX_rugas_linho", "CLOUDS")
            tex.noise_scale = 0.07
            tex.noise_depth = 1
            d = o.modifiers.new("rugas_grandes", "DISPLACE")
            d.texture = tex
            d.texture_coords = "LOCAL"     # antes do Armature = coordenada de repouso (nao nada)
            d.strength = 0.018
            d.mid_level = 0.35
            _move_modifier_first(o, d)
            rig = _find_rig(body)
            _shirt_folds(o, rig, body)
            _mask_skin_under_shirt(body, rig, o)


def _bone_head_local(rig, body, name):
    return np.array((body.matrix_world.inverted() @ rig.matrix_world) @ rig.data.bones[name].head_local)


def _shirt_folds(shirt, rig, body):
    """Dobras de pano de verdade (geometria), still 1: "camiseta lisa demais".
    Geometry Nodes depois do Armature: subdivide 1x (aresta 1,8 -> 0,9 cm) e empurra para FORA (nunca
    para dentro -> nao abre buraco para a pele) uma altura h(rest_co) em metros:
      * cintura: dobras de compressao horizontais, comprimento de onda 4,5 cm, 3-10 mm;
      * tronco: drapeado diagonal grande, 11 cm, 2-13 mm (estilo.md: grandes 8-15 cm / 5-15 mm);
      * braco direito levantado: dobras de tensao irradiando da axila para peito/ombro, ate 13 mm,
        com peso 'braco' (0 = braco abaixado, 1 = no alto; keyframes em animate()).
    So na camiseta (UV V >= 0,59 no atlas do male_casualsuit06), nunca no jeans."""
    ng = bpy.data.node_groups.new("GN_rugas_linho", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    s_arm = ng.interface.new_socket(name="braco", in_out="INPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    gi = ng.nodes.new("NodeGroupInput")
    go = ng.nodes.new("NodeGroupOutput")
    sub = ng.nodes.new("GeometryNodeSubdivideMesh")
    sub.inputs["Level"].default_value = 1
    ng.links.new(gi.outputs[0], sub.inputs["Mesh"])

    def named(name):
        n = ng.nodes.new("GeometryNodeInputNamedAttribute")
        n.data_type = "FLOAT_VECTOR"
        n.inputs["Name"].default_value = name
        return n.outputs["Attribute"]

    P = named("rest_co")
    x, y, z = M.sep_xyz(ng, P)[:3]
    V = M.sep_xyz(ng, named("UVMap"))[1]
    shirt_m = M.smooth(ng, V, 0.575, 0.595)
    n1 = M.noise(ng, P, 6.0, 2.0, 0.5)
    n2 = M.noise(ng, M.vmath(ng, "ADD", P, (1.7, 4.2, 0.3)), 9.0, 2.0, 0.5)
    tau = 2.0 * math.pi

    def outward(phase):                               # 0..1, crista estreita + vale largo (cara de dobra)
        u = M.math_(ng, "MULTIPLY", M.math_(ng, "ADD", M.math_(ng, "SINE", phase), 1.0), 0.5)
        return M.math_(ng, "MULTIPLY", u, u)

    # cintura
    ph_w = M.math_(ng, "MULTIPLY", M.math_(ng, "ADD", z, M.centered(ng, n1, 0.03)), tau / 0.045)
    m_w = M.math_(ng, "MULTIPLY", M.smooth(ng, z, 0.93, 0.99), M.smooth(ng, z, 1.22, 1.14))
    h = M.math_(ng, "MULTIPLY", outward(ph_w), M.math_(ng, "MULTIPLY", m_w, M.mix_f(ng, n2, 0.003, 0.010)))
    # drapeado diagonal grande
    diag = M.math_(ng, "ADD", M.math_(ng, "MULTIPLY", x, 0.55), z)
    ph_d = M.math_(ng, "MULTIPLY", M.math_(ng, "ADD", diag, M.centered(ng, n1, 0.06)), tau / 0.11)
    m_d = M.math_(ng, "MULTIPLY", M.smooth(ng, z, 0.95, 1.05), M.smooth(ng, z, 1.45, 1.35))
    h = M.math_(ng, "ADD", h, M.math_(ng, "MULTIPLY", outward(ph_d),
                                      M.math_(ng, "MULTIPLY", m_d, M.mix_f(ng, M.smooth(ng, n2, 0.3, 0.7), 0.002, 0.013))))
    # tensao da axila direita (pessoa olha -Y; direita dela = -X)
    sh = _bone_head_local(rig, body, "upperarm01.R")
    ax, az = float(sh[0]) + 0.025, float(sh[2]) - 0.12      # axila: 2,5 cm para dentro, 12 cm abaixo do ombro
    dx = M.math_(ng, "SUBTRACT", x, ax)
    dz = M.math_(ng, "SUBTRACT", z, az)
    r = M.math_(ng, "SQRT", M.math_(ng, "ADD", M.math_(ng, "MULTIPLY", dx, dx), M.math_(ng, "MULTIPLY", dz, dz)))
    ang = M.math_(ng, "ARCTAN2", dz, dx)
    ph_t = M.math_(ng, "ADD", M.math_(ng, "MULTIPLY", ang, 9.0), M.centered(ng, n1, 3.0))
    m_t = M.math_(ng, "MULTIPLY", M.smooth(ng, r, 0.03, 0.07), M.smooth(ng, r, 0.30, 0.18))
    m_t = M.math_(ng, "MULTIPLY", m_t, M.smooth(ng, dx, -0.03, 0.01))            # so para dentro do tronco
    a_t = M.math_(ng, "MULTIPLY", gi.outputs[s_arm.identifier], 0.013)
    h = M.math_(ng, "ADD", h, M.math_(ng, "MULTIPLY", outward(ph_t), M.math_(ng, "MULTIPLY", m_t, a_t)))
    h = M.math_(ng, "MULTIPLY", h, shirt_m)

    nrm = ng.nodes.new("GeometryNodeInputNormal")
    off = M.vmath(ng, "SCALE", nrm.outputs[0], scale=h)
    sp = ng.nodes.new("GeometryNodeSetPosition")
    ng.links.new(sub.outputs["Mesh"], sp.inputs["Geometry"])
    ng.links.new(off, sp.inputs["Offset"])
    ng.links.new(sp.outputs["Geometry"], go.inputs[0])

    md = shirt.modifiers.new("rugas_gn", "NODES")
    md.node_group = ng
    names = [m.name for m in shirt.modifiers]
    target = names.index("Armature") + 1 if "Armature" in names else len(names) - 1
    try:
        shirt.modifiers.move(len(names) - 1, target)
    except (AttributeError, TypeError):
        with bpy.context.temp_override(object=shirt, active_object=shirt):
            bpy.ops.object.modifier_move_to_index(modifier=md.name, index=target)
    shirt["rugas_socket"] = s_arm.identifier
    print("[pessoa] dobras GN na camiseta: axila rest (%.3f, %.3f); pilha %s" %
          (ax, az, [m.name for m in shirt.modifiers]))
    return md


def _mask_skin_under_shirt(body, rig, shirt, max_gap=0.04, edge_margin=0.03):
    """Still 1: pele do braco/axila atravessava a manga com o braco levantado. Esconde (Mask do MPFB,
    grupo Delete.<roupa>) os vertices da pele que estao COBERTOS pela camiseta na pose de repouso:
    ponto mais proximo da roupa a < 4 cm, do lado de fora da pele, e a > 3 cm de qualquer borda da
    roupa (barra/manga/gola) -> nao abre buraco visivel pela abertura da manga."""
    from mathutils.bvhtree import BVHTree
    from mathutils.kdtree import KDTree
    vg = next((g for g in body.vertex_groups if g.name.startswith("Delete.")), None)
    if vg is None:
        print("[pessoa] AVISO: sem grupo Delete.* na pele; mascara da manga ignorada")
        return 0
    bco = _rest_coords(body, rig)
    sco = np.array([d.vector[:] for d in shirt.data.attributes["rest_co"].data], dtype=np.float64)
    polys = [tuple(p.vertices) for p in shirt.data.polygons]
    bvh = BVHTree.FromPolygons([tuple(v) for v in sco], polys)
    ecount = {}
    for p in shirt.data.polygons:
        for e in p.edge_keys:
            ecount[e] = ecount.get(e, 0) + 1
    border = sorted({i for e, c in ecount.items() if c == 1 for i in e})
    kd = KDTree(len(border))
    for k, i in enumerate(border):
        kd.insert(sco[i], k)
    kd.balance()
    # so na regiao da camiseta (tronco/ombro/braco), nunca pescoco/rosto/maos
    body_idx = _group_indices(body, "body")
    cand = np.zeros(len(bco), dtype=bool)
    if body_idx is not None:
        cand[body_idx] = True
    cand &= (bco[:, 2] > 0.95) & (bco[:, 2] < 1.50)
    gi = vg.index
    already = np.zeros(len(bco), dtype=bool)
    for v in body.data.vertices:
        for g in v.groups:
            if g.group == gi and g.weight > 0.5:
                already[v.index] = True
    add = []
    for i in np.nonzero(cand & ~already)[0]:
        loc, nrm, fi, dist = bvh.find_nearest(Vector(bco[i]), max_gap)
        if loc is None:
            continue
        if (loc - Vector(bco[i])).dot(nrm) < -0.002 and dist > 0.004:
            continue                                     # pele por fora da roupa: nao esconder
        _, _, dmin = kd.find(loc)
        if dmin < edge_margin:
            continue
        add.append(int(i))
    if add:
        vg.add(add, 1.0, "REPLACE")
    print("[pessoa] pele sob a camiseta escondida: +%d vertices (ja havia %d)" % (len(add), int(already.sum())))
    return len(add)


# ------------------------------------------------------------------ animacao (FK proprio, sem depender do roll dos ossos)

def _inout(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def _ramp(f, f0, f1):
    return _inout((f - f0) / float(f1 - f0))


def wave_s(f, fps=24):
    """Mesma funcao do previs/gen_anim.py: +1 = mao no ponto mais a esquerda do quadro."""
    t = f / float(fps)
    if t < 3.0 or t > 7.0:
        return 0.0
    env = _ramp(f, 72, 78) * (1 - _ramp(f, 162, 168))
    return env * math.sin(2 * math.pi * (t - 3.0))


def _rot_axis(axis, deg):
    return Quaternion(Vector(axis).normalized(), math.radians(deg)).to_matrix()


def _frame_from(y, a):
    """Base ortonormal [a', y, a' x y] (colunas)."""
    y = Vector(y).normalized()
    a = (Vector(a) - y * Vector(a).dot(y)).normalized()
    return Matrix((a, y, a.cross(y))).transposed()


def _swing(u, v):
    u, v = Vector(u).normalized(), Vector(v).normalized()
    return u.rotation_difference(v).to_matrix()


def _signed_angle(a, b, axis):
    axis = Vector(axis).normalized()
    a = (Vector(a) - axis * Vector(a).dot(axis)).normalized()
    b = (Vector(b) - axis * Vector(b).dot(axis)).normalized()
    return math.atan2(axis.dot(a.cross(b)), max(min(a.dot(b), 1.0), -1.0))


def _compose(rot3, head):
    m = rot3.to_4x4()
    m.translation = head
    return m


class RigFK:
    def __init__(self, rig):
        self.rig = rig
        bones = rig.data.bones
        self.rest = {b.name: b.matrix_local.copy() for b in bones}
        self.parent = {b.name: (b.parent.name if b.parent else None) for b in bones}
        self.order = []

        def walk(b):
            self.order.append(b.name)
            for c in b.children:
                walk(c)
        for b in bones:
            if b.parent is None:
                walk(b)

    def solve(self, custom):
        poses, basis = {}, {}
        for n in self.order:
            p = self.parent[n]
            inh = self.rest[n].copy() if p is None else poses[p] @ self.rest[p].inverted() @ self.rest[n]
            des = custom[n](inh, poses) if n in custom else inh
            poses[n] = des
            basis[n] = inh.inverted() @ des
        return poses, basis

    def rest_rot(self, n):
        return self.rest[n].to_3x3()


def _finger_bones(rig, side):
    out = {}
    for i in range(1, 6):
        for j in range(1, 4):
            n = "finger%d-%d.%s" % (i, j, side)
            if n in rig.data.bones:
                out[(i, j)] = n
    return out


def animate(person, anim, cam_pos_world, fps=24):
    """Keyframes de esqueleto (240 quadros) a partir de previs/anim.json + extras:
    torcao do antebraco (pronacao/supinacao), reacao do tronco/peso, dedos com overlap,
    clavicula, olhar na lente com microsacadas. cam_pos_world(f) -> Vector (mundo)."""
    rig, C = person["rig"], person["C"]
    fk = RigFK(rig)
    W2A = rig.matrix_world.inverted()          # mundo -> espaco do armature (inclui escala)
    can = lambda v: C @ Vector(v)              # canonico -> armature (direcoes)
    keys = anim["keyframes"]
    n_frames = len(keys)
    wr_series = [k["wrist_r"][1] for k in keys]

    def wr_at(fr):
        fr = min(max(fr, 0.0), n_frames - 1.0)
        i = int(math.floor(fr))
        j = min(i + 1, n_frames - 1)
        return wr_series[i] + (wr_series[j] - wr_series[i]) * (fr - i)

    def d_frontal(phi, side):
        p = math.radians(phi)
        return Vector((-side * math.sin(p), 0.0, -math.cos(p)))

    rest_palm = {}
    fingers = {s: _finger_bones(rig, s) for s in ("R", "L")}
    spread_sign = {}
    for s, sgn in (("R", -1.0), ("L", 1.0)):
        w = fk.rest["wrist.%s" % s].translation
        f3 = fk.rest[fingers[s][(3, 1)]].translation
        f2 = fk.rest[fingers[s][(2, 1)]].translation
        f5 = fk.rest[fingers[s][(5, 1)]].translation
        rest_palm[s] = (sgn * (f3 - w).cross(f2 - f5)).normalized()
        for (i, j), n in fingers[s].items():
            if j != 1:
                continue
            y0 = fk.rest[n].to_3x3().col[1]
            away = fk.rest[n].translation - f3
            spread_sign[n] = 1.0 if rest_palm[s].cross(y0).dot(away) >= 0 else -1.0

    rng = np.random.RandomState(7)
    sacc_t = np.cumsum(rng.uniform(24, 44, size=20))          # microsacadas a cada 1-1,8 s
    sacc_v = rng.uniform(-0.8, 0.8, size=(21, 2))

    def saccade(f):
        k = int(np.searchsorted(sacc_t, f))
        prev = sacc_v[max(k - 1, 0)] if k > 0 else sacc_v[0]
        cur = sacc_v[k]
        t0 = sacc_t[k - 1] if k > 0 else -10
        u = min(max((f - t0) / 2.0, 0.0), 1.0)                 # transicao em 2 quadros
        return prev + (cur - prev) * u

    relaxed = {1: (5, 8, 8), 2: (9, 20, 12), 3: (12, 22, 14), 4: (14, 24, 15), 5: (17, 26, 16)}
    open_ = {1: (2, 3, 3), 2: (2, 4, 3), 3: (2, 4, 3), 4: (3, 5, 3), 5: (4, 6, 4)}
    spread_top = {1: 14.0, 2: 5.0, 3: 0.0, 4: 4.0, 5: 9.0}
    lag = {1: 1.0, 2: 1.0, 3: 1.3, 4: 1.6, 5: 2.0}

    anim_bones = set()
    for f in range(n_frames):
        k = keys[f]
        t = f / float(fps)
        sh, el, wr = k["shoulder_r"][1], k["elbow_r"][1], k["wrist_r"][1]
        w = min(max((sh - 6.0) / (72.0 - 6.0), 0.0), 1.0)
        breath = k["chest_lift_m"] / 0.01                       # 0..1
        ws2 = wave_s(f - 2, fps)
        cam_a = W2A @ cam_pos_world(f)
        custom = {}

        # --- raiz: balanco postural 0,5-1 cm (0,23 / 0,17 Hz) + quadril desloca 0,7 cm com o braco
        sway = Vector((0.006 * math.sin(2 * math.pi * 0.23 * t) - 0.007 * w,
                       0.003 * math.sin(2 * math.pi * 0.17 * t + 1.1), 0.0))

        def root_fn(inh, poses, sway=sway):
            m = inh.copy()
            m.translation = inh.translation + W2A.to_3x3() @ sway
            return m
        custom["root"] = root_fn

        # --- coluna: inclina 1,5 graus para a esquerda da pessoa com o braco no alto + respiracao
        lean = 1.5 * w
        spines = [n for n in ("spine05", "spine04", "spine03", "spine02", "spine01") if n in fk.rest]

        def spine_fn_factory(name):
            upper = name in ("spine02", "spine01")

            def fn(inh, poses):
                r = _rot_axis(can((0, 1, 0)), lean / len(spines))
                if upper:
                    r = _rot_axis(can((-1, 0, 0)), 0.5 * breath) @ r
                return _compose(r @ inh.to_3x3(), inh.translation)
            return fn
        for n in spines:
            custom[n] = spine_fn_factory(n)

        # --- clavicula sobe com o braco (8 graus) e com a respiracao
        def clav_factory(side_s, side, amount):
            def fn(inh, poses):
                r = _rot_axis(can((0, side, 0)), amount)
                return _compose(r @ inh.to_3x3(), inh.translation)
            return fn
        custom["clavicle.R"] = clav_factory("R", 1.0, 8.0 * w + 0.8 * breath)
        custom["clavicle.L"] = clav_factory("L", -1.0, 0.8 * breath)

        # --- bracos
        def arm_targets(side_s, side, sh_, el_, wr_, w_):
            psi = math.radians(2.0 + 10.0 * w_)          # braco um pouco a frente do plano do corpo
            d_up = (d_frontal(sh_, side) * math.cos(psi) + Vector((0, -math.sin(psi), 0))).normalized()
            b_s = Vector((0, -1, 0)) - d_up * Vector((0, -1, 0)).dot(d_up)
            df = d_frontal(sh_ + el_, side)
            b_f = df - d_up * df.dot(d_up)
            bend = (b_s.normalized() * (1 - w_) + (b_f.normalized() if b_f.length > 1e-6 else b_s.normalized()) * w_).normalized()
            th = math.radians(el_ + 6.0 * (1 - w_))       # cotovelo relaxado ~10 graus em repouso
            d_fore = (d_up * math.cos(th) + bend * math.sin(th)).normalized()
            d_hand = (_rot_axis((0, side, 0), wr_) @ d_fore).normalized()
            return d_up, bend, d_fore, d_hand

        def palm_target(side, w_, hand_pos_a, wobble):
            palm_rest = can(Vector((side, 0.3, 0.0)).normalized())
            to_cam = (cam_a - hand_pos_a).normalized()
            p = palm_rest.slerp(to_cam, w_) if hasattr(palm_rest, "slerp") else (palm_rest * (1 - w_) + to_cam * w_)
            return p.normalized(), wobble

        for side_s, side in (("R", 1.0), ("L", -1.0)):
            if side_s == "R":
                sh_, el_, wr_, w_ = sh, el, wr, w
            else:
                sh_ = 6.0 + 0.6 * math.sin(2 * math.pi * t / 3.7) + 1.5 * w
                el_, wr_, w_ = 4.0 + 1.0 * math.sin(2 * math.pi * t / 4.3 + 0.7), 0.0, 0.0
            d_up, bend, d_fore, d_hand = [can(v) for v in arm_targets(side_s, side, sh_, el_, wr_, w_)]
            ua, la1, la2, wrn = ("upperarm01.%s" % side_s, "lowerarm01.%s" % side_s,
                                 "lowerarm02.%s" % side_s, "wrist.%s" % side_s)
            ext = math.radians(10.0 * w_)
            state = {}

            def ua_fn(inh, poses, n=ua, d_up=d_up, bend=bend):
                r0 = fk.rest_rot(n)
                a0 = can((0, -1, 0))
                R = _frame_from(d_up, bend) @ _frame_from(r0.col[1], a0).transposed()
                return _compose(R @ r0, inh.translation)

            def la1_fn(inh, poses, n=la1, d_fore=d_fore, side=side, side_s=side_s, w_=w_, state=state):
                y = inh.to_3x3().col[1]
                rot = _swing(y, d_fore) @ inh.to_3x3()
                delta = rot @ fk.rest_rot(n).transposed()
                palm_now = delta @ rest_palm[side_s]
                hand_pos = inh.translation + d_fore * fk.rig.data.bones[n].length * 2
                pt, _ = palm_target(side, w_, hand_pos, 0)
                pt = _rot_axis(d_fore, 7.0 * ws2 * w_) @ pt                  # pronacao no aceno (atraso 2 q)
                tau = math.degrees(_signed_angle(palm_now, pt, d_fore))
                state["tau"], state["palm_t"] = tau, pt
                rot = _rot_axis(d_fore, 0.4 * tau) @ rot
                return _compose(rot, inh.translation)

            def la2_fn(inh, poses, state=state):
                y = inh.to_3x3().col[1]
                return _compose(_rot_axis(y, 0.6 * state.get("tau", 0.0)) @ inh.to_3x3(), inh.translation)

            def wr_fn(inh, poses, n=wrn, d_hand=d_hand, side_s=side_s, state=state, ext=ext):
                pt = state.get("palm_t", rest_palm[side_s])
                dh = (d_hand * math.cos(ext) - pt * math.sin(ext)).normalized()   # extensao leve do punho
                r0 = fk.rest_rot(n)
                R = _frame_from(dh, pt) @ _frame_from(r0.col[1], rest_palm[side_s]).transposed()
                rot = R @ r0
                state["palm_now"] = (rot @ r0.transposed()) @ rest_palm[side_s]
                return _compose(rot, inh.translation)

            custom[ua], custom[la1], custom[la2], custom[wrn] = ua_fn, la1_fn, la2_fn, wr_fn

            for (i, j), n in fingers[side_s].items():
                flex = relaxed[i][j - 1] * (1 - w_) + open_[i][j - 1] * w_
                trail = 0.0
                if side_s == "R" and j <= 2:
                    trail = max(-6.0, min(6.0, 0.3 * wr_at(f - lag[i]))) * (1.0 if j == 1 else 0.4)
                    flex += 2.5 * abs(wave_s(f - lag[i], fps)) * (j == 2)
                spread = (spread_top[i] * w_ + 0.3 * spread_top[i] * (1 - w_)) if j == 1 else 0.0

                def fin_fn(inh, poses, n=n, flex=flex, trail=trail, spread=spread, side=side, side_s=side_s, j=j, state=state):
                    rot = inh.to_3x3()
                    palm = state.get("palm_now", rest_palm[side_s])
                    y = rot.col[1]
                    kx = y.cross(palm)
                    if kx.length > 1e-6:
                        rot = _rot_axis(kx, flex) @ rot
                    if j == 1 and spread:
                        rot = _rot_axis(palm, spread * spread_sign.get(n, 1.0)) @ rot
                    if trail:
                        rot = _rot_axis(can((0, side, 0)), trail) @ rot
                    return _compose(rot, inh.translation)
                custom[n] = fin_fn

        # --- pescoco/cabeca: curvas do previs (graus, eixos do mundo) + compensacao da inclinacao do tronco
        hx, hy, hz = k["head"]
        hy_eff = hy - 0.7 * lean + 0.3 * math.sin(2 * math.pi * 0.21 * t + 0.4)
        hx_eff = hx + 0.25 * math.sin(2 * math.pi * 0.13 * t)
        chain = [("neck01", 0.2), ("neck02", 0.2), ("neck03", 0.2), ("head", 0.4)]

        def neck_factory(frac):
            def fn(inh, poses):
                r = (_rot_axis(can((0, 1, 0)), hy_eff * frac) @ _rot_axis(can((1, 0, 0)), hx_eff * frac)
                     @ _rot_axis(can((0, 0, 1)), hz * frac))
                return _compose(r @ inh.to_3x3(), inh.translation)
            return fn
        for n, frac in chain:
            if n in fk.rest:
                custom[n] = neck_factory(frac)

        # --- olhos: fixos na lente + microsacadas 0,5-1 grau
        sx, sz = saccade(f)
        for n in ("eye.L", "eye.R"):
            def efn(inh, poses, n=n):
                delta = inh.to_3x3() @ fk.rest_rot(n).transposed()
                g_cur = delta @ can((0, -1, 0))
                tgt = (cam_a - inh.translation).normalized()
                tgt = _rot_axis(can((0, 0, 1)), sx) @ (_rot_axis(can((1, 0, 0)), sz) @ tgt)
                return _compose(_swing(g_cur, tgt) @ inh.to_3x3(), inh.translation)
            custom[n] = efn

        poses, basis = fk.solve(custom)
        for n in custom:
            pb = rig.pose.bones[n]
            pb.rotation_mode = "QUATERNION"
            q = basis[n].to_quaternion()
            prev = pb.rotation_quaternion
            if f > 0 and q.dot(prev) < 0:
                q.negate()
            pb.rotation_quaternion = q
            pb.keyframe_insert("rotation_quaternion", frame=f, group=n)
            if n == "root":
                pb.location = basis[n].translation
                pb.keyframe_insert("location", frame=f, group=n)
            anim_bones.add(n)
    print("[pessoa] esqueleto animado: %d ossos x %d quadros" % (len(anim_bones), n_frames))
    for o in person["objs"]:
        md = o.modifiers.get("rugas_gn") if o.type == "MESH" else None
        if md is None:
            continue
        sock = o.get("rugas_socket")
        try:      # Blender 5.x: modifiers[...].properties.inputs.<Socket_N>.value
            st = getattr(md.properties.inputs, sock)
            path = st.path_from_id() + ".value"

            def setv(v, st=st):
                st.value = v
        except AttributeError:      # 4.x: md["Socket_N"]
            path = 'modifiers["%s"]["%s"]' % (md.name, sock)

            def setv(v, md=md):
                md[sock] = v
        for f in range(n_frames):
            sh = keys[f]["shoulder_r"][1]
            setv(float(min(max((sh - 6.0) / (72.0 - 6.0), 0.0), 1.0)))
            o.keyframe_insert(data_path=path, frame=f)
        print("[pessoa] dobras de tensao animadas com o braco em", o.name)


# ------------------------------------------------------------------ rosto (shape keys)

def _keys_track(points, n):
    """Curva por quadro a partir de pontos (f, v) com interpolacao suave entre eles."""
    out = np.zeros(n)
    pts = sorted(points)
    for f in range(n):
        if f <= pts[0][0]:
            out[f] = pts[0][1]
        elif f >= pts[-1][0]:
            out[f] = pts[-1][1]
        else:
            for (f0, v0), (f1, v1) in zip(pts, pts[1:]):
                if f0 <= f <= f1:
                    out[f] = v0 + (v1 - v0) * _inout((f - f0) / float(f1 - f0))
                    break
    return out


def calibrate_mouth(body, rig, lm, scale, target_gap_m=0.012):
    """Peso do jawOpen para a boca abrir ~1,2 cm no pico do 'O' (medido nos deltas das shape keys)."""
    dJ, dO = _key_delta(body, "jawOpen"), _key_delta(body, "viseme_O")
    if dJ is None:
        print("[pessoa] AVISO: sem jawOpen; boca do 'Oi!' so por visema")
        return 0.0, 1.0
    co = _rest_coords(body, rig)
    Mo = lm["M"]
    reg = (np.abs(co[:, 0]) < 0.004) & (co[:, 2] > Mo[2] - 0.02) & (co[:, 2] < Mo[2] + 0.008) & (co[:, 1] < Mo[1] + 0.012)
    if reg.sum() < 3:
        return 0.35, 1.0
    tgt = target_gap_m / scale
    if dO is None:
        dO = np.zeros_like(dJ)

    def gap(wo, j):
        dz = (wo * dO + j * dJ)[reg, 2]
        return max(0.0, -dz.min()) + max(0.0, dz.max())
    best = min(((abs(gap(1.0, j) - tgt), j) for j in np.linspace(0, 1, 101)))[1]
    o_scale = 1.0
    if gap(1.0, 0.0) > tgt:
        best, o_scale = 0.0, tgt / max(gap(1.0, 0.0), 1e-6)
    print("[pessoa] boca: jawOpen=%.2f, escala O=%.2f, abertura=%.1f mm" %
          (best, o_scale, 1000 * scale * gap(o_scale, best)))
    return float(best), float(o_scale)


def animate_face(person, n_frames=240):
    """Sorriso (AU12+AU6), 'Oi!' (O -> I, boca 1,2 cm entre 72-81), 3 piscadas, sobrancelha."""
    body, lm = person["body"], person["lm"]
    J, o_scale = calibrate_mouth(body, person["rig"], lm, person["scale"])
    S = _keys_track([(0, 0), (48, 0), (60, 1), (168, 1), (192, 0.5), (239, 0.5)], n_frames)
    o = _keys_track([(70, 0), (72, 0.6), (73, 0.9), (74, 1.0), (75, 0.8), (76, 0.45), (77, 0.2), (78, 0.05), (79, 0)], n_frames)
    i_ = _keys_track([(74, 0), (76, 0.6), (77, 0.8), (78, 0.7), (79, 0.45), (80, 0.15), (81, 0)], n_frames)
    a = _keys_track([(70, 0), (72, 0.55), (73, 0.9), (74, 1.0), (75, 0.95), (76, 0.8), (77, 0.65), (78, 0.5),
                     (79, 0.3), (80, 0.12), (81, 0)], n_frames)
    brow = _keys_track([(66, 0), (72, 1), (82, 1), (92, 0)], n_frames)
    blink = np.zeros(n_frames)
    for f0 in (29, 137, 216):                       # 1,2 s, ~5,7 s, ~9,0 s (fora do "Oi!")
        for df, v in ((-1, 0.55), (0, 1.0), (1, 0.6), (2, 0.15)):
            if 0 <= f0 + df < n_frames:
                blink[f0 + df] = max(blink[f0 + df], v)
    Sm = S * (1 - 0.5 * o)
    curves = {
        "mouthSmileLeft": 0.62 * Sm, "mouthSmileRight": 0.56 * Sm,
        "cheekSquintLeft": 0.45 * S, "cheekSquintRight": 0.40 * S,
        "eyeSquintLeft": 0.18 * S, "eyeSquintRight": 0.16 * S,
        "mouthDimpleLeft": 0.15 * S, "mouthDimpleRight": 0.12 * S,
        "eyeBlinkLeft": blink, "eyeBlinkRight": blink,
        "browInnerUp": 0.18 * brow, "browOuterUpLeft": 0.10 * brow, "browOuterUpRight": 0.08 * brow,
        "viseme_O": o_scale * o, "viseme_I": 0.8 * i_, "jawOpen": J * a,
    }
    targets = [ob for ob in [body] + person["objs"] if ob.type == "MESH" and ob.data.shape_keys]
    for ob in targets:
        kb = ob.data.shape_keys.key_blocks
        for name, curve in curves.items():
            if name not in kb:
                continue
            key = kb[name]
            for f in range(n_frames):
                key.value = float(np.clip(curve[f], 0.0, 1.0))
                key.keyframe_insert("value", frame=f)
    print("[pessoa] rosto animado em", [ob.name for ob in targets])


def load_anim(path=None):
    path = path or os.path.join(PROJECT_DIR, "previs", "anim.json")
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)
