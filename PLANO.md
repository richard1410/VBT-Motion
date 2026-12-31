# Plano da versão 5

Rastreamento de corpo, mãos e rosto de graça e aberto, com o que a pessoa já tem: webcam, celular, VR Box, trackers SlimeVR, ou tudo junto.

## O que é possível e o que não é

| Equipamento | De onde vem a profundidade | O que esperar |
|---|---|---|
| 1 webcam | Estimada pela IA, corrigida pelo tamanho dos seus ossos e das suas mãos | Boa para jogar. Nunca é medida: uma imagem plana não contém distância |
| 2 webcams a 60° | Medida por triangulação | Erro de 5 mm na conta ideal, 17 a 29 mm com os erros típicos da IA |
| 1 webcam + sensores | Direção do osso medida pelo sensor, posição pela câmera | O melhor custo para pernas |
| 2 webcams + sensores | As duas coisas | O melhor que dá sem headset caro |

Números medidos em simulação para este plano, com câmera Full HD a 2,5 m e 3 pixels de erro da IA:

| Ângulo entre as câmeras | 15° | 30° | 45° | **60°** | 75° | 90° | 120° |
|---|---|---|---|---|---|---|---|
| Erro de profundidade | 18,7 mm | 8,8 | 5,7 | **4,7** | 3,8 | 3,5 | 4,8 |

60° à direita é uma boa escolha: 90° mede só 1 mm melhor e esconde mais o braço esquerdo.

Correção por ossos com uma câmera, na pior junta, quando a IA encolhe a profundidade para 40%: braço esticado de 326 para 94 mm, sentado de 234 para 51 mm.

Resolução: do mesmo quadro em 480p a 4K, a posição muda de 0,4 a 1,0 pixel, porque a IA reduz tudo a 256 pixels. 1080p basta. 4K não atrapalha, mas não paga.

## O que já existe

| Projeto | O que faz | O que falta para este público | O que aproveitamos |
|---|---|---|---|
| SlimeVR | Sensores de rotação, aberto | Custa o kit, escorrega e exige resets | O protocolo: os trackers dele conectam aqui |
| owoTrack | Celular como sensor | Precisa de aplicativo e de vários celulares | Aceito direto |
| Driver4VR | Webcam e Kinect no SteamVR | US$ 17,99, 60% de avaliações positivas, fechado | Nada |
| MocapForAll | Duas ou mais webcams | US$ 99, fechado | A ideia de triangular |
| Amethyst | Kinect no SteamVR | Precisa de Kinect | Nada |
| WalkinVR | VR para pessoas com deficiência | Recursos principais pagos | Alcance aumentado e jogo com uma mão |
| PhoneVR + ALVR | Celular como headset | Parado desde 2024 e preso a uma versão antiga | A prova de que dá; caminho próprio pela página web |
| VRto3D, VMT, MediaPipe | Visão, mãos e trackers no SteamVR, IA | | São a base |

Não encontramos projeto que junte a rotação do celular na cabeça com a posição vista por webcam.

## Arquitetura

```
webcam 1 ─┐                                          ┌─ SteamVR (VRto3D + VMT) ─ VRChat e outros
webcam 2 ─┼─ IA ─ profundidade ─┐                    ├─ OSC ─ VRChat no Quest sozinho
          │                     ├─ corpo ─ 90 Hz ────┤
SlimeVR ──┤                     │                    ├─ VMC ─ VSeeFace, Warudo, Blender
owoTrack ─┼─ sensores ──────────┘                    └─ parâmetros ─ cauda, orelha, rosto
VMC ──────┤      │
celular ──┴──────┴─ página web: tracker, headset VR Box, joystick
```

| Arquivo | Papel | Situação |
|---|---|---|
| `nucleo.py` | Contas: profundidade, corpo, dedos | Ganha correção por ossos e calibração pelo corpo |
| `gestos.py` | Poses da mão, ações, clique parado, rosto como botão | Novo |
| `sensores.py` | Recebe os giroscópios e casa cada um com um osso | Novo |
| `celular.py`, `celular.html` | Página do celular: tracker, headset e joystick | Novo |
| `saida.py` | SteamVR, OSC e VMC | Ganha dois destinos |
| `mocap.py` | Câmeras, calibração, motor | Liga tudo |
| `janela.py`, `dialogos.py`, `visual.py` | Telas | Ganham Dispositivos, Gestos e Acessibilidade |

### Como o sensor casa com a câmera

O sensor sabe a inclinação com precisão, mas não sabe para que lado do corpo está virado e escorrega no giro horizontal. A câmera vê a direção do osso, com ruído e sem escorregar. Então:

1. Na pose neutra, guardamos a rotação do sensor.
2. Quando o membro se mexe, procuramos o giro horizontal que faz o movimento do sensor bater com o osso visto. Isso substitui o reset de montagem do SlimeVR.
3. Dali em diante o sensor manda na rotação e a câmera corrige o giro devagar.
4. Se a câmera perde o membro, o sensor segura sozinho.

### Como o VR Box funciona

O celular manda a rotação da cabeça. A webcam manda a posição. O VRto3D desenha lado a lado, o programa captura e manda para a página, e a página gira a imagem para a posição atual da cabeça antes de mostrar.

### Como o Quest funciona

São dois jeitos, e o programa pergunta em Configurações, "Onde você vê o jogo".

| | Quest sozinho | Quest ligado ao PC |
|---|---|---|
| Onde roda o VRChat | No próprio Quest | No PC, pelo SteamVR (Steam Link, Air Link, Virtual Desktop) |
| O que o PC faz | Só a câmera e a IA | Câmera, IA e o jogo |
| Caminho | OSC pelo Wi-Fi, porta 9000 | Trackers virtuais no SteamVR (VMT) |
| Quem dá a cabeça e as mãos | O Quest | O Quest |
| Quem dá quadril, pés, joelhos, cotovelos e peito | A câmera e os sensores | A câmera e os sensores |
| Alinhamento | A cabeça vista pela câmera vai junto e o VRChat encaixa os dois espaços | Lemos a posição do headset no SteamVR e encaixamos os trackers nela |

O rosto não entra: o headset cobre os olhos.

### Por que Python

Medido em 4 núcleos de 2,1 GHz, imagem 1080p, modelo preciso:

| Etapa de um quadro | Tempo | Onde roda |
|---|---|---|
| IA de corpo e mãos | 24 ms | C++ (MediaPipe) |
| Nossas contas: profundidade, corpo, filtro, dedos | 1,6 ms | Python com NumPy |
| Gestos | menos de 0,01 ms | Python |

Cerca de 94% do tempo já é C++. Reescrever o resto em Rust ou C++ ganharia no máximo 6% e custaria meses. O que valeu foi achar o desperdício na janela: tela cheia caiu de 13 a 19 ms para 8 ms por desenho, e atrás do jogo ela desenha 10 vezes por segundo em vez de 30. Para ficar mais rápido de verdade, o caminho é rodar a IA na placa de vídeo, não trocar a linguagem.

### Linux

O núcleo, os sensores, o OSC e a página do celular são iguais nos dois sistemas. O VRto3D tem versão para Linux; o VMT não. Por isso, no Linux o corpo vai por OSC direto ao VRChat, e quem joga precisa de headset. Levar o VMT para o Linux abriria o modo sem headset.

## Ordem de execução

1. Correção por ossos e calibração pelo corpo.
2. Sensores, fusão e partes custom.
3. Poses, ações e acessibilidade.
4. Saídas OSC e VMC.
5. Celular: tracker, headset e joystick.
6. Telas, guia, licença.
7. Conferência deste plano, item por item.

Pronto quer dizer: tem teste que passa. O que depende de Windows, SteamVR, VRChat, celular ou tracker de verdade está marcado como não testado em aparelho no fim do `LEIA-ME.md`.

## Contagem

| | entra na v5 | já existia | feito na 5.1 | depois | limite |
|---|---|---|---|---|---|
| 300 furos | 175 | 36 | 13 | 48 | 28 |
| 300 melhorias | 146 | 39 | 21 | 94 | 0 |

## 300 furos

Cada furo tem a resposta e a situação. `limite` quer dizer que não tem conserto do nosso lado e está dito ao usuário.

### Profundidade com uma câmera

