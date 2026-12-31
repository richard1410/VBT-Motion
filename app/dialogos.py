"""Telas de Dispositivos, Gestos, Virar e andar, Acessibilidade e o começo da calibração com duas câmeras."""
import cv2
import numpy as np
from PySide6.QtCore import QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QAbstractButton, QButtonGroup, QCheckBox, QComboBox, QDialog, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QScrollArea, QVBoxLayout,
                               QWidget)

import mocap
from cena import CorpoSensores, Exemplo, SalaCameras, SalaVirar
from conforto import ANDAR, VIRAR
from entrada import INTERRUPTORES
from gestos import ACOES, NOMES, POSES
from idioma import T, dec
from saida import ip_local
from sensores import PARTES, nome_custom
from visual import ACESO, APAGADO, CAMPO, DIR, ESQ, PALCO, TEXTO, Barra, Opcoes, botao, cabe, campo, figura, fonte, rotulo, secao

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


class Tela(QDialog):
    """Desenho à esquerda, ajustes à direita e os botões embaixo. Tudo vale na hora e é salvo ao fechar."""

    def __init__(self, dona, titulo, cena=None, larg=360):
        super().__init__(dona)
        self.setWindowTitle(titulo)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.dona, self.cfg, tudo, meio = dona, dona.cfg, QVBoxLayout(self), QHBoxLayout()
        self.pe, self.v, coluna = QHBoxLayout(), QVBoxLayout(), QWidget()
        tudo.setContentsMargins(16, 16, 16, 14)
        tudo.setSpacing(14)
        meio.setSpacing(20)
        self.cena = cena
        if cena:
            meio.addWidget(cena, 1)
        coluna.setLayout(self.v)
        self.v.setContentsMargins(0, 0, 0, 0)
        self.v.setSpacing(11)
        if cena:
            coluna.setFixedWidth(larg)
        meio.addWidget(coluna, 0 if cena else 1)
        tudo.addLayout(meio, 1)
        tudo.addLayout(self.pe)

    def muda(self, k, x):
        self.cfg[k] = x

    def fim(self, *extras):
        for b in extras:
            self.pe.addWidget(b)
        self.pe.addStretch()
        self.pe.addWidget(botao(T("Fechar"), self.close, "principal"))

    def showEvent(self, e):
        super().showEvent(e)
        if not e.spontaneous():
            cabe(self)

    def closeEvent(self, e):
        self.dona.salva()
        super().closeEvent(e)

    reject = QDialog.close  # Esc também salva


class LinhaSensor(QWidget):
    def __init__(self, tela, a):
        super().__init__()
        self.tela, self.a, self.cfg = tela, a, tela.cfg
        self.estado = rotulo(px=13, nome="apagado")
        self.nome = rotulo(a.nome, 15, peso=QFont.DemiBold)
        self.parte, self.pai = QComboBox(), combo(PAIS, self.cfg["pai"].get(a.id, "quadril"), self._pai, T("Onde está preso"))
        self.parte.setAccessibleName(T("Parte do corpo de {nome}", nome=a.nome))
        self.parte.wheelEvent = lambda e: e.ignore()
        self.parte.activated.connect(self._escolhe)
        self.enche()
        v, h = QVBoxLayout(self), QHBoxLayout()
        v.setContentsMargins(0, 6, 0, 8)
        v.setSpacing(4)
        v.addWidget(self.nome)
        v.addWidget(self.estado)
        h.addWidget(self.parte, 1)
        h.addWidget(self.pai, 1)
        v.addLayout(h)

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


BAIXA = "https://github.com/richard1410/VBT-Motion/releases/latest/download/VBT-Motion.apk"
PAPEL = dict(sensor="sensor", headset="headset", camera="câmera")


