"""Telas de Dispositivos, Gestos, Acessibilidade e o começo da calibração com duas câmeras."""
import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QInputDialog, QLabel, QSlider, QVBoxLayout,
                               QWidget)

import mocap
from gestos import ACOES, NOMES, POSES
from saida import ip_local
from sensores import PARTES, nome_custom
from visual import APAGADO, BOTAO, DIR, ESQ, PALCO, TEXTO, botao, fonte, rotulo

PAIS = dict(quadril="Preso ao quadril", peito="Preso ao peito", cabeca="Preso à cabeça")


def combo(itens, atual, muda, nome=""):
    """Lista de escolha a partir de {valor: texto}; muda(valor) só quando a pessoa troca."""
    c = QComboBox()
    for v, t in itens.items():
        c.addItem(t, v)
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
        h.addWidget(botao("Fechar", self.close, "principal"))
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
        self.parte, self.pai = QComboBox(), combo(PAIS, self.cfg["pai"].get(a.id, "quadril"), self._pai, "Onde está preso")
        self.parte.setAccessibleName(f"Parte do corpo de {a.nome}")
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
        for v, t in {"": "Não usar", **{k: x[0] for k, x in PARTES.items()}, "novo": "Outra parte do avatar"}.items():
            if v == "novo" and atual.startswith("custom:"):
                self.parte.addItem(f"Avatar: {atual[7:]}", atual)
            self.parte.addItem(t, v)
        self.parte.setCurrentIndex(max(0, self.parte.findData(atual)))
        self.pai.setVisible(atual.startswith("custom:"))

    def _escolhe(self, i):
        v = self.parte.itemData(i)
        if v == "novo":
            txt, ok = QInputDialog.getText(self, "Outra parte do avatar", "Nome da parte, igual ao parâmetro do avatar. Exemplo: Cauda")
            try:
                v = "custom:" + nome_custom(txt.strip()) if ok else None
            except ValueError as e:
                self.tela.dona.avisa("Esse nome não serve", str(e))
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
            t = "Sem sinal"
        elif not parte:
            t = "Mexendo" if a.mexe > .4 else "Parado. Mexa um deles para saber qual é"
        elif parte in PARTES and PARTES[parte][1] and not a.casado:
            t = "Descobrindo a posição. Dobre e estique esse membro na frente da câmera"
        else:
            t = "Funcionando"
        if a.bateria is not None:
            t += f", bateria em {a.bateria:.0%}"
        if t != self.estado.text():
            self.estado.setText(t)


class Dispositivos(Tela):
    def __init__(self, dona):
        super().__init__(dona, "Dispositivos", 640)
        self.vazio, self.linhas = rotulo(), {}
        self.lista = QVBoxLayout()
        self.lista.setSpacing(4)
        caixa, cel = QGroupBox("Sensores de movimento"), QGroupBox("Celular")
        dentro, dentro_cel = QVBoxLayout(caixa), QVBoxLayout(cel)
        dentro.addWidget(self.vazio)
        dentro.addLayout(self.lista)
        self.v.addWidget(caixa)
        self.v.addWidget(cel)
        self.usa = QCheckBox("Aceitar celulares como sensor, headset ou joystick")
        self.usa.setChecked(self.cfg["celular"] or self.cfg["headset"])
        self.usa.setEnabled(not self.cfg["headset"])
        self.usa.toggled.connect(self._celular)
        dentro_cel.addWidget(self.usa)
        self.qr, self.como, h, lado = QLabel(), rotulo(), QHBoxLayout(), QVBoxLayout()
        self.cabo = botao("Usar cabo USB (Android)", self._cabo)
        self.qr.setAccessibleName("QR da página do celular")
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
            self.dona.avisa("Ainda não deu pelo cabo", falta)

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
            self.vazio.setText("Abra a câmera primeiro. Os sensores aparecem aqui sozinhos.")
        elif not m.sensores.aberta["slime"]:
            self.vazio.setText("Outro programa está usando a porta dos trackers, quase sempre o SlimeVR Server. Nele, ligue a saída VMC para a porta 39539. Ou feche-o e reabra este programa: "
                               "os trackers passam a falar direto com ele.")
        else:
            self.vazio.setText(f"Nenhum ainda. Ligue o tracker SlimeVR na mesma rede deste PC ({ip_local()}). No owoTrack, use esse endereço e a porta 6969.")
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
            lig = [f"{x.nome}: {'headset' if x.papel == 'headset' else 'sensor'}" + (f", resposta em {x.ping:.0f} ms" if x.ping else "") for x in list(c.ligacoes)] if c else []
            self.como.setText((c.aviso if c else "") or "\n".join(lig) or "Aponte a câmera do celular para o QR, com ele no mesmo Wi-Fi. O navegador vai dizer que a página não é segura, "
                              "porque quem a criou foi este PC: toque em Avançado e em Continuar.\n\nSe não abrir, libere o programa no firewall para redes privadas.")


