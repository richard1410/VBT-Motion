# Como ajudar

O que mais falta é **teste em aparelho de verdade**: o aplicativo no seu celular, Quest, VR Box, trackers SlimeVR, owoTrack, joysticks e webcams variadas. Diga o que usou, o que fez e o que aconteceu, com o texto de *Ajuda, Copiar relatório de erro*. Confira o texto antes de publicar: ele mostra pastas do seu PC.

## Traduzir

Não precisa programar. Copie `app/idiomas/en.json`, dê ao arquivo a sigla do seu idioma (`es.json`, `fr.json`), mude `"nome"` e traduza o texto da **direita** de cada linha. O da esquerda e o que está entre `{ }` ficam como estão. Em *Ajuda, Abrir a pasta de configurações*, crie uma pasta `idiomas` e ponha o arquivo nela. Ao abrir o programa de novo, o idioma aparece em *Configurações*, e a página do celular também o usa.

Pode mandar pela metade: o que faltar sai em inglês. Se nunca usou Git, anexe o arquivo numa issue.

## Mexer no código

```
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r app/requisitos.txt
.venv\Scripts\python app/teste.py
.venv\Scripts\python app/abrir.py
```

No Linux: `sh instalar.sh` e depois `.venv/bin/python app/teste.py`.

`teste.py` roda sem câmera, sem SteamVR e sem rede externa. Função nova pede um teste nele. O código fica em `app`.

| Arquivo | Papel |
|---|---|
| `nucleo.py` | Contas: profundidade, corpo, dedos, filtro, calibração pela pessoa |
| `mocap.py` | Câmeras, IA, calibração, motor, configuração |
| `sensores.py` | SlimeVR, owoTrack e VMC de entrada, união com a câmera, partes do avatar |
| `conforto.py` | Virar e andar com o corpo, sem perder o monitor de vista |
| `perfis.py` | O que cada botão faz em cada jogo, e que pose ou tecla o aperta |
| `gestos.py` | Poses, botões, clique parado, rosto como botão |
| `celular.py`, `celular.html` | Página do celular: sensor, headset e joystick. A mesma página roda dentro do aplicativo |
| `rede.py` | Como o celular acha o PC: endereços, VPN, firewall e a ligação pela internet |
| `../celular/` | Aplicativo para Android, montado e provado num emulador pelo GitHub |
| `saida.py` | SteamVR, Quest, OSC e VMC |
| `entrada.py`, `rosto.py` | Controle e teclado; rosto |
| `bvh.py` | Gravação de movimento |
| `painel_vr.py` | Avisos dentro do SteamVR |
| `idioma.py`, `idiomas/` | Traduções |
| `instalador/` | Instalador do Windows e pacote `.deb`, montados pelo GitHub |
| `janela.py`, `dialogos.py`, `visual.py`, `mascote.py` | Telas |
| `cena.py` | Os desenhos em 3D que mostram o que cada ajuste faz |
| `poses/`, `icones/`, `letra/` | Figuras, ícones e letra das telas |

## Regras

- Texto de tela curto, em português simples, dizendo o que fazer, dentro de `T("...")` e com a versão em `idiomas/en.json`.
- Erro sempre explica o próximo passo.
- Nenhuma imagem sai do PC sem a pessoa escolher e a tela avisar para onde vai.
- Nada de modelo de IA com licença que proíba uso comercial: impediria a GPL.
- O que não foi testado em aparelho é dito no `LEIA-ME.md` e no `docs/GUIDE.md`, que é a tradução dele.

Ao contribuir, você aceita publicar sob a GPL-3.0.