1. `limite` Uma câmera nunca mede distância, só estima. **Resposta:** Tirar "sem adivinhar" da promessa com uma câmera; quem mede é a segunda câmera ou um sensor.
2. `entra na v5` A IA encolhe braço e perna apontados para a câmera. **Resposta:** Corrigir pelo comprimento dos ossos, medido na calibração.
3. `entra na v5` Com o osso em comprimento certo sobram duas soluções, frente e trás. **Resposta:** A profundidade da IA decide o lado; o osso só acerta o tamanho.
4. `entra na v5` Osso reto de lado não informa profundidade e o cálculo fica instável. **Resposta:** Prior fraco na profundidade da IA segura a conta.
5. `entra na v5` A calibração pode medir o osso errado se o braço estiver torto. **Resposta:** Mediana dos quadros parados e comparação com proporções humanas.
6. `entra na v5` Sentado, as pernas escondidas dariam ossos inventados. **Resposta:** Osso só entra na conta se as duas pontas têm confiança acima de 0,5.
7. `já existia` A distância até a câmera treme mais que os outros eixos. **Resposta:** Filtro extra só nela.
8. `já existia` A escala do corpo inteiro é ambígua. **Resposta:** Altura informada pela pessoa fixa a escala.
9. `depois` Altura informada errada em 5 cm erra tudo em 3%. **Resposta:** Conferir com a distância entre as pupilas quando o rosto estiver perto.
10. `depois` Abertura da lente chutada em 70° erra a distância quando a webcam é de 90°. **Resposta:** Lista de webcams conhecidas e opção de informar.
11. `limite` Lente que muda de foco altera a abertura. **Resposta:** Pedir foco travado; o Iriun tem a opção.
12. `depois` O corte digital do celular (estabilização) muda a imagem a cada quadro. **Resposta:** Detectar pelo fundo e avisar.
13. `entra na v5` Corrigir osso por osso empurra o erro para a ponta. **Resposta:** Resolver todos juntos, em mínimos quadrados.
14. `entra na v5` A correção pode saltar entre quadros quando a confiança oscila. **Resposta:** O filtro One Euro vem depois dela.
15. `já existia` Mão na frente do rosto confunde a pose. **Resposta:** O tamanho aparente da mão decide a distância da mão.
16. `já existia` Mão pequena de criança parece mão longe. **Resposta:** Fator de escala da mão medido na calibração.
17. `depois` Luva grossa muda o tamanho da mão. **Resposta:** Recalibrar com a luva; avisar no guia.
18. `limite` Roupa larga esconde quadril e joelho. **Resposta:** Sensor no quadril resolve; está no guia de compra.
19. `depois` Saia ou casaco comprido some com as pernas. **Resposta:** Mesmo caminho: sensor ou modo sentado.
20. `depois` Espelho ou pôster vira uma segunda pessoa. **Resposta:** Seguir a pessoa mais próxima da posição anterior.
21. `depois` Outra pessoa passando troca o alvo. **Resposta:** Travar pelo tamanho do osso e pela posição.
22. `limite` Contraluz apaga o contorno. **Resposta:** Aviso de imagem escura já existe; falta aviso de contraluz.
23. `já existia` Pé fora do quadro vira chute. **Resposta:** Confiança cai para 30% fora da imagem.
24. `já existia` Câmera inclinada entorta o mundo. **Resposta:** A pose neutra define o chão e a vertical.
25. `entra na v5` Sentado a câmera é tida como nivelada. **Resposta:** Com celular ou sensor calibrado a vertical vem da gravidade no sensor.
26. `feito` Mexeram na câmera durante o jogo e ninguém notou. **Resposta:** Vigiar o fundo e pedir nova calibração.
27. `limite` 4K não melhora a pose: o modelo reduz tudo a 256 px. **Resposta:** Medido: 0,4 a 1,0 px de diferença. Dizer isso em vez de vender 4K.
28. `entra na v5` O usuário acha que 4K é obrigatório. **Resposta:** O guia diz que 720p serve de perto e 1080p basta.
29. `limite` Dançar de costas troca esquerda e direita. **Resposta:** Segunda câmera ou sensor no peito desempata.
30. `já existia` Perna cruzada troca as pernas. **Resposta:** Correção de pernas trocadas pelo quadro anterior.

### Duas câmeras

31. `entra na v5` Imprimir tabuleiro afasta quem não tem impressora. **Resposta:** Calibrar com o próprio corpo andando na frente das câmeras.
32. `entra na v5` Com o corpo, a escala fica solta. **Resposta:** A altura informada fecha a escala.
33. `entra na v5` Corpo parado no centro não informa a geometria. **Resposta:** A conta recusa caminhada pequena, diz o motivo e pede mais dez segundos.
34. `entra na v5` A IA tem viés diferente em cada vista. **Resposta:** Muitas poses e perda robusta; erro simulado de 17 a 29 mm com viés de 12 mm.
35. `entra na v5` As duas câmeras não disparam juntas. **Resposta:** Estimar o atraso antes, com a mesma caminhada.
36. `entra na v5` Atraso errado vira erro de geometria. **Resposta:** Calcular geometria, atraso, geometria de novo.
37. `entra na v5` Um ponto ruim estraga o ajuste. **Resposta:** Pontos com confiança baixa saem e o resto usa peso de Huber.
38. `entra na v5` Tentar achar a abertura da lente junto desandou no teste (foco subiu 25%). **Resposta:** Resíduo em unidade de imagem e foco preso ao valor inicial.
39. `entra na v5` A pessoa não sabe onde fica "60 graus à direita". **Resposta:** Desenho e medida em metros no assistente.
40. `entra na v5` O programa não diz se ficou em 60. **Resposta:** Mostrar o ângulo medido e dizer se vale mover.
41. `entra na v5` Abaixo de 30° a profundidade piora muito. **Resposta:** Avisar; medido 18,7 mm a 15° contra 4,7 mm a 60°.
42. `entra na v5` O usuário marcou a câmera da direita como principal. **Resposta:** Dizer na escolha que a primeira marcada é a da frente.
43. `depois` Câmera trocada de porta USB troca de número. **Resposta:** Guardar o nome do dispositivo, não só o número.
44. `já existia` Resolução diferente da calibração invalida tudo. **Resposta:** Já recusa e cai para uma câmera.
45. `já existia` Uma câmera cai no meio do jogo. **Resposta:** Segue com a outra, na mesma escala.
46. `depois` Duas webcams no mesmo hub USB travam. **Resposta:** Medir fps na escolha e sugerir outra porta.
47. `limite` Câmera de lado perde o braço oposto. **Resposta:** O ponto visto por uma só usa a estimativa dela presa à articulação medida.
48. `já existia` Atraso do Iriun muda durante o uso. **Resposta:** Botão Sincronizar refaz a conta.
49. `depois` O atraso pode derivar sozinho. **Resposta:** Reestimar em segundo plano a cada minuto.
50. `já existia` Misturar dedo medido com estimado deforma a mão. **Resposta:** Ou a mão toda, ou nada.
51. `entra na v5` Quem já calibrou com tabuleiro perderia precisão. **Resposta:** O tabuleiro continua disponível como opção precisa.
52. `entra na v5` Calibração nova apaga a velha. **Resposta:** A anterior fica guardada em .bak.
53. `depois` Lente grande-angular distorce a borda. **Resposta:** Só o tabuleiro mede distorção; a calibração pelo corpo ignora.
54. `entra na v5` A calibração pelo corpo pode dar resultado absurdo e ser aceita. **Resposta:** Recusar se o erro passar do limite ou o ângulo não fizer sentido.
55. `depois` Três ou mais câmeras não cabem. **Resposta:** A conta de triangulação aceita, a interface não. Fica para depois.
56. `limite` Duas câmeras dobram o custo de CPU. **Resposta:** Modelo leve e segunda câmera em metade da taxa.
57. `depois` Notebook fraco não aguenta duas. **Resposta:** Rodar a segunda câmera em outro PC pela rede.
58. `já existia` A troca entre uma e duas câmeras faz o avatar pular. **Resposta:** Aprende escala e deslocamento enquanto as duas veem.
59. `entra na v5` O usuário faz a caminhada longe do teclado. **Resposta:** Sons guiam começo, progresso e fim.
60. `feito` Câmera de cabeça para baixo ou de lado. **Resposta:** Opção de girar a imagem.