class Gestos(Tela):
    def __init__(self, dona):
        super().__init__(dona, "Gestos", 920)
        self.agora = rotulo("Faça uma pose para a câmera", 18, peso=QFont.DemiBold)
        self.v.addWidget(self.agora)
        self.v.addWidget(rotulo("Escolha o que cada pose faz. Pose com ação própria deixa de clicar e agarrar enquanto dura."
                                + (" Com headset, os botões são os do seu controle: aqui só valem pausar, recentrar e calibrar." if self.cfg["destino"] != "steamvr" else ""), 13, "apagado"))
        g = QGridLayout()
        g.setHorizontalSpacing(14)
        g.setVerticalSpacing(8)
        acoes = {k: x[0] for k, x in ACOES.items()}
        maos, rosto = list(POSES), [k for k in NOMES if k not in POSES]
        meio = (len(NOMES) + 1) // 2
        for i, k in enumerate(maos + rosto):
            col = 3 * (i >= meio)
            r = rotulo(NOMES[k])
            r.setMinimumWidth(168)
            g.addWidget(r, i % meio, col)
            c = combo(acoes, self.cfg["acoes"].get(k, "nada"), lambda v, k=k: self.cfg["acoes"].__setitem__(k, v), NOMES[k])
            c.setMinimumWidth(236)
            g.addWidget(c, i % meio, col + 1)
        g.setColumnMinimumWidth(2, 14)
        self.v.addLayout(g)
        f = QFormLayout()
        f.setHorizontalSpacing(20)
        f.addRow("Segurar a pose por", deslizante((1, 30), round(self.cfg["segurar_s"] * 10), lambda x: f"{x / 10:.1f} s".replace(".", ","),
                                                  lambda x: self.muda("segurar_s", x / 10), "Tempo segurando a pose"))
        self.v.addLayout(f)
        self.v.addWidget(rotulo("O avatar também recebe a pose de cada mão nos parâmetros MocapGestoE e MocapGestoD, de 1 a 14, na ordem da lista. "
                                "Expressão usada como botão também aparece no rosto do avatar.", 13, "apagado"))
        self.fim(botao("Pinça, punho e controles", dona.controles))
        self.passo = QTimer(self, interval=100)
        self.passo.timeout.connect(self.atualiza)
        self.passo.start()

    def atualiza(self):
        s = self.dona.sessao
        ps = s.acoes.poses if isinstance(s, mocap.Motor) else [None, None]
        t = ", ".join(f"{NOMES[p]} na {m}" for p, m in zip(ps, ("esquerda", "direita")) if p)
        self.agora.setText(t or "Faça uma pose para a câmera")


