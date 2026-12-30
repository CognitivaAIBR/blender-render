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
    n.inputs["From Min"].default_value = e0
    n.inputs["From Max"].default_value = e1
    return n.outputs["Result"]


def attr(nt, name, out="Fac"):
    n = nt.nodes.new("ShaderNodeAttribute")
    n.attribute_type = "GEOMETRY"
    n.attribute_name = name
    return n.outputs[out]


def noise(nt, vec, scale, detail=2.0, rough=0.5, out="Fac"):
    n = nt.nodes.new("ShaderNodeTexNoise")
    try:
        n.noise_dimensions = "3D"
    except AttributeError:
        pass
    setin(nt, n.inputs["Vector"], vec)
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    return n.outputs[out]


def voronoi(nt, vec, scale, feature="F1", out="Distance", randomness=1.0):
    n = nt.nodes.new("ShaderNodeTexVoronoi")
    n.voronoi_dimensions = "3D"
    n.feature = feature
    setin(nt, n.inputs["Vector"], vec)
    n.inputs["Scale"].default_value = scale
    n.inputs["Randomness"].default_value = randomness
    return n.outputs[out]


def bump(nt, height, strength, distance, normal=None):
    n = nt.nodes.new("ShaderNodeBump")
    setin(nt, n.inputs["Height"], height)
    n.inputs["Strength"].default_value = strength
    n.inputs["Distance"].default_value = distance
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
    "lips": "#A9604F",       # [decisao do Artista] labio 1 tom mais vermelho/escuro que a base
    "hair": "#2A1E17",
    "beard": "#1E1712",
    "sss_radius_mm": (3.67, 1.37, 0.68),   # Jensen 2001 skin1
    "sss_scale": 0.001,                     # se ficar "cera": 0,0006 (estilo.md)
    "ior": 1.4,
    "rough": {"face": 0.50, "tzone": 0.34, "lips": 0.35, "body": 0.56},
}


