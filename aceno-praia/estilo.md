# Estilo — aceno-praia (números)

Base: `brief.md` e `cena.md` (2026-12-30). Sem vídeo de referência; escolha do David: pessoa realista, praia, fim de tarde, sol baixo em contraluz, 16:9, 1 plano de 10 s, 50 mm f/2,8.
Eixos: metros, Z para cima, câmera olha para +Y, pessoa na origem. "Esquerda" = esquerda do quadro (−X).
Legenda da fonte: **[HDRI]** = medido nesta sessão no arquivo `noordhoek_sunset_4k.hdr` (numpy/OpenCV); **[cena]** = copiado de `cena.md`; **[calc]** = conta óptica/geométrica feita aqui; **[prática]** = regra de foto/cinema/animação; **[decisão]** = escolha do estilista dentro da faixa citada, a validar no render.

---

## 1. HDRI (fundo + luz ambiente)

| Item | Valor | Fonte |
|---|---|---|
| Asset | `noordhoek_sunset` — "Noordhoek Sunset" (Dario Barresi / Jarod Guest), CC0 | Poly Haven API `/assets?t=hdris` e `/info/noordhoek_sunset` |
| Download 4k | https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/4k/noordhoek_sunset_4k.hdr (24 391 199 bytes, md5 `50eaa6b70a3658b40854bf4f6945b4bb`, conferido) | Poly Haven API `/files/noordhoek_sunset` |
| Conteúdo | praia de areia branca, mar no horizonte, sol visível sobre o mar, céu sem nuvens perto do sol, montanha a ~90° do sol | Poly Haven (tags) + prévia `ref/noordhoek_sunset_pano.jpg` |
| Faixa dinâmica | evs_cap 22 (sol não clipado); WB da captura 5313 K | Poly Haven `/info` |
| Sol no arquivo | u = 0,6003; elevação 4,17°; pico de luminância 88 719 | [HDRI] |
| Rotação | Mapping (Point) Z = **−161,1°**, para o sol cair em azimute 35° à esquerda de +Y. Conta (convenção Cycles u = 0,5 − atan2(y,x)/2π): ângulo do sol na textura −36,1°; alvo no mundo 125°; θ = −36,1 − 125 = −161,1° | [calc] |
| Verificação da rotação | render de teste com a câmera girada 35° para a esquerda e 4° para cima: disco do sol no centro ±1°. Se cair espelhado, usar +161,1° | [calc] |
| Corte do sol no HDRI | limitar luminância do HDRI a 50 (nó Vector Math → Minimum 50) e pôr o sol como lâmpada (seção 2). Remove 4,87 de irradiância (Y) em 1086 px, sem dupla contagem | [HDRI] |
| World strength | 1,0 | [decisão] |
| Plano de areia | albedo linear (0,55; 0,50; 0,43) = `#C4BCAF`, roughness 0,85–0,95; Δ luma na emenda com o chão do HDRI ≤ 0,03 | [decisão] (areia branca da prévia) |

## 2. Luz

| Item | Valor | Fonte |
|---|---|---|
| Sol — elevação | **4,2°** (igual ao HDRI, sombras coerentes com o fundo) | [HDRI] |
| Sol — azimute | **35° à esquerda de +Y** (atrás da pessoa, lado esquerdo do quadro). Vetor para o sol (−0,572; 0,817; 0,073) | [decisão]; fora do quadro porque meio-campo horizontal = 19,8° [calc: atan(18/50)] |
| Sol — lâmpada Sun | rotação Euler XYZ (−85,8°; 0°; 35°); cor RGB linear **(1,000; 0,538; 0,161)**; strength **8,2**; ângulo 0,53° | cor e energia = integral do disco no HDRI, RGB (8,21; 4,42; 1,32) [HDRI]; 0,53° = diâmetro angular do Sol |
| Temperatura do sol | ≈ **2750–2800 K** relativo ao branco de 5313 K (razão R:G:B medida 1,88 : 1 : 0,30 = corpo negro 2800 K → 1,87 : 1 : 0,31) | [HDRI] + [calc Planck/CIE 1931] |
| Temperatura do céu (fill) | razão R:G:B na frente do rosto 0,94 : 1 : 1,10 ≈ 6000–6500 K | [HDRI] |
| Key/fill sem rebatedor | lado do sol (sol + céu) ÷ frente do rosto (só céu + chão) = **2,77 EV** | [HDRI] irradiâncias 4,74 + 3,10 vs 1,15 |
| Key/fill alvo | **2,0 EV ± 0,2** | [prática] retrato em contraluz com rebatedor: 1,5–2,5 EV |
| Rebatedor (fill) | Area light 1,0 × 1,0 m em (0,9; −1,6; 1,35) apontando para (0; −0,09; 1,62); cor (1,00; 0,86; 0,72); potência ajustada até a bochecha subir **+0,8 EV** em relação ao render sem rebatedor | [decisão]; simula areia/rebatedor dourado [prática] |
| Rim no cabelo/ombros | vem do Sol (sem lâmpada extra). Alvo: rim no cabelo 1,5–2,5 EV acima da bochecha; no máximo 0,5% dos pixels da pessoa acima de 0,98 de luma display | [prática] contraluz +1,5–2,5 EV; [decisão] limite de clip |
| Exposição | Color Management: AgX, Exposure **+0,5 EV**. Conta: radiância da bochecha com rebatedor ≈ 0,204 → alvo 0,29 linear (+0,7 EV acima de 18% cinza); log2(0,29/0,204) = 0,51 | [calc]; +0,5 a +1 EV para pele clara/média = Zona VI do sistema de zonas (Adams) |