class Acessibilidade(Tela):
    def __init__(self, dona):
        super().__init__(dona, "Acessibilidade", 580)
        c, f = self.cfg, QFormLayout()
        self.antes = {k: c[k] if k != "ausentes" else list(c[k]) for k in ("ausentes", "modo", "tremor")}
        f.setHorizontalSpacing(20)
        f.setVerticalSpacing(14)
        maos = "e" if c["ausentes"] == ["braco_d"] else "d" if c["ausentes"] else "uma" if c["mao_unica"] else "duas"
        f.addRow("Mãos", combo(dict(duas="Uso as duas", d="Só a direita", e="Só a esquerda", uma="Uso as duas, mas os botões ficam todos na direita"), maos, self._maos, "Mãos"))
        f.addRow("Posição", combo(dict(completo="Em pé, corpo inteiro", tronco="Sentado ou na cadeira de rodas"), c["modo"], lambda v: self.muda("modo", v), "Posição"))
        f.addRow("Firmar mão que treme", deslizante((0, 100), round(c["tremor"]), lambda x: f"{x}%" if x else "Não", lambda x: self.muda("tremor", x), "Firmar mão que treme"))
        f.addRow("Alcance do braço", deslizante((10, 40), round(c["alcance"] * 10), lambda x: "Normal" if x == 10 else f"{x / 10:.1f} vezes".replace(".", ","),
                                                lambda x: self.muda("alcance", x / 10), "Alcance do braço"))
        f.addRow("Clicar parando a mão", combo({0: "Não", .6: "Depois de 0,6 s", 1: "Depois de 1 s", 1.5: "Depois de 1,5 s", 2.5: "Depois de 2,5 s"}, c["clique_parado_s"],
                                               lambda v: self.muda("clique_parado_s", v), "Clicar parando a mão"))
        f.addRow("Tempo para se posicionar", deslizante((3, 20), round(c["contagem_s"]), lambda x: f"{x} s", lambda x: self.muda("contagem_s", x), "Tempo para se posicionar"))
        self.v.addLayout(f)
        self.v.addWidget(rotulo("Sem usar as mãos: em Gestos, a boca, as sobrancelhas e o sorriso também clicam, abrem o menu e pausam.", 13, "apagado"))
        self.fim(botao("Abrir Gestos", dona.gestos))

    def _maos(self, v):
        self.cfg.update(ausentes=dict(d=["braco_e"], e=["braco_d"]).get(v, []), mao_unica=v != "duas")

    def closeEvent(self, e):
        super().closeEvent(e)
        if any(self.cfg[k] != v for k, v in self.antes.items()):
            self.antes = {k: self.cfg[k] for k in self.antes}
            self.dona.voltar()


class Planta(QWidget):
    """A sala vista de cima: você, a câmera da frente e a segunda a 60 graus, à direita."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(270)
        self.setAccessibleName("Desenho da sala: uma câmera na sua frente e outra a 60 graus para a direita, as duas a cerca de dois metros e meio")

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(PALCO))
        eu, raio = QPointF(self.width() * .4, self.height() - 56), 178.
        lugar = lambda g, r=raio: eu + QPointF(np.sin(np.radians(g)) * r, -np.cos(np.radians(g)) * r)
        for g, cor, nome in ((0, ESQ, "Câmera 1, na frente"), (60, DIR, "Câmera 2")):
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
        p.drawText(QRectF(eu.x() - 60, eu.y() + 20, 120, 24), Qt.AlignCenter, "Você")


class DuasCameras(Tela):
    def __init__(self, dona):
        super().__init__(dona, "Calibrar as duas câmeras", 600)
        self.v.addWidget(Planta())
        self.v.addWidget(rotulo("Deixe as duas na altura do peito, a uns 2,5 m de você, com o corpo inteiro aparecendo nas duas. Fixe bem: se uma se mexer, é preciso calibrar de novo."))
        self.v.addWidget(rotulo("Depois é só andar devagar por 20 segundos. O programa descobre a posição das câmeras olhando você, com a altura informada em Configurações "
                                f"({self.cfg['altura'] * 100:.0f} cm). Fique sozinho na imagem."))
        h = QHBoxLayout()
        h.addWidget(botao("Usar tabuleiro impresso", lambda: self._vai(mocap.CalibraCameras)))
        h.addStretch()
        h.addWidget(botao("Começar", lambda: self._vai(mocap.CalibraPessoa), "principal"))
        self.v.addLayout(h)

    def _vai(self, sessao):
        self.dona.troca(lambda: sessao(self.dona.cfg))
        self.close()
