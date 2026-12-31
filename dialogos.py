"""Telas de Dispositivos, Gestos, Acessibilidade e o começo da calibração com duas câmeras."""
import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QInputDialog, QLabel, QSlider, QVBoxLayout,
                               QWidget)

import mocap
from entrada import INTERRUPTORES
from gestos import ACOES, NOMES, POSES
from idioma import T, dec
from saida import ip_local
from sensores import PARTES, nome_custom
from visual import APAGADO, BOTAO, DIR, ESQ, PALCO, TEXTO, botao, fonte, rotulo

PAIS = dict(quadril="Preso ao quadril", peito="Preso ao peito", cabeca="Preso à cabeça")


def combo(itens, atual, muda, nome=""):
    """Lista de escolha a partir de {valor: texto}; muda(valor) só quando a pessoa troca."""
    c = QComboBox()
    for v, t in itens.items():
        c.addItem(T(t), v)
    c.setCurrentIndex(max(0, c.findData(atual)))
    c.setAccessibleName(nome)
    c.setFocusPolicy(Qt.StrongFocus)
    c.wheelEvent = lambda e: e.ignore()  # rolar a lista não pode trocar a escolha
    c.activated.connect(lambda i: muda(c.itemData(i)))
    return c


def deslizante(lim, valor, texto, muda, nome):
    s, v, h = QSlider(Qt.Horizontal), rotulo(texto(valor)), QHBoxLayout()
    s.setRange(*lim)
    s.setValue(valor)
    s.setAccessibleName(nome)
    v.setFixedWidth(86)
    s.valueChanged.connect(lambda x: (v.setText(texto(x)), muda(x)))
    h.setSpacing(12)
    h.addWidget(s, 1)
    h.addWidget(v)
    return h


class Tela(QDialog):
    def __init__(self, dona, titulo, larg):
        super().__init__(dona)
        self.setWindowTitle(titulo)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.dona, self.cfg, self.v = dona, dona.cfg, QVBoxLayout(self)
        self.v.setSpacing(10)
        self.setMinimumWidth(larg)

    def muda(self, k, x):
        self.cfg[k] = x

    def fim(self, *extras):
        h = QHBoxLayout()
        for b in extras:
            h.addWidget(b)
        h.addStretch()
        h.addWidget(botao(T("Fechar"), self.close, "principal"))
        self.v.addLayout(h)

    def closeEvent(self, e):
        self.dona.salva()
        super().closeEvent(e)

    reject = QDialog.close  # Esc também salva


class LinhaSensor(QWidget):
    def __init__(self, tela, a):
        super().__init__()
        self.tela, self.a, self.cfg = tela, a, tela.cfg
        self.estado = rotulo(px=13, nome="apagado")
        self.nome = rotulo(a.nome, peso=QFont.DemiBold)
        self.parte, self.pai = QComboBox(), combo(PAIS, self.cfg["pai"].get(a.id, "quadril"), self._pai, T("Onde está preso"))
        self.parte.setAccessibleName(T("Parte do corpo de {nome}", nome=a.nome))
        self.parte.wheelEvent = lambda e: e.ignore()
        self.parte.activated.connect(self._escolhe)
        self.enche()
        textos, h = QVBoxLayout(), QHBoxLayout(self)
        textos.setSpacing(1)
        textos.addWidget(self.nome)
        textos.addWidget(self.estado)
        h.setContentsMargins(0, 4, 0, 4)
        h.addLayout(textos, 1)
        h.addWidget(self.pai)
        h.addWidget(self.parte)

    def enche(self):
        atual = self.cfg["sensores"].get(self.a.id, self.a.sugerida)
        self.parte.clear()
        for v, t in {"": T("Não usar"), **{k: x[0] for k, x in PARTES.items()}, "novo": T("Outra parte do avatar")}.items():
            if v == "novo" and atual.startswith("custom:"):
                self.parte.addItem(f"Avatar: {atual[7:]}", atual)
            self.parte.addItem(T(t), v)
        self.parte.setCurrentIndex(max(0, self.parte.findData(atual)))
        self.pai.setVisible(atual.startswith("custom:"))

    def _escolhe(self, i):
        v = self.parte.itemData(i)
        if v == "novo":
            txt, ok = QInputDialog.getText(self, T("Outra parte do avatar"), T("Nome da parte, igual ao parâmetro do avatar. Exemplo: Cauda"))
            try:
                v = "custom:" + nome_custom(txt.strip()) if ok else None
            except ValueError as e:
                self.tela.dona.avisa(T("Esse nome não serve"), str(e))
                v = None
        if v is not None:
            for x in self.tela.linhas.values():  # um aparelho por parte: escolher aqui libera o outro
                if x is not self and v and self.cfg["sensores"].get(x.a.id, x.a.sugerida) == v:
                    self.cfg["sensores"][x.a.id] = ""
                    x.enche()
            self.cfg["sensores"][self.a.id] = v
            self.a.solta()
        self.enche()

    def _pai(self, v):
        self.cfg["pai"][self.a.id] = v
        self.a.solta()

    def atualiza(self):
        a, parte = self.a, self.cfg["sensores"].get(self.a.id, self.a.sugerida)
        if mocap.relogio() - a.t > .5:
            t = T("Sem sinal")
        elif not parte:
            t = T("Mexendo") if a.mexe > .4 else T("Parado. Mexa um deles para saber qual é")
        elif parte in PARTES and PARTES[parte][1] and not a.casado:
            t = T("Descobrindo a posição. Dobre e estique esse membro na frente da câmera")
        else:
            t = T("Funcionando")
        if a.bateria is not None:
            t += T(", bateria em {b:.0%}", b=a.bateria)
        if t != self.estado.text():
            self.estado.setText(t)


