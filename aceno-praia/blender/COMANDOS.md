# aceno-praia — comandos do diretor (render no GitHub Actions)

Repo: `CognitivaAIBR/blender-render` (público). Clone na VPS: `~/render-farm/blender-render`.
Blender **5.3.1 Linux x64** (sha256 fixo no workflow), Cycles CPU + OpenImageDenoise.
Quadros no índice do `camera.json`: **0–239** (24 fps). `1-240` é recusado de propósito.

## 1. Copiar o projeto para o repo (sem binário grande)
```bash
cd ~/render-farm/blender-render
rsync -a --delete \
  --exclude 'previs/frames/' --exclude 'previs/vendor/' --exclude 'previs/check/' --exclude 'previs/*.mp4' \
  --exclude 'ref/' --exclude 'blender/_assets/' --exclude 'blender/renders/' --exclude '__pycache__/' \
  /home/ubuntu/cognitiva-work/workspace/creative/blender/aceno-praia/ aceno-praia/
mkdir -p .github/workflows && cp aceno-praia/blender/ci/render.yml .github/workflows/render.yml
git add aceno-praia .github/workflows/render.yml
git commit -m "aceno-praia: cena Blender + workflow de render"
git push
```
Precisa ir: `camera.json`, `estilo.md`, `cena.md`, `brief.md`, `previs/anim.json`, `blender/**`.
HDRI, MPFB e packs MakeHuman são baixados no workflow por `blender/fetch_assets.sh` (URLs fixas + SHA-256, com `actions/cache`).

## 2. Disparar, em ordem (só avance olhando o resultado do degrau anterior)
Pelo site: Actions → **render** → Run workflow. Ou com `gh`:

| Degrau | Comando | Jobs | Relógio estimado |
|---|---|---|---|
| ficha | `gh workflow run render.yml -R CognitivaAIBR/blender-render -f project=aceno-praia -f mode=ficha -f frames=0 -f chunks=1` | 1 | 12–20 min |
| still (quadro 108) | `gh workflow run render.yml -R CognitivaAIBR/blender-render -f project=aceno-praia -f mode=still -f frames=108 -f chunks=1` | 1 | 8–12 min |
| low | `gh workflow run render.yml -R CognitivaAIBR/blender-render -f project=aceno-praia -f mode=low -f frames=0-239 -f chunks=20` | 20 | 12–20 min |
| final | `gh workflow run render.yml -R CognitivaAIBR/blender-render -f project=aceno-praia -f mode=final -f frames=0-239 -f chunks=20` | 20 | 60–85 min |

Acompanhar e baixar:
```bash
gh run list -R CognitivaAIBR/blender-render -w render -L 3
gh run watch <run-id> -R CognitivaAIBR/blender-render
gh run download <run-id> -R CognitivaAIBR/blender-render -n render-<modo> \
  -D /home/ubuntu/cognitiva-work/workspace/creative/blender/aceno-praia/blender/renders/<modo>
```
Artifact `render-<modo>`: MP4 (H.264, yuv420p, 24 fps, CRF 16) + PNGs (ficha/still) + `logs/`.
O resumo do run mostra `FRAME n: X s`, a média por quadro, a altura medida do MPFB, a calibração da boca e todo `AVISO`.

## 3. O que conferir em cada degrau
- **ficha**: rosto e mão de perto (quadro 108). Palma virada para a câmera, dedos abertos, dedões no lado certo, cotovelo dobrando para o lado anatômico, sem "bala de papel" no antebraço. Cabelo/barba presentes (se faltar → `AVISO: sistema de partículas`). Log: `altura MPFB ... -> escala` perto de 1,0.
- **still 108**: sol fora do quadro, contraluz à esquerda do quadro (se o rim vier do lado errado, HDRI espelhado → `HDRI_ROT_Z_DEG = +161.1` em `lib/beach.py`). Bochecha +0,8 EV com o rebatedor (`REFLECTOR["power_w"]`, partida 10 W). Pele: luma 0,45–0,55; céu atrás da cabeça 0,80–0,90.
- **low**: tempo do aceno, "Oi!" (boca abre ~1,2 cm entre 72–81; log `boca: ... abertura=X mm`), 3 piscadas (29, 137, 216), avanço da câmera 204–239.

## 4. Orçamento do final (< 90 min de relógio)
20 jobs × 12 quadros. Regra: `t_final ≈ 8 × t_still` (4× pixels, ~2× amostras médias no adaptativo).
Estimativa: still 30–45 s/quadro → final 4–6 min/quadro → 12 × 5 min + ~7 min de preparo + ~3 min de montagem ≈ **70 min**.
Se o still passar de ~50 s (final > 6,5 min/quadro), antes do final ajuste em `lib/render_cfg.py`:
`final.threshold` 0,01 → 0,015 (≈ −25 %) ou `samples` 256 → 192. Avise o David antes, porque isso muda o acabamento.

## Detalhe (2027-01-01, pedido do David: "MUITOS DETALHES" em rosto/pele e cabelo/roupa)
- Final **sem denoiser** (`render_cfg.py`, `final.denoise=False`): o OIDN alisava fios, barba, poros e trama.
  Limiar adaptativo 0,01 deixa ~1 % de ruido = grao do estilo.md secao 7. Still/low seguem com OIDN.
- Tempo medido no Actions (1920x1080): run 53075997218 (q108, teto 256) = 780 s; run 53079268111 (q185, linho
  otimizado, teto 256) = 762 s; run 53081781527 (q108, teto 224, versao aprovada) = 530 s (8,8 min).
  12 quadros por job -> ~2,3-2,5 h por job, dentro do limite de 5 h.
- Cabelo = objeto Curves `CABELO_fios` preso ao osso `head`, vento por Geometry Nodes (tempo da cena, sem simulacao).
  Barba/sobrancelha = particulas no emissor-copia `aceno.pelos` (sem motion blur, emissor invisivel).
- Debug: `ACENO_SUBDIV=1` baixa a subdivisao da camiseta no GN (2 -> 1, -14 % de tempo, vincos mais moles).

## Re-render parcial
Mesmo comando com `frames=A-B` e `chunks` proporcional (12 quadros por job). Os quadros de cada job ficam 3 dias no artifact `frames-<modo>-<idx>`.
