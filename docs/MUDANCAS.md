# Versão 5.1

- **Inglês:** o programa e a página do celular seguem o idioma do computador, e dá para trocar em *Configurações*. Qualquer pessoa pode acrescentar o seu idioma.
- **Acessibilidade:** interruptores adaptados, movimento brusco, alcance maior em um braço só, tela que pisca junto com o som, letras maiores e lembrete de descanso.
- **Câmera de lado:** botão *Girar a imagem*. Celular em pé pega o corpo inteiro de mais perto.
- **Avisos** quando a câmera sai do lugar, quando está escuro e quando há luz forte atrás de você.
- **Gravar movimento** em BVH, para o Blender e outros programas.
- Guardar as configurações em arquivo e abrir em outro computador.

Interruptores, câmera girada e avisos de luz ainda não foram testados em aparelho.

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

Tudo aqui está no código. Nada foi testado ainda com SteamVR, VRto3D, VMT ou VRChat reais.

## 67 problemas corrigidos

### Suavização e tempo
1. A saída só andava quando chegava quadro novo, em degraus
2. Rotações pulavam junto com a posição
3. Dedos abriam e fechavam em degraus
4. Voltar de uma perda arrastava a pose antiga
5. A velocidade antiga continuava valendo após uma perda
6. Instante de captura oscilava com o USB e sujava a velocidade
7. Tronco, rosto e pernas usavam o mesmo filtro das mãos
8. Avatar patinava com os pés parados
9. Visão saltava ao completar meia-volta
10. Buraco longo no histórico era preenchido com movimento inventado

### Desempenho
11. Pose e mãos rodavam em sequência
12. A imagem inteira ia para o modelo de pose, que usa 256 px
13. A fusão das câmeras era refeita centenas de vezes por segundo sem dado novo
14. A prévia era desenhada em toda volta do laço
15. Cada atualização virava ~40 envios de rede
16. Sincronizar congelava o programa por 1,5 s

### Rastreamento do corpo
17. Pernas trocadas pela IA chegavam ao avatar
18. Ponto que voava por um quadro chegava ao avatar
19. Membro invisível ficava solto no lugar antigo da sala
20. Um lado do quadril perdido entortava o tronco
21. Ponto fora da imagem contava como medido
22. Rotação da cabeça usava 3 pontos e tremia
23. Orientação do pé falhava com a perna em certas posições
24. Orientação degenerada (membro esticado) virava rotação inválida
25. Pé podia entrar no chão
26. Triangulação dava o mesmo peso a ponto bom e ruim
27. Ponto visto por uma câmera só não respeitava a articulação de cima
28. Dedos medidos e estimados se misturavam e deformavam a mão
29. Queda de uma das câmeras derrubava a leitura
30. A troca para uma câmera só fazia o avatar pular
31. Distância com uma câmera só não tinha filtro próprio

### Mãos e botões
32. Mão sem dedos visíveis congelava em vez de seguir o antebraço
33. Andar com o corpo mexia o analógico
34. Um quadro ruim interrompia a caminhada
35. Analógico dava tranco ao sair da zona morta
36. Punho piscava com um dedo mal detectado
37. Apontar com o indicador contava como agarrar
38. Não dava para segurar e usar um objeto
39. Recorte da mão podia sair da imagem ou ficar gigante
40. Pausar, fechar ou cair podia deixar botão preso

### Calibração
41. Aceitava pose com pessoa em movimento
42. Aceitava pose com pés ou quadril invisíveis
43. Pés fora do quadro impediam qualquer uso
44. Era preciso recalibrar a pose toda vez que abria
45. Tabuleiro em movimento era aceito como vista
46. Vistas repetidas contavam como novas
47. Uma vista tremida estragava a calibração inteira
48. Calibração valia mesmo com as câmeras trocadas de ordem
49. Calibração valia mesmo com outra resolução
50. Sincronia aceitava resposta sem sentido com os braços parados
51. Recalibrar apagava a calibração anterior sem cópia

### Robustez
52. Câmera que caía encerrava o programa
53. Erro na thread da câmera morria calado
54. Erro na thread de envio morria calado
55. Mudança de resolução no meio estragava tudo em silêncio
56. Fechar podia deixar a câmera presa no Windows
57. Fechar a janela no X não encerrava
58. Queda de luz ao salvar podia corromper os arquivos
59. JSON quebrado gerava erro incompreensível
60. Valores absurdos na configuração eram aceitos (altura 175)
61. Dava para abrir duas vezes e os dois brigarem
62. Acento no caminho da pasta podia falhar no Windows
63. VMT aparecia OK mesmo depois de fechar o SteamVR
64. hmd_height diferente no VRto3D deslocava a cabeça em relação às mãos
65. Porta diferente no VRto3D parava a cabeça
66. Letra maiúscula não acionava os atalhos
67. Texto da tela ficava ilegível no OpenCV 5

## 33 melhorias

### Uso
1. Saída contínua a 90 Hz em thread própria
2. Previsão de movimento limitada, que compensa parte do atraso
3. Suavização ajustável com o programa aberto
4. Reconexão automática da câmera
5. Bipes na calibração, para quem está longe da tela
6. Contagem regressiva grande na tela
7. Tempo da contagem configurável
8. Mensagem diz qual parte do corpo faltou
9. Medição da altura real com duas câmeras, com aviso se não bater
10. Pose salva entre sessões
11. Atraso entre câmeras salvo
12. Tela mostra botões e analógico de cada mão
13. Tela mostra tempo da IA e fps por câmera
14. Cor diferente para ponto pouco confiável
15. Aviso de lentidão e de pés fora do quadro
16. Aviso de câmera sem imagem

### Recursos
17. Modo tronco, para jogar sentado
18. Trackers opcionais de joelhos, cotovelos e peito
19. Modelo de pose leve, para PC fraco
20. Botão A pela pinça do mínimo
21. Segurar e usar com a mesma mão

### Assistência
22. Diagnóstico da instalação (6-diagnostico.bat)
23. Diagnóstico automático se o VMT não responder no teste
24. Escolha de câmera e altura por perguntas
25. Medição do fps real e aviso de imagem escura
26. Segunda forma de abrir a câmera no Windows se a primeira falhar
27. Calibração captura e termina sozinha
28. Mapa das posições já cobertas pelo tabuleiro
29. Ângulo e distância entre câmeras informados para conferir
30. Aviso de erro alto na calibração
31. Cópia da calibração anterior (.bak)
32. erro.log com os dados para investigar falhas

### Testes
33. Autoteste ampliado de 10 para 19 verificações