class Dispositivos(Tela):
    def __init__(self, dona):
        super().__init__(dona, T("Dispositivos"), 640)
        self.vazio, self.linhas = rotulo(), {}
        self.lista = QVBoxLayout()
        self.lista.setSpacing(4)
        caixa, cel = QGroupBox(T("Sensores de movimento")), QGroupBox(T("Celular"))
        dentro, dentro_cel = QVBoxLayout(caixa), QVBoxLayout(cel)
        dentro.addWidget(self.vazio)
        dentro.addLayout(self.lista)
        self.v.addWidget(caixa)
        self.v.addWidget(cel)
        self.usa = QCheckBox(T("Aceitar celulares como sensor, headset ou joystick"))
        self.usa.setChecked(self.cfg["celular"] or self.cfg["headset"])
        self.usa.setEnabled(not self.cfg["headset"])
        self.usa.toggled.connect(self._celular)
        dentro_cel.addWidget(self.usa)
        self.qr, self.como, h, lado = QLabel(), rotulo(), QHBoxLayout(), QVBoxLayout()
        self.cabo = botao(T("Usar cabo USB (Android)"), self._cabo)
        self.qr.setAccessibleName(T("QR da página do celular"))
        h.setSpacing(18)
        h.addWidget(self.qr, 0, Qt.AlignTop)
        lado.addWidget(self.como)
        lado.addWidget(self.cabo, 0, Qt.AlignLeft)
        lado.addStretch()
        h.addLayout(lado, 1)
        dentro_cel.addLayout(h)
        self.v.addStretch()
        self.fim()
        self.url, self.passo = None, QTimer(self, interval=250)
        self.passo.timeout.connect(self.atualiza)
        self.passo.start()
        self.atualiza()

    def _celular(self, sim):
        self.muda("celular", sim)
        self.dona.salva()
        self.dona.voltar()

    def _cabo(self):
        self.setCursor(Qt.WaitCursor)
        falta = self.dona.sessao.cel.cabo()
        self.unsetCursor()
        if falta:
            self.dona.avisa(T("Ainda não deu pelo cabo"), falta)

    def atualiza(self):
        s = self.dona.sessao
        m = s if isinstance(s, mocap.Motor) and s.sensores else None
        ap = {a.id: a for a in m.sensores.lista()} if m else {}
        for k in [k for k, x in self.linhas.items() if ap.get(k) is not x.a]:
            self.linhas.pop(k).deleteLater()
        for k, a in ap.items():
            if k not in self.linhas:
                self.linhas[k] = LinhaSensor(self, a)
                self.lista.addWidget(self.linhas[k])
            self.linhas[k].atualiza()
        self.vazio.setVisible(not ap)
        if not m:
            self.vazio.setText(T("Abra a câmera primeiro. Os sensores aparecem aqui sozinhos."))
        elif not m.sensores.aberta["slime"]:
            self.vazio.setText(T("Outro programa está usando a porta dos trackers, quase sempre o SlimeVR Server. Nele, ligue a saída VMC para a porta 39539. Ou feche-o e reabra este programa: "
                               "os trackers passam a falar direto com ele."))
        else:
            self.vazio.setText(T("Nenhum ainda. Ligue o tracker SlimeVR na mesma rede deste PC ({ip}). No owoTrack, use esse endereço e a porta 6969.", ip=ip_local()))
        c = m and m.cel
        self.qr.setVisible(bool(c and c.url()))
        self.cabo.setVisible(self.qr.isVisible())
        self.como.setVisible(self.usa.isChecked())
        if c and c.url() != self.url:
            self.url = c.url()
            if self.url:
                q = np.pad(c.qr(), 2, constant_values=255).astype(np.uint8)
                img = QImage(q.tobytes(), q.shape[1], q.shape[0], q.shape[1], QImage.Format_Grayscale8)
                self.qr.setPixmap(QPixmap.fromImage(img).scaled(196, 196, Qt.KeepAspectRatio, Qt.FastTransformation))
        if self.como.isVisible():
            lig = [f"{x.nome}: {'headset' if x.papel == 'headset' else 'sensor'}" + (T(", resposta em {ms:.0f} ms", ms=x.ping) if x.ping else "") for x in list(c.ligacoes)] if c else []
            self.como.setText((c.aviso if c else "") or "\n".join(lig) or T("Aponte a câmera do celular para o QR, com ele no mesmo Wi-Fi. O navegador vai dizer que a página não é segura, "
                              "porque quem a criou foi este PC: toque em Avançado e em Continuar.\n\nSe não abrir, libere o programa no firewall para redes privadas."))


