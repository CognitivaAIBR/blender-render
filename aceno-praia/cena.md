# Cena — aceno-praia (240 quadros, 24 fps)

Eixos: metros, Z para cima. Pessoa na origem, de frente para −Y (olhando para a câmera). Mar atrás dela, em +Y. Um único plano, sem corte.

## Imagem

| Tempo | Quadros | O que acontece |
|---|---|---|
| 0,0–2,0 s | 0–47 | Pessoa parada de pé, pés em (0, 0, 0), altura 1,76 m. Braços soltos ao lado do corpo. Respiração: peito sobe 1 cm e volta a cada 4 s. Piscada de 0,15 s em 1,2 s. Câmera parada em (0, −3,0, 1,40) — horizonte no peito, cabeça inteira contra o céu, alvo (0, 0, 1,45), lente 50 mm, sensor 36 mm, f/2,8, foco a 3,0 m. Enquadramento: da cintura (~1,0 m) até 0,25 m acima da cabeça. |
| 2,0–2,8 s | 48–67 | Braço direito sobe em 0,8 s (ease in-out): ombro ~72°, cotovelo ~118° (ver previs/anim.json). Mão para 20 cm acima do ombro e 25 cm para o lado, palma voltada para a câmera, dedos abertos. Sorriso começa: canto da boca sobe em 0,5 s. |
| 2,8–3,0 s | 68–71 | Mão estabiliza no alto. |
| 3,0–3,4 s | 72–81 | Pessoa diz "Oi!": boca abre ~1,2 cm e fecha (o tempo exato da sílaba segue o WAV). |
| 3,0–7,0 s | 72–167 | Aceno: 4 ciclos de 1,0 s. Antebraço e mão oscilam ±25° em torno do cotovelo (ponto mais à esquerda em 3,25 / 4,25 / 5,25 / 6,25 s). Cabeça inclina 5° para a direita da pessoa e sobe 2° no queixo. Sorriso mantido. |
| 7,0–8,5 s | 168–203 | Braço desce em 1,5 s (ease in-out) até a posição inicial. Sorriso relaxa para 50% em 1,0 s. |
| 8,5–10,0 s | 204–239 | Pessoa parada, respiração continua. Câmera avança em linha reta de y = −3,00 para y = −2,80 (20 cm em 1,5 s, ease-in), mesma altura e mesmo alvo. |

Fundo, o tempo todo: areia em primeiro plano até a linha d'água a ~12 m atrás da pessoa; ondas pequenas (≤ 0,4 m) quebrando a 15–25 m; horizonte na altura da câmera (1,40 m), passando no peito. Cabelo e camiseta mexem com vento de ~3 m/s vindo da esquerda do quadro.

## Som

| Tempo | Som |
|---|---|
| 0,0–10,0 s | Ambiente de praia contínuo: ondas quebrando a cada ~6 s (picos em ~1,5 s e ~7,5 s) + vento leve. Entra em fade-in de 0,3 s e sai em fade-out de 0,5 s. |
| 3,0 s | "Oi!" — uma sílaba, ~0,4 s, começando no quadro 72. É a única fala. Volume da fala −16 a −14 LUFS; ambiente 12 dB abaixo. |
| 3,4–10,0 s | Só ambiente. |