### Captura e desempenho

61. `já existia` Webcam promete 60 fps e entrega 15 no escuro. **Resposta:** Mostrar o fps real.
62. `já existia` Cair de fps deixa o avatar travado. **Resposta:** Transmissão a 90 Hz com previsão.
63. `depois` A IA roda só em CPU. **Resposta:** Versão ONNX com GPU, quando houver modelo de licença livre equivalente.
64. `limite` GPU usada pelo jogo e pela IA briga. **Resposta:** CPU é o padrão de propósito.
65. `já existia` Windows freia programa em segundo plano. **Resposta:** Pedido de velocidade plena ao sistema.
66. `já existia` Câmera ocupada por outro programa. **Resposta:** Mensagem dizendo para fechar o outro.
67. `entra na v5` O servidor do celular pode travar o rastreamento. **Resposta:** Threads próprias; falha nele não derruba o motor.
68. `entra na v5` Capturar a tela para o celular consome o PC. **Resposta:** Só captura com celular conectado, e no ritmo que ele consegue receber.
69. `entra na v5` Fila de quadros aumenta o atraso a cada segundo. **Resposta:** Só vai um quadro novo depois que o celular confirma o anterior.
70. `entra na v5` Python tem trava global entre threads. **Resposta:** O peso está em OpenCV e MediaPipe, que soltam a trava.
71. `feito` O atraso total não é medido. **Resposta:** Mostrar o tempo da câmera ao envio.
72. `já existia` A IA falha num quadro e tudo para. **Resposta:** Recria o detector antes de desistir.
73. `já existia` Programa fecha e a câmera fica presa. **Resposta:** Fecha a câmera antes de sair.
74. `feito` Log não diz qual parte está lenta. **Resposta:** Tempo por etapa no relatório.
75. `entra na v5` Dois envios a 90 Hz enchem a rede no modo OSC. **Resposta:** OSC de trackers vai a 45 Hz.
76. `já existia` Câmera virtual entrega imagem parada. **Resposta:** Reconhecida como câmera lenta.
77. `depois` HDR do celular muda o brilho e perde a mão. **Resposta:** Guia: desligar HDR.
78. `limite` Luz de 60 Hz pisca com exposição curta. **Resposta:** Guia: exposição automática ou luz sem cintilação.
79. `depois` Python 3.12 obrigatório confunde. **Resposta:** Instalador único com Python dentro.
80. `já existia` Pasta com acento quebra a IA. **Resposta:** Modelos lidos em memória.

### Mãos e gestos

81. `entra na v5` Só existia pinça e punho. **Resposta:** Reconhecer 14 poses de mão.
82. `entra na v5` Pose reconhecida por acaso dispara ação. **Resposta:** Só vale segurando por meio segundo.
83. `entra na v5` Fazer paz para um amigo abriria menu. **Resposta:** De fábrica só a pose hang loose tem ação; as outras a pessoa escolhe.
84. `entra na v5` Polegar é o dedo que a IA mais erra. **Resposta:** Medir pela distância da ponta à base do indicador, não só pelo ângulo.
85. `entra na v5` Joinha e joinha para baixo têm os mesmos dedos. **Resposta:** Usar a direção do polegar no mundo.
86. `entra na v5` Entre dedo dobrado e esticado há um meio-termo que pisca. **Resposta:** Faixa morta: no meio, mantém a pose anterior.
87. `entra na v5` Menu redondo pela mão era impossível. **Resposta:** Ação radial: segurar a pose abre e mexer a mão aponta.
88. `limite` Dedos escondidos atrás da mão não são vistos. **Resposta:** A IA chuta; luva com sensor de flexão entra pelo protocolo SlimeVR.
89. `já existia` Mão apontada para a câmera some. **Resposta:** Limiares baixos e três enquadramentos.
90. `já existia` Mão esquerda e direita se trocam ao cruzar. **Resposta:** A mão tem que estar perto do pulso da pose.
91. `depois` Bater palma junta as duas. **Resposta:** Prever a separação pela velocidade.
92. `depois` Mão atrás das costas gruda no corpo. **Resposta:** Com sensor no antebraço, a posição vem dele.
93. `entra na v5` Gesto com controle na mão vira ação falsa. **Resposta:** Com controle ligado, gestos param.
94. `entra na v5` A mesma pose nas duas mãos dispara duas vezes. **Resposta:** Cada ação declara a mão que aperta o botão.
95. `entra na v5` Ação contínua (andar) e de clique são diferentes. **Resposta:** Pausar, calibrar e recentrar disparam uma vez por pose.
96. `entra na v5` O avatar não sabe que gesto a pessoa fez. **Resposta:** Parâmetros MocapGestoE e MocapGestoD com o número da pose.
97. `já existia` O gesto muda os dedos do avatar no meio do clique. **Resposta:** Aceito: é o que o VRChat espera do Index.
98. `limite` Pinça de longe com 20 px por dedo é ruído. **Resposta:** Botão, celular na mão ou rosto como alternativa.
99. `entra na v5` Mão com menos dedos nunca faz as poses padrão. **Resposta:** Dá para usar só rosto, sensor ou clique parado.
100. `depois` Língua de sinais precisa de movimento, não de pose. **Resposta:** Fora da v5; só poses paradas.
101. `depois` Gravar gesto próprio. **Resposta:** Precisa de treino por exemplos; planejado com vizinho mais próximo.
102. `já existia` Punho faz agarrar toda hora. **Resposta:** Modo só gestos desligados.
103. `entra na v5` Segurar meio segundo é longo para alguns e curto para outros. **Resposta:** Tempo ajustável.
104. `entra na v5` Tremor quebra a contagem do meio segundo. **Resposta:** Perda curta de até 0,15 s não zera.
105. `depois` Unhas postiças longas mudam a ponta do dedo. **Resposta:** Sem dado para testar.
106. `limite` Pele escura em ambiente escuro reduz a detecção. **Resposta:** Luz de frente; não escondemos o limite.
107. `depois` Anel e pulseira grandes atrapalham o pulso. **Resposta:** Sem dado para testar.
108. `já existia` Analógico pela mão anda sozinho quando a mão some. **Resposta:** Solta tudo em 0,3 s.
109. `entra na v5` Rosto como botão clica ao falar. **Resposta:** Ação de rosto exige expressão exagerada e tempo de espera.
110. `entra na v5` Expressão usada como botão também mexe a boca do avatar. **Resposta:** Aceito e avisado na tela de gestos.

### Sensores no corpo (SlimeVR e outros)