class Gestos(Tela):
    def __init__(self, dona):
        super().__init__(dona, T("Gestos"), 920)
        self.agora = rotulo(T("Faça uma pose para a câmera"), 18, peso=QFont.DemiBold)
        self.v.addWidget(self.agora)
        self.v.addWidget(rotulo(T("Escolha o que cada pose faz. Pose com ação própria deixa de clicar e agarrar enquanto dura.")
                                + (T(" Com headset, os botões são os do seu controle: aqui só valem pausar, recentrar e calibrar.") if self.cfg["destino"] != "steamvr" else ""), 13, "apagado"))
        g = QGridLayout()
        g.setHorizontalSpacing(14)
        g.setVerticalSpacing(8)
        acoes = {k: x[0] for k, x in ACOES.items()}
        maos, rosto = list(POSES), [k for k in NOMES if k not in POSES]
        meio = (len(NOMES) + 1) // 2
        for i, k in enumerate(maos + rosto):
            col = 3 * (i >= meio)
            r = rotulo(T(NOMES[k]))
            r.setMinimumWidth(168)
            g.addWidget(r, i % meio, col)
            c = combo(acoes, self.cfg["acoes"].get(k, "nada"), lambda v, k=k: self.cfg["acoes"].__setitem__(k, v), T(NOMES[k]))
            c.setMinimumWidth(236)
            g.addWidget(c, i % meio, col + 1)
        g.setColumnMinimumWidth(2, 14)
        self.v.addLayout(g)
        f = QFormLayout()
        f.setHorizontalSpacing(20)
        f.addRow(T("Segurar a pose por"), deslizante((1, 30), round(self.cfg["segurar_s"] * 10), lambda x: f"{dec(x / 10)} s",
                                                  lambda x: self.muda("segurar_s", x / 10), T("Tempo segurando a pose")))
        self.v.addLayout(f)
        self.v.addWidget(rotulo(T("O avatar também recebe a pose de cada mão nos parâmetros MocapGestoE e MocapGestoD, de 1 a 14, na ordem da lista. "
                                "Expressão usada como botão também aparece no rosto do avatar."), 13, "apagado"))
        self.fim(botao(T("Pinça, punho e controles"), dona.controles))
        self.passo = QTimer(self, interval=100)
        self.passo.timeout.connect(self.atualiza)
        self.passo.start()

    def atualiza(self):
        s = self.dona.sessao
        ps = s.acoes.poses if isinstance(s, mocap.Motor) else [None, None]
        t = ", ".join(T(m, pose=T(NOMES[p])) for p, m in zip(ps, (T("{pose} na esquerda"), T("{pose} na direita"))) if p)
        self.agora.setText(t or T("Faça uma pose para a câmera"))