def desenha_qr(txt, lado):
    """QR nítido: cada quadradinho ocupa um número inteiro de pixels."""
    q = np.pad(cv2.QRCodeEncoder.create().encode(txt), 2, constant_values=255).astype(np.uint8)
    k = max(1, lado // len(q))
    img = QImage(q.tobytes(), len(q), len(q), len(q), QImage.Format_Grayscale8)
    return QPixmap.fromImage(img).scaled(k * len(q), k * len(q), Qt.KeepAspectRatio, Qt.FastTransformation)


class CelularCamera(Tela):
    """Dois QR: um instala o aplicativo, o outro liga o celular. Quando a imagem chega, ela já aparece na escolha de câmera."""

    def __init__(self, dona):
        super().__init__(dona, T("Usar o celular como câmera"))
        self.cfg["celular"] = True
        self.dona.salva()
        self.url, self.cel = None, mocap.servidor_celular(self.cfg)
        lados, self.qr = QHBoxLayout(), QLabel()
        lados.setSpacing(28)
        self.app = QLabel()
        self.app.setPixmap(desenha_qr(BAIXA, 210))
        self.app.setAccessibleName(T("QR para baixar o aplicativo: {link}", link=BAIXA))
        self.qr.setAccessibleName(T("QR que liga o celular a este PC"))
        for q, a, b in ((self.app, T("1. Instale o aplicativo"), T("Aponte a câmera do celular para este QR. É para Android 7 ou mais novo. Se ele perguntar, permita instalar pelo navegador.")),
                        (self.qr, T("2. Leia este com o aplicativo"), T("Abra o VBT-Motion no celular, toque em Ler o QR do PC e escolha Câmera. O celular precisa estar no mesmo Wi-Fi."))):
            c = QVBoxLayout()
            c.setSpacing(8)
            c.addWidget(rotulo(a, 16, peso=QFont.DemiBold))
            c.addWidget(q)
            c.addWidget(rotulo(b, 13))
            c.addStretch()
            lados.addLayout(c, 1)
        self.v.addLayout(lados)
        self.estado = rotulo(px=15)
        self.v.addWidget(self.estado)
        self.v.addStretch()
        self.cabo = botao(T("Usar cabo USB"), self._cabo)
        self.cabo.setToolTip(T("Mais estável que o Wi-Fi, e carrega o celular enquanto você joga."))
        self.fim(self.cabo)
        self.resize(620, 460)
        self.passo = QTimer(self, interval=250)
        self.passo.timeout.connect(self.atualiza)
        self.passo.start()
        self.atualiza()

    def _cabo(self):
        cabo(self, self.cel)

    def atualiza(self):
        self.cel = mocap.CEL or self.cel
        if self.cel.url() != self.url:
            self.url = self.cel.url()
            if self.url:
                self.qr.setPixmap(desenha_qr(self.url, 210))
        x = next(iter(self.cel.cameras()), None)
        self.estado.setText(self.cel.aviso or (T("{nome} mandando imagem de {w} x {h}. Pode fechar esta tela.", nome=x.nome, w=x.quadro.width, h=x.quadro.height) if x
                                               else T("Esperando o celular. Se ele não conectar, libere o programa no firewall para redes privadas, ou use o cabo.")))


def cabo(tela, cel):
    tela.setCursor(Qt.WaitCursor)
    falta = cel.cabo()
    tela.unsetCursor()
    if falta:
        tela.dona.avisa(T("Ainda não deu pelo cabo"), falta)


class Dispositivos(Tela):
    def __init__(self, dona):
        super().__init__(dona, T("Dispositivos"), CorpoSensores(dona), 400)
        self.vazio, self.linhas = rotulo(), {}
        self.lista = QVBoxLayout()
        self.lista.setSpacing(2)
        secao(self.v, T("Sensores de movimento"))
        self.v.addWidget(self.vazio)
        dentro, rola = QWidget(), QScrollArea()  # quem tem dez trackers rola a lista
        dentro.setLayout(self.lista)
        self.lista.setContentsMargins(0, 0, 8, 0)
        self.lista.setAlignment(Qt.AlignTop)
        rola.setWidget(dentro)
        rola.setWidgetResizable(True)
        rola.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        rola.viewport().setAutoFillBackground(False)
        dentro.setAutoFillBackground(False)
        self.rola = rola
        self.v.addWidget(rola, 1)
        secao(self.v, T("Celular"))
        self.usa = QCheckBox(T("Aceitar celulares como câmera, sensor ou headset"))
        self.usa.setChecked(self.cfg["celular"] or self.cfg["headset"])
        self.usa.setEnabled(not self.cfg["headset"])
        self.usa.toggled.connect(self._celular)
        self.v.addWidget(self.usa)
        self.qr, self.como, h, lado = QLabel(), rotulo(px=13), QHBoxLayout(), QVBoxLayout()
        self.cabo = botao(T("Usar cabo USB (Android)"), self._cabo)
        self.qr.setAccessibleName(T("QR da página do celular"))
        h.setSpacing(14)
        h.addWidget(self.qr, 0, Qt.AlignTop)
        lado.addWidget(self.como)
        lado.addWidget(self.cabo, 0, Qt.AlignLeft)
        lado.addStretch()
        h.addLayout(lado, 1)
        self.v.addLayout(h)
        self.v.addStretch()
        self.fim()
        self.resize(960, 640)
        self.url, self.passo = None, QTimer(self, interval=250)
        self.passo.timeout.connect(self.atualiza)
        self.passo.start()
        self.atualiza()

    def _celular(self, sim):
        self.muda("celular", sim)
        if not sim and mocap.CEL:
            mocap.CEL.esquece()
        self.dona.salva()
        self.dona.voltar()

    def _cabo(self):
        cabo(self, self.dona.sessao.cel)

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
        self.rola.setVisible(bool(ap))
        partes = {k: self.cfg["sensores"].get(k, a.sugerida) for k, a in ap.items()}
        self.cena.usados = {(self.cfg["pai"].get(k, "quadril") if partes[k].startswith("custom:") else partes[k]): (a.nome, mocap.relogio() - a.t < .5, a.mexe > .4) for k, a in ap.items() if partes[k]}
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
                self.qr.setPixmap(desenha_qr(self.url, 190))
        if self.como.isVisible():
            lig = [f"{x.nome}: {T(PAPEL[x.papel])}" + (T(", resposta em {ms:.0f} ms", ms=x.ping) if x.ping else "") for x in list(c.ligacoes)] if c else []
            self.como.setText((c.aviso if c else "") or "\n".join(lig) or T("Com o aplicativo, toque em Ler o QR do PC. O celular precisa estar no mesmo Wi-Fi.\n\n"
                              "Sem ele, aponte a câmera do celular para o QR. O navegador vai dizer que a página não é segura, porque quem a criou foi este PC: "
                              "toque em Avançado e em Continuar.\n\nSe não abrir, libere o programa no firewall para redes privadas."))


class Pose(QAbstractButton):
    """Um quadradinho da lista de poses: a figura, o nome e, se houver, o que ela faz."""

    def __init__(self, tela, k):
        super().__init__()
        self.tela, self.k, self.vendo = tela, k, None
        self.setCheckable(True)
        self.setFixedSize(116, 128)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.diz()

    def acao(self):
        return self.tela.cfg["acoes"].get(self.k, "nada")

    def diz(self):
        self.setAccessibleName(f"{T(NOMES[self.k])}: {T(ACOES[self.acao()][0])}")
        self.update()

    def sizeHint(self):
        return QSize(116, 128)

    def paintEvent(self, _):
        p, r, c = QPainter(self), QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5), QPainterPath()
        p.setRenderHint(QPainter.Antialiasing)
        c.addRoundedRect(r, 5, 5)
        cheio, sim = self.acao() != "nada", self.isChecked()
        p.fillPath(c, QColor(ACESO if sim else "#4A4A4A" if self.underMouse() else PALCO if cheio else CAMPO))
        if self.vendo:  # é esta que a câmera está vendo agora: azul na mão esquerda, laranja na direita, metade de cada nas duas
            for i, cor in enumerate(self.vendo):
                p.setClipRect(QRectF(i * self.width() / len(self.vendo), 0, self.width() / len(self.vendo), self.height()))
                p.setPen(QPen(QColor(cor), 3))
                p.drawPath(c)
            p.setClipping(False)
        elif self.hasFocus():
            p.setPen(QPen(QColor("#1B1B1B" if sim else "#FFFFFF"), 1.5))
            p.drawPath(c)
        m = figura(self.k, 74)
        p.drawPixmap(int((self.width() - 74) / 2), 8, m)
        cor, alt = QColor("#1B1B1B" if sim else TEXTO), 18 if cheio else 36
        p.setPen(cor)
        p.setFont(fonte(13))
        nome = T(NOMES[self.k])
        p.drawText(QRectF(4, 85, self.width() - 8, alt), Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap, p.fontMetrics().elidedText(nome, Qt.ElideRight, self.width() - 10) if cheio else nome)
        if cheio:
            p.setFont(fonte(12, QFont.Bold))
            p.drawText(QRectF(4, 103, self.width() - 8, 18), Qt.AlignCenter, p.fontMetrics().elidedText(T(ACOES[self.acao()][0]).split(":")[0], Qt.ElideRight, self.width() - 10))