111. `entra na v5` Quem tem SlimeVR não larga o que já comprou. **Resposta:** Falar o protocolo dele: o tracker conecta sem trocar firmware.
112. `entra na v5` A porta 6969 já está ocupada pelo SlimeVR Server. **Resposta:** Ouvir VMC na 39539, que o próprio servidor sabe mandar.
113. `entra na v5` Sensor não sabe para onde está virado no corpo. **Resposta:** A câmera descobre sozinha comparando o movimento do osso.
114. `entra na v5` Isso exige movimento. **Resposta:** Enquanto não houver, o sensor só ajuda no que é seguro e a tela diz "mexa este membro".
115. `entra na v5` O giro horizontal escorrega com o tempo. **Resposta:** A câmera corrige devagar enquanto vê o membro.
116. `entra na v5` A câmera errada puxa um sensor certo. **Resposta:** Correção com constante de tempo longa e só com confiança alta.
117. `entra na v5` Sensor desconecta e congela o membro. **Resposta:** Meio segundo sem dado, volta para a câmera.
118. `entra na v5` Sensor desligado e religado perde a referência. **Resposta:** Pacote de handshake marca reinício e pede nova referência.
119. `entra na v5` Sensor trocado de perna. **Resposta:** Cada um mostra se está mexendo; é só mexer e ver qual acende.
120. `entra na v5` Bateria acaba no meio do jogo. **Resposta:** Porcentagem na lista e aviso abaixo de 15%.
121. `entra na v5` Pacotes fora de ordem fazem o membro voltar. **Resposta:** Número do pacote antigo é descartado.
122. `entra na v5` Pacote malformado derruba o programa. **Resposta:** Todo pacote inválido é ignorado e testado com lixo aleatório.
123. `entra na v5` Qualquer aparelho da rede poderia mandar movimento. **Resposta:** Só aceita da rede local e só vale se a pessoa atribuir a uma parte.
124. `entra na v5` Um atacante na rede enche a lista de aparelhos falsos. **Resposta:** Limite de 64 aparelhos.
125. `entra na v5` Eixo do sensor diferente do nosso mundo. **Resposta:** Mesma conversão do servidor SlimeVR, lida no código dele.
126. `entra na v5` owoTrack usa pacote antigo. **Resposta:** Tipos 1, 4 e 16 aceitos.
127. `entra na v5` Firmware novo junta pacotes. **Resposta:** Bundles 100 e 101 aceitos.
128. `depois` Trackers por ESP-NOW usam receptor USB próprio. **Resposta:** Funcionam com o SlimeVR Server aberto, por VMC.
129. `depois` Joy-Con precisa de driver próprio. **Resposta:** Programas ponte existentes já falam o protocolo SlimeVR.
130. `depois` Joy-Con 2 usa só BLE. **Resposta:** Mesma saída: ponte.
131. `depois` Mocopi usa formato próprio na porta 12351. **Resposta:** Ler o formato aberto pela Sony fica para depois.
132. `depois` HaritoraX tem protocolo fechado. **Resposta:** SlimeTora faz a ponte.
133. `limite` Vive Tracker já entra pelo SteamVR. **Resposta:** Não precisa passar por aqui.
134. `limite` Sensor não mede posição, só rotação. **Resposta:** A posição vem da câmera; por isso os dois juntos.
135. `entra na v5` Pé com sensor precisa de altura do chão. **Resposta:** A altura continua vindo da câmera e da trava de pé.
136. `entra na v5` Sensor na coxa ajuda o joelho, mas o tracker é o joelho. **Resposta:** A parte do corpo escolhe o tracker sozinha.
137. `entra na v5` Sensor no antebraço e câmera discordam do pulso. **Resposta:** A câmera manda quando vê; o sensor manda quando ela perde.
138. `entra na v5` Misturar sensor e câmera cria tranco na troca. **Resposta:** Peso muda aos poucos, não de uma vez.
139. `entra na v5` Metal perto confunde o magnetômetro. **Resposta:** Não usamos o norte; só a câmera corrige.
140. `entra na v5` Calibrar com o sensor torto na perna. **Resposta:** Não importa: vale a diferença desde a pose neutra.
141. `entra na v5` O sensor escorrega na roupa durante o jogo. **Resposta:** Calibrar pose de novo zera; reset pelo botão do tracker também.
142. `entra na v5` O botão do tracker manda reset que ninguém ouve. **Resposta:** Ação 2 e 3 recentram; ação 4 refaz o encaixe; 5 pausa.
143. `entra na v5` Dois sensores na mesma parte. **Resposta:** O último atribuído vale; o outro fica livre.
144. `entra na v5` A lista mostra códigos MAC ilegíveis. **Resposta:** Nome curto com os últimos quatro dígitos.
145. `entra na v5` Trackers anunciam a própria posição. **Resposta:** Quando anunciam, a parte já vem preenchida.
146. `depois` Sentado com sensores nas pernas não mexe as pernas. **Resposta:** O modo sentado ignora pernas nesta versão.
147. `limite` Sensor barato (MPU6050) escorrega em minutos. **Resposta:** O guia recomenda ICM-45686 ou BMI270.
148. `depois` Sem câmera nenhuma não funciona. **Resposta:** Para só sensores o SlimeVR Server é melhor; não reinventar.
149. `entra na v5` Dormir ou deitar vira o corpo todo. **Resposta:** Rotação completa por matriz, sem ângulo que trava.
150. `entra na v5` Firewall do Windows bloqueia a porta. **Resposta:** A tela explica se nenhum aparelho apareceu e mostra o IP a digitar.

### Partes custom do avatar

151. `entra na v5` O VRChat não tem tracker de cauda. **Resposta:** Vira parâmetro do avatar: Nome_X, Nome_Y, Nome_Z.
152. `entra na v5` O avatar precisa estar preparado. **Resposta:** Guia curto: criar o parâmetro e ligar numa blend tree.
153. `entra na v5` Parâmetro sincronizado custa 8 bits cada. **Resposta:** Avisar; usar só os eixos necessários.
154. `entra na v5` Rotação absoluta gira a cauda quando o corpo vira. **Resposta:** Ângulo relativo ao quadril, peito ou cabeça.
155. `entra na v5` Ângulo passa de 180 e salta. **Resposta:** Limite de ±90° por eixo, que cobre orelha, cauda e asa.
156. `entra na v5` Tremor pequeno gasta rede. **Resposta:** Só manda quando muda mais de 0,5%.
157. `entra na v5` Nome com espaço ou acento quebra o endereço. **Resposta:** Só letras, números e sublinhado.
158. `entra na v5` Nome igual ao de um parâmetro do VRChat. **Resposta:** Nomes reservados são recusados.
159. `entra na v5` A pessoa quer um botão, não um ângulo. **Resposta:** Toque no tracker vira Nome_Toque; flexão vira Nome_Flex.
160. `depois` Prótese ou membro extra com física própria. **Resposta:** Física fica no avatar, com PhysBones.
161. `limite` Outros jogadores veem com taxa menor. **Resposta:** Limite da rede do VRChat.
162. `depois` Outros jogos não leem parâmetro OSC do VRChat. **Resposta:** VMC entrega ossos padrão; partes extras ficam só no OSC.
163. `entra na v5` Pai da parte some da câmera. **Resposta:** Usa a última rotação conhecida do pai.
164. `entra na v5` Trocar de avatar perde o valor. **Resposta:** Reenvio completo a cada segundo.
165. `depois` Falta avatar de exemplo pronto. **Resposta:** Depende de projeto Unity; fica para a comunidade.

### VR Box: celular como headset