class Acessibilidade(Tela):
    def __init__(self, dona):
        super().__init__(dona, T("Acessibilidade"), 940)
        c, lados = self.cfg, QHBoxLayout()

        def grupo(nome, onde):
            caixa = QGroupBox(nome)
            f = QFormLayout(caixa)
            f.setHorizontalSpacing(20)
            f.setVerticalSpacing(14)
            onde.addWidget(caixa)
            return f
        direita, f = QVBoxLayout(), grupo(T("Movimento"), lados)
        self.antes = {k: c[k] if k != "ausentes" else list(c[k]) for k in ("ausentes", "modo", "tremor", "tamanho")}
        maos = "e" if c["ausentes"] == ["braco_d"] else "d" if c["ausentes"] else "uma" if c["mao_unica"] else "duas"
        f.addRow(T("Mãos"), combo(dict(duas=T("Uso as duas"), d=T("Só a direita"), e=T("Só a esquerda"), uma=T("Uso as duas, mas os botões ficam todos na direita")), maos, self._maos, T("Mãos")))
        f.addRow(T("Posição"), combo(dict(completo=T("Em pé, corpo inteiro"), tronco=T("Sentado ou na cadeira de rodas")), c["modo"], lambda v: self.muda("modo", v), T("Posição")))
        f.addRow(T("Firmar mão que treme"), deslizante((0, 100), round(c["tremor"]), lambda x: f"{x}%" if x else T("Não"), lambda x: self.muda("tremor", x), T("Firmar mão que treme")))
        f.addRow(T("Alcance do braço"), deslizante((10, 40), round(c["alcance"] * 10), lambda x: T("Normal") if x == 10 else T("{x} vezes", x=dec(x / 10)),
                                                lambda x: self.muda("alcance", x / 10), T("Alcance do braço")))
        f.addRow(T("Aumentar o alcance"), combo({"": "Nos dois braços", "e": "Só no esquerdo", "d": "Só no direito"}, c["alcance_lado"], lambda v: self.muda("alcance_lado", v), T("Aumentar o alcance")))
        f.addRow(T("Segurar movimento brusco"), combo({0: "Não", 1.5: "Um pouco", .7: "Bastante"}, c["brusco"], lambda v: self.muda("brusco", v), T("Segurar movimento brusco")))
        f.addRow(T("Clicar parando a mão"), combo({0: T("Não"), **{s: T("Depois de {s} s", s=dec(s) if s % 1 else s) for s in (.6, 1, 1.5, 2.5)}}, c["clique_parado_s"],
                                               lambda v: self.muda("clique_parado_s", v), T("Clicar parando a mão")))
        f.addRow(T("Tempo para se posicionar"), deslizante((3, 20), round(c["contagem_s"]), lambda x: f"{x} s", lambda x: self.muda("contagem_s", x), T("Tempo para se posicionar")))
        lados.addLayout(direita)
        f = grupo(T("Interruptores adaptados"), direita)
        teclas = {"": "Nenhum", **{k: x[0] for k, x in INTERRUPTORES.items()}}
        acoes = {k: x[0] for k, x in ACOES.items() if k not in ("nada", "radial")}
        self.inter = (list(c["interruptores"].items()) + [("", "clique")] * 2)[:2]
        for i in (0, 1):  # muita gente joga com dois
            h, nome = QHBoxLayout(), T("Interruptor {i}", i=i + 1)
            h.addWidget(combo(teclas, self.inter[i][0], lambda v, i=i: self._inter(i, 0, v), nome), 2)
            h.addWidget(combo(acoes, self.inter[i][1], lambda v, i=i: self._inter(i, 1, v), T("Ação do interruptor {i}", i=i + 1)), 5)
            f.addRow(nome, h)
        f.addRow(rotulo(T("Escolha a tecla que o seu acionador manda. Vale com o jogo na frente, no Windows."), 13, "apagado"))
        f = grupo(T("Conforto"), direita)
        f.addRow(T("Lembrar de descansar"), combo({0: "Não", 30: "A cada 30 minutos", 60: "A cada hora"}, c["descanso_min"], lambda v: self.muda("descanso_min", v), T("Lembrar de descansar")))
        f.addRow(T("Tamanho das letras"), combo({100: "Normal", 125: "Grande", 150: "Muito grande"}, c["tamanho"], lambda v: self.muda("tamanho", v), T("Tamanho das letras")))
        luz = QCheckBox(T("Piscar a tela junto com cada som"))
        luz.setChecked(c["luz"])
        luz.toggled.connect(lambda x: self.muda("luz", x))
        f.addRow(T("Para quem não ouve"), luz)
        direita.addStretch()
        self.v.addLayout(lados)
        self.v.addWidget(rotulo(T("Sem usar as mãos: em Gestos, a boca, as sobrancelhas e o sorriso também clicam, abrem o menu e pausam."), 13, "apagado"))
        self.fim(botao(T("Abrir Gestos"), dona.gestos))

    def _inter(self, i, qual, v):
        x = list(self.inter[i])
        x[qual] = v
        self.inter[i] = tuple(x)
        self.muda("interruptores", {k: a for k, a in self.inter if k})

    def _maos(self, v):
        self.cfg.update(ausentes=dict(d=["braco_e"], e=["braco_d"]).get(v, []), mao_unica=v != "duas")

    def closeEvent(self, e):
        super().closeEvent(e)
        if self.cfg["tamanho"] != self.antes["tamanho"]:
            self.dona.reabre()
        elif any(self.cfg[k] != v for k, v in self.antes.items()):
            self.antes = {k: self.cfg[k] for k in self.antes}
            self.dona.voltar()