## 3. Câmera (copiado do cena.md + contas)

| Item | Valor | Fonte |
|---|---|---|
| Lente / sensor | 50 mm; sensor 36 mm (fit horizontal → 36 × 20,25 mm em 16:9) | [cena] + [calc] |
| Abertura / foco | f/2,8; foco 3,0 m | [cena] |
| Posição / alvo | (0; −3,00; 1,40) → alvo (0; 0; 1,45); inclinação +0,95° (revisão do diretor: horizonte saía no queixo) | [cena] + [calc] |
| Campo a 3,0 m | 2,16 m × 1,215 m; enquadramento 0,84–2,06 m em Z (cintura a 0,30 m acima da cabeça) | [calc] |
| Pixel no rosto | 1,125 mm/px a 3,0 m; 1,05 mm/px a 2,8 m. Rosto (140 mm) ≈ 125–133 px de largura | [calc] |
| Movimento | parada 0–203; avanço reto y −3,00 → −2,80 nos quadros 204–239 (20 cm em 1,5 s, ease-in), mesma altura e alvo; velocidade máx. ≈ 0,27 m/s | [cena] + [calc] |
| Profundidade de campo (c = 0,03 mm) | 2,73–3,32 m com foco em 3,0 m | [calc] hiperfocal 29,8 m |
| Atenção ao foco | olhos ficam a 2,91 m (início) e 2,71 m (fim do avanço) → 2,71 m está fora do limite de 2,73 m. Recomendação: foco em Empty nos olhos (0; −0,09; 1,62) — 2,91 → 2,71 m | [calc]; decisão final do diretor |
| Horizonte | na altura da câmera (1,40 m), passa no peito da pessoa, ~46% da altura do quadro a partir de baixo | [cena] + [calc] |
| Areia visível | do chão a 5,8 m da câmera (2,8 m atrás da pessoa) até a linha d'água a 12 m | [calc] borda inferior a −14,5° |

## 4. Pessoa realista