class Vestindo(QWidget):
    """Enquanto as figuras das poses carregam, o personagem veste a fantasia de gente. Uma vez por uso; clique ou tecla pula."""
    CENAS = .9, 1.1, .9, 1.  # segundos de cada uma
    visto = False

    def __init__(self, tela):
        super().__init__(tela)
        self.tela, self.k, self.t0, self.falta = tela, 0, mocap.relogio(), [(k, px) for k in NOMES for px in (74, 190)]
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName(T("Preparando cena"))
        self.figs = [figura(f"veste_{i}", 400) for i in range(1, 5)]
        self.passo = QTimer(self, interval=16)
        self.passo.timeout.connect(self._anda)
        self.passo.start()
        self.resize(tela.size())
        self.show()
        self.raise_()
        self.setFocus()

    def _anda(self):
        if self.size() != self.tela.size():
            self.resize(self.tela.size())
        if self.falta:
            figura(*self.falta.pop())
        if mocap.relogio() - self.t0 > self.CENAS[self.k]:
            self.k, self.t0 = self.k + 1, mocap.relogio()
            if self.k == len(self.CENAS):
                return self.sai()
            self.update()

    def sai(self):
        Vestindo.visto, self.tela.vestindo = True, None
        self.passo.stop()
        self.hide()
        self.deleteLater()
        self.tela.poses[self.tela.k].setFocus()

    def mousePressEvent(self, _):
        self.sai()

    def keyPressEvent(self, _):
        self.sai()

    def paintEvent(self, _):
        p, k = QPainter(self), min(self.k, 3)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.fillRect(self.rect(), QColor(PALCO))
        m, meio = self.figs[k], self.width() / 2
        lado = min(400, self.height() - 110)
        p.drawPixmap(QRectF(meio - lado / 2, 20, lado, lado), m, QRectF(m.rect()))
        p.setPen(QColor(TEXTO))
        p.setFont(fonte(20, QFont.Bold))
        p.drawText(QRectF(0, self.height() - 80, self.width(), 30), Qt.AlignCenter, T("Preparando cena"))
        p.setPen(Qt.NoPen)  # as quatro cenas, em pontinhos
        for i in range(4):
            p.setBrush(QColor("#FFFFFF" if i <= k else "#5A5A5A"))
            p.drawEllipse(QRectF(meio - 33 + i * 18, self.height() - 38, 8, 8))


