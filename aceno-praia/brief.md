# Brief — aceno-praia

- **Pedido (David, 2026-12-30):** vídeo de 10 s, só uma pessoa acenando.
- **Formato:** 16:9, 1920×1080, 24 fps, 240 quadros, MP4 H.264 + AAC 48 kHz.
- **Estilo da pessoa:** B — realista (risco avisado: rosto e mão de perto são o caso mais difícil do motor).
- **Cenário:** praia.
- **Som:** só um "Oi!" (falado pela pessoa) + ambiente de praia. Sem música, sem narração.
- **Render:** GitHub Actions, repositório público dedicado `CognitivaAIBR/blender-render` (nada nos repos do produto). Sem GPU → Cycles em CPU, quadros divididos em jobs paralelos (matrix).
- **Decisões do diretor (sem pergunta extra):**
  - Pessoa: homem adulto, ~35 anos, 1,76 m, pele morena clara, cabelo curto escuro, barba curta de 3 dias, camiseta de linho azul-clara com manga curta.
  - Luz: fim de tarde, sol baixo vindo de trás e da lateral (contraluz suave favorece pele realista).
  - Fundo: mar e areia desfocados por profundidade de campo (f/2.8) — esconde detalhe do mar e põe o foco na pessoa.
  - Voz do "Oi!": voz clonada do David (VoiceStudio no Mac); se o Mac estiver offline, voz sintética masculina pt-BR.
- **Critério de entrega:** Avaliador independente com nota ≥ 9,5; máximo 3 tentativas.