166. `limite` VR Box não vira um Quest. **Resposta:** Atraso maior, sem rastreio próprio, imagem mais fraca. Está escrito no guia.
167. `entra na v5` PhoneVR está parado e preso a uma versão antiga. **Resposta:** Página web própria, sem instalar aplicativo.
168. `entra na v5` O navegador só libera giroscópio em página segura. **Resposta:** HTTPS com certificado gerado no PC, ou cabo USB com localhost.
169. `entra na v5` O navegador assusta com aviso de certificado. **Resposta:** A tela explica o que tocar; o certificado é só do seu PC.
170. `entra na v5` Quem abrir o endereço na rede veria a tela do PC. **Resposta:** Chave aleatória no QR code; sem ela o servidor recusa.
171. `entra na v5` Atraso causa enjoo. **Resposta:** Reprojeção no celular: a imagem gira com a cabeça antes do quadro novo chegar.
172. `entra na v5` Reprojeção só corrige rotação. **Resposta:** Limite conhecido; translação espera o quadro.
173. `entra na v5` A borda fica preta ao girar rápido. **Resposta:** Campo de visão do jogo um pouco maior que o da lente.
174. `entra na v5` Lente do VR Box distorce. **Resposta:** Correção de barril ajustável na página.
175. `entra na v5` Cada VR Box tem distância de lente diferente. **Resposta:** Controles de zoom e distância, guardados no celular.
176. `entra na v5` Tela do celular apaga. **Resposta:** Trava de tela acesa.
177. `entra na v5` A barra do navegador aparece. **Resposta:** Tela cheia ao tocar.
178. `entra na v5` A imagem gira se o celular virar. **Resposta:** Paisagem travada quando o navegador deixa.
179. `entra na v5` Formato 16:9 por olho desperdiça tela e corta a vertical. **Resposta:** Render quadrado por olho no VRto3D.
180. `entra na v5` A convergência do VRto3D é feita para TV 3D. **Resposta:** No modo headset os olhos ficam paralelos.
181. `entra na v5` VRto3D precisa mudar de Mono para lado a lado. **Resposta:** O botão Corrigir ajusta conforme o modo escolhido.
182. `entra na v5` Giro reduzido de 50% serve para monitor, não para headset. **Resposta:** Com celular na cabeça o giro é real.
183. `entra na v5` O filtro de 40 ms atrasaria a cabeça. **Resposta:** Rotação do celular entra direto na transmissão, sem filtro.
184. `entra na v5` A cabeça de costas para a câmera perde a posição. **Resposta:** Fica a última posição relativa aos ombros.
185. `entra na v5` O VR Box tampa o rosto e a IA perde os olhos. **Resposta:** Posição da cabeça passa a vir das orelhas e ombros.
186. `entra na v5` Rastreio de rosto com VR Box é impossível. **Resposta:** Desligado sozinho nesse modo.
187. `limite` Dois celulares são necessários se a câmera também é celular. **Resposta:** Uma webcam de 720p resolve; dito antes de começar.
188. `entra na v5` O giroscópio do celular escorrega. **Resposta:** Recentrar por botão, pose ou toque de dois dedos.
189. `entra na v5` iPhone pede permissão para o sensor. **Resposta:** Botão que pede permissão no toque.
190. `depois` Safari recusa WebSocket com certificado próprio em algumas versões. **Resposta:** Não testado; caminho seguro é Android.
191. `entra na v5` Captura de tela falha em tela cheia exclusiva. **Resposta:** Captura a área do monitor, não a janela.
192. `entra na v5` Dois monitores: captura o errado. **Resposta:** Usa o monitor onde está a janela do VRto3D.
193. `depois` JPEG consome banda e perde qualidade. **Resposta:** H.264 por WebCodecs fica para depois.
194. `entra na v5` Wi-Fi de 2,4 GHz engasga. **Resposta:** Qualidade cai sozinha quando o retorno demora.
195. `entra na v5` Celular esquenta. **Resposta:** 60 quadros no máximo e qualidade adaptável.
196. `depois` Bateria acaba rápido. **Resposta:** Guia: cabo longo.
197. `entra na v5` O celular cai da rede no meio do jogo. **Resposta:** Reconecta sozinho; a cabeça volta para a câmera.
198. `entra na v5` Página aberta em dois celulares. **Resposta:** Cada um é um aparelho; só um é o headset.
199. `entra na v5` Tela preta sem explicação. **Resposta:** A página diz o que falta: SteamVR fechado, VRto3D sem janela.
200. `limite` Resolução por olho fica perto de 1000 px. **Resposta:** Limite do celular.
201. `depois` Som sai no PC. **Resposta:** Fone Bluetooth ligado ao PC.
202. `entra na v5` Mensagem gigante trava o servidor. **Resposta:** Limite de 64 KB por mensagem do celular.
203. `entra na v5` O certificado tem prazo e IP dentro. **Resposta:** Gerado de novo quando o IP muda ou vence.
204. `limite` Crianças com menos de 13 não devem usar headset por muito tempo. **Resposta:** Aviso no guia.
205. `entra na v5` Medir o enjoo não dá, mas dá para medir o atraso. **Resposta:** A página mostra ida e volta em ms.

### Joystick do VR Box

206. `entra na v5` Ele tem quatro modos e só um serve. **Resposta:** Guia: segurar @ e B para modo jogo.
207. `entra na v5` Cada cópia manda botões com números diferentes. **Resposta:** A página ensina: toque a ação e aperte o botão.
208. `entra na v5` Alguns mandam tecla em vez de botão. **Resposta:** Teclas também podem ser ensinadas.
209. `entra na v5` Um analógico só não anda e vira. **Resposta:** Segurar um botão troca andar por virar.
210. `entra na v5` O pareamento é com o celular, não com o PC. **Resposta:** O celular repassa pelo mesmo canal.
211. `entra na v5` Zona morta ruim faz andar sozinho. **Resposta:** Mesma zona morta radial do resto do programa.
212. `entra na v5` Botão preso se o celular desconectar. **Resposta:** Solta tudo em 0,3 s sem dado.
213. `depois` iPhone só aceita o modo de música. **Resposta:** Sem conserto do nosso lado.
214. `depois` Ligar direto no PC. **Resposta:** XInput não vê esse controle; leitura por HID fica para depois.
215. `entra na v5` Controle ligado desligaria os gestos. **Resposta:** O joystick do celular soma, não substitui.

### Saídas para jogos

216. `entra na v5` Só funcionava com SteamVR. **Resposta:** Trackers por OSC para VRChat, inclusive no Quest.
217. `entra na v5` OSC do VRChat usa mão esquerda e ordem de ângulo própria. **Resposta:** Conversão testada contra a definição da documentação.
218. `entra na v5` No Quest o espaço dele não é o nosso. **Resposta:** Mandar a cabeça alinha os dois.
219. `entra na v5` O IP do Quest muda. **Resposta:** Botão Procurar acha o VRChat na rede; endereço de fora da rede de casa é recusado.
220. `entra na v5` O VRChat piora com trackers ruins. **Resposta:** Só quadril e pés de fábrica, como a documentação recomenda.
221. `limite` No modo desktop o VRChat não faz corpo inteiro. **Resposta:** Por isso o caminho com SteamVR continua sendo o padrão.
222. `entra na v5` VTuber não usa VRChat. **Resposta:** Saída VMC para VSeeFace, Warudo e Blender.
223. `entra na v5` VMC pede rotação local por osso. **Resposta:** Calculada da pose em T, na ordem pai para filho.
224. `entra na v5` VMC sem dedos parece manequim. **Resposta:** Trinta ossos de dedo a partir da abertura.
225. `entra na v5` Mandar VMC para quem não ouve gasta à toa. **Resposta:** Desligado de fábrica.
226. `entra na v5` Porta VMC conflita com a que ouvimos. **Resposta:** Saída 39540 e entrada 39539 separadas.
227. `já existia` O VMT não recebe mais versões desde 2023. **Resposta:** Funciona hoje; driver próprio é o plano B.
228. `depois` Driver próprio exige C++ e assinatura. **Resposta:** Fase seguinte, depois de ter usuários.
229. `depois` Resonite e ChilloutVR usam SteamVR. **Resposta:** Entram pelo caminho padrão; falta testar.
230. `limite` Jogo com anticheat pode recusar driver. **Resposta:** Não contornamos anticheat.
231. `já existia` VRChat atualiza e muda o OSC. **Resposta:** Endereços num lugar só.
232. `depois` Quest sozinho não vê a mão pela nossa câmera. **Resposta:** O Quest já rastreia as mãos.
233. `entra na v5` Dois destinos ao mesmo tempo dobram o trabalho. **Resposta:** Mesma pose, dois envios; custo medido em teste.
234. `depois` OSCQuery resolveria IP e porta sozinho. **Resposta:** Depois.
235. `entra na v5` Parâmetro custom e rosto usam a mesma porta. **Resposta:** Mesmo destino, nomes diferentes.

### Acessibilidade

236. `já existia` Exigir ficar em pé exclui cadeirante. **Resposta:** Modo sentado com cabeça e ombros.
237. `entra na v5` A pose de calibração pede dois braços. **Resposta:** Braço ausente marcado não é exigido.
238. `entra na v5` Membro ausente treme porque a IA inventa. **Resposta:** Fica em repouso natural, sem tremer.
239. `entra na v5` Quem usa um braço só não alcança os botões do outro. **Resposta:** Todas as ações podem sair de uma mão.
240. `entra na v5` Alcance curto não chega no que está no jogo. **Resposta:** Alcance multiplicado de 1 a 4 vezes.
241. `entra na v5` Tremor vira tremor no avatar. **Resposta:** Nível de estabilização que baixa o corte do filtro e exige gesto mais firme.
242. `entra na v5` Pinça é impossível para muita gente. **Resposta:** Clique parado: manter a mão quieta clica.
243. `entra na v5` Clique parado dispara sem querer. **Resposta:** Só com a mão erguida, e rearma ao mexer.
244. `entra na v5` Quem não move as mãos fica de fora. **Resposta:** Expressões do rosto viram botões.
245. `entra na v5` Levantar as duas mãos para calibrar é impossível para alguns. **Resposta:** Botão, tecla C e pose escolhida fazem o mesmo.
246. `entra na v5` Contagem de 6 s é curta. **Resposta:** Ajustável até 20 s.
247. `já existia` Só cor indica estado. **Resposta:** Forma muda junto com a cor.
248. `já existia` Texto pequeno a 2,5 m. **Resposta:** Tela cheia com letra grande e sons.
249. `depois` Quem não enxerga usa leitor de tela. **Resposta:** Nomes acessíveis existem; falta testar com NVDA.
250. `feito` Surdo não ouve os sons. **Resposta:** Opção de piscar a tela a cada som.
251. `limite` Modelos de pose erram mais em cadeirantes. **Resposta:** Sem dado de treino; sensor no tronco compensa. Está escrito.
252. `limite` Prótese e membro diferente confundem a IA. **Resposta:** Marcar como ausente ou usar sensor.
253. `feito` Espasmo gera ação. **Resposta:** Opção que limita a velocidade da mão e segura os botões.
254. `depois` Comando de voz. **Resposta:** Reconhecimento local pesa; depois.
255. `depois` Rastreio dos olhos como ponteiro. **Resposta:** O rosto dá só direção grosseira.
256. `entra na v5` Configuração cheia de opção assusta. **Resposta:** Acessibilidade em uma tela só, com uma frase por opção.
257. `feito` Só português. **Resposta:** Inglês pronto; outro idioma é um arquivo em `idiomas/`.
258. `limite` Não testamos com pessoas com deficiência. **Resposta:** Precisa ser feito antes de prometer qualquer coisa.
259. `entra na v5` Dizer que serve para todos seria mentira. **Resposta:** O guia lista o que não funciona.
260. `feito` Interruptor adaptado externo. **Resposta:** Dois interruptores por tecla, com ação à escolha. Falta testar em aparelho.