| Item | Valor | Fonte |
|---|---|---|
| Pele — base | `#C48A69` (albedo linear 0,31; saturação HSV 0,46) | [decisão] Fitzpatrick III–IV; dentro de 30–240 sRGB (Allegorithmic PBR Guide) |
| Pele — sombra/dobras | `#8E5A40` (albedo 0,13) — vincos, sob o queixo, pálpebra | [decisão] |
| Pele — rubor nariz/orelhas/bochechas | `#C77A62` (albedo 0,27), máscara 15–30% sobre a base | [decisão]; orelhas também recebem SSS do contraluz |
| Subsurface | Random Walk (Skin); peso 1,0; raio RGB **(3,67; 1,37; 0,68) mm** (Scale 0,001 com raio 3,67/1,37/0,68); IOR 1,40. Se ficar cera: Scale 0,0006 | Jensen et al. 2001, "A Practical Model for Subsurface Light Transport", tabela skin1 |
| Especular | IOR 1,4 (F0 ≈ 0,028) | F0 de pele 0,028 (literatura PBR em tempo real) |
| Roughness — testa, nariz, zona T | 0,30–0,38 | [prática] pele oleosa na zona T |
| Roughness — bochechas, queixo | 0,45–0,55 | [prática] |
| Roughness — lábios | 0,30–0,40 | [prática] |
| Roughness — pescoço/braços | 0,50–0,60 | [prática] |
| Poros | diâmetro 0,10–0,30 mm; profundidade no bump 0,02–0,05 mm; abaixo de 1 px (1,1 mm/px) → só quebram o especular, não aparecem como pontos | dermatologia: poros faciais 0,02–0,5 mm; [calc] pixel |
| Barba de 3 dias | comprimento 1,0–1,5 mm; diâmetro do fio 0,08–0,10 mm; 40 fios/cm²; cor `#1E1712`; escurecer a pele em 15–25% na área da barba + bump 0,05 mm | crescimento 0,3–0,5 mm/dia [prática]; [decisão] densidade |
| Cabelo | `#2A1E17`; topo 3–5 cm, laterais 1,0–1,5 cm; Principled Hair (Chiang): melanina 0,85, vermelho 0,30, roughness 0,30, radial 0,30; fio 0,07 mm | [decisão]; brief "cabelo curto escuro" |
| Camiseta linho azul-clara | `#A9C4DB` (albedo 0,53; sat 0,23); roughness 0,80–0,90; sheen 0,3–0,5 | [decisão] |
| Trama do linho | passo 0,6 mm (≈ 16 fios/cm); irregularidade (slub) 2–10 mm; < 1 px → aplicar como normal map filtrado, nunca como textura de cor de alto contraste (evita moiré) | linho tela 12–20 fios/cm [prática]; [calc] pixel |
| Rugas | grandes: comprimento de onda 8–15 cm, amplitude 5–15 mm; médias: 2–5 cm, amplitude 1–3 mm | [decisão] linho amassa |
| Vento 3 m/s da esquerda | pontas do cabelo 3–8 mm a 1,5–3 Hz; barra/mangas da camiseta 5–15 mm | [cena] velocidade; amplitudes = [decisão] |

## 5. Mar / areia / céu (paleta)

Hex medidos na janela do quadro (u 0,641–0,752 após a rotação), cromaticidade do HDRI:

| Zona | Hex | Saturação HSV | Luminância HDRI (mediana) | Fonte |
|---|---|---|---|---|
| Céu 6–13° | `#CCD0CA` | 0,03 | 1,39 | [HDRI] |
| Céu 0,5–6° | `#ECDBB7` | 0,23 | 1,69 | [HDRI] |
| Mar no horizonte (−1,5 a 0,5°) | `#9C9483` | 0,17 | 0,48 | [HDRI] |
| Areia (chão HDRI) | `#C3B098` | 0,22 | 0,64 | [HDRI] |
| Plano de areia (albedo) | `#C4BCAF` | 0,11 | — | [decisão] |
| Mar perto (plano/ondas a 12–25 m) | base `#9C9483` refletindo o céu; espuma `#E6E1D6` | — | — | [HDRI] + [decisão] |

