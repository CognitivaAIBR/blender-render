"""Presets de render — Cycles em CPU (GitHub Actions ubuntu-latest, 4 vCPU, sem GPU) + OpenImageDenoise.

| preset | resolucao  | amostragem                                   |
|--------|------------|----------------------------------------------|
| ficha  | 960x540    | 64 spp fixos + OIDN (cada quadrante da grade) |
| still  | 960x540    | 64 spp fixos + OIDN                           |
| low    | 960x540    | 32 spp fixos + OIDN                           |
| final  | 1920x1080  | adaptativo: limiar 0,01, max 224, min 32, SEM denoiser (detalhe) |

Todos os presets usam as MESMAS configuracoes de luz/cor/seed (estilo.md secao 7: sem flicker entre
jobs da matrix -> seed fixa, nada aleatorio por job).
"""
import math

PRESETS = {
    "ficha": {"res": (960, 540), "samples": 64, "adaptive": False, "threshold": 0.0},
    "still": {"res": (960, 540), "samples": 64, "adaptive": False, "threshold": 0.0},
    "low": {"res": (960, 540), "samples": 32, "adaptive": False, "threshold": 0.0},
    "final": {"res": (1920, 1080), "samples": 224, "adaptive": True, "threshold": 0.01, "denoise": False},
}
# detalhe 2027-01: no final o OIDN apagava justamente o detalhe pedido (fios de cabelo/barba viravam
# massa lisa, poros/trama sumiam; teste local lado a lado). Final sem denoiser: o limiar adaptativo
# 0,01 deixa ~1 % de ruido, na faixa do grao pedido no estilo.md secao 7 (0,8-1,2 % no ceu).
# Teto 256 -> 224: Actions mediu 762-780 s/quadro com 256; 224 = -6 % (teste local) para ficar <= 12 min.

# estilo.md secao 7 — curva display (entrada -> saida)
GRADE_CURVE = [(0.0, 0.02), (0.25, 0.235), (0.5, 0.5), (0.75, 0.77), (1.0, 0.98)]
EXPOSURE_EV = 0.5          # estilo.md secao 2 (Zona VI)
SEED = 1976                # fixa em todos os jobs


def _try_set(obj, attr, values):
    """Atribui o primeiro valor aceito (nomes de enum mudam entre versoes)."""
    for v in values:
        try:
            setattr(obj, attr, v)
            return v
        except (TypeError, AttributeError, ValueError):
            continue
    print("[render_cfg] aviso: nao consegui definir %s em %s" % (attr, obj))
    return None


def apply(scene, preset, fps=24, frame_start=0, frame_end=239, color_grade=True):
    if preset not in PRESETS:
        raise ValueError("preset invalido: %s" % preset)
    p = PRESETS[preset]
    r = scene.render
    r.engine = "CYCLES"
    r.resolution_x, r.resolution_y = p["res"]
    r.resolution_percentage = 100
    r.fps = int(fps)
    r.fps_base = 1.0
    scene.frame_start = frame_start
    scene.frame_end = frame_end
    r.use_persistent_data = True            # reaproveita BVH estatico entre quadros do mesmo job
    r.film_transparent = False
    r.use_motion_blur = True                # obturador 180 graus (cinema), aceno a 157 graus/s borra de leve
    r.motion_blur_shutter = 0.5
    r.threads_mode = "AUTO"

    c = scene.cycles
    c.device = "CPU"
    c.samples = p["samples"]
    c.use_adaptive_sampling = p["adaptive"]
    if p["adaptive"]:
        c.adaptive_threshold = p["threshold"]
        c.adaptive_min_samples = 32
    c.seed = SEED
    c.use_animated_seed = False
    c.use_denoising = p.get("denoise", True)
    _try_set(c, "denoiser", ["OPENIMAGEDENOISE"])
    _try_set(c, "denoising_input_passes", ["RGB_ALBEDO_NORMAL"])
    _try_set(c, "denoising_prefilter", ["ACCURATE"])
    _try_set(c, "denoising_quality", ["HIGH"])
    try:
        c.denoising_use_gpu = False
    except AttributeError:
        pass
    # Caminhos de luz: suficiente para SSS + cabelo + olho (cornea) sem desperdicar CPU
    c.max_bounces = 8
    c.diffuse_bounces = 3
    c.glossy_bounces = 3
    c.transmission_bounces = 8
    c.volume_bounces = 0
    c.transparent_max_bounces = 32          # cilios/sobrancelhas MakeHuman sao cartoes com alpha
    c.caustics_reflective = False
    c.caustics_refractive = False
    c.sample_clamp_direct = 0.0
    c.sample_clamp_indirect = 8.0
    c.blur_glossy = 1.0
    try:
        c.use_light_tree = True
    except AttributeError:
        pass
    c.pixel_filter_type = "BLACKMAN_HARRIS"
    c.filter_width = 1.2     # still 1 "pessoa mole": 1,5 px (padrao) amacia o rosto de ~65 px; 1,2 ainda sem serrilhado
    try:  # fios como fitas viradas para a camera: bem mais rapido que tubo 3D a 1 mm/px
        scene.cycles_curves.shape = "RIBBONS"
        scene.cycles_curves.subdivisions = 2
    except AttributeError:
        pass

    # Cor: AgX + Base Contrast, exposicao +0,5 EV, curva do estilo.md
    vs = scene.view_settings
    scene.display_settings.display_device = "sRGB"
    _try_set(vs, "view_transform", ["AgX"])
    _try_set(vs, "look", ["AgX - Base Contrast", "Base Contrast", "None"])
    vs.exposure = EXPOSURE_EV if color_grade else 0.0
    vs.gamma = 1.0
    vs.use_curve_mapping = bool(color_grade)
    if color_grade:
        _set_curve(vs.curve_mapping, GRADE_CURVE)

    # Saida: PNG 16 bits RGB (o job final do workflow converte para H.264 yuv420p)
    im = r.image_settings
    try:
        im.media_type = "IMAGE"  # Blender 5.x
    except (AttributeError, TypeError):
        pass
    im.file_format = "PNG"
    im.color_mode = "RGB"
    im.color_depth = "16"
    im.compression = 15
    r.use_file_extension = True
    return p


def _set_curve(cm, pts):
    curve = cm.curves[3]  # curva "C" (combinada)
    while len(curve.points) > 2:
        curve.points.remove(curve.points[-1])
    curve.points[0].location = pts[0]
    curve.points[1].location = pts[-1]
    for x, y in pts[1:-1]:
        curve.points.new(x, y)
    cm.update()


def estimate_note():
    return ("final: 1920x1080 adaptativo 0,01/256 em 4 vCPU -> estimativa 3-6 min/quadro; "
            "medir no log 'FRAME n: X s' do degrau low/still e recalcular chunks.")
