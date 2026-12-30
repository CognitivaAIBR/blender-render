#!/usr/bin/env python3
"""Gera previs/anim.json — curvas de rotacao do aceno (graus, por quadro).

Fonte das curvas para o previs Three.js E para o esqueleto do Artista Blender.
Rodar: python3 previs/gen_anim.py   (sem dependencias)
"""
import json, math, os

FPS, FRAMES = 24, 240
H = 1.76  # altura do homem (m)

# Medidas (fracoes antropometricas de Drillis-Contini sobre H = 1,76 m)
RIG = {
    "height_m": H,
    "hip_z": 0.93,                     # 0,530 H
    "shoulder_r_pivot": [-0.20, 0.0, 1.44],  # 0,818 H; direita da pessoa = -X (ela olha para -Y)
    "shoulder_l_pivot": [0.20, 0.0, 1.44],
    "upper_arm_len": 0.327,            # 0,186 H
    "forearm_len": 0.257,              # 0,146 H
    "hand_len": 0.190,                 # 0,108 H
    "head_pivot": [0.0, 0.0, 1.50],    # base do cranio / C1
    "chin_z": 1.53, "head_top_z": 1.76,
}
UA, FA, HL = RIG["upper_arm_len"], RIG["forearm_len"], RIG["hand_len"]

# Poses (graus). Todas as rotacoes do braco sao em torno do eixo Y do mundo
# (plano frontal, visto pela camera); +Y afasta o braco direito do corpo (-X).
REST = {"sh": 6.0, "el": 4.0}
TOP = {"sh": 72.0, "el": 118.0}   # mao ~20 cm acima e ~25 cm para fora do ombro
WAVE_AMP = 25.0                    # +-25 graus no cotovelo
SH_WAVE = 3.0                      # ombro acompanha +-3 graus (lidera)
D_SH_EL = 2                        # atraso ombro -> cotovelo (quadros)
D_EL_WR = 3                        # atraso cotovelo -> pulso (quadros)
WRIST_K = 0.7


def inout(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def ramp(f, f0, f1):
    return inout((f - f0) / (f1 - f0))


def wave_s(f):
    """+1 = mao no ponto mais a esquerda do quadro (para fora); 3,25/4,25/5,25/6,25 s."""
    t = f / FPS
    if t < 3.0 or t > 7.0:
        return 0.0
    env = ramp(f, 72, 78) * (1 - ramp(f, 162, 168))
    return env * math.sin(2 * math.pi * (t - 3.0))


def shoulder(f):
    lift = ramp(f, 48, 67) - ramp(f, 168, 200)
    return REST["sh"] + (TOP["sh"] - REST["sh"]) * lift + SH_WAVE * wave_s(f + D_SH_EL)


def elbow(f):
    lift = ramp(f, 48 + D_SH_EL, 67 + D_SH_EL) - ramp(f, 168 + D_SH_EL, 200 + D_SH_EL)
    return REST["el"] + (TOP["el"] - REST["el"]) * lift - WAVE_AMP * wave_s(f)


def forearm_abs(f):
    return shoulder(f) + elbow(f)


def wrist(f):
    # mao arrastada: o angulo absoluto da mao persegue o do antebraco com 3 quadros de atraso
    w = WRIST_K * (forearm_abs(f - D_EL_WR) - forearm_abs(f))
    return max(-30.0, min(30.0, w))


def head(f):
    env = ramp(f, 72, 84) * (1 - ramp(f, 168, 192))
    t = f / FPS
    nod = -1.5 * math.sin(math.pi * (f - 72) / 10) if 72 <= f <= 82 else 0.0  # "Oi!"
    # X negativo = queixo sobe; Y negativo = topo da cabeca vai para a direita da pessoa (-X)
    return [-2.0 * env + nod, -5.0 * env, 0.0]


def chest_lift(f):
    t = f / FPS
    return 0.005 * (1 - math.cos(2 * math.pi * t / 4.0))  # 0 -> 1 cm -> 0 a cada 4 s


def fk_hand(f):
    """Centro da mao (mundo) — so para conferencia."""
    sx, sy, sz = RIG["shoulder_r_pivot"]
    sz += chest_lift(f)
    a = math.radians(shoulder(f)); b = math.radians(shoulder(f) + elbow(f))
    c = math.radians(shoulder(f) + elbow(f) + wrist(f))
    ex, ez = sx - UA * math.sin(a), sz - UA * math.cos(a)
    wx, wz = ex - FA * math.sin(b), ez - FA * math.cos(b)
    hx, hz = wx - HL / 2 * math.sin(c), wz - HL / 2 * math.cos(c)
    return [round(hx, 4), 0.0, round(hz, 4)]


frames = []
for f in range(FRAMES):
    frames.append({
        "f": f,
        "shoulder_r": [0.0, round(shoulder(f), 3), 0.0],
        "elbow_r": [0.0, round(elbow(f), 3), 0.0],
        "wrist_r": [0.0, round(wrist(f), 3), 0.0],
        "head": [round(v, 3) for v in head(f)],
        "chest_lift_m": round(chest_lift(f), 5),
        "hand_r_center_world": fk_hand(f),
    })

out = {
    "fps": FPS, "frames": FRAMES, "units": "deg", "up": "Z",
    "rotation_mode": "XYZ (convencao Blender: R = Rz*Ry*Rx), relativa ao pai, eixos alinhados ao mundo na pose de repouso",
    "rest_pose": "braco reto para baixo (-Z); pessoa na origem olhando para -Y; direita da pessoa = -X",
    "hierarchy": "root > chest(+chest_lift_m em Z) > [head, shoulder_r > elbow_r > wrist_r]",
    "rig": RIG,
    "poses_deg": {"rest": REST, "top": TOP, "wave_amp_elbow": WAVE_AMP, "shoulder_wave": SH_WAVE},
    "delays_frames": {"shoulder_to_elbow": D_SH_EL, "elbow_to_wrist": D_EL_WR},
    "notes": [
        "Braco do previs gira so no plano frontal (eixo Y). No esqueleto real isso equivale a: ombro abduzido + rotacao externa de ~90 graus do umero (palma para a camera), cotovelo dobrando no plano frontal.",
        "Cena.md pede ombro ~120 / cotovelo ~70 E mao 20 cm acima + 25 cm para fora do ombro; com bracos de 1,76 m as duas coisas nao fecham no plano frontal. O previs prioriza a POSICAO DA MAO (o que aparece no quadro): ombro 72, cotovelo 118 (mao em x~-0,45, z~1,66).",
        "Aceno: cotovelo -25*sin(2*pi*(t-3)) -> ponto mais a esquerda do quadro em 3,25/4,25/5,25/6,25 s; envelope de 6 quadros na entrada/saida.",
        "Pulso = 0,7 * (angulo do antebraco 3 quadros atras - angulo atual), limitado a +-30: mao arrastada (follow-through).",
        "head[0] negativo = queixo sobe 2; head[1] negativo = inclina 5 para a direita da pessoa. Aceno de 1,5 no 'Oi!' (quadros 72-82)."
    ],
    "keyframes": frames,
}
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "anim.json")
with open(path, "w") as fh:
    json.dump(out, fh, indent=1, ensure_ascii=False)
for f in (0, 48, 60, 67, 72, 78, 90, 102, 108, 168, 186, 204):
    k = frames[f]
    print(f, f"{f/FPS:5.2f}s", "sh", k["shoulder_r"][1], "el", k["elbow_r"][1], "wr", k["wrist_r"][1], "hand", k["hand_r_center_world"])
print("wrote", path)