### Instalação e uso

261. `já existia` Instalação com cinco programas espanta. **Resposta:** Lista na lateral mostra o que falta, com botão.
262. `entra na v5` Mais funções, mais confusão. **Resposta:** Tela principal igual; o novo fica em Dispositivos, Gestos e Acessibilidade.
263. `entra na v5` QR code depende de biblioteca extra. **Resposta:** O OpenCV já desenha.
264. `entra na v5` Dependência nova para o certificado. **Resposta:** cryptography, só usada pelo celular; sem ela o resto funciona.
265. `entra na v5` Configuração velha não tem as chaves novas. **Resposta:** Valor padrão entra sozinho.
266. `entra na v5` Calibração velha não tem os dados novos. **Resposta:** Chave de versão força nova calibração.
267. `entra na v5` Celular não acha o PC. **Resposta:** A tela mostra endereço, rede e firewall.
268. `entra na v5` PC com várias placas de rede mostra IP errado. **Resposta:** Escolhe a rota de saída; o endereço pode ser trocado.
269. `depois` Antivírus desconfia de programa sem assinatura. **Resposta:** SignPath assina de graça projeto aberto; exige repositório público.
270. `depois` Atualizar é baixar outro zip. **Resposta:** Aviso de versão nova, sem baixar sozinho.
271. `já existia` Desinstalar deixa lixo. **Resposta:** Tudo fica na pasta; apagar basta.
272. `entra na v5` Guia longo ninguém lê. **Resposta:** Guia por objetivo: tenho isto, faço isto.
273. `já existia` Erro técnico na tela. **Resposta:** Mensagem diz o que fazer; detalhe no relatório.
274. `depois` Falta vídeo mostrando. **Resposta:** Precisa do usuário real.
275. `entra na v5` Testes só rodam no meu ambiente. **Resposta:** O instalador roda os testes na máquina da pessoa.
276. `já existia` Duas cópias abertas brigam. **Resposta:** Só abre uma.
277. `feito` Linux e Mac. **Resposta:** Linux funciona com headset ou Quest; Mac fica de fora.
278. `entra na v5` Tecla de calibrar com jogo na frente não chega. **Resposta:** Gesto escolhido e botão do tracker fazem.
279. `entra na v5` Sensor novo aparece no meio do jogo. **Resposta:** Entra na lista sem reiniciar.
280. `já existia` Tela do PC apaga. **Resposta:** Impedida enquanto o programa roda.

### Projeto aberto, licença, segurança e privacidade

281. `entra na v5` "Open source" sem licença não é. **Resposta:** Licença GPL-3.0 na pasta: livre, e versão modificada também precisa ser aberta.
282. `entra na v5` Modelos com licença não comercial contaminam. **Resposta:** Só MediaPipe (Apache-2.0); WiLoR, HaMeR, GVHMR e Multi-HMR ficam fora.
283. `entra na v5` Copiar código do SlimeVR sem crédito. **Resposta:** Protocolo reescrito a partir da leitura; crédito em AVISOS.md.
284. `entra na v5` Usar o nome SlimeVR como se fosse oficial. **Resposta:** "Compatível com"; sem logo e com aviso.
285. `já existia` Imagem da câmera é dado sensível. **Resposta:** Nada sai do PC; nenhuma imagem é gravada.
286. `entra na v5` O celular agora recebe a tela do PC. **Resposta:** Só com chave, só na rede local, só com o modo ligado.
287. `entra na v5` A chave no endereço fica no histórico do celular. **Resposta:** Vai depois do #, que o navegador não envia, e muda a cada sessão.
288. `entra na v5` Servidor web vira porta de entrada. **Resposta:** Só entrega um arquivo fixo; nenhum caminho vem do cliente.
289. `entra na v5` Site malicioso conecta no WebSocket local. **Resposta:** Origem conferida e chave exigida.
290. `entra na v5` Relatório de erro pode levar dado pessoal. **Resposta:** Leva configuração e log; a chave do celular não entra.
291. `feito` Ninguém revisa contribuição de fora. **Resposta:** CONTRIBUTING diz o mínimo: teste junto e uma mudança por vez.
292. `entra na v5` Projeto de uma pessoa só morre. **Resposta:** Código curto, testes e protocolos abertos para outro assumir.
293. `limite` "Vai trocar o SlimeVR" é promessa grande. **Resposta:** Hoje complementa: usa os sensores dele e soma câmera.
294. `entra na v5` Sem repositório público ninguém acha. **Resposta:** Publicado em github.com/richard1410/VBT-Motion.
295. `entra na v5` Prometer cura de barreira para deficientes. **Resposta:** Linguagem honesta e lista de limites.
296. `feito` Falta política de segurança. **Resposta:** SECURITY.md.
297. `feito` Nome do programa genérico. **Resposta:** VBT-Motion.
298. `entra na v5` Dependência com versão solta quebra um dia. **Resposta:** Versões fixas.
299. `limite` Aparelho médico tem regra própria. **Resposta:** Isto é jogo e acesso a VR, não tratamento.
300. `feito` Marca SteamVR, VRChat e Index. **Resposta:** Citar só como compatibilidade.

## 300 melhorias

Mesma marcação.

### Profundidade com uma câmera

1. `entra na v5` Resolver 12 juntas de uma vez pelos comprimentos de osso.
2. `entra na v5` Usar o comprimento real dos ossos da pessoa, não a média.
3. `entra na v5` Manter a imagem como verdade: a correção só anda no raio da câmera.
4. `entra na v5` Ignorar osso com ponta escondida.
5. `entra na v5` Custo de menos de 1 ms por quadro.
6. `entra na v5` Corrigir joelho levantado, sentado e braço à frente com a mesma conta.
7. `já existia` Distância da mão pelo tamanho dela.
8. `já existia` Escala da mão da pessoa.
9. `já existia` Limite físico do alcance do braço.
10. `já existia` Filtro extra só na distância.
11. `depois` Estimar a abertura da lente pelo rosto a distância conhecida.
12. `depois` Lista de webcams com abertura conhecida.
13. `depois` Modelo de profundidade métrica leve como terceira opinião.
14. `depois` Detectar o chão e usar o contato do pé como régua.
15. `depois` Detector de pessoa para recortar e ganhar nitidez de longe.
16. `depois` Recorte automático do corpo em 4K, para aproveitar a resolução.
17. `depois` Seguir uma pessoa só quando houver várias.
18. `feito` Aviso de contraluz.
19. `feito` Aviso de câmera mexida.
20. `já existia` Correção de pernas trocadas.
21. `já existia` Rejeição de salto impossível.
22. `já existia` Trava do pé de apoio.
23. `depois` Suavização diferente para dança e para conversa.
24. `feito` Mostrar na tela quais partes são medidas e quais são estimadas.
25. `entra na v5` Comparação medida em simulação guardada nos testes.