| Regra | Valor | Fonte |
|---|---|---|
| Saturação média do fundo | 0,15–0,23 | [HDRI] |
| Saturação da pele | 0,45–0,55 | [decisão] — pele acima do fundo |
| Contraste pessoa × fundo (cena-linear) | céu atrás da cabeça +2,8 a +3,1 EV acima da bochecha; mar +1,2 EV; areia iluminada +0,3 EV | [HDRI] 1,39/1,69/0,48 vs bochecha 0,29 após exposição |
| Contraste no render (display, após AgX) | bochecha luma 0,45–0,55; céu atrás da cabeça 0,80–0,90; **Δ luma ≥ 0,30** (pessoa sempre mais escura que o céu) | [calc] a partir dos EV acima; conferir no frame |
| Desfoque do fundo (círculo de confusão no sensor; d = distância à câmera — a linha d'água, 12 m atrás da pessoa, fica a d = 15 m) | d = 12 m: 0,227 mm = **12 px**; ondas 15 m: 0,242 mm = **13 px**; 25 m: 0,266 mm = 14 px; horizonte: 0,303 mm = **16 px** de diâmetro (1920 px) | [calc] c = f²/(N(s−f)) · (d−s)/d; 53,3 px/mm |
| Desfoque após avanço (y = −2,80, foco 2,71 m) | 15 m ≈ 14 px; horizonte ≈ 18 px | [calc] |

## 6. Movimento humano (limites)

| Item | Valor | Fonte |
|---|---|---|
| Aceno | ±25° no cotovelo, 4 ciclos de 1,0 s → velocidade angular de pico **157°/s**; teto **200°/s** | [cena] + [calc] A·2π/T |
| Atraso do pulso | **2–3 quadros** (83–125 ms) atrás do antebraço; amplitude extra do pulso ±10–15° | [prática] overlap/follow-through (Williams, *The Animator's Survival Kit*: 1–3 quadros) |
| Atraso dos dedos | 1–2 quadros atrás do pulso; abertura 5–10° oscilando | [prática] |
| Ombro durante o aceno | contramovimento ±1–2° | [prática] |
| Subida/descida do braço | 0,8 s e 1,5 s, ease in-out, sem interpolação linear | [cena] |
| Transferência de peso | ao subir o braço, tronco inclina 1–2° para o lado oposto e quadril desloca 0,5–1 cm | [prática] |
| Micro-movimento corporal | balanço de 0,5–1 cm, 0,2–0,3 Hz, o tempo todo (nunca 0 cm) | posturografia: oscilação em pé parado 0,5–1 cm, < 0,5 Hz |
| Respiração | peito +1 cm a cada 4 s (15/min) | [cena]; normal 12–20/min |
| Piscadas | 0,15 s (fecha 1–2 quadros, abre 2); em 1,2 s [cena] + **2 extras** em ~5,7 s e ~9,0 s (fora do "Oi!") | taxa espontânea 15–20/min → 2–3 em 10 s |
| Olhar | fixo na lente; microsacadas 0,5–1° a cada 1–2 s | [prática] |
| Sorriso | AU12 (canto da boca) + AU6 (bochecha sobe 2–3 mm, pálpebra inferior fecha 10–20%); sem AU6 o sorriso lê como falso | Ekman, FACS (sorriso de Duchenne) |
| Cabeça no aceno | inclina 5° e sobe 2° | [cena] |
| Lip sync "Oi!" | boca abre 1,2 cm; forma da boca 1–2 quadros **antes** do som; "O" (lábios arredondados) → "I" (lábios esticados) | [cena]; [prática] antecipação de visema |

## 7. Grade final / cor

| Item | Valor | Fonte |
|---|---|---|
| View transform | AgX, look "Base Contrast"; WB = do HDRI (5313 K), sem correção extra | [decisão] |
| Curva (display, entrada → saída) | (0 → 0,02) (0,25 → 0,235) (0,5 → 0,5) (0,75 → 0,77) (1 → 0,98) | [decisão] preto levantado 2%, S de ±1,5% |
| Granulação | temporal (muda a cada quadro); desvio-padrão da luma no céu liso **0,8–1,2%** (2–3 de 255); grão 1–1,5 px. Em ffmpeg `noise=c0s=N:c0f=t`, ajustar N até medir esse desvio | [prática] grão 35 mm leve; também quebra banding no céu |
| Vinheta | cantos −0,3 EV ±0,05 vs centro; 60% central do raio sem queda | [decisão]; lentes 50 mm a f/2,8 caem 0,5–1 EV (o motor não simula) |
| Sem flicker | região estática (céu de canto 100 × 100 px): desvio-padrão da luma média entre quadros ≤ 0,3 de 255; salto entre o último quadro de um job e o primeiro do próximo ≤ 0,5%; seed fixa; mesmas configurações em todos os jobs da matrix | [decisão] métrica de aceite |
| Saída | render EXR 16-bit half → H.264 yuv420p CRF 16–18, 24 fps, 1920×1080 | [brief] + [decisão] CRF |

## 8. Som

| Item | Valor | Fonte |
|---|---|---|
| Ambiente (ondas + vento) | **−28 a −26 LUFS** integrado nos 10 s | pedido + [cena] "12 dB abaixo da fala" (−15 − 12 = −27) |
| Fala "Oi!" | **−16 a −14 LUFS** (loudness momentânea máx., janela 400 ms — a sílaba tem 0,4 s, curta demais para integrado com gate) | pedido; medição ITU-R BS.1770-4 / EBU R128 |
| Pico | ≤ −1,0 dBTP | EBU R128 / plataformas de streaming |
| Tempos | fala começa no quadro 72 (3,0 s); ondas com pico em ~1,5 s e ~7,5 s (nenhum sobre a fala); fade-in 0,3 s; fade-out 0,5 s | [cena] |
| Formato | AAC 48 kHz | [brief] |

---

## Prévia do HDRI
`workspace/creative/blender/aceno-praia/ref/noordhoek_sunset_pano.jpg` (tonemapeado, só para consulta).