class Gestos(Tela):
    def __init__(self, dona):
        super().__init__(dona, T("Gestos"))
        self.cfg_antes, self.poses, self.grupo = None, {}, QButtonGroup(self)
        self.v.setSpacing(6)
        tudo, esq, dir_ = QHBoxLayout(), QVBoxLayout(), QVBoxLayout()
        tudo.setSpacing(24)
        esq.setSpacing(8)
        for titulo, quais in ((T("Com a mão"), list(POSES)), (T("Com o rosto"), [k for k in NOMES if k not in POSES])):
            secao(esq, titulo)
            g = QGridLayout()
            g.setSpacing(6)
            for i, k in enumerate(quais):
                b = self.poses[k] = Pose(self, k)
                self.grupo.addButton(b)
                b.clicked.connect(lambda _, k=k: self.escolhe(k))
                g.addWidget(b, i // 7, i % 7)
            g.setColumnStretch(7, 1)
            esq.addLayout(g)
        esq.addStretch()
        tudo.addLayout(esq)
        lado = QWidget()
        lado.setFixedWidth(300)
        lado.setLayout(dir_)
        dir_.setContentsMargins(0, 0, 0, 0)
        dir_.setSpacing(8)
        self.grande, self.nome = QLabel(), rotulo(px=22, peso=QFont.Bold)
        self.grande.setAlignment(Qt.AlignCenter)
        self.nome.setAlignment(Qt.AlignCenter)
        dir_.addWidget(self.grande)
        dir_.addWidget(self.nome)
        self.agora = rotulo(px=14, nome="apagado")
        self.agora.setAlignment(Qt.AlignCenter)
        dir_.addWidget(self.agora)
        dir_.addSpacing(8)
        self.faz = combo({k: x[0] for k, x in ACOES.items()}, "nada", self._muda, T("O que esta pose faz"))
        campo(dir_, T("O que esta pose faz"), self.faz)
        dir_.addWidget(rotulo(T("Enquanto você faz uma pose com ação, a mão não clica nem agarra.")
                              + (T(" Com headset, os botões são os do seu controle: aqui só valem pausar, recentrar e calibrar.") if self.cfg["destino"] in ("headset_pc", "quest") else ""), 13, "apagado"))
        dir_.addSpacing(8)
        dir_.addWidget(Barra(T("Segurar a pose por"), (1, 30), round(self.cfg["segurar_s"] * 10), lambda x: f"{dec(x / 10)} s", lambda x: self.muda("segurar_s", x / 10)))
        dir_.addStretch()
        dir_.addWidget(rotulo(T("O avatar também recebe a pose de cada mão nos parâmetros MocapGestoE e MocapGestoD, de 1 a 14, na ordem da lista. "
                                "Expressão usada como botão também aparece no rosto do avatar."), 12, "apagado"))
        tudo.addWidget(lado)
        self.v.addLayout(tudo)
        self.fim(botao(T("Pinça, punho e controles"), dona.controles))
        self.escolhe(next((k for k in NOMES if self.cfg["acoes"].get(k, "nada") != "nada"), "punho"))
        self.poses[self.k].setFocus()
        self.vestindo = None if Vestindo.visto else Vestindo(self)
        self.passo = QTimer(self, interval=100)
        self.passo.timeout.connect(self.atualiza)
        self.passo.start()
        self.atualiza()

    def escolhe(self, k):
        self.k = k
        self.poses[k].setChecked(True)
        self.grande.setPixmap(figura(k, 190))
        self.nome.setText(T(NOMES[k]))
        self.faz.setCurrentIndex(self.faz.findData(self.cfg["acoes"].get(k, "nada")))

    def _muda(self, v):
        self.cfg["acoes"][self.k] = v
        self.poses[self.k].diz()

    def atualiza(self):
        s = self.dona.sessao
        a = s.acoes if isinstance(s, mocap.Motor) else None
        ps = a.poses if a else [None, None]
        cores = {k: tuple(c for p, c in zip(ps, (ESQ, DIR)) if p == k) for k in ps if k}
        for k, b in self.poses.items():
            if b.vendo != cores.get(k):
                b.vendo = cores.get(k)
                b.update()
        t = ", ".join(T(m, pose=T(NOMES[p])) for p, m in zip(ps, (T("{pose} na esquerda"), T("{pose} na direita"))) if p)
        self.agora.setText(T("Vendo agora: {pose}", pose=t) if t else T("Faça uma pose: a câmera acende a figura dela") if a else T("Abra a câmera para testar as poses aqui"))


class Virar(Tela):
    def __init__(self, dona):
        super().__init__(dona, T("Virar e andar"), SalaVirar(dona), 350)
        c, v = self.cfg, self.v
        secao(v, T("Virar"))
        v.addWidget(combo(VIRAR, c["virar"], lambda x: (self.muda("virar", x), arruma()), T("Virar")))
        self.de = Barra(T("Começa a virar em"), (10, 60), round(c["virar_de"]), lambda x: f"{x}°", lambda x: self.muda("virar_de", x))
        self.vel = Barra(T("Velocidade"), (20, 240), round(c["virar_vel"]), lambda x: T("{x}° por s", x=x), lambda x: self.muda("virar_vel", x))
        v.addWidget(self.de)
        v.addWidget(self.vel)
        secao(v, T("Olhar em volta"))
        v.addWidget(Barra(T("Giro da visão"), (20, 200), round(c["giro_cabeca"] * 100), lambda x: f"{x}%", lambda x: self.muda("giro_cabeca", x / 100)))
        v.addWidget(rotulo(T("Quanto a visão acompanha a sua cabeça. Pouco ajuda a não perder o monitor de vista; muito deixa olhar em volta mexendo menos."), 13, "apagado"))
        secao(v, T("Andar"))
        andar = {k: t for k, t in ANDAR.items() if k != "marchar" or c["modo"] == "completo"}  # sentado não há pés para marchar
        v.addWidget(combo(andar, c["andar"], lambda x: (self.muda("andar", x), arruma()), T("Andar")))
        self.cm = Barra(T("Começa a andar em"), (5, 30), round(c["andar_cm"]), lambda x: f"{x} cm", lambda x: self.muda("andar_cm", x))
        v.addWidget(self.cm)
        v.addStretch()
        v.addWidget(rotulo(T("Vale na hora: gire e veja. Se o desenho começar torto, olhe para o monitor e aperte Recentrar."), 13, "apagado"))

        def arruma():
            for x in (self.de, self.vel):
                x.setVisible(c["virar"] != "nao")
            self.cm.setVisible(c["andar"] == "inclinar")
        arruma()
        self.fim(botao(T("Recentrar"), lambda: dona.pede("recentrar")))
        self.resize(940, 600)


class Acessibilidade(Tela):
    """Mexeu ou parou o mouse num ajuste, o corpo ao lado mostra o que ele faz."""

    def __init__(self, dona):
        super().__init__(dona, T("Acessibilidade"), Exemplo(dona), 640)
        c, lados, e, d = self.cfg, QHBoxLayout(), QVBoxLayout(), QVBoxLayout()
        self.donos = {}
        self.antes = {k: c[k] if k != "ausentes" else list(c[k]) for k in ("ausentes", "modo", "tremor", "tamanho")}

        def poe(v, w, mostra, nome=None):
            q = campo(v, nome, w) if nome else w
            if not nome:
                v.addWidget(w)
            for x in (q, *q.findChildren(QWidget)):
                self.donos[x] = mostra
                x.installEventFilter(self)
        for v in (e, d):
            v.setSpacing(10)
        lados.setSpacing(24)
        lados.addLayout(e, 1)
        lados.addLayout(d, 1)
        secao(e, T("Seu corpo"))
        maos = "e" if c["ausentes"] == ["braco_d"] else "d" if c["ausentes"] else "uma" if c["mao_unica"] else "duas"
        poe(e, combo(dict(duas=T("Uso as duas"), d=T("Só a direita"), e=T("Só a esquerda"), uma=T("Uso as duas, mas os botões ficam todos na direita")), maos, self._maos, T("Mãos")), "maos", T("Mãos"))
        poe(e, Opcoes(T("Posição"), dict(completo=T("Em pé"), tronco=T("Sentado")), c["modo"], lambda v: self.muda("modo", v)), "modo", T("Posição, também na cadeira de rodas"))
        poe(e, Barra(T("Alcance do braço"), (10, 40), round(c["alcance"] * 10), lambda x: T("Normal") if x == 10 else T("{x} vezes", x=dec(x / 10)), lambda x: self.muda("alcance", x / 10)), "alcance")
        poe(e, Opcoes(T("Aumentar o alcance"), {"": T("Nos dois"), "e": T("Esquerdo"), "d": T("Direito")}, c["alcance_lado"], lambda v: self.muda("alcance_lado", v)), "alcance", T("Aumentar o alcance"))
        secao(e, T("Mão firme"))
        poe(e, Barra(T("Firmar mão que treme"), (0, 100), round(c["tremor"]), lambda x: f"{x}%" if x else T("Não"), lambda x: self.muda("tremor", x)), "tremor")
        poe(e, Opcoes(T("Segurar movimento brusco"), {0: T("Não"), 1.5: T("Um pouco"), .7: T("Bastante")}, c["brusco"], lambda v: self.muda("brusco", v)), "brusco", T("Segurar movimento brusco"))
        poe(e, Opcoes(T("Clicar parando a mão"), {0: T("Não"), **{s: f"{dec(s) if s % 1 else s} s" for s in (.6, 1, 1.5, 2.5)}}, c["clique_parado_s"], lambda v: self.muda("clique_parado_s", v)), "parado", T("Clicar parando a mão"))
        secao(d, T("Interruptores adaptados"))
        teclas = {"": "Nenhum", **{k: x[0] for k, x in INTERRUPTORES.items()}}
        acoes = {k: x[0] for k, x in ACOES.items() if k not in ("nada", "radial")}
        self.inter = (list(c["interruptores"].items()) + [("", "clique")] * 2)[:2]
        for i in (0, 1):  # muita gente joga com dois
            h, nome = QHBoxLayout(), T("Interruptor {i}", i=i + 1)
            h.setSpacing(6)
            h.addWidget(combo(teclas, self.inter[i][0], lambda v, i=i: self._inter(i, 0, v), nome), 4)
            h.addWidget(combo(acoes, self.inter[i][1], lambda v, i=i: self._inter(i, 1, v), T("Ação do interruptor {i}", i=i + 1)), 5)
            poe(d, h, "interruptor", nome)
        d.addWidget(rotulo(T("Escolha a tecla que o seu acionador manda. Vale com o jogo na frente, no Windows."), 13, "apagado"))
        secao(d, T("Tempo e avisos"))
        poe(d, Barra(T("Tempo para se posicionar"), (3, 20), round(c["contagem_s"]), lambda x: f"{x} s", lambda x: self.muda("contagem_s", x)), "tempo")
        poe(d, Opcoes(T("Lembrar de descansar"), {0: T("Não"), 30: "30 min", 60: "1 h"}, c["descanso_min"], lambda v: self.muda("descanso_min", v)), "descanso", T("Lembrar de descansar"))
        poe(d, Opcoes(T("Tamanho das letras"), {100: T("Normal"), 125: T("Grande"), 150: T("Maior")}, c["tamanho"], lambda v: self.muda("tamanho", v)), "letras", T("Tamanho das letras"))
        luz = QCheckBox(T("Piscar a tela junto com cada som"))
        luz.setChecked(c["luz"])
        luz.toggled.connect(lambda x: self.muda("luz", x))
        poe(d, luz, "luz")
        for v in (e, d):
            v.addStretch()
        self.v.addLayout(lados)
        self.v.addWidget(rotulo(T("Sem usar as mãos: em Gestos, a boca, as sobrancelhas e o sorriso também clicam, abrem o menu e pausam."), 13, "apagado"))
        self.fim(botao(T("Abrir Gestos"), dona.gestos))
        self.resize(1120, 640)

    def eventFilter(self, w, e):
        if e.type() in (e.Type.Enter, e.Type.FocusIn, e.Type.MouseButtonPress) and w in self.donos:
            self.cena.mostra(self.donos[w])
        return False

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


class DuasCameras(Tela):
    def __init__(self, dona):
        super().__init__(dona, T("Calibrar as duas câmeras"), SalaCameras(dona), 330)
        secao(self.v, T("Arrume as câmeras"))
        self.v.addWidget(rotulo(T("Deixe as duas na altura do peito, a uns 2,5 m de você, com o corpo inteiro aparecendo nas duas. Fixe bem: se uma se mexer, é preciso calibrar de novo.")))
        secao(self.v, T("Ande um pouco"))
        self.v.addWidget(rotulo(T("Ande devagar por 20 segundos, sozinho na imagem. O programa descobre onde estão as câmeras olhando você e usa a sua altura, {cm:.0f} cm. Se mudou, corrija em Configurações.",
                                  cm=self.cfg["altura"] * 100)))
        self.v.addStretch()
        self.pe.addWidget(botao(T("Usar tabuleiro impresso"), lambda: self._vai(mocap.CalibraCameras)))
        self.pe.addStretch()
        self.pe.addWidget(botao(T("Começar"), lambda: self._vai(mocap.CalibraPessoa), "principal"))
        self.resize(900, 560)

    def _vai(self, sessao):
        self.dona.troca(lambda: sessao(self.dona.cfg))
        self.close()