class Planta(QWidget):
    """A sala vista de cima: você, a câmera da frente e a segunda a 60 graus, à direita."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(270)
        self.setAccessibleName(T("Desenho da sala: uma câmera na sua frente e outra a 60 graus para a direita, as duas a cerca de dois metros e meio"))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(PALCO))
        eu, raio = QPointF(self.width() * .4, self.height() - 56), 178.
        lugar = lambda g, r=raio: eu + QPointF(np.sin(np.radians(g)) * r, -np.cos(np.radians(g)) * r)
        for g, cor, nome in ((0, ESQ, T("Câmera 1, na frente")), (60, DIR, T("Câmera 2"))):
            c = lugar(g)
            p.setPen(QPen(QColor(cor), 2, Qt.DashLine))
            p.drawLine(c, eu)
            p.save()
            p.translate(c)
            p.rotate(g)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(cor))
            p.drawRoundedRect(QRectF(-15, -20, 30, 18), 3, 3)
            p.drawRect(QRectF(-6, -3, 12, 6))
            p.restore()
            p.setPen(QColor(TEXTO))
            p.setFont(fonte(13))
            p.drawText(QRectF(c.x() + 24, c.y() - 22, 190, 22), Qt.AlignLeft | Qt.AlignVCenter, nome)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(APAGADO), 2))
        p.drawArc(QRectF(eu.x() - 62, eu.y() - 62, 124, 124), 30 * 16, 60 * 16)
        p.setPen(QColor(TEXTO))
        p.setFont(fonte(16, QFont.DemiBold))
        p.drawText(QRectF(lugar(30, 84).x() - 24, lugar(30, 84).y() - 14, 60, 28), Qt.AlignCenter, "60°")
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(BOTAO))
        p.drawEllipse(eu, 34, 15)
        p.setBrush(QColor(TEXTO))
        p.drawEllipse(eu, 13, 13)
        p.setPen(QColor(TEXTO))
        p.setFont(fonte(13))
        p.drawText(QRectF(eu.x() - 60, eu.y() + 20, 120, 24), Qt.AlignCenter, T("Você"))


class DuasCameras(Tela):
    def __init__(self, dona):
        super().__init__(dona, T("Calibrar as duas câmeras"), 600)
        self.v.addWidget(Planta())
        self.v.addWidget(rotulo(T("Deixe as duas na altura do peito, a uns 2,5 m de você, com o corpo inteiro aparecendo nas duas. Fixe bem: se uma se mexer, é preciso calibrar de novo.")))
        self.v.addWidget(rotulo(T("Depois é só andar devagar por 20 segundos. O programa descobre a posição das câmeras olhando você, com a altura informada em Configurações "
                                  "({cm:.0f} cm). Fique sozinho na imagem.", cm=self.cfg["altura"] * 100)))
        h = QHBoxLayout()
        h.addWidget(botao(T("Usar tabuleiro impresso"), lambda: self._vai(mocap.CalibraCameras)))
        h.addStretch()
        h.addWidget(botao(T("Começar"), lambda: self._vai(mocap.CalibraPessoa), "principal"))
        self.v.addLayout(h)

    def _vai(self, sessao):
        self.dona.troca(lambda: sessao(self.dona.cfg))
        self.close()
