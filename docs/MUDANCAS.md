# Versão 5.4

- **Avisa quando sai versão nova e atualiza por um botão.** Baixa, instala e abre de novo, no Windows e no Linux. Câmeras, calibração e configurações continuam como estavam. Nada é baixado sem você pedir, e dá para desligar o aviso em *Ajuda*. Quem está na 5.3 baixa esta uma última vez.
- **Lembra a sua câmera pelo nome,** mesmo em outra porta USB ou com uma câmera virtual instalada depois. Antes ela era só um número, e o número muda.
- **As configurações têm cópia boa.** Se o arquivo estragar, como numa queda de energia, ela volta.
- **As mãos agora se mexem com o VMT recém-instalado.** Ele ignora qualquer posição até alguém definir a *Room Matrix* no VMT Manager, e isso não estava escrito em lugar nenhum. O programa cuida disso sozinho.
- **VMT em um clique.** O botão *Instalar VMT* baixa, instala e liga ao SteamVR, sem abrir o VMT Manager.
- **Menu redondo do VRChat no controle de Xbox:** View abre, o direcional aponta, A escolhe e B volta. Antes era preciso apertar e empurrar o mesmo analógico. O controle também vibra quando o jogo pede.
- **Mais ajustes para o seu jeito.** Sensibilidade da pinça, quanto a mão precisa arrastar, força da expressão do rosto, folga do analógico do Xbox e vibração. Dá também para baixar a qualidade da câmera em PC fraco, desligar o quadril e os pés, e mandar o VMC para outro PC da casa.
- **Celular pelo cabo sem adb.** Basta ligar o *Tethering USB* nas configurações do celular. O modo desenvolvedor não é mais preciso.
- **Mão bem mais firme.** Quando a câmera perdia os dedos por um instante, a mão do avatar pulava para a frente e para trás. Em vídeos de gente dançando no escuro, os saltos de distância caíram pela metade.
- **A mão não gira mais sozinha.** De um quadro para o outro, a câmera às vezes confundia a palma com as costas da mão, e ela dava meia-volta no jogo. Agora o programa percebe o engano e segue o antebraço até ver direito. Em quatro vídeos de gente se mexendo, os giros bruscos caíram de 277 para 13.
- **Mão no escuro e em movimento.** O programa clareia só o pedaço da imagem onde está a mão e, se perde os dedos, procura de novo no mesmo quadro. Ela aparece mais, mas mão borrada pelo movimento ainda se perde: luz na sua frente é o que mais ajuda.
- **A tela conta de onde vêm as mãos.** Com um headset ligado ao PC, e no Linux, o programa manda só o corpo, e as mãos são as dos controles. Antes não dizia isso em lugar nenhum.
- Trocar de câmera ou sair do teste não faz mais aparecer "feche o VMT Manager" sem ele estar aberto.
- **Suavização até 400 ms,** para quem prefere o movimento bem liso. Antes ia até 150.
- **Mãos paradas no jogo:** o SteamVR desliga o VMT sozinho depois de travar. Agora o programa percebe, diz isso e tem um botão para ligar de novo. Ele também confere com o SteamVR se as mãos chegaram lá, e a linha *Mãos e corpo* conta.
- **Segue só você.** Se alguém passar na frente, ele volta para você em cerca de um segundo. Se você sair, ele não segue quem ficou.
- **Lente do celular:** o aplicativo diz a abertura dela, e a distância fica certa também na grande-angular.
- O aplicativo do Android avisa quando há um novo.

Os nomes das webcams, a abertura da lente, o celular pelo cabo, a troca de qualidade da câmera e o menu redondo no controle de Xbox ainda não foram testados em aparelhos de verdade.

# Versão 5.3

- **Ligar o celular ficou mais fácil:** uma tela só, com três caminhos: mesma rede, pela internet e cabo. Se algo impede, ela diz se é a VPN, o firewall ou a falta de rede.
- **Pela internet:** para quando o Wi-Fi não deixa. Funciona como uma chamada de vídeo, com mais atraso, e a imagem passa pelos servidores da Cloudflare.
- **Linux:** um `.deb` para Ubuntu e Linux Mint. Dois cliques e pronto.
- **No aplicativo:** lente grande-angular, luz, botão *Parar* na notificação, e ele acha o PC quando o roteador troca o endereço.
- **Conexão que cai:** quando ela volta, o celular volta a filmar na qualidade cheia e diz isso. No VR Box, a tela avisa que está procurando o PC, em vez de congelar.
- **Pouca luz:** o programa clareia sozinho a imagem que lê, quando falta luz em você ou há uma janela atrás. A câmera não muda, e dá para desligar.
- As telas cabem em notebook pequeno e com letra grande, sem rolar para o lado.
- A janela lembra o lugar e o tamanho. No menu *Mocap* dá para voltar tudo ao padrão.
- O relatório de erro não leva mais o nome de usuário do seu computador.
- Textos mais curtos.
- As animações do instalador não piscam mais.

A ligação pela internet foi testada entre computadores, não com celular de verdade.

# Versão 5.2

- **Aplicativo para Android:** o celular vira câmera, em até 1080p a 60 fps, por Wi-Fi ou cabo. Também serve de sensor com a tela apagada e de headset no VR Box.
- **Controles com nome de botão:** gatilho, grip, A e B, como no controle VR, e o que cada um faz no jogo.
- **Um perfil para cada jogo:** VRChat, Resonite e ChilloutVR prontos, e dá para criar o seu. Há um do VRChat para quem conversa em língua de sinais.
- **Imagem da câmera:** girar, espelhar e pôr de cabeça para baixo, no PC e no aplicativo.
- **Menu redondo:** a mesma pose abre e aponta.
- Desenhos novos na página do celular e em *Calibrar as duas câmeras*, com a primeira câmera azul e a segunda rosa.