### Duas câmeras

26. `entra na v5` Calibrar andando, sem imprimir nada.
27. `entra na v5` Achar posição, ângulo e atraso na mesma caminhada.
28. `entra na v5` Escala pela altura informada.
29. `entra na v5` Contagem regressiva que só anda quando as duas câmeras veem o corpo inteiro.
30. `entra na v5` Sons de começo, avanço e fim.
31. `entra na v5` Mostrar o ângulo final e a distância entre as câmeras.
32. `entra na v5` Desenho de cima com a posição sugerida a 60°.
33. `entra na v5` Sugerir o lado e quanto mover quando o ângulo sai de 40° a 100°.
34. `entra na v5` Recusar resultado absurdo com motivo.
35. `entra na v5` Repetir a conta sem os piores quadros.
36. `entra na v5` Manter o tabuleiro como caminho de maior precisão.
37. `entra na v5` Guardar a calibração anterior.
38. `já existia` Continuar com uma câmera se a outra cair.
39. `já existia` Aprender a diferença entre uma e duas câmeras durante o uso.
40. `já existia` Peso por confiança na triangulação.
41. `já existia` Mão inteira ou nada na triangulação.
42. `já existia` Sincronizar câmeras por software.
43. `depois` Reestimar o atraso em segundo plano.
44. `depois` Refinar a calibração durante o jogo.
45. `depois` Aceitar três câmeras ou mais.
46. `depois` Segunda câmera em outro PC pela rede.
47. `depois` Celular como câmera pela mesma página web, sem Iriun.
48. `depois` Usar a foto do chão para achar a vertical.
49. `depois` Nome do dispositivo em vez do número.
50. `depois` Ajuste de distorção da lente pelo corpo.

### Captura e desempenho

51. `entra na v5` Servidor do celular em thread própria.
52. `entra na v5` Só capturar a tela quando alguém está olhando.
53. `entra na v5` Um quadro por confirmação, sem fila.
54. `entra na v5` Qualidade do JPEG ajustada pela resposta da rede.
55. `já existia` Transmissão a 90 Hz separada da câmera.
56. `já existia` Previsão curta entre quadros.
57. `já existia` Mãos, rosto e pose em paralelo.
58. `já existia` Modelo leve com um clique.
59. `já existia` Recuperação automática da câmera.
60. `já existia` Recuperação automática da IA.
61. `depois` Pose em ONNX com GPU opcional.
62. `feito` Tempo de cada etapa no relatório.
63. `feito` Medir atraso da câmera à saída.
64. `feito` Pular o rosto quando a CPU aperta.
65. `depois` Pular a mão que não mexe.
66. `depois` Captura por DXGI, com menos custo.
67. `depois` H.264 pela placa de vídeo para o celular.
68. `depois` Teste de desempenho de um minuto que escolhe as opções.
69. `já existia` Pedido de velocidade plena ao Windows.
70. `já existia` Uma cópia do programa por vez.
71. `entra na v5` Mostrar ida e volta do celular em ms.
72. `entra na v5` Enviar OSC de trackers à metade da taxa.
73. `entra na v5` Só mandar parâmetro que mudou.
74. `depois` Modo economia para notebook na bateria.
75. `depois` Interpolar a segunda câmera a meia taxa.

### Mãos e gestos

76. `entra na v5` Catorze poses: punho, aberta, apontar, paz, rock, arminha, joinha, joinha para baixo, hang loose, três, quatro, te amo, ok e mindinho.
77. `entra na v5` Escolher a ação de cada pose numa tabela.
78. `entra na v5` A ação sai na mão que fez a pose.
79. `entra na v5` Tempo de segurar ajustável.
80. `entra na v5` Menu redondo inteiro com uma mão.
81. `entra na v5` Mandar a pose ao avatar como número.
82. `entra na v5` Mostrar a pose reconhecida na tela, na hora.
83. `entra na v5` Expressões do rosto como botão: boca aberta, bochecha cheia, sobrancelha, sorriso, bico e olhos fechados.
84. `entra na v5` Pausar o rastreamento com uma pose.
85. `entra na v5` Calibrar com uma pose, sem voltar ao teclado.
86. `entra na v5` Recentrar a visão com uma pose.
87. `entra na v5` Mudo com uma pose.
88. `entra na v5` Pular com uma pose.
89. `entra na v5` Clicar e agarrar com a pose que a pessoa conseguir fazer.
90. `entra na v5` Tolerar perda curta da mão sem cancelar.
91. `entra na v5` Som curto quando a pose vira ação.
92. `entra na v5` Faixa morta entre dedo dobrado e esticado.
93. `entra na v5` Polegar medido por distância.
94. `já existia` Dedos analógicos no VRChat.
95. `já existia` Agarrar com punho e usar com o indicador.
96. `já existia` Analógico por arraste.
97. `já existia` Três enquadramentos de recorte.
98. `depois` Gestos em movimento: aceno, deslizar, girar.
99. `depois` Gravar poses próprias por exemplo.
100. `depois` Sequência de duas poses.
101. `depois` Gesto com as duas mãos juntas.
102. `depois` Abertura lateral dos dedos.
103. `depois` Modelo de gesto treinado com mãos variadas.
104. `depois` Alfabeto de Libras parado.
105. `depois` Teclado virtual por pinça.

### Sensores no corpo

106. `entra na v5` Receber trackers SlimeVR direto, sem o servidor.
107. `entra na v5` Receber owoTrack.
108. `entra na v5` Receber VMC do SlimeVR Server ou de outro programa.
109. `entra na v5` Usar a câmera para descobrir como o sensor está preso.
110. `entra na v5` Corrigir o escorregamento do giro com a câmera.
111. `entra na v5` Segurar o membro quando a câmera perde.
112. `entra na v5` Colocar qualquer aparelho em qualquer parte.
113. `entra na v5` Quinze partes do corpo, mais as inventadas.
114. `entra na v5` Ver na lista qual aparelho está mexendo.
115. `entra na v5` Mostrar bateria e sinal de vida.
116. `entra na v5` Reset pelo próprio tracker.
117. `entra na v5` Toque no tracker como botão do avatar.
118. `entra na v5` Sensor de flexão de dedo ou de parte custom.
119. `entra na v5` Celular como tracker pela página, sem aplicativo.
120. `entra na v5` Celular velho vira tracker de quadril.
121. `entra na v5` Preencher a parte quando o tracker informa.
122. `entra na v5` Ligar o tracker certo do VRChat sozinho.
123. `entra na v5` Rotação completa do osso, inclusive torção, que a câmera não vê.
124. `entra na v5` Peso suave entre câmera e sensor.
125. `entra na v5` Aviso de bateria baixa.
126. `entra na v5` Testes com pacotes montados byte a byte.
127. `entra na v5` Mostrar o endereço do PC para configurar o tracker.
128. `depois` Ler mocopi.
129. `depois` Ler Joy-Con direto.
130. `depois` Ler HaritoraX direto.
131. `depois` Mostrar o quanto cada sensor escorrega por minuto.
132. `depois` Reconhecer sozinho em que parte está, pelo movimento.
133. `depois` Usar o acelerômetro para mão muito rápida.
134. `depois` Trava de pé pelo acelerômetro.
135. `depois` Pernas por sensor no modo sentado.
136. `depois` Gravar firmware pelo programa.
137. `depois` Lista de compra com preço atual.
138. `depois` Vibrar o tracker para achar.
139. `depois` Sensor de batimento para o avatar.
140. `depois` Funcionar só com sensores.

### Partes custom do avatar

141. `entra na v5` Cauda, orelha, asa, qualquer nome.
142. `entra na v5` Ângulo relativo ao quadril, ao peito ou à cabeça.
143. `entra na v5` Três eixos por parte.
144. `entra na v5` Botão por toque.
145. `entra na v5` Valor por flexão.
146. `entra na v5` Limite de nomes seguro.
147. `entra na v5` Reenvio a cada segundo para troca de avatar.
148. `entra na v5` Guia de como ligar no Unity.
149. `entra na v5` Zero automático na calibração.
150. `depois` Curva de resposta por parte.
151. `depois` Inverter eixo por parte.
152. `depois` Alcance por parte em graus.
153. `depois` Prefab de cauda pronto.
154. `depois` Parte custom como tracker no SteamVR.
155. `depois` Expressão do rosto ligada a parte custom.

