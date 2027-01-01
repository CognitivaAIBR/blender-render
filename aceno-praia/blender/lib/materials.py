"""Materiais procedurais (bpy) — numeros do estilo.md, secoes 1 e 4.

Toda textura de pele/roupa usa o atributo de ponto "rest_co" (posicao do vertice na pose de repouso,
em metros, gravada por assets/pessoa.py) como coordenada: o padrao fica preso a pele e nao "nada"
quando o esqueleto deforma a malha.

Tres escalas juntas (regra do papel Blender):
  pele  : pregas/vincos medios (linhas da testa 9 mm, cavidades por pointiness) +
          micro-relevo fino (~1,5 mm) + poros (0,10-0,30 mm, bump 0,02-0,05 mm)
  linho : rugas grandes (Displace, 8-15 cm) + rugas medias (bump 2-5 cm) + slub/trama (<1 px, so normal)
  areia : ondulacao (Displace 1-3 m) + marcas de vento/pegadas (7 cm / 30 cm) + graos (0,7 mm)
Imperfeicao: variacao de cor em 3 escalas, rubor por zona, roughness por zona (zona T oleosa),
areia molhada perto da agua, sujeira/escurecimento em cavidades (pointiness).
"""
import math

import bpy


# ---------------------------------------------------------------- utilidades de no