O aplicativo e os perfis ainda não foram testados em aparelho.

# Versão 5.1

- **Inglês:** o programa e a página do celular seguem o idioma do computador, e dá para trocar em *Configurações*. Qualquer pessoa pode acrescentar o seu idioma.
- **Acessibilidade:** interruptores adaptados, movimento brusco, alcance maior em um braço só, tela que pisca junto com o som, letras maiores e lembrete de descanso.
- **Câmera de lado:** botão *Girar a imagem*. Celular em pé pega o corpo inteiro de mais perto.
- **Avisos** quando a câmera sai do lugar, quando está escuro e quando há luz forte atrás de você.
- **Virar sem perder a tela:** gire o tronco, continue olhando o monitor, e a visão vira. A tela de ajuste mostra o seu corpo na frente do monitor, na hora.
- **Andar com o corpo:** marchando no lugar ou inclinando. Vem desligado.
- **Sem jogo:** corpo, dedos e rosto direto para VSeeFace, Warudo e Blender, sem SteamVR, também no Linux.
- Digitar em outra janela não clica mais no jogo.
- Dar uma volta completa não deixa mais a visão de costas para o corpo.
- **Gravar movimento** em BVH, para o Blender e outros programas.
- **Instalador para Windows:** um `.exe`, sem Python e sem terminal. Você escolhe a pasta e o que baixar junto.
- Vermelho agora só aparece no que parou de funcionar. O que falta fazer não tem mais cara de erro.
- **Telas refeitas:** cada pose tem figura, e cada ajuste de acessibilidade mostra num desenho o que ele faz. A letra é a Atkinson Hyperlegible, feita para quem enxerga pouco.
- **Avisos dentro do SteamVR:** aparecem por cima do jogo por alguns segundos e somem.
- Guardar as configurações em arquivo e abrir em outro computador.

Virar e andar com o corpo, interruptores, câmera girada, avisos de luz e avisos no SteamVR ainda não foram testados em aparelho.

# Versão 5

Agora livre, sob a GPL-3.0. O que é novo passou nos testes em simulação e ainda não foi testado em aparelho.

- **Quest:** sozinho, por OSC no Wi-Fi, ou ligado ao PC, com os trackers encaixados na posição do headset.
- **VR Box:** o celular vira headset pelo navegador, sem instalar aplicativo, com ajuste de lente e joystick.
- **Sensores:** trackers SlimeVR, owoTrack, VMC e celular velho, em qualquer parte do corpo, unidos à câmera.
- **Partes do avatar:** cauda, orelha e asa viram parâmetros.
- **Uma câmera:** a profundidade é corrigida pelo tamanho dos seus ossos. Braço esticado: erro de 32 para 9 cm na simulação.
- **Duas câmeras:** calibração só andando, sem tabuleiro. Com tabuleiro, o erro de posição caiu cerca de dez vezes.
- **Gestos:** 14 poses da mão e 6 expressões com ação à escolha; menu redondo só com a mão.
- **Acessibilidade:** uma mão, braço ausente, tremor, alcance, clique parado.
- **VMC:** saída para VSeeFace, Warudo e Blender.
- **Linux:** funciona com Quest sozinho e com headset ligado ao PC. Instalador `instalar.sh`.
- **Tela nova:** cara de programa 3D, aviso escrito como legenda embaixo da imagem, mãos desenhadas.
- **Sons:** efeitos do pacote Interface Sounds, de Kenney, no lugar dos bipes do Windows.
- **Mais leve:** desenhar a tela cheia custa cerca de metade, e atrás do jogo ela se atualiza três vezes menos.
- Recentrar com a tecla `R`.
- Pede uma calibração nova de pose ao abrir. A calibração antiga das câmeras continua valendo.

# Versão 4

- Controle de Xbox e teclado/mouse viram botões e analógicos das mãos. Gestos simples por padrão.
- Menus redondos: analógico direito, setas ou arrastar com o botão do meio.
- Modo sentado refeito: só cabeça e ombros, sem usar quadril nem pernas; braço escondido desce para repouso.
- Mão esticada para a câmera: distância medida pelo tamanho aparente da mão, e o pulso manda no braço.
- Rosto: olhar, piscar, boca e sobrancelhas por OSC.
- Pede uma calibração nova ao abrir, porque ela agora mede também a mão e o rosto.

# Versão 3

- Uma janela no lugar dos seis arquivos `.bat` e da janela de prévia.
- Escolha de câmera pela imagem; lista do que falta, com botão de conserto.
- Calibração começa levantando as mãos; tela cheia para ler de longe.
- Leitor de dedos e gestos ao vivo.
- Configuração inválida ou ilegível volta ao padrão e é guardada, em vez de impedir a abertura.
- Câmera que não existe ou cai: a janela abre, avisa e reconecta sozinha.
- Falha da IA: recria até 3 vezes antes de parar, e oferece tentar de novo.
- Correção automática do VRto3D, com cópia do original.
- Aviso visível se faltar dependência; relatório de erro copiável.
- Pede ao Windows para não frear o programa atrás do jogo nem apagar a tela.

# Versão 2

- Movimento mais liso, mesmo com a câmera a 19 fps, e sem saltos ao dar meia-volta.
- Mais leve: pose e mãos são lidas ao mesmo tempo.
- Pernas trocadas pela IA e pontos perdidos não chegam mais ao avatar.
- A calibração termina sozinha e avisa quando o erro ficou alto.
- Escolha de câmera e altura por perguntas.
