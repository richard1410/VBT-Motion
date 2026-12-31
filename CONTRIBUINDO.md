# Como ajudar

O que mais falta é **teste em aparelho de verdade**: Quest, VR Box, trackers SlimeVR, owoTrack, joysticks e webcams variadas. Diga o que usou, o que fez e o que aconteceu, com o texto de *Ajuda, Copiar relatório de erro*. Confira o texto antes de publicar: ele mostra pastas do seu PC.

## Mexer no código

```
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requisitos.txt
.venv\Scripts\python teste.py
.venv\Scripts\python abrir.py
```

No Linux: `sh instalar.sh` e depois `.venv/bin/python teste.py`.

`teste.py` roda sem câmera, sem SteamVR e sem rede externa. Função nova pede um teste nele.

| Arquivo | Papel |
|---|---|
| `nucleo.py` | Contas: profundidade, corpo, dedos, filtro, calibração pela pessoa |
| `mocap.py` | Câmeras, IA, calibração, motor, configuração |
| `sensores.py` | SlimeVR, owoTrack e VMC de entrada, união com a câmera, partes do avatar |
| `gestos.py` | Poses, ações, clique parado, rosto como botão |
| `celular.py`, `celular.html` | Página do celular: sensor, headset e joystick |
| `saida.py` | SteamVR, Quest, OSC e VMC |
| `entrada.py`, `rosto.py` | Controle e teclado; rosto |
| `janela.py`, `dialogos.py`, `visual.py` | Telas |

## Regras

- Texto de tela curto, em português simples, dizendo o que fazer.
- Erro sempre explica o próximo passo.
- Nenhuma imagem sai do PC.
- Nada de modelo de IA com licença que proíba uso comercial: impediria a GPL.
- O que não foi testado em aparelho é dito no `LEIA-ME.md`.

Ao contribuir, você aceita publicar sob a GPL-3.0.