### VR Box

156. `entra na v5` Headset sem instalar nada no celular.
157. `entra na v5` QR code para abrir.
158. `entra na v5` Reprojeção por rotação.
159. `entra na v5` Correção de lente.
160. `entra na v5` Ajuste de zoom e de distância entre olhos.
161. `entra na v5` Posição da cabeça pela webcam: andar, agachar e inclinar funcionam.
162. `entra na v5` Rotação direta, sem o filtro.
163. `entra na v5` Recentrar por toque de dois dedos.
164. `entra na v5` Conexão por cabo com localhost.
165. `entra na v5` Conexão por Wi-Fi com HTTPS.
166. `entra na v5` Reconexão sozinha.
167. `entra na v5` Tela acesa e cheia.
168. `entra na v5` Mostrar atraso.
169. `entra na v5` Qualidade adaptável.
170. `entra na v5` Configurar o VRto3D para headset com um botão.
171. `entra na v5` Voltar para monitor com um botão.
172. `entra na v5` Imagem de teste para ajustar a lente antes do SteamVR.
173. `entra na v5` Mensagem clara quando não há imagem do jogo.
174. `entra na v5` Desligar o rosto sozinho nesse modo.
175. `entra na v5` Chave nova a cada sessão.
176. `entra na v5` Continuar jogando se o celular cair.
177. `entra na v5` Lembrar ajustes no celular.
178. `depois` H.264 por WebCodecs.
179. `depois` Som no celular.
180. `depois` Microfone do celular.
181. `depois` Perfis de lente lidos do QR do Cardboard.
182. `depois` Reprojeção de posição com profundidade.
183. `depois` Taxa de 90 ou 120 Hz.
184. `depois` Aplicativo Android próprio com menor atraso.
185. `depois` Correção de cor da lente.
186. `depois` Câmera do celular para ver a sala.
187. `depois` Suporte a Sunshine e Moonlight.
188. `depois` Usar a câmera do celular na cabeça para achar a posição.
189. `depois` Borda de segurança da sala.
190. `feito` Alerta de pausa a cada 30 ou 60 minutos.

### Joystick do VR Box

191. `entra na v5` Ensinar os botões na página.
192. `entra na v5` Aceitar botão e tecla.
193. `entra na v5` Andar com o analógico.
194. `entra na v5` Virar segurando um botão.
195. `entra na v5` Clicar, agarrar, menu, pular e mudo.
196. `entra na v5` Recentrar pelo joystick.
197. `entra na v5` Guardar o ensino no celular.
198. `entra na v5` Soltar tudo se cair.
199. `depois` Dois joysticks, um por mão.
200. `depois` Ligar direto no PC por HID.

### Saídas

201. `entra na v5` Quest sozinho: corpo por OSC no Wi-Fi, com a cabeça alinhando os dois espaços a cada quadro.
202. `entra na v5` VMC para VTuber e animação.
203. `entra na v5` Dedos no VMC.
204. `entra na v5` Esqueleto em pose T correta.
205. `entra na v5` Escolher o destino na tela.
206. `entra na v5` Achar o endereço do Quest com um botão e conferir antes de salvar.
207. `entra na v5` Quest no PC, por Steam Link, Air Link ou Virtual Desktop: trackers encaixados na posição do headset lida do SteamVR.
208. `entra na v5` Mandar para dois destinos juntos.
209. `já existia` Dez dispositivos no SteamVR.
210. `já existia` Rosto em avatar com VRCFT.
211. `já existia` Olhos nativos do VRChat.
212. `já existia` Um pacote por atualização.
213. `depois` Achar o VRChat sozinho por OSCQuery.
214. `feito` Gravar movimento em BVH.
215. `depois` Gravar em VMD para dança.
216. `depois` Gravar em FBX.
217. `depois` Tocar um movimento gravado.
218. `depois` Driver próprio no lugar do VMT.
219. `depois` Perfil para Resonite.
220. `depois` Perfil para ChilloutVR.
221. `depois` Plugin para Godot e Unity.
222. `depois` Teclado e mouse para jogos comuns.
223. `depois` Saída para robô ou fisioterapia com ângulos.
224. `depois` API local simples para outros programas.
225. `depois` Transmitir o esqueleto pela rede para outro PC.

### Acessibilidade

226. `entra na v5` Tela única de acessibilidade.
227. `entra na v5` Marcar braço ausente ou que não mexe.
228. `entra na v5` Marcar pernas que não mexem.
229. `entra na v5` Jogar com uma mão só, com todos os botões.
230. `entra na v5` Alcance aumentado.
231. `entra na v5` Estabilização para tremor.
232. `entra na v5` Clique parado.
233. `entra na v5` Tempo do clique parado ajustável.
234. `entra na v5` Botões pelo rosto.
235. `entra na v5` Tempo de segurar gesto ajustável.
236. `entra na v5` Contagem de calibração maior.
237. `entra na v5` Calibrar sem levantar os braços.
238. `entra na v5` Sensor em qualquer parte que mexa.
239. `já existia` Modo sentado.
240. `já existia` Teclas e controle no lugar de gestos.
241. `já existia` Letra gigante e som.
242. `já existia` Forma junto com a cor.
243. `já existia` Funciona com braço escondido.
244. `depois` Voz para comandos.
245. `depois` Leitor de tela testado.
246. `feito` Aviso por luz para surdos.
247. `depois` Outra pessoa ajudando com o controle dela.
248. `depois` Perfis por pessoa.
249. `feito` Filtro de espasmo.
250. `depois` Andar olhando ou inclinando o corpo.
251. `feito` Interruptor adaptado mapeável.
252. `depois` Pernas do avatar andando sozinhas para quem está sentado.
253. `feito` Alcance diferente por braço.
254. `depois` Teste com pessoas com deficiência.
255. `feito` Contraste alto: o texto já passa de 7:1.

### Instalação e uso

256. `entra na v5` Tela de dispositivos com sensores e celular.
257. `entra na v5` Tela de gestos com escolha de ação.
258. `entra na v5` Tela principal sem botão novo.
259. `entra na v5` Linha de sensores na lateral só quando existe algum.
260. `entra na v5` Guia por objetivo.
261. `entra na v5` Guia de compra por faixa de preço, sem link patrocinado.
262. `entra na v5` Configuração velha aproveitada.
263. `entra na v5` Testes rodando na instalação.
264. `entra na v5` Endereço do PC visível.
265. `já existia` Verificação da instalação com botão de conserto.
266. `já existia` Relatório copiável.
267. `já existia` Teste com boneco sem câmera.
268. `já existia` Tela cheia para ver de longe.
269. `já existia` Atalhos de teclado.
270. `já existia` Fecha soltando os botões do avatar.
271. `depois` Instalador único.
272. `depois` Aviso de versão nova.
273. `feito` Inglês, e qualquer outro idioma por arquivo.
274. `depois` Vídeo curto de cada passo.
275. `depois` Modo assistente na primeira vez.
276. `feito` Exportar e importar configuração.
277. `depois` Perfil por jogo.
278. `depois` Ícone na bandeja.
279. `depois` Pacote no winget.
280. `feito` Linux.

### Projeto aberto

281. `entra na v5` Licença GPL-3.0.
282. `entra na v5` README com o que faz e o que não faz.
283. `entra na v5` CONTRIBUTING curto.
284. `entra na v5` Créditos de terceiros.
285. `entra na v5` Nota de privacidade.
286. `entra na v5` Protocolos documentados no código.
287. `entra na v5` Testes para cada função nova.
288. `entra na v5` Plano público com furos assumidos.
289. `entra na v5` Dependências fixas.
290. `entra na v5` Nenhuma imagem sai do PC.
291. `entra na v5` Tamanho pequeno de código, legível por uma pessoa.
292. `feito` Repositório público.
293. `feito` Integração contínua no Windows.
294. `depois` Assinatura gratuita pela SignPath.
295. `feito` Modelo de relato de problema.
296. `depois` Comunidade no Discord.
297. `depois` Lista de aparelhos testados por usuários.
298. `feito` Política de segurança.
299. `feito` Nome e identidade próprios.
300. `depois` Parceria com grupo de acessibilidade em jogos.