def srgb_hex(h):
    """'#C48A69' -> (r, g, b) linear."""
    h = h.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def new_material(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (1200, 0)
    return mat, nt, out


def _is_socket(v):
    return isinstance(v, bpy.types.NodeSocket)


def setin(nt, sock, v):
    if _is_socket(v):
        nt.links.new(v, sock)
        return
    if isinstance(v, (tuple, list)):
        n = len(sock.default_value)
        v = tuple(v) + (1.0,) * (n - len(v)) if len(v) < n else tuple(v)[:n]
    sock.default_value = v


def node(nt, kind, inputs=None, **props):
    n = nt.nodes.new(kind)
    for k, v in props.items():
        setattr(n, k, v)
    for k, v in (inputs or {}).items():
        setin(nt, n.inputs[k], v)
    return n


def value(nt, v):
    n = nt.nodes.new("ShaderNodeValue")
    n.outputs[0].default_value = v
    return n.outputs[0]


def math_(nt, op, a, b=0.0, clamp=False):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    n.use_clamp = clamp
    setin(nt, n.inputs[0], a)
    setin(nt, n.inputs[1], b)
    return n.outputs[0]


def vmath(nt, op, a, b=None, scale=None):
    n = nt.nodes.new("ShaderNodeVectorMath")
    n.operation = op
    setin(nt, n.inputs[0], a)
    if b is not None:
        setin(nt, n.inputs[1], b)
    if scale is not None:
        setin(nt, n.inputs["Scale"], scale)
    return n.outputs["Value"] if op in ("LENGTH", "DOT_PRODUCT", "DISTANCE") else n.outputs["Vector"]


def mix_rgb(nt, fac, a, b, blend="MIX"):
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type = "RGBA"
    n.blend_type = blend
    n.clamp_result = False
    setin(nt, n.inputs[0], fac)
    setin(nt, n.inputs[6], a)
    setin(nt, n.inputs[7], b)
    return n.outputs[2]


def mix_f(nt, fac, a, b):
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type = "FLOAT"
    setin(nt, n.inputs[0], fac)
    setin(nt, n.inputs[2], a)
    setin(nt, n.inputs[3], b)
    return n.outputs[0]


def smooth(nt, x, e0, e1):
    """smoothstep(e0, e1, x) via Map Range."""
    n = nt.nodes.new("ShaderNodeMapRange")
    n.interpolation_type = "SMOOTHSTEP"
    n.clamp = True
    setin(nt, n.inputs["Value"], x)
    setin(nt, n.inputs["From Min"], e0)
    setin(nt, n.inputs["From Max"], e1)
    return n.outputs["Result"]


def attr(nt, name, out="Fac"):
    n = nt.nodes.new("ShaderNodeAttribute")
    n.attribute_type = "GEOMETRY"
    n.attribute_name = name
    return n.outputs[out]


# Dados por vertice empacotados em mapas UV extras (assets/pessoa.py: _pack_uv). Ficha 2: os atributos
# genericos (rest_co, m_*) nao chegavam ao shader (pele/linho sem variacao nenhuma, barba invisivel);
# mapas UV passam por qualquer modificador e o Cycles sempre le. Nome -> (mapa UV, componente).
UV_PACK = {
    "rest_x": ("AC_pack1", 0), "rest_y": ("AC_pack1", 1),
    "rest_z": ("AC_pack2", 0), "m_beard": ("AC_pack2", 1),
    "m_lips": ("AC_pack3", 0), "m_tzone": ("AC_pack3", 1),
    "m_cheek": ("AC_pack4", 0), "m_flush": ("AC_pack4", 1),
    "m_crease": ("AC_pack5", 0), "m_scalp": ("AC_pack5", 1),
    "m_body": ("AC_pack6", 0), "m_forehead": ("AC_pack6", 1),
    "m_ear": ("AC_pack7", 0), "m_wet": ("AC_pack7", 1),          # detalhe 2027-01: orelha (SSS) e borda umida da palpebra
    # camiseta (objeto proprio, mapas livres): distancia de repouso (m) ate a gola, a barra e a boca da manga
    "d_neck": ("AC_pack3", 0), "d_hem": ("AC_pack3", 1), "d_sleeve": ("AC_pack4", 0),
}


def packed(nt, key):
    """Valor empacotado (float) lido do mapa UV correspondente."""
    layer, comp = UV_PACK[key]
    uvn = nt.nodes.new("ShaderNodeUVMap")
    uvn.uv_map = layer
    return sep_xyz(nt, uvn.outputs["UV"])[comp]


def rest_pos(nt):
    """Posicao de repouso (m) a partir dos mapas UV empacotados."""
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    for i, k in enumerate(("rest_x", "rest_y", "rest_z")):
        setin(nt, comb.inputs[i], packed(nt, k))
    return comb.outputs[0]


def noise(nt, vec, scale, detail=2.0, rough=0.5, out="Fac"):
    n = nt.nodes.new("ShaderNodeTexNoise")
    try:
        n.noise_dimensions = "3D"
    except AttributeError:
        pass
    setin(nt, n.inputs["Vector"], vec)
    setin(nt, n.inputs["Scale"], scale)
    setin(nt, n.inputs["Detail"], detail)
    setin(nt, n.inputs["Roughness"], rough)
    return n.outputs[out]


def voronoi(nt, vec, scale, feature="F1", out="Distance", randomness=1.0):
    n = nt.nodes.new("ShaderNodeTexVoronoi")
    n.voronoi_dimensions = "3D"
    n.feature = feature
    setin(nt, n.inputs["Vector"], vec)
    setin(nt, n.inputs["Scale"], scale)
    setin(nt, n.inputs["Randomness"], randomness)
    return n.outputs[out]


def bump(nt, height, strength, distance, normal=None):
    n = nt.nodes.new("ShaderNodeBump")
    setin(nt, n.inputs["Height"], height)
    setin(nt, n.inputs["Strength"], strength)
    setin(nt, n.inputs["Distance"], distance)
    if normal is not None:
        setin(nt, n.inputs["Normal"], normal)
    return n.outputs["Normal"]


def centered(nt, fac, amp):
    """(fac - 0,5) * amp"""
    return math_(nt, "MULTIPLY", math_(nt, "SUBTRACT", fac, 0.5), amp)


def principled(nt, **inputs):
    n = nt.nodes.new("ShaderNodeBsdfPrincipled")
    for k, v in inputs.items():
        if k in n.inputs:
            setin(nt, n.inputs[k], v)
        else:
            print("[materials] aviso: Principled sem entrada %s" % k)
    return n


def sep_xyz(nt, vec):
    n = nt.nodes.new("ShaderNodeSeparateXYZ")
    setin(nt, n.inputs[0], vec)
    return n.outputs


# ---------------------------------------------------------------- pele

SKIN = {
    "base": "#C48A69",       # albedo ~0,31, Fitzpatrick III-IV
    "crease": "#8E5A40",     # vincos, palpebra, sob o queixo
    "flush": "#C77A62",      # nariz/orelhas/bochechas, 15-30 %
    "lips": "#B5675C",       # still 1: #A9604F + vinco escuro lia como "buraco" no sorriso -> rosado mais claro
    "hair": "#2A1E17",
    "beard": "#1E1712",
    "sss_radius_mm": (3.67, 1.37, 0.68),   # Jensen 2001 skin1
    "sss_scale": 0.0006,                    # 1a ficha (0,001) leu como cera -> 0,0006 (estilo.md)
    "sss_scale_ear": 0.0016,                # orelha fina (3-5 mm): luz do sol atravessa no contraluz
    "ior": 1.4,
    # detalhe 2027-01 (David: "MUITOS DETALHES"): zona T mais oleosa e quebrada, bochecha mais seca
    "rough": {"face": 0.52, "tzone": 0.34, "lips": 0.30, "body": 0.60},
}


def _seg_dist(nt, px, pz, a, b):
    """Distancia no plano (|x|, z) do ponto ao segmento a-b e o parametro h (0 em a, 1 em b)."""
    dx, dz = b[0] - a[0], b[1] - a[1]
    qx, qz = math_(nt, "SUBTRACT", px, a[0]), math_(nt, "SUBTRACT", pz, a[1])
    h = math_(nt, "MULTIPLY", math_(nt, "ADD", math_(nt, "MULTIPLY", qx, dx), math_(nt, "MULTIPLY", qz, dz)),
              1.0 / (dx * dx + dz * dz), clamp=True)
    ex = math_(nt, "SUBTRACT", qx, math_(nt, "MULTIPLY", h, dx))
    ez = math_(nt, "SUBTRACT", qz, math_(nt, "MULTIPLY", h, dz))
    return math_(nt, "SQRT", math_(nt, "ADD", math_(nt, "MULTIPLY", ex, ex), math_(nt, "MULTIPLY", ez, ez))), h


def _ellipse(nt, px, pz, c, r):
    """((px-cx)/rx)^2 + ((pz-cz)/rz)^2"""
    u = math_(nt, "DIVIDE", math_(nt, "SUBTRACT", px, c[0]), r[0])
    v = math_(nt, "DIVIDE", math_(nt, "SUBTRACT", pz, c[1]), r[1])
    return math_(nt, "ADD", math_(nt, "MULTIPLY", u, u), math_(nt, "MULTIPLY", v, v))


def _tint(nt, col, fac, mult):
    return mix_rgb(nt, fac, col, vmath(nt, "MULTIPLY", col, mult))


def skin(lm, detail_image=None, detail_mean=None):
    """Pele realista. lm = marcos faciais (metros, espaco de repouso) de assets/pessoa.py.

    Dados por vertice (mapas UV empacotados): rest_co, m_beard, m_lips, m_tzone, m_cheek, m_flush,
    m_crease, m_scalp, m_body, m_forehead, m_ear, m_wet. Rugas de expressao/manchas sao formas
    analiticas sobre a posicao de repouso + marcos (cabem sem mapa UV novo).
    No "SORRISO" (Value, 0..1) e animado por animate_face: pes de galinha e sulco nasolabial
    aprofundam com o sorriso.

    Tudo dimensionado para 1080p no enquadramento do filme (1,1 mm/px): o que tem < 1 px (poros,
    micro-relevo) so quebra o especular; rugas, sardas, barba e manchas tem 1-6 px.
    """
    mat, nt, out = new_material("MAT_pele")
    P = rest_pos(nt)
    m = {k: packed(nt, k) for k in ("m_beard", "m_lips", "m_tzone", "m_cheek", "m_flush",
                                  "m_crease", "m_scalp", "m_body", "m_forehead", "m_ear", "m_wet")}
    xyz = sep_xyz(nt, P)
    X, Y, Z = xyz[0], xyz[1], xyz[2]
    AX = math_(nt, "ABSOLUTE", X)
    E = lm["E"]
    Ey, Ez = float(E[1]), float(E[2])
    eye_x = abs(float(lm["eyeL"][0]))
    Mz = float(lm["M"][2])
    hw = abs(float(lm["cornerL"][0]) - float(lm["cornerR"][0])) / 2.0
    nose = lm["nose"]
    smile_n = nt.nodes.new("ShaderNodeValue")
    smile_n.name = smile_n.label = "SORRISO"
    smile_n.outputs[0].default_value = 0.0
    smile = smile_n.outputs[0]
    front = smooth(nt, Y, Ey + 0.040, Ey + 0.020)          # 1 = frente do rosto
    side_front = smooth(nt, Y, Ey + 0.065, Ey + 0.045)     # inclui o canto externo do olho
    right_side = smooth(nt, X, 0.004, -0.004)              # direita da pessoa (-X): assimetria leve

    # --- cor: base x variacao em 3 escalas (5 cm / 1 cm / 2 mm)
    n_l = noise(nt, P, 18.0, 2.0, 0.5)
    n_m = noise(nt, P, 95.0, 3.0, 0.55)
    n_s = noise(nt, P, 480.0, 1.0, 0.5)
    v = math_(nt, "ADD", 1.0, centered(nt, n_l, 0.16))
    v = math_(nt, "ADD", v, centered(nt, n_m, 0.12))
    v = math_(nt, "ADD", v, centered(nt, n_s, 0.10))
    base = node(nt, "ShaderNodeRGB")
    base.outputs[0].default_value = srgb_hex(SKIN["base"]) + (1.0,)
    col = vmath(nt, "SCALE", base.outputs[0], scale=v)
    # variacao de matiz: capilares avermelhados (3 cm) e amarelados (1 cm) em lugares diferentes
    red_m = smooth(nt, noise(nt, P, 30.0, 3.0, 0.6), 0.45, 0.75)
    col = mix_rgb(nt, math_(nt, "MULTIPLY", red_m, 0.75), col, vmath(nt, "MULTIPLY", col, (1.13, 0.87, 0.85)))
    yel_m = smooth(nt, noise(nt, vmath(nt, "ADD", P, (3.1, 1.7, 0.4)), 70.0, 2.0, 0.5), 0.5, 0.8)
    col = mix_rgb(nt, math_(nt, "MULTIPLY", yel_m, 0.45), col, vmath(nt, "MULTIPLY", col, (1.05, 1.02, 0.84)))

    # textura pintada do MakeHuman (CC0, 2048 px: ~0,6 mm/texel no rosto) como mapa de luminancia
    if detail_image is not None:
        tex = node(nt, "ShaderNodeTexImage", image=detail_image, interpolation="Cubic")
        bw = node(nt, "ShaderNodeRGBToBW")
        nt.links.new(tex.outputs["Color"], bw.inputs[0])
        ratio = math_(nt, "DIVIDE", bw.outputs[0], max(detail_mean or 0.5, 0.05))
        ratio = math_(nt, "MINIMUM", math_(nt, "MAXIMUM", ratio, 0.6), 1.4)
        detail = mix_f(nt, 0.65, 1.0, ratio)
        col = vmath(nt, "SCALE", col, scale=detail)

    # rubor (bochecha/nariz/orelha) 15-30 %; orelha e ponta do nariz mais vermelhas
    flush = node(nt, "ShaderNodeRGB")
    flush.outputs[0].default_value = srgb_hex(SKIN["flush"]) + (1.0,)
    flush_amt = math_(nt, "MULTIPLY", math_(nt, "MAXIMUM", m["m_flush"], math_(nt, "MULTIPLY", m["m_cheek"], 0.75)),
                      math_(nt, "ADD", 0.38, centered(nt, n_m, 0.24)))
    col = mix_rgb(nt, flush_amt, col, vmath(nt, "SCALE", flush.outputs[0], scale=v))
    col = _tint(nt, col, math_(nt, "MULTIPLY", m["m_ear"], 0.45), (1.14, 0.84, 0.80))
    # testa amarelada (sebo/sol) e olheira arroxeada
    fore = math_(nt, "MULTIPLY", smooth(nt, Z, Ez + 0.018, Ez + 0.045), front)
    col = _tint(nt, col, math_(nt, "MULTIPLY", fore, 0.55), (1.05, 1.00, 0.82))
    d_ue = _ellipse(nt, AX, Z, (eye_x + 0.001, Ez - 0.016), (0.017, 0.0075))
    under_eye = math_(nt, "MULTIPLY", smooth(nt, d_ue, 1.0, 0.15), front)
    col = _tint(nt, col, math_(nt, "MULTIPLY", under_eye, 0.60), (0.84, 0.76, 0.84))

    # sardas de sol (1-2 mm) e manchas maiores (3-5 mm) no nariz, bochechas e testa
    fr_pos = vmath(nt, "ADD", P, (7.3, 2.9, 1.3))
    fr_d = voronoi(nt, fr_pos, 160.0, "F1", "Distance")
    fr_pick = smooth(nt, sep_xyz(nt, voronoi(nt, fr_pos, 160.0, "F1", "Color"))[0], 0.80, 0.86)
    freck = math_(nt, "MULTIPLY", math_(nt, "MULTIPLY", smooth(nt, fr_d, 0.24, 0.10), fr_pick),
                  math_(nt, "MULTIPLY", front, smooth(nt, Z, Mz + 0.005, Mz + 0.02)))
    col = _tint(nt, col, math_(nt, "MULTIPLY", freck, 0.45), (0.80, 0.68, 0.58))
    sp_pos = vmath(nt, "ADD", P, (1.1, 5.3, 2.2))
    sp_d = voronoi(nt, sp_pos, 45.0, "F1", "Distance")
    sp_pick = smooth(nt, sep_xyz(nt, voronoi(nt, sp_pos, 45.0, "F1", "Color"))[1], 0.84, 0.90)
    spot = math_(nt, "MULTIPLY", math_(nt, "MULTIPLY", smooth(nt, sp_d, 0.30, 0.12), sp_pick), side_front)
    col = _tint(nt, col, math_(nt, "MULTIPLY", spot, 0.22), (0.86, 0.78, 0.70))
    # pintas (nevos) fixas, 2-3 mm: bochecha esquerda, maxilar direito, testa
    for (mx, mz, r) in ((0.047, Ez - 0.036, 0.0013), (-0.050, Mz - 0.010, 0.0011), (0.019, Ez + 0.050, 0.0010)):
        dm = math_(nt, "SQRT", _ellipse(nt, X, Z, (mx, mz), (1.0, 1.0)))
        mole = math_(nt, "MULTIPLY", smooth(nt, dm, r, r * 0.45), side_front)
        col = mix_rgb(nt, math_(nt, "MULTIPLY", mole, 0.75), col, (0.11, 0.065, 0.045))

    # labios: vermelhao com borda mais escura, centro mais claro, manchas de ressecamento
    lips = node(nt, "ShaderNodeRGB")
    lips.outputs[0].default_value = srgb_hex(SKIN["lips"]) + (1.0,)
    lip_col = vmath(nt, "SCALE", lips.outputs[0], scale=v)
    lip_edge = math_(nt, "MULTIPLY", smooth(nt, m["m_lips"], 0.25, 0.55), smooth(nt, m["m_lips"], 0.95, 0.70))
    lip_col = _tint(nt, lip_col, math_(nt, "MULTIPLY", lip_edge, 0.55), (0.80, 0.70, 0.74))
    lip_dry = smooth(nt, noise(nt, vmath(nt, "MULTIPLY", P, (1.0, 1.0, 2.5)), 260.0, 3.0, 0.6), 0.58, 0.72)
    lip_col = _tint(nt, lip_col, math_(nt, "MULTIPLY", lip_dry, 0.35), (1.12, 1.02, 0.98))
    col = mix_rgb(nt, math_(nt, "MULTIPLY", m["m_lips"], 0.78), col, lip_col)

    # rugas de expressao (mascaras analiticas)
    #  sulco nasolabial: da asa do nariz ate 9 mm fora do canto da boca; aprofunda com o sorriso
    nl_d, nl_h = _seg_dist(nt, AX, Z, (0.019, float(nose[2]) + 0.002), (hw + 0.009, Mz - 0.013))
    nl = math_(nt, "MULTIPLY", smooth(nt, nl_d, 0.0048, 0.0), math_(nt, "MULTIPLY", smooth(nt, nl_h, 0.0, 0.12),
                                                                    smooth(nt, nl_h, 1.0, 0.80)))
    nl = math_(nt, "MULTIPLY", nl, front)
    k_nl = math_(nt, "ADD", 0.30, math_(nt, "MULTIPLY", smile, 0.70))
    k_nl = math_(nt, "MULTIPLY", k_nl, math_(nt, "ADD", 1.0, math_(nt, "MULTIPLY", right_side, 0.15)))
    nl_k = math_(nt, "MULTIPLY", nl, k_nl)
    col = _tint(nt, col, math_(nt, "MULTIPLY", nl_k, 0.34), (0.74, 0.62, 0.60))
    #  pes de galinha: leque de 14 linhas no canto externo do olho (12-20 mm), forte no sorriso
    cfx, cfz = eye_x + 0.021, Ez + 0.001
    qx, qz = math_(nt, "SUBTRACT", AX, cfx), math_(nt, "SUBTRACT", Z, cfz)
    cf_r = math_(nt, "SQRT", math_(nt, "ADD", math_(nt, "MULTIPLY", qx, qx), math_(nt, "MULTIPLY", qz, qz)))
    cf_t = math_(nt, "ARCTAN2", qz, qx)
    cf_m = math_(nt, "MULTIPLY", math_(nt, "MULTIPLY", smooth(nt, cf_r, 0.002, 0.006), smooth(nt, cf_r, 0.021, 0.012)),
                 math_(nt, "MULTIPLY", smooth(nt, math_(nt, "ABSOLUTE", cf_t), 1.15, 0.55), side_front))
    cf_w = math_(nt, "SINE", math_(nt, "ADD", math_(nt, "MULTIPLY", cf_t, 15.0), centered(nt, noise(nt, P, 70.0, 2.0), 4.0)))
    cf_l = math_(nt, "POWER", math_(nt, "MULTIPLY", math_(nt, "ADD", cf_w, 1.0), 0.5), 4.0)
    k_cf = math_(nt, "ADD", 0.22, math_(nt, "MULTIPLY", smile, 0.78))
    k_cf = math_(nt, "MULTIPLY", k_cf, math_(nt, "SUBTRACT", 1.0, math_(nt, "MULTIPLY", right_side, 0.2)))
    cf = math_(nt, "MULTIPLY", math_(nt, "MULTIPLY", cf_m, cf_l), k_cf)
    col = _tint(nt, col, math_(nt, "MULTIPLY", cf, 0.40), (0.76, 0.66, 0.64))
    #  linhas da testa (periodo 9 mm) e glabela (2 linhas verticais)
    f_lines = math_(nt, "SINE", math_(nt, "MULTIPLY",
                                      math_(nt, "ADD", Z, centered(nt, noise(nt, P, 40.0, 2.0), 0.004)),
                                      2.0 * math.pi / 0.009))
    f_lines = math_(nt, "MULTIPLY", f_lines, math_(nt, "MULTIPLY", m["m_forehead"],
                                                   mix_f(nt, noise(nt, P, 25.0, 1.0), 0.35, 1.0)))
    f_groove = math_(nt, "MAXIMUM", math_(nt, "MULTIPLY", f_lines, -1.0), 0.0)
    col = _tint(nt, col, math_(nt, "MULTIPLY", f_groove, 0.12), (0.82, 0.74, 0.72))
    gl = math_(nt, "MULTIPLY", smooth(nt, math_(nt, "ABSOLUTE", math_(nt, "SUBTRACT", AX, 0.0055)), 0.0017, 0.0),
               math_(nt, "MULTIPLY", smooth(nt, Z, Ez + 0.002, Ez + 0.008), smooth(nt, Z, Ez + 0.026, Ez + 0.018)))
    gl = math_(nt, "MULTIPLY", gl, front)

    # vincos: mascara (palpebra, sob o queixo) + cavidades por pointiness
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    cav = smooth(nt, math_(nt, "SUBTRACT", 0.5, geo.outputs["Pointiness"]), 0.0, 0.08)
    crease_amt = math_(nt, "MAXIMUM", m["m_crease"], math_(nt, "MULTIPLY", cav, 0.7))
    # still 1: a cavidade (pointiness) escurecia a fenda entre os labios -> "buraco" no sorriso
    crease_amt = math_(nt, "MULTIPLY", crease_amt, math_(nt, "SUBTRACT", 1.0, math_(nt, "MULTIPLY", m["m_lips"], 0.8)))
    crease = node(nt, "ShaderNodeRGB")
    crease.outputs[0].default_value = srgb_hex(SKIN["crease"]) + (1.0,)
    col = mix_rgb(nt, math_(nt, "MULTIPLY", crease_amt, 0.45), col, crease.outputs[0])

    # barba de 3 dias (os fios de 1,5-2,5 mm estao no sistema de particulas BARBA): sombra azulada
    # sob a pele com densidade variavel (1 cm e 3 mm) e borda irregular (limiar com ruido de 1 cm)
    # (borda irregular ja vem na mascara m_beard, assets/pessoa.py)
    dens = math_(nt, "ADD", math_(nt, "ADD", 0.80, centered(nt, noise(nt, P, 60.0, 2.0), 0.50)),
                 centered(nt, noise(nt, P, 300.0, 2.0), 0.30))
    beard_m = math_(nt, "MULTIPLY", m["m_beard"], dens, clamp=True)
    dark = vmath(nt, "MULTIPLY", col, (0.50, 0.54, 0.66))
    col = mix_rgb(nt, beard_m, col, dark)
    stub = voronoi(nt, P, 650.0, "F1", "Distance", randomness=0.9)
    dots = smooth(nt, stub, 0.24, 0.08)
    bcol = node(nt, "ShaderNodeRGB")
    bcol.outputs[0].default_value = srgb_hex(SKIN["beard"]) + (1.0,)
    col = mix_rgb(nt, math_(nt, "MULTIPLY", math_(nt, "MULTIPLY", dots, beard_m), 0.9), col, bcol.outputs[0])
    # couro cabeludo sob o cabelo
    hairc = node(nt, "ShaderNodeRGB")
    hairc.outputs[0].default_value = srgb_hex(SKIN["hair"]) + (1.0,)
    col = mix_rgb(nt, math_(nt, "MULTIPLY", m["m_scalp"], 0.75), col, hairc.outputs[0])
    # borda umida da palpebra (linha d'agua + menisco lacrimal): rosada, molhada
    col = mix_rgb(nt, math_(nt, "MULTIPLY", m["m_wet"], 0.55), col, (0.52, 0.20, 0.18))

    # --- roughness por zona: zona T oleosa e quebrada (manchas de sebo de 3-8 mm), bochecha seca
    R = SKIN["rough"]
    rough = mix_f(nt, m["m_body"], R["face"], R["body"])
    rough = mix_f(nt, m["m_tzone"], rough, R["tzone"])
    rough = mix_f(nt, m["m_lips"], rough, R["lips"])
    sebum = noise(nt, vmath(nt, "ADD", P, (2.2, 0.3, 1.9)), 160.0, 3.0, 0.6)
    rough = math_(nt, "ADD", rough, math_(nt, "MULTIPLY", centered(nt, sebum, 0.30), m["m_tzone"]))
    rough = math_(nt, "ADD", rough, math_(nt, "MULTIPLY", beard_m, 0.08))
    rough = math_(nt, "ADD", rough, centered(nt, n_m, 0.08))
    rough = math_(nt, "ADD", rough, centered(nt, noise(nt, P, 240.0, 2.0), 0.12), clamp=True)
    rough = mix_f(nt, m["m_wet"], rough, 0.05)

    # --- relevo em 3 escalas (+ rugas de expressao)
    # media: rugas de expressao
    nrm = bump(nt, f_lines, 0.50, 0.00020)
    nrm = bump(nt, math_(nt, "MULTIPLY", nl_k, -1.0), 0.9, 0.0012, nrm)
    nrm = bump(nt, math_(nt, "MULTIPLY", cf, -1.0), 0.8, 0.0006, nrm)
    nrm = bump(nt, math_(nt, "MULTIPLY", gl, -0.6), 0.6, 0.0003, nrm)
    nrm = bump(nt, math_(nt, "MULTIPLY", under_eye, -0.5), 0.4, 0.0008, nrm)
    # media-fina: ondulacao irregular ~5 mm (quebra o reflexo largo da testa/nariz)
    nrm = bump(nt, noise(nt, P, 180.0, 3.0, 0.55), 0.35, 0.00025, nrm)
    # fina: micro-relevo ~1,5 mm (losangos da pele) — mais forte no corpo/pescoco que no rosto
    fine = noise(nt, P, 650.0, 4.0, 0.6)
    nrm = bump(nt, fine, mix_f(nt, m["m_body"], 0.36, 0.42), 0.00010, nrm)
    # "casca de laranja" do nariz/bochecha (~0,8 mm) + poros 0,10-0,30 mm (Voronoi F1 ~0,33 mm)
    peel = voronoi(nt, vmath(nt, "ADD", P, (0.4, 0.9, 0.1)), 1250.0, "F1", "Distance")
    pore_zone = math_(nt, "MAXIMUM", m["m_tzone"], m["m_cheek"])
    nrm = bump(nt, math_(nt, "MULTIPLY", smooth(nt, peel, 0.0, 0.6), pore_zone), 0.45, 0.00008, nrm)
    pore = voronoi(nt, P, 3000.0, "F1", "Distance")
    pore_mask = math_(nt, "ADD", 0.45, math_(nt, "MULTIPLY", pore_zone, 0.55))
    pore_mask = math_(nt, "MULTIPLY", pore_mask, math_(nt, "SUBTRACT", 1.0, math_(nt, "MULTIPLY", m["m_lips"], 0.9)))
    pore_h = math_(nt, "MULTIPLY", smooth(nt, pore, 0.0, 0.45), pore_mask)
    nrm = bump(nt, pore_h, 0.60, 0.00005, nrm)
    # labios: rachaduras verticais finas (0,3 mm x 3-6 mm)
    lip_cr = smooth(nt, noise(nt, vmath(nt, "MULTIPLY", P, (1.0, 1.0, 0.06)), 900.0, 2.0, 0.5), 0.60, 0.68)
    nrm = bump(nt, math_(nt, "MULTIPLY", lip_cr, math_(nt, "MULTIPLY", m["m_lips"], -1.0)), 0.6, 0.00012, nrm)
    # pontas dos fios da barba (relevo 0,05 mm nos mesmos pontos da cor)
    nrm = bump(nt, math_(nt, "MULTIPLY", dots, beard_m), 0.5, 0.00005, nrm)

    coat_w = mix_f(nt, m["m_lips"], 0.08, 0.35)
    coat_w = math_(nt, "ADD", coat_w, math_(nt, "MULTIPLY", m["m_tzone"], smooth(nt, sebum, 0.45, 0.70)))
    coat_w = mix_f(nt, m["m_wet"], coat_w, 1.0)
    coat_r = mix_f(nt, m["m_lips"], 0.36, 0.22)
    coat_r = mix_f(nt, m["m_wet"], coat_r, 0.03)
    bsdf = principled(nt, **{
        "Base Color": col, "Roughness": rough, "Normal": nrm,
        "IOR": SKIN["ior"], "Subsurface Weight": 1.0,
        "Subsurface Radius": SKIN["sss_radius_mm"],
        "Subsurface Scale": mix_f(nt, m["m_ear"], SKIN["sss_scale"], SKIN["sss_scale_ear"]),
        "Subsurface Anisotropy": 0.8,
        "Specular IOR Level": 0.5,
        "Sheen Weight": 0.18, "Sheen Roughness": 0.35,   # penugem: acende o contorno no contraluz
        # oleosidade/umidade: camada fina (sebo na zona T em manchas, labio umido, linha d'agua)
        "Coat Weight": math_(nt, "MINIMUM", coat_w, 1.0), "Coat Roughness": coat_r,
        "Coat IOR": 1.45, "Coat Normal": nrm,
    })
    for meth in ("RANDOM_WALK_SKIN", "RANDOM_WALK"):
        try:
            bsdf.subsurface_method = meth
            break
        except TypeError:
            continue
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    return mat


# ---------------------------------------------------------------- cabelo / barba (Principled Hair, Chiang)

def hair(name="MAT_cabelo", melanin=0.85, redness=0.30, rough=0.30, radial=0.30):
    mat, nt, out = new_material(name)
    h = nt.nodes.new("ShaderNodeBsdfHairPrincipled")
    for attr_name, val in (("model", "CHIANG"), ("parametrization", "MELANIN")):
        try:
            setattr(h, attr_name, val)
        except (AttributeError, TypeError):
            pass
    for k, v in (("Melanin", melanin), ("Melanin Redness", redness), ("Roughness", rough),
                 ("Radial Roughness", radial), ("Coat", 0.0), ("IOR", 1.55),
                 ("Random Roughness", 0.15), ("Random Color", 0.10)):
        if k in h.inputs:
            h.inputs[k].default_value = v
    nt.links.new(h.outputs[0], out.inputs["Surface"])
    return mat


def hair_strands(name="MAT_cabelo_fios", mel_root=0.94, mel_tip=0.84, red_root=0.22, red_tip=0.32):
    """Cabelo em curvas (objeto Curves): raiz mais escura, pontas mais claras e quentes (sol),
    variacao fio a fio (Curves Info: Intercept 0 = raiz, 1 = ponta; Random por fio)."""
    mat, nt, out = new_material(name)
    h = nt.nodes.new("ShaderNodeBsdfHairPrincipled")
    for attr_name, val in (("model", "CHIANG"), ("parametrization", "MELANIN")):
        try:
            setattr(h, attr_name, val)
        except (AttributeError, TypeError):
            pass
    info = nt.nodes.new("ShaderNodeHairInfo")
    it = info.outputs["Intercept"]
    rnd = info.outputs["Random"]
    t = smooth(nt, it, 0.15, 1.0)
    mel = math_(nt, "ADD", mix_f(nt, t, mel_root, mel_tip), centered(nt, rnd, 0.10), clamp=True)
    red = math_(nt, "ADD", mix_f(nt, t, red_root, red_tip), centered(nt, rnd, 0.08), clamp=True)
    setin(nt, h.inputs["Melanin"], mel)
    setin(nt, h.inputs["Melanin Redness"], red)
    setin(nt, h.inputs["Roughness"], math_(nt, "ADD", 0.26, math_(nt, "MULTIPLY", rnd, 0.10)))
    for k, v in (("Radial Roughness", 0.30), ("Coat", 0.05), ("IOR", 1.55), ("Random Roughness", 0.15),
                 ("Random Color", 0.08)):
        if k in h.inputs:
            h.inputs[k].default_value = v
    nt.links.new(h.outputs[0], out.inputs["Surface"])
    return mat


# ---------------------------------------------------------------- olho (malha "high-poly" do MakeHuman)

EYE = {
    # layout UV do high-poly.obj (conferido no .obj e no procedural_eyes.json do MPFB 2.0.18):
    # globo interno = disco de raio 0,285 centrado em (0,295; 0,30) [olho esq.] ou (0,705; 0,70) [dir.];
    # cornea (casca externa) = canto U > 0,85, V < 0,15.
    "c1": (0.295, 0.30), "c2": (0.705, 0.70), "disc": 0.285,
    "iris": 0.39,          # raio da iris / raio do disco (IrisToEyeWhiteRelation do MPFB)
    "pupil": 0.30,         # raio da pupila / raio da iris (~3,6 mm de pupila na luz do dia)
    "sclera": (0.80, 0.72, 0.64),   # branco levemente quente (albedo linear ~0,73)
    "iris_major": (0.12, 0.055, 0.021), "iris_minor": (0.045, 0.021, 0.009),   # ficha 1: iris clara/esverdeada
    "collarette": (0.22, 0.11, 0.035), "limbal": (0.030, 0.020, 0.016),
    "cornea_ior": 1.376,
}


def eye(name="MAT_olho"):
    """Esclera quente com veias leves, iris castanha com fibras radiais, colarete e anel limbal;
    cornea = Transparent + Glossy por Fresnel (IOR 1,376): reflexo especular nitido e a luz direta
    atravessa (sombra transparente) — Transmission + caustics off deixava o globo no escuro."""
    E = EYE
    mat, nt, out = new_material(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    uv = sep_xyz(nt, tc.outputs["UV"])
    U, V = uv[0], uv[1]
    outer = math_(nt, "MULTIPLY", math_(nt, "GREATER_THAN", U, 0.85), math_(nt, "LESS_THAN", V, 0.15))
    s = math_(nt, "GREATER_THAN", math_(nt, "ADD", U, V), 1.0)
    dx = math_(nt, "SUBTRACT", U, mix_f(nt, s, E["c1"][0], E["c2"][0]))
    dy = math_(nt, "SUBTRACT", V, mix_f(nt, s, E["c1"][1], E["c2"][1]))
    d = math_(nt, "SQRT", math_(nt, "ADD", math_(nt, "MULTIPLY", dx, dx), math_(nt, "MULTIPLY", dy, dy)))
    nd = math_(nt, "DIVIDE", d, E["disc"])                 # 0 = centro da pupila, 1 = fundo do globo
    r = math_(nt, "DIVIDE", nd, E["iris"])                 # 0..1 dentro da iris
    dsafe = math_(nt, "MAXIMUM", d, 1e-5)
    ux, uy = math_(nt, "DIVIDE", dx, dsafe), math_(nt, "DIVIDE", dy, dsafe)
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    setin(nt, comb.inputs[0], math_(nt, "MULTIPLY", ux, 9.0))
    setin(nt, comb.inputs[1], math_(nt, "MULTIPLY", uy, 9.0))
    setin(nt, comb.inputs[2], math_(nt, "MULTIPLY", r, 1.2))
    polar = comb.outputs[0]                                # muda rapido com o angulo, devagar com o raio
    fib = noise(nt, polar, 4.0, 6.0, 0.65)                 # fibras radiais (estroma)
    fib2 = noise(nt, polar, 11.0, 3.0, 0.5)
    crypt = smooth(nt, voronoi(nt, polar, 3.0, "F1", "Distance"), 0.10, 0.30)   # criptas de Fuchs

    # iris
    icol = mix_rgb(nt, smooth(nt, math_(nt, "ADD", math_(nt, "MULTIPLY", fib, 0.7),
                                         math_(nt, "MULTIPLY", fib2, 0.3)), 0.35, 0.65),
                   E["iris_minor"], E["iris_major"])
    collar = math_(nt, "MULTIPLY", smooth(nt, r, 0.34, 0.44), smooth(nt, r, 0.62, 0.50))
    icol = mix_rgb(nt, math_(nt, "MULTIPLY", collar, math_(nt, "MULTIPLY", fib, 0.9)), icol, E["collarette"])
    icol = mix_rgb(nt, math_(nt, "MULTIPLY", math_(nt, "SUBTRACT", 1.0, crypt), 0.45), icol,
                   vmath(nt, "MULTIPLY", icol, (0.45, 0.45, 0.45)))
    icol = mix_rgb(nt, smooth(nt, r, 0.80, 1.0), icol, E["limbal"])
    icol = mix_rgb(nt, smooth(nt, r, E["pupil"] + 0.025, E["pupil"] - 0.01), icol, (0.004, 0.004, 0.004))
    # esclera: veias finas so na periferia, sombreando para o fundo do globo
    vein = smooth(nt, noise(nt, vmath(nt, "MULTIPLY", polar, (1.0, 1.0, 6.0)), 6.0, 8.0, 0.7), 0.62, 0.70)
    vein = math_(nt, "MULTIPLY", vein, smooth(nt, nd, 0.55, 0.85))
    scol = mix_rgb(nt, math_(nt, "MULTIPLY", vein, 0.45), E["sclera"], (0.55, 0.20, 0.16))
    # vermelhidao leve nos cantos (esclera exposta ao vento/sol): horizontal, periferia
    corner = math_(nt, "MULTIPLY", math_(nt, "MULTIPLY", ux, ux), smooth(nt, nd, 0.50, 0.85))
    scol = mix_rgb(nt, math_(nt, "MULTIPLY", corner, 0.45), scol, (0.74, 0.44, 0.40))
    scol = mix_rgb(nt, smooth(nt, nd, 0.6, 1.0), scol, vmath(nt, "MULTIPLY", E["sclera"], (0.75, 0.70, 0.68)))
    in_iris = smooth(nt, r, 1.04, 0.97)
    base = mix_rgb(nt, in_iris, scol, icol)
    ibump = math_(nt, "MULTIPLY", math_(nt, "ADD", math_(nt, "MULTIPLY", fib, 0.6), math_(nt, "MULTIPLY", crypt, 0.4)), in_iris)
    inner = principled(nt, **{"Base Color": base, "Roughness": mix_f(nt, in_iris, 0.35, 0.45),
                              "Normal": bump(nt, ibump, 0.4, 0.00015),
                              "Subsurface Weight": mix_f(nt, in_iris, 0.25, 0.0),
                              "Subsurface Radius": (1.2, 0.5, 0.3), "Subsurface Scale": 0.001,
                              "Specular IOR Level": 0.3})
    # cornea / pelicula lacrimal
    fres = node(nt, "ShaderNodeFresnel", {"IOR": E["cornea_ior"]})
    glossy = node(nt, "ShaderNodeBsdfGlossy", {"Roughness": 0.015})
    try:
        glossy.distribution = "GGX"
    except TypeError:
        pass
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    cornea = nt.nodes.new("ShaderNodeMixShader")
    setin(nt, cornea.inputs[0], math_(nt, "MULTIPLY", fres.outputs[0], 1.6, clamp=True))
    nt.links.new(transp.outputs[0], cornea.inputs[1])
    nt.links.new(glossy.outputs[0], cornea.inputs[2])
    mix = nt.nodes.new("ShaderNodeMixShader")
    setin(nt, mix.inputs[0], outer)
    nt.links.new(inner.outputs[0], mix.inputs[1])
    nt.links.new(cornea.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return mat


# ---------------------------------------------------------------- roupa: camiseta de linho + jeans

LINEN = {"color": "#A9C4DB", "rough": (0.80, 0.90), "sheen": 0.7, "weave_m": 0.0006}   # sheen 0,4 -> 0,7: fibra acende no contraluz


def linen_and_denim(images=None, shirt_only=False, geom=None):
    """Material unico para o asset de roupa do MakeHuman (camiseta + calca na mesma malha/textura).

    A mascara da camiseta sai da propria textura difusa do asset (camiseta branca = min(R,G,B) alto,
    jeans azul = baixo). Camiseta -> linho azul-claro procedural; calca -> jeans original escurecido.
    images: dict opcional {"diffuse": bpy.types.Image, "normal": Image}.
    """
    images = images or {}
    mat, nt, out = new_material("MAT_linho_jeans")
    P = rest_pos(nt)

    # mascara camiseta pelo UV: no atlas do male_casualsuit06 a camiseta ocupa a metade de cima
    # (vertices com V >= 0,595) e o jeans a de baixo (V <= 0,558; medido no .obj). A mascara por cor (min RGB) classificava o logo
    # laranja "MAKEHUMAN" como jeans e ele aparecia na frente/costas -> agora a camiseta e 100 % linho.
    if images.get("diffuse") is not None and not shirt_only:
        tex = node(nt, "ShaderNodeTexImage", image=images["diffuse"])
        uvn = nt.nodes.new("ShaderNodeTexCoord")
        shirt = smooth(nt, sep_xyz(nt, uvn.outputs["UV"])[1], 0.570, 0.590)
        denim_col = vmath(nt, "MULTIPLY", tex.outputs["Color"], (0.75, 0.78, 0.85))
    else:
        shirt = value(nt, 1.0)
        denim_col = (0.05, 0.08, 0.15)

    # --- linho
    slub_a = noise(nt, vmath(nt, "MULTIPLY", P, (250.0, 250.0, 40.0)), 1.0, 2.0)
    slub_b = noise(nt, vmath(nt, "MULTIPLY", P, (40.0, 40.0, 250.0)), 1.0, 2.0)
    slub = math_(nt, "MULTIPLY", math_(nt, "ADD", slub_a, slub_b), 0.5)
    # still 1: "camiseta lisa demais, trama invisivel". Fios grossos do linho (slub) como riscos de
    # 3-4 mm x 3-6 cm nas duas direcoes da trama -> legiveis a 1,1 mm/px sem moire
    streak_v = smooth(nt, noise(nt, vmath(nt, "MULTIPLY", P, (320.0, 320.0, 22.0)), 1.0, 2.0), 0.58, 0.72)
    streak_h = smooth(nt, noise(nt, vmath(nt, "MULTIPLY", P, (22.0, 22.0, 320.0)), 1.0, 2.0), 0.60, 0.74)
    streak = math_(nt, "MAXIMUM", streak_v, streak_h)
    v = math_(nt, "ADD", 1.0, centered(nt, slub, 0.10))
    v = math_(nt, "SUBTRACT", v, math_(nt, "MULTIPLY", streak, 0.07))
    v = math_(nt, "ADD", v, centered(nt, noise(nt, P, 12.0, 2.0), 0.06))   # desbotado/umidade em manchas grandes
    lc = node(nt, "ShaderNodeRGB")
    lc.outputs[0].default_value = srgb_hex(LINEN["color"]) + (1.0,)
    lin_col = vmath(nt, "SCALE", lc.outputs[0], scale=v)
    lin_rough = math_(nt, "ADD", sum(LINEN["rough"]) / 2.0, centered(nt, slub, 0.1), clamp=True)
    # rugas medias 2-5 cm (amplitude 1-3 mm)
    nrm = bump(nt, noise(nt, P, 28.0, 3.0, 0.5), 0.6, 0.002)
    # trama 0,6 mm (< 1 px a 1,1 mm/px): so normal, fraca (evita moire)
    xyz = sep_xyz(nt, P)
    k = 2.0 * math.pi / LINEN["weave_m"]
    weave = math_(nt, "MULTIPLY",
                  math_(nt, "SINE", math_(nt, "MULTIPLY", math_(nt, "ADD", xyz[0], xyz[1]), k)),
                  math_(nt, "SINE", math_(nt, "MULTIPLY", xyz[2], k)))
    nrm = bump(nt, weave, 0.04, 0.00005, nrm)
    nrm = bump(nt, slub, 0.25, 0.0003, nrm)
    nrm = bump(nt, streak, 0.35, 0.0003, nrm)
    # amassado tipico do linho: vincos finos de 1-2 cm (Voronoi F2-F1 = linhas de quebra)
    # (1o teste local: 0,35 lia como couro rachado -> mais distorcido e fraco)
    Pd = vmath(nt, "ADD", P, vmath(nt, "SCALE", noise(nt, P, 14.0, 3.0, 0.6, out="Color"), scale=0.03))
    crk = voronoi(nt, Pd, 45.0, "DISTANCE_TO_EDGE", "Distance")
    crk = math_(nt, "MULTIPLY", smooth(nt, crk, 0.0, 0.10), smooth(nt, noise(nt, P, 9.0, 2.0), 0.35, 0.65))
    nrm = bump(nt, crk, 0.18, 0.0008, nrm)
    # detalhe 2027-01: fios irregulares (slub) de 0,4-0,8 mm x 5-30 mm nas duas direcoes, com cor
    # propria (linho tingido no fio = mescla) -> textura de trama visivel a 1,1 mm/px
    yarn_w = noise(nt, vmath(nt, "MULTIPLY", P, (1.0, 1.0, 0.09)), 1700.0, 2.0, 0.5)   # urdume (vertical)
    yarn_f = noise(nt, vmath(nt, "MULTIPLY", P, (0.09, 0.09, 1.0)), 1700.0, 2.0, 0.5)  # trama (horizontal)
    yarn_d = math_(nt, "MAXIMUM", smooth(nt, yarn_w, 0.62, 0.74), smooth(nt, yarn_f, 0.63, 0.75))
    yarn_l = math_(nt, "MAXIMUM", smooth(nt, yarn_w, 0.36, 0.26), smooth(nt, yarn_f, 0.35, 0.25))
    lin_col = _tint(nt, lin_col, math_(nt, "MULTIPLY", yarn_d, 0.55), (0.84, 0.86, 0.88))
    lin_col = _tint(nt, lin_col, math_(nt, "MULTIPLY", yarn_l, 0.45), (1.08, 1.07, 1.05))
    nrm = bump(nt, math_(nt, "SUBTRACT", yarn_d, math_(nt, "MULTIPLY", yarn_l, 0.5)), 0.30, 0.00025, nrm)
    lin_rough = math_(nt, "ADD", lin_rough, math_(nt, "MULTIPLY", yarn_d, 0.05), clamp=True)
    # costuras (so na camiseta): barra e bocas de manga com bainha de 2,2 cm e pesponto a 1,6 cm;
    # gola canelada 1,8 cm (nervuras de 2,5 mm) com pesponto duplo; costura de ombro, cava, lateral e
    # sob a manga = planos analiticos no espaco de repouso (geom vem de assets/pessoa.py)
    if geom:
        xyzr = sep_xyz(nt, P)
        X, Y, Z = xyzr[0], xyzr[1], xyzr[2]
        AX = math_(nt, "ABSOLUTE", X)
        d_neck, d_hem, d_slv = packed(nt, "d_neck"), packed(nt, "d_hem"), packed(nt, "d_sleeve")
        d_bor = math_(nt, "MINIMUM", d_hem, d_slv)
        step = smooth(nt, d_bor, 0.0235, 0.0205)                       # bainha dobrada (degrau)
        dash = math_(nt, "MULTIPLY", math_(nt, "ADD", math_(nt, "SINE", math_(nt, "MULTIPLY",
                     math_(nt, "ADD", math_(nt, "ADD", X, Y), Z), 2.0 * math.pi / 0.0032)), 1.0), 0.5)
        stitch = math_(nt, "MULTIPLY", smooth(nt, math_(nt, "ABSOLUTE", math_(nt, "SUBTRACT", d_bor, 0.016)), 0.0009, 0.0),
                       smooth(nt, dash, 0.25, 0.55))
        collar = smooth(nt, d_neck, 0.0195, 0.0170)
        ang = math_(nt, "ARCTAN2", X, math_(nt, "SUBTRACT", Y, geom["neck_c"][1]))
        rib = math_(nt, "MULTIPLY", math_(nt, "ADD", math_(nt, "SINE", math_(nt, "MULTIPLY", ang, geom["rib_n"])), 1.0), 0.5)
        rib = math_(nt, "MULTIPLY", rib, collar)
        n_st = math_(nt, "MAXIMUM",
                     smooth(nt, math_(nt, "ABSOLUTE", math_(nt, "SUBTRACT", d_neck, 0.0215)), 0.0008, 0.0),
                     smooth(nt, math_(nt, "ABSOLUTE", math_(nt, "SUBTRACT", d_neck, 0.0245)), 0.0008, 0.0))
        n_st = math_(nt, "MULTIPLY", n_st, smooth(nt, dash, 0.25, 0.55))
        # costuras planas: ombro (coronal y = yc, em cima), lateral (coronal, tronco), cava (plano
        # perpendicular ao braco no ombro) e sob a manga (coronal, metade de baixo da manga)
        J, A = geom["J"], geom["A"]                                     # lado +X; -X por simetria (|x|)
        rel = vmath(nt, "SUBTRACT", node(nt, "ShaderNodeCombineXYZ", {"X": AX, "Y": Y, "Z": Z}).outputs[0], J)
        s_arm = vmath(nt, "DOT_PRODUCT", rel, A)                        # >0 = manga
        cor = math_(nt, "ABSOLUTE", math_(nt, "SUBTRACT", Y, geom["yc"]))
        on_torso = smooth(nt, s_arm, 0.020, 0.005)
        shoulder = math_(nt, "MULTIPLY", on_torso, math_(nt, "MULTIPLY", smooth(nt, Z, geom["sh_z"] - 0.02, geom["sh_z"] + 0.01),
                                                         smooth(nt, d_neck, 0.022, 0.030)))
        side = math_(nt, "MULTIPLY", on_torso, math_(nt, "MULTIPLY", smooth(nt, Z, geom["sh_z"] - 0.04, geom["sh_z"] - 0.08),
                                                     smooth(nt, AX, 0.10, 0.13)))
        arm_perp = vmath(nt, "SUBTRACT", rel, vmath(nt, "SCALE", A, scale=s_arm))
        below = smooth(nt, sep_xyz(nt, arm_perp)[2], 0.01, -0.01)
        under = math_(nt, "MULTIPLY", math_(nt, "MULTIPLY", smooth(nt, s_arm, 0.02, 0.035), below),
                      smooth(nt, d_slv, 0.02, 0.03))
        plane_m = math_(nt, "MAXIMUM", math_(nt, "MAXIMUM", shoulder, side), under)
        seam_c = math_(nt, "MULTIPLY", smooth(nt, cor, 0.0016, 0.0), plane_m)
        arm_hole = math_(nt, "MULTIPLY", smooth(nt, math_(nt, "ABSOLUTE", math_(nt, "SUBTRACT", s_arm, 0.012)), 0.0016, 0.0),
                         smooth(nt, vmath(nt, "LENGTH", rel), 0.16, 0.11))
        seam = math_(nt, "MAXIMUM", seam_c, arm_hole)
        top_c = math_(nt, "MULTIPLY", smooth(nt, math_(nt, "ABSOLUTE", math_(nt, "SUBTRACT", cor, 0.005)), 0.0008, 0.0), plane_m)
        top_a = math_(nt, "MULTIPLY", smooth(nt, math_(nt, "ABSOLUTE", math_(nt, "SUBTRACT", s_arm, 0.018)), 0.0008, 0.0),
                      smooth(nt, vmath(nt, "LENGTH", rel), 0.16, 0.11))
        topst = math_(nt, "MULTIPLY", math_(nt, "MAXIMUM", top_c, top_a), smooth(nt, dash, 0.25, 0.55))
        stitch_all = math_(nt, "MAXIMUM", math_(nt, "MAXIMUM", stitch, n_st), topst)
        lin_col = _tint(nt, lin_col, math_(nt, "MULTIPLY", collar, 0.5), (0.93, 0.95, 0.97))
        lin_col = _tint(nt, lin_col, math_(nt, "MULTIPLY", seam, 0.35), (0.78, 0.80, 0.84))
        lin_col = _tint(nt, lin_col, math_(nt, "MULTIPLY", stitch_all, 0.55), (1.10, 1.08, 1.05))
        h_sm = math_(nt, "SUBTRACT", math_(nt, "ADD", math_(nt, "MULTIPLY", step, 0.6), math_(nt, "MULTIPLY", rib, 0.5)),
                     math_(nt, "ADD", seam, math_(nt, "MULTIPLY", stitch_all, 0.5)))
        nrm = bump(nt, h_sm, 0.8, 0.0006, nrm)
    linen = principled(nt, **{"Base Color": lin_col, "Roughness": lin_rough, "Normal": nrm,
                              "Sheen Weight": LINEN["sheen"], "Sheen Roughness": 0.5,
                              "Specular IOR Level": 0.3})

    # --- jeans
    dn = None
    if images.get("normal") is not None:
        nmt = node(nt, "ShaderNodeTexImage", image=images["normal"])
        try:
            images["normal"].colorspace_settings.name = "Non-Color"
        except TypeError:
            pass
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(nmt.outputs["Color"], nm.inputs["Color"])
        dn = nm.outputs["Normal"]
    denim_n = bump(nt, noise(nt, P, 900.0, 2.0), 0.2, 0.0002, dn)
    denim = principled(nt, **{"Base Color": denim_col, "Roughness": 0.82, "Normal": denim_n,
                              "Specular IOR Level": 0.35, "Sheen Weight": 0.2})
    mix = nt.nodes.new("ShaderNodeMixShader")
    setin(nt, mix.inputs[0], shirt)
    nt.links.new(denim.outputs[0], mix.inputs[1])
    nt.links.new(linen.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return mat


# ---------------------------------------------------------------- areia

SAND = {"albedo": (0.55, 0.50, 0.43), "rough": (0.85, 0.95)}


def sand(fade_r0=10.5, fade_r1=13.0, wet_y0=9.0, wet_y1=11.5):
    """Areia branca em 3 escalas + areia molhada perto da agua + borda que some no HDRI."""
    mat, nt, out = new_material("MAT_areia")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    P = tc.outputs["Object"]  # plano parado: espaco do objeto = mundo
    xyz = sep_xyz(nt, P)

    v = math_(nt, "ADD", 1.0, centered(nt, noise(nt, P, 0.5, 3.0), 0.10))
    v = math_(nt, "ADD", v, centered(nt, noise(nt, P, 6.0, 2.0), 0.06))
    v = math_(nt, "ADD", v, centered(nt, noise(nt, P, 900.0, 1.0), 0.10))
    wet = smooth(nt, math_(nt, "ADD", xyz[1], centered(nt, noise(nt, P, 0.8, 2.0), 1.2)), wet_y0, wet_y1)
    v = math_(nt, "MULTIPLY", v, mix_f(nt, wet, 1.0, 0.68))
    col = vmath(nt, "SCALE", SAND["albedo"], scale=v)
    rough = mix_f(nt, wet, SAND["rough"][1], 0.45)
    rough = math_(nt, "SUBTRACT", rough, centered(nt, noise(nt, P, 40.0, 1.0), 0.10))
    # brilho de graos de quartzo (pontos raros e lisos)
    spark = smooth(nt, voronoi(nt, P, 900.0, "F1", "Distance"), 0.06, 0.0)
    rough = mix_f(nt, math_(nt, "MULTIPLY", spark, 0.8), rough, 0.15)

    # media: marcas de vento (7 cm) distorcidas + pegadas/afundamentos (celulas de 40 cm)
    rip = math_(nt, "SINE", math_(nt, "MULTIPLY",
                                  math_(nt, "ADD", math_(nt, "ADD", xyz[1], math_(nt, "MULTIPLY", xyz[0], 0.3)),
                                        centered(nt, noise(nt, P, 1.5, 2.0), 0.25)),
                                  2.0 * math.pi / 0.07))
    rip = math_(nt, "MULTIPLY", rip, math_(nt, "SUBTRACT", 1.0, wet))
    nrm = bump(nt, rip, 0.35, 0.004)
    cell = voronoi(nt, P, 2.5, "F1", "Distance")
    cell_rand = voronoi(nt, P, 2.5, "F1", "Color")
    pick = smooth(nt, sep_xyz(nt, cell_rand)[0], 0.62, 0.70)
    dent = math_(nt, "MULTIPLY", smooth(nt, cell, 0.16, 0.02), pick)
    nrm = bump(nt, math_(nt, "MULTIPLY", dent, -1.0), 0.6, 0.02, nrm)
    # pequena: graos 0,7 mm
    nrm = bump(nt, noise(nt, P, 1400.0, 2.0), 0.5, 0.0005, nrm)

    bsdf = principled(nt, **{"Base Color": col, "Roughness": rough, "Normal": nrm, "Specular IOR Level": 0.4})
    # borda radial que dissolve no chao do HDRI (emenda Delta luma <= 0,03 com albedo #C4BCAF)
    r = vmath(nt, "LENGTH", vmath(nt, "MULTIPLY", P, (1.0, 1.0, 0.0)))
    alpha = math_(nt, "SUBTRACT", 1.0, smooth(nt, r, fade_r0, fade_r1))
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    setin(nt, mix.inputs[0], alpha)
    nt.links.new(transp.outputs[0], mix.inputs[1])
    nt.links.new(bsdf.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return mat


# ---------------------------------------------------------------- ajustes de materiais MakeHuman

def tint_existing(mat, rgb_mult, roughness=None):
    """Multiplica a cor base de todos os Principled do material (cilios, sobrancelha, dentes, cabelo-malha)."""
    if mat is None or not mat.use_nodes:
        return
    nt = mat.node_tree
    for n in list(nt.nodes):
        if n.type != "BSDF_PRINCIPLED":
            continue
        sock = n.inputs["Base Color"]
        if sock.is_linked:
            src = sock.links[0].from_socket
            nt.links.remove(sock.links[0])
            nt.links.new(vmath(nt, "MULTIPLY", src, rgb_mult), sock)
        else:
            c = sock.default_value
            sock.default_value = (c[0] * rgb_mult[0], c[1] * rgb_mult[1], c[2] * rgb_mult[2], 1.0)
        if roughness is not None and not n.inputs["Roughness"].is_linked:
            n.inputs["Roughness"].default_value = roughness


def neutral_gray(name="MAT_cinza18", gray=0.18):
    mat, nt, out = new_material(name)
    b = principled(nt, **{"Base Color": (gray, gray, gray), "Roughness": 0.9})
    nt.links.new(b.outputs[0], out.inputs["Surface"])
    return mat