def skin(lm, detail_image=None, detail_mean=None):
    """Pele realista. lm = marcos faciais (metros, espaco de repouso) de assets/pessoa.py.

    Atributos de ponto usados (gerados em pessoa.py): rest_co, m_beard, m_lips, m_tzone,
    m_cheek, m_flush, m_crease, m_scalp, m_body, m_forehead.
    """
    mat, nt, out = new_material("MAT_pele")
    P = attr(nt, "rest_co", "Vector")
    m = {k: attr(nt, k) for k in ("m_beard", "m_lips", "m_tzone", "m_cheek", "m_flush",
                                  "m_crease", "m_scalp", "m_body", "m_forehead")}

    # --- cor: base x variacao em 3 escalas (5 cm / 1 cm / 2 mm)
    n_l = noise(nt, P, 18.0, 2.0, 0.5)
    n_m = noise(nt, P, 95.0, 3.0, 0.55)
    n_s = noise(nt, P, 480.0, 1.0, 0.5)
    v = math_(nt, "ADD", 1.0, centered(nt, n_l, 0.12))
    v = math_(nt, "ADD", v, centered(nt, n_m, 0.08))
    v = math_(nt, "ADD", v, centered(nt, n_s, 0.06))
    base = node(nt, "ShaderNodeRGB")
    base.outputs[0].default_value = srgb_hex(SKIN["base"]) + (1.0,)
    col = vmath(nt, "SCALE", base.outputs[0], scale=v)

    # textura pintada do MakeHuman (CC0) so como mapa de detalhe de luminancia (manchas, labio, sardas)
    if detail_image is not None:
        tex = node(nt, "ShaderNodeTexImage", image=detail_image, interpolation="Cubic")
        bw = node(nt, "ShaderNodeRGBToBW")
        nt.links.new(tex.outputs["Color"], bw.inputs[0])
        ratio = math_(nt, "DIVIDE", bw.outputs[0], max(detail_mean or 0.5, 0.05))
        ratio = math_(nt, "MINIMUM", math_(nt, "MAXIMUM", ratio, 0.6), 1.4)
        detail = mix_f(nt, 0.45, 1.0, ratio)
        col = vmath(nt, "SCALE", col, scale=detail)

    # rubor (bochecha/nariz/orelha) 15-30 %
    flush = node(nt, "ShaderNodeRGB")
    flush.outputs[0].default_value = srgb_hex(SKIN["flush"]) + (1.0,)
    flush_amt = math_(nt, "MULTIPLY", math_(nt, "MAXIMUM", m["m_flush"], math_(nt, "MULTIPLY", m["m_cheek"], 0.7)),
                      math_(nt, "ADD", 0.22, centered(nt, n_m, 0.16)))
    col = mix_rgb(nt, flush_amt, col, vmath(nt, "SCALE", flush.outputs[0], scale=v))
    # labios
    lips = node(nt, "ShaderNodeRGB")
    lips.outputs[0].default_value = srgb_hex(SKIN["lips"]) + (1.0,)
    col = mix_rgb(nt, math_(nt, "MULTIPLY", m["m_lips"], 0.75), col, vmath(nt, "SCALE", lips.outputs[0], scale=v))
    # vincos: mascara (palpebra, sob o queixo) + cavidades por pointiness
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    cav = smooth(nt, math_(nt, "SUBTRACT", 0.5, geo.outputs["Pointiness"]), 0.0, 0.08)
    crease_amt = math_(nt, "MAXIMUM", m["m_crease"], math_(nt, "MULTIPLY", cav, 0.6))
    crease = node(nt, "ShaderNodeRGB")
    crease.outputs[0].default_value = srgb_hex(SKIN["crease"]) + (1.0,)
    col = mix_rgb(nt, math_(nt, "MULTIPLY", crease_amt, 0.45), col, crease.outputs[0])
    # barba de 3 dias: pele 15-25 % mais escura, levemente acinzentada, borda quebrada por ruido
    beard_m = math_(nt, "MULTIPLY", m["m_beard"], math_(nt, "ADD", 0.85, centered(nt, noise(nt, P, 260.0, 2.0), 0.4)))
    beard_m = math_(nt, "MINIMUM", beard_m, 1.0)
    dark = vmath(nt, "MULTIPLY", col, (0.74, 0.76, 0.80))
    col = mix_rgb(nt, beard_m, col, dark)
    # couro cabeludo sob o cabelo
    hairc = node(nt, "ShaderNodeRGB")
    hairc.outputs[0].default_value = srgb_hex(SKIN["hair"]) + (1.0,)
    col = mix_rgb(nt, math_(nt, "MULTIPLY", m["m_scalp"], 0.75), col, hairc.outputs[0])

    # --- roughness por zona
    R = SKIN["rough"]
    rough = mix_f(nt, m["m_body"], R["face"], R["body"])
    rough = mix_f(nt, m["m_tzone"], rough, R["tzone"])
    rough = mix_f(nt, m["m_lips"], rough, R["lips"])
    rough = math_(nt, "ADD", rough, math_(nt, "MULTIPLY", beard_m, 0.05))
    rough = math_(nt, "ADD", rough, centered(nt, n_m, 0.08), clamp=True)

    # --- relevo em 3 escalas
    # media: linhas da testa (periodo 9 mm), so na testa, quebradas por ruido
    xyz = sep_xyz(nt, P)
    lines = math_(nt, "SINE", math_(nt, "MULTIPLY",
                                    math_(nt, "ADD", xyz[2], centered(nt, noise(nt, P, 40.0, 2.0), 0.004)),
                                    2.0 * math.pi / 0.009))
    lines = math_(nt, "MULTIPLY", lines, math_(nt, "MULTIPLY", m["m_forehead"], noise(nt, P, 25.0, 1.0)))
    nrm = bump(nt, lines, 0.25, 0.00015)
    # fina: micro-relevo ~1,5 mm (losangos da pele) — mais forte no corpo/pescoco que no rosto
    fine = noise(nt, P, 650.0, 4.0, 0.6)
    nrm = bump(nt, fine, mix_f(nt, m["m_body"], 0.22, 0.32), 0.00008, nrm)
    # poros 0,10-0,30 mm: Voronoi F1 (celula ~0,33 mm), mais fundos na zona T e bochechas
    pore = voronoi(nt, P, 3000.0, "F1", "Distance")
    pore_mask = math_(nt, "ADD", 0.45, math_(nt, "MULTIPLY", math_(nt, "MAXIMUM", m["m_tzone"], m["m_cheek"]), 0.55))
    pore_mask = math_(nt, "MULTIPLY", pore_mask, math_(nt, "SUBTRACT", 1.0, math_(nt, "MULTIPLY", m["m_lips"], 0.9)))
    pore_h = math_(nt, "MULTIPLY", smooth(nt, pore, 0.0, 0.45), pore_mask)
    nrm = bump(nt, pore_h, 0.35, 0.00004, nrm)
    # foliculos da barba (0,05 mm)
    nrm = bump(nt, math_(nt, "MULTIPLY", noise(nt, P, 1500.0, 1.0), beard_m), 0.3, 0.00005, nrm)

    bsdf = principled(nt, **{
        "Base Color": col, "Roughness": rough, "Normal": nrm,
        "IOR": SKIN["ior"], "Subsurface Weight": 1.0,
        "Subsurface Radius": SKIN["sss_radius_mm"], "Subsurface Scale": SKIN["sss_scale"],
        "Subsurface IOR": SKIN["ior"], "Subsurface Anisotropy": 0.8,
        "Specular IOR Level": 0.5,
        "Sheen Weight": 0.08, "Sheen Roughness": 0.35,   # penugem: so aparece no contraluz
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


# ---------------------------------------------------------------- roupa: camiseta de linho + jeans

LINEN = {"color": "#A9C4DB", "rough": (0.80, 0.90), "sheen": 0.4, "weave_m": 0.0006}


def linen_and_denim(images=None, shirt_only=False):
    """Material unico para o asset de roupa do MakeHuman (camiseta + calca na mesma malha/textura).

    A mascara da camiseta sai da propria textura difusa do asset (camiseta branca = min(R,G,B) alto,
    jeans azul = baixo). Camiseta -> linho azul-claro procedural; calca -> jeans original escurecido.
    images: dict opcional {"diffuse": bpy.types.Image, "normal": Image}.
    """
    images = images or {}
    mat, nt, out = new_material("MAT_linho_jeans")
    P = attr(nt, "rest_co", "Vector")

    # mascara camiseta
    if images.get("diffuse") is not None and not shirt_only:
        tex = node(nt, "ShaderNodeTexImage", image=images["diffuse"])
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(tex.outputs["Color"], sep.inputs[0])
        mn = math_(nt, "MINIMUM", math_(nt, "MINIMUM", sep.outputs[0], sep.outputs[1]), sep.outputs[2])
        shirt = smooth(nt, mn, 0.30, 0.50)
        denim_col = vmath(nt, "MULTIPLY", tex.outputs["Color"], (0.75, 0.78, 0.85))
    else:
        shirt = value(nt, 1.0)
        denim_col = (0.05, 0.08, 0.15)

    # --- linho
    slub_a = noise(nt, vmath(nt, "MULTIPLY", P, (250.0, 250.0, 40.0)), 1.0, 2.0)
    slub_b = noise(nt, vmath(nt, "MULTIPLY", P, (40.0, 40.0, 250.0)), 1.0, 2.0)
    slub = math_(nt, "MULTIPLY", math_(nt, "ADD", slub_a, slub_b), 0.5)
    v = math_(nt, "ADD", 1.0, centered(nt, slub, 0.08))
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
    nrm = bump(nt, slub, 0.15, 0.0002, nrm)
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
