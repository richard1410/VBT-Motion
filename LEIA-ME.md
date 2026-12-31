# VBT-Motion

*[In English](docs/GUIDE.md)*

Captura de movimento com o que você já tem: uma webcam ou um celular. Corpo, mãos, dedos e rosto no VRChat e em outros jogos do SteamVR, em avatar de VTuber, no Blender ou em qualquer programa que leia VMC ou BVH. Dá para somar uma segunda câmera, trackers SlimeVR, celulares velhos, VR Box ou um Quest. De graça, de código aberto (GPL-3.0), sem conta e sem mandar nenhuma imagem para fora do seu PC.

> **O que já foi testado.** O rastreamento por câmera foi usado de verdade no VRChat na versão 4. Tudo o que é novo na versão 5 passou nos testes do programa, em simulação. Ainda **não foi testado em aparelho**: Quest, VR Box, trackers SlimeVR, owoTrack, joystick, interruptores adaptados, avisos dentro do SteamVR, Linux com VRChat, calibração sem tabuleiro, virar e andar com o corpo e jogos além do VRChat. Se algo falhar, use *Ajuda, Copiar relatório de erro*.

## Escolha o seu caso

| O que você tem | O que ganha | Vá para |
|---|---|---|
| Webcam ou celular, sem headset | Corpo, mãos, dedos e rosto, vendo pelo monitor | [Instalar](#instalar-uma-vez) |
| Quest, jogando direto nele | Quadril e pés no Quest, sem jogo no PC | [Quest](#quest) |
| Quest ligado ao PC, Index, Vive | Quadril e pés no SteamVR, sem comprar trackers | [Quest](#quest) |
| VR Box e um celular | O celular vira headset | [VR Box](#vr-box) |
| Trackers SlimeVR ou celular velho | Pernas certas mesmo fora da câmera | [Sensores](#sensores-slimevr-owotrack-e-celular-velho) |
| Duas câmeras | Profundidade medida, não estimada | [Duas câmeras](#duas-câmeras) |
| Avatar de VTuber ou Blender, sem jogo | Corpo, dedos e expressões básicas ao vivo, sem SteamVR | [VTuber e animação](#vtuber-e-animação) |

**Se for comprar algo**, nesta ordem: nada (teste com o celular que você tem), um tripé, uma webcam 1080p para somar ao celular, trackers SlimeVR para as pernas. 720p serve de perto e 1080p basta. 4K não atrapalha, mas não melhora: a IA reduz a imagem antes de olhar. Prefira luz boa a resolução.

## O que esperar da profundidade

Uma imagem plana não contém distância. Com **uma câmera** ela é estimada e corrigida pelo tamanho dos seus ossos e das suas mãos: boa para jogar, nunca medida. Com **duas câmeras a 60°** ela é medida. Nas simulações o erro ficou perto de 5 mm na conta ideal, e de 17 a 29 mm com os erros normais da IA.

## Instalar (uma vez)

1. Baixe o **[VBT-Motion-Setup.exe](https://github.com/richard1410/VBT-Motion/releases/latest)** e abra. Você escolhe a pasta, e ele não pede senha de administrador.
2. Diga como quer jogar. Ele oferece baixar os outros programas de que você precisa, todos grátis:
   - **SteamVR**, pela Steam. O **Quest sozinho** e quem não vai jogar não precisam de nenhum destes.
   - **[VRto3D](https://github.com/oneup03/VRto3D/releases)**, que faz o papel do headset. Só para quem não tem headset.
   - **[VMT](https://github.com/gpsnmeajp/VirtualMotionTracker/releases)**, que cria as mãos e os trackers. Depois de instalar, abra o VMT Manager, clique em *Install*, reinicie o SteamVR, libere no firewall e **feche o VMT Manager**.
3. Abra e feche o SteamVR uma vez.

Se pulou algum, tudo bem: a lista à direita da janela mostra o que falta e tem um botão para instalar.

O Windows pode dizer que não reconhece o programa, porque a assinatura digital é paga. Clique em *Mais informações* e *Executar assim mesmo*.

**No Linux**, veja [Linux](#linux).

Quando o Windows perguntar sobre o firewall, libere em **redes privadas**. Celular, trackers e Quest precisam disso.

## Usar

1. Celular como câmera: abra o Iriun no celular e no PC. Em tripé, câmera traseira, sem espelhar, corpo inteiro na imagem, boa luz. Em quarto pequeno, deixe o celular em pé e use *Girar a imagem* na escolha da câmera: o corpo cabe de mais perto.
2. Abra o **VBT-Motion**, clique na imagem da sua câmera e informe sua altura.
3. O programa já abre do jeito que você escolheu ao instalar. Para trocar: *Configurações, Onde você vai usar*.
4. Veja a lista à direita. O que tiver `!` diz o que falta, e quando dá para resolver dali aparece um botão.
5. Vá para o seu lugar e **levante as duas mãos acima da cabeça**, ou use *Calibrar pose*. Fique reto até ouvir o som: subindo é calibrado, descendo é que não deu, e a tela diz por quê.
6. Calibre o corpo no jogo. No VRChat é *Calibrate FBT*.

**Antes de comprar webcam para jogar sem headset:** use *Mocap, Testar sem câmera*. Se o boneco não mexer visão, mãos e dedos dentro do jogo, a webcam não resolve.

Enquanto você joga, avisos curtos aparecem dentro do SteamVR quando importam, como a contagem da calibração ou a câmera sem imagem, e somem sozinhos. Desligue em *Configurações, Mostrar avisos dentro do jogo*.

Teclas: `C` calibra, `P` pausa, `R` recentra, `F11` tela cheia para ler de longe, `F1` controles.

## Quest

O Quest continua dando cabeça e mãos. O programa acrescenta quadril e pés, e joelhos, cotovelos e peito se você ligar em *Trackers extras*. O rosto fica de fora, porque o headset cobre os olhos.

### Jogando direto no Quest
O PC só olha a câmera. O jogo roda no Quest e recebe o corpo pelo Wi-Fi.

1. Quest e PC no mesmo Wi-Fi.
2. No Quest, dentro do VRChat: menu redondo, *Options, OSC, Enabled*.
3. No programa: *Configurações, Onde você vai usar, Quest sozinho*. Clique em **Procurar**. Se não achar, digite o endereço que aparece no Quest em *Configurações, Wi-Fi*, na rede conectada.
4. Fique onde a câmera vê você inteiro e calibre a pose no programa.
5. No VRChat, use *Calibrate FBT*.

Se o corpo ficar virado para o lado, olhe para a frente e aperte `R`.

### Jogando no PC com o Quest, Index ou Vive
O jogo roda no PC e aparece no headset por Steam Link, Air Link ou Virtual Desktop.

1. Instale o SteamVR e o VMT. O VRto3D não é preciso; se já instalou, desligue-o em *SteamVR, Settings, Startup, Manage Add-ons*.
2. Abra o SteamVR pelo headset.
3. No programa: *Configurações, Onde você vai usar, Headset ligado ao PC*.
4. Calibre a pose no programa e depois no VRChat.

O programa lê a posição do headset no SteamVR e encaixa os trackers nela. Não é preciso alinhar nada à mão.

### Mãos sem controle, pelas câmeras do Quest
O próprio Quest já enxerga suas mãos e dedos, e o VRChat aceita. Não precisa de root nem de instalar nada nele. O VBT-Motion só cuida do corpo e não mexe nas mãos.

1. No Quest, em *Configurações, Rastreamento de movimento*, ligue o rastreamento de mãos e corpo.
2. **Jogando direto no Quest:** solte os controles e o jogo passa a usar suas mãos.
3. **Jogando no PC:** ligue isso antes de abrir o **Steam Link**, que leva as mãos ao SteamVR. No **Virtual Desktop**, ligue também *Emulate Index Controllers*. Pelo cabo Quest Link os dedos podem não chegar ao jogo.
4. Na hora do *Calibrate FBT*, use os controles: o VRChat confirma com os dois gatilhos. Depois, solte-os.

No PC, o VRChat usa estes gestos: polegar com indicador da mão esquerda clica, ou abre o menu com a palma virada para você. Polegar com o dedo médio anda, na esquerda, e vira, na direita.

Mãos do Quest junto com o corpo do VBT-Motion ainda não foram testadas em aparelho. Se você testar, [conte como foi](https://github.com/richard1410/VBT-Motion/issues).

## VR Box

O celular mostra o jogo e acompanha a sua cabeça. A webcam vê onde você está. **O celular dentro do VR Box não pode ser a câmera ao mesmo tempo**: use uma webcam ou outro celular.

1. *Configurações, Onde você vai usar, Celular no VR Box*. Na linha *Visão*, clique em *Corrigir* e reinicie o SteamVR.
2. *Mocap, Dispositivos*: aponte a câmera do celular para o QR.
3. O navegador avisa que a página não é segura, porque o certificado foi criado pelo seu PC. Toque em *Avançado* e em *Continuar*.
4. Escolha **Dentro do VR Box**, ajuste o tamanho e a distância até as duas imagens virarem uma, e entre no jogo.
5. Dois dedos na tela recentram.

**Pelo cabo é mais rápido** (Android): instale o adb com `winget install Google.PlatformTools`, ligue a depuração USB no celular e use *Dispositivos, Usar cabo USB*.

**Joystick:** pareie por Bluetooth com o celular, não com o PC. Coloque no modo jogo, em geral segurando `@` e `B` ao ligar. Na página, *Configurar o joystick* pergunta cada ação e você aperta o botão que quiser.

O que não esperar: um VR Box não vira um Quest. O atraso é maior e a imagem é mais fraca. Comece com poucos minutos, sentado, e pare se enjoar. No iPhone, a página pode não conectar por causa do certificado.

## Linux

| Uso | Funciona no Linux? |
|---|---|
| Quest sozinho | Sim, igual ao Windows |
| VRChat no PC com headset (SteamVR, ALVR, WiVRn) | Sim. O corpo vai por OSC direto ao jogo, sem VMT nem VRto3D. Ligue o OSC no VRChat |
| Sensores, celular como sensor, partes do avatar, VMC | Sim |
| Sem headset, ou celular no VR Box | Não. Falta o VMT, que cria as mãos virtuais e só existe para Windows |

1. Instale o Python 3.12 ou 3.13 e rode `sh instalar.sh`. Ele testa tudo e cria o atalho **VBT-Motion** no menu.
2. Se a janela não abrir no Ubuntu ou Debian: `sudo apt install libxcb-cursor0 libegl1 libgl1`.
3. Com firewall ligado, libere as portas `6969/udp`, `39539/udp` e `8766/tcp`.

## Sensores: SlimeVR, owoTrack e celular velho

A câmera mede posição, mas perde a perna escondida. O sensor sabe a inclinação do membro mesmo sem ver, mas escorrega no giro. Juntos, um corrige o outro. Na simulação, com o pé escondido, o erro caiu de 30 cm para perto de 2 cm.

| Aparelho | Como ligar |
|---|---|
| Tracker SlimeVR | Ponha o Wi-Fi nele uma vez pelo SlimeVR Server. Feche o servidor e abra este programa: o tracker conecta sozinho |
| SlimeVR com o servidor aberto | No servidor, ligue a saída VMC para `127.0.0.1`, porta `39539` |
| owoTrack | Use o endereço que aparece em *Dispositivos* e a porta `6969` |
| Qualquer celular velho | *Dispositivos*, aponte para o QR e escolha **Preso no corpo**. Não instala nada |

Em *Mocap, Dispositivos*, mexa um aparelho para saber qual é e escolha onde ele está. São 15 partes, e você pode criar outras. Prenda firme, calibre a pose e dobre cada membro na frente da câmera uma vez: é assim que o programa descobre como o sensor está virado. Se escorregar, calibre de novo.

### Partes do avatar: cauda, orelha, asa

Em *Dispositivos*, escolha **Outra parte do avatar** e dê um nome, como `Cauda`. O programa manda para o avatar:

| Parâmetro | Tipo | Valor |
|---|---|---|
| `Cauda_X`, `Cauda_Y`, `Cauda_Z` | Float | -1 a 1, de -90° a 90°, em relação ao quadril, peito ou cabeça |
| `Cauda_Toque` | Bool | Toque no tracker |
| `Cauda_Flex` | Float | Sensor de flexão, se houver |
| `MocapGestoE`, `MocapGestoD` | Int | Pose de cada mão, de 1 a 14 |

No Unity, com o VRChat SDK:
1. Em *Expression Parameters*, crie `Cauda_X` como Float. Cada Float sincronizado custa 8 bits: crie só os eixos que for usar.
2. No *FX Controller*, crie o mesmo parâmetro e uma *Blend Tree* 1D com ele: animação da cauda para um lado em -1, parada em 0, para o outro lado em 1.
3. Envie o avatar. No VRChat, ligue o OSC. Se o avatar já usava OSC, use *Options, OSC, Reset Config*.

## Duas câmeras

Uma na sua frente e a outra a **60° para a direita**, as duas na altura do peito, a uns 2,5 m, com o corpo inteiro nas duas.

1. *Câmeras, Escolher câmera*: marque primeiro a da frente, depois a outra.
2. *Câmeras, Calibrar as duas câmeras* e ande devagar por 20 segundos. O programa descobre a posição delas olhando você e diz o ângulo que ficou.
3. Não mexa mais nelas. Se uma sair do lugar, o programa avisa: calibre de novo.

Quer mais precisão? *Usar tabuleiro impresso*, na mesma tela. Imprima em A4 no tamanho real por *Câmeras, Salvar tabuleiro para imprimir*, cole em algo rígido e confira se cada quadrado mede 38 mm. Depois use *Câmeras, Sincronizar as duas câmeras*.

Pode ser celular na frente e webcam ao lado, ou duas webcams em portas USB diferentes.

## Controles, sem headset

Um **controle de Xbox** é o jeito mais fácil: ligue e jogue, os gestos param sozinhos. Sem ele, use teclado e mouse com a janela do jogo (VRto3D ou VRChat) na frente.

| Ação | Controle de Xbox | Teclado e mouse |
|---|---|---|
| Andar | Analógico esquerdo | W A S D |
| Virar e mexer nos menus redondos | Analógico direito | Setas, Q e E, ou arrastar com o botão do meio |
| Clicar | RT (LT na esquerda) | Botão esquerdo (F na esquerda) |
| Agarrar | RB (LB na esquerda) | Botão direito (G na esquerda) |
| Abrir o menu | B (Y na esquerda) | R |
| Pular / mudo | A / X | Espaço / V |

Controle de PlayStation precisa do DS4Windows aberto.

Enquanto você digita em outra janela, os gestos esperam: dedos no teclado não clicam no jogo.

**Só com as mãos:** pinça do indicador clica e mão fechada agarra. Em *Mocap, Gestos* há 14 poses e 6 expressões do rosto, cada uma com a ação que você escolher. De fábrica, *hang loose* abre o menu redondo: segure a pose e mexa a mão para apontar.

## Virar e andar, sem headset

No monitor, virar o corpo faria você perder a tela de vista. Por isso basta **girar o tronco e continuar olhando para o monitor**: a visão vai virando até você voltar a ficar de frente. Se você girar de verdade, com a cabeça junto, o jogo só acompanha.

Em *Mocap, Virar e andar* você vê o seu corpo na frente do monitor, ao vivo, e escolhe:

- **Quanto girar** até começar a virar, e a **velocidade**. Virou sem querer ao esticar o braço? Aumente o primeiro.
- **Virar com a cabeça**, para quem não consegue girar o tronco, ou só com teclado e controle.
- **Giro da visão:** quanto a visão acompanha a cabeça.
- **Andar** marchando no lugar, em pé, ou inclinando o corpo, também sentado. Vem desligado.

## Acessibilidade

*Mocap, Acessibilidade* reúne tudo em uma tela:

- **Mãos.** Usar só uma, com todos os botões nela. O braço ausente fica em repouso e não é pedido na calibração.
- **Sentado ou na cadeira de rodas.** Só cabeça e ombros precisam aparecer.
- **Firmar mão que treme.** Quanto mais alto, mais firme.
- **Segurar movimento brusco.** A mão do avatar não dispara, e o que você estava segurando não cai. Quanto mais forte, mais devagar a mão anda.
- **Alcance do braço.** O avatar alcança até 4 vezes mais longe, nos dois braços ou só em um.
- **Clicar parando a mão.** Para quem não consegue fazer pinça.
- **Tempo para se posicionar.** Até 20 segundos antes da calibração.
- **Interruptores adaptados.** Até dois, cada um com a ação que você escolher. Escolha a tecla que o seu acionador manda (Espaço, Enter ou F1 a F12). No Windows, com o jogo na frente.
- **Lembrar de descansar.** A cada 30 ou 60 minutos.
- **Letras maiores** e **tela que pisca** junto com cada som.

Sem usar as mãos: boca, sobrancelhas, bochechas e sorriso viram botões em *Gestos*. A calibração também tem botão na tela, tecla `C` e pode ser uma pose.

## Rosto, sem headset

1. No VRChat: menu redondo, *Options, OSC, Enabled*. Depois troque de avatar uma vez.
2. Calibre a pose com o rosto relaxado: ele vira o zero.

Olhar e piscar funcionam em avatares com olhos configurados. Boca e sobrancelhas só em avatares com **face tracking**, os feitos para VRCFaceTracking. Nos outros, a boca segue o microfone. Não abra o VRCFaceTracking junto.

## VTuber e animação

Não vai jogar? Em *Configurações, Onde você vai usar*, escolha *Sem jogo*. Vão corpo, dedos, boca, piscadas e sorriso, e o SteamVR não é preciso. Também funciona no Linux.

Para usar junto com o jogo, *Configurações, Mandar também para* envia o corpo e os dedos por VMC para `127.0.0.1`, porta `39540`. VSeeFace, Warudo e o Blender com um complemento de VMC recebem.

*Mocap, Gravar movimento* guarda o corpo e os dedos em um arquivo BVH, que o Blender e a maioria dos programas de animação abrem. Precisa da pose calibrada.

## Outro idioma

O programa segue o idioma do computador. Troque em *Configurações*. Se o seu não está lá, [dá para acrescentar](docs/CONTRIBUINDO.md#traduzir) sem programar, e a ajuda é muito bem-vinda.

## Trocar os sons

Em *Ajuda, Abrir a pasta de configurações*, crie uma pasta `sons` e ponha nela o seu `.wav` com um destes nomes: `certo`, `errado`, `conta`, `gesto`, `passo` ou `centro`.

## Se algo der errado

| Sintoma | O que fazer |
|---|---|
| Mãos mexem, visão parada | Botão *Corrigir* em Visão e reinicie o SteamVR |
| Mãos sem botão no VRChat | *Controller Binding, VRChat*: padrão "Index Controller" |
| Tracker com tipo errado, ou mudou os trackers extras | Reinicie o SteamVR |
| O Quest não aparece em *Procurar* | OSC ligado? Mesmo Wi-Fi? Alguns roteadores isolam aparelhos: digite o endereço |
| Corpo longe ou torto no Quest | Aperte `R` olhando para a frente e refaça *Calibrate FBT* |
| O celular não abre a página | Libere o programa no firewall para redes privadas, ou use o cabo |
| VR Box com tela preta | A página diz o que falta: SteamVR fechado ou VRto3D sem janela |
| Tracker SlimeVR não aparece | Feche o SlimeVR Server e reabra este programa |
| VRChat não abre com o VRto3D | Alternativa conhecida: headset virtual do Driver4VR (pago) |
| Mão esticada não chega na frente | Calibre de novo com as duas mãos visíveis e relaxadas: é ali que o tamanho da sua mão é medido |
| Rosto não mexe | OSC ligado? Trocou de avatar depois? A linha *Rosto* diz o que o avatar aceita |
| Movimento treme ou atrasa | Configurações, *Suavização*: mais alto é mais liso e mais lento |
| Câmera lenta | Configurações, *Rastreamento, Leve* |
| Aviso de luz forte atrás | Feche a cortina, ou fique com a janela na sua frente |
| Outro erro | *Ajuda, Copiar relatório de erro* |

## Limites

- Uma câmera estima a profundidade. Para medir, use duas ou some sensores.
- Dedos cobertos ou de lado para a câmera falham. Em parada brusca a mão pode passar um pouco do ponto.
- De costas para a câmera a posição piora. Sensores ajudam.
- Uma pessoa por vez na imagem.
- No Linux é preciso um headset para jogar.

## Privacidade

A imagem da câmera é analisada no seu PC, não é gravada e não sai dele. O programa não tem conta, anúncio nem estatística de uso. Pela rede de casa saem só movimento e ângulos, para o aparelho que você escolheu, e a imagem do jogo, para o celular que abriu o seu QR. O código do QR muda a cada vez que o programa abre.

Quer entender ou ajudar? Leia [como ajudar](docs/CONTRIBUINDO.md). Créditos em [docs/AVISOS.md](docs/AVISOS.md).

Fontes: [trackers por OSC no VRChat](https://docs.vrchat.com/docs/osc-trackers), [OSC no VRChat](https://docs.vrchat.com/docs/osc-overview), [OSC e VMC no SlimeVR](https://docs.slimevr.dev/server/osc-information.html).
