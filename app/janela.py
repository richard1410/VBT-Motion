"""Janela do VBT-Motion. Abrir: python janela.py"""
import json
import os
import platform
import re
import socket
import subprocess
import sys
import threading
import traceback
import webbrowser
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QColor, QDesktopServices, QFont, QFontMetricsF, QIcon, QImage, QKeySequence, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QAbstractButton, QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QGridLayout, QHBoxLayout, QLabel,
                               QLineEdit, QMainWindow, QMessageBox, QSizePolicy, QToolButton, QVBoxLayout, QWidget)

import mascote
import mocap
import nucleo as n
from bvh import Gravacao
from dialogos import Acessibilidade, Dispositivos, DuasCameras, Gestos, Virar
from idioma import IDIOMAS, LINGUAS, T, atual
from painel_vr import ALTURA, LARGURA, Painel
from saida import procura_quest
from visual import (ACESO, APAGADO, BOTAO, CAMPO, CLARO, DIR, ESQ, LINHA, PALCO, RUIM, TEXTO, Barra, Opcoes, bola, botao, cabe, campo, figura, fonte, icone, pinta, rotulo, secao,
                    tubo, veste)


def imagem(q, larg, alt, espelho=False):
    """Imagem do OpenCV já no tamanho, no lado e no formato da tela: o Qt só copia, em vez de converter a cada desenho."""
    larg, alt = max(1, int(larg)), max(1, int(alt))
    q = cv2.resize(q, (larg, alt), interpolation=cv2.INTER_AREA if larg < q.shape[1] / 1.5 else cv2.INTER_LINEAR)
    q = cv2.cvtColor(cv2.flip(q, 1) if espelho else q, cv2.COLOR_BGR2BGRA)
    i = QImage(q.data, larg, alt, larg * 4, QImage.Format_RGB32)
    i.dono = q  # o QImage não copia: a memória precisa viver tanto quanto ele
    return i


def cartaz(titulo, detalhe, grave):
    """O aviso que aparece no jogo, em RGBA."""
    q = QImage(LARGURA, ALTURA, QImage.Format_RGBA8888)
    q.fill(Qt.transparent)
    p = QPainter(q)
    p.setRenderHint(QPainter.TextAntialiasing)
    caixa, fundo = QRectF(24, 0, LARGURA - 48, ALTURA), QColor(RUIM if grave else PALCO)
    fundo.setAlpha(225)
    p.fillRect(q.rect(), fundo)
    p.setPen(QColor(TEXTO))
    for txt, y, h, px, peso in ((titulo, 14, 76, 50, QFont.DemiBold), (detalhe, 92, ALTURA - 104, 31, QFont.Normal)):
        r = QRectF(caixa.x(), y, caixa.width(), h)
        while px > 20 and (b := QFontMetricsF(fonte(px, peso)).boundingRect(r, Qt.AlignHCenter | Qt.TextWordWrap, txt)) and (b.height() > h or b.width() > r.width()):
            px -= 2  # tradução comprida encolhe em vez de cortar
        p.setFont(fonte(px, peso))
        p.drawText(r, Qt.AlignHCenter | Qt.AlignVCenter | Qt.TextWordWrap, txt)
    p.end()
    return bytes(q.constBits())


def _ligacoes():
    corpo = [((11, 12), TEXTO), ((23, 24), TEXTO)]
    for l, cor in ((0, ESQ), (1, DIR)):
        for a, b in ((11, 13), (13, 15), (11, 23), (23, 25), (25, 27), (27, 29), (27, 31), (29, 31)):
            corpo.append(((a + l, b + l), cor))
    maos = [((m + a, m + b), cor) for m, cor in zip(n.MAO, (ESQ, DIR))
            for dedo in ((0, 1, 2, 3, 4), (0, 5, 6, 7, 8), (0, 9, 10, 11, 12), (0, 13, 14, 15, 16), (0, 17, 18, 19, 20)) for a, b in zip(dedo, dedo[1:])]
    return [(*l, 2.4) for l in corpo] + [(*l, 1.6) for l in maos]


LIGACOES = _ligacoes()


class Palco(QWidget):
    """A imagem das câmeras com o esqueleto por cima, espelhada como um espelho de verdade."""

    def __init__(self):
        super().__init__()
        self.quadros, self.conta, self.espelho, self.titulo, self.detalhe, self.grave, self.luz = [], None, True, "", "", False, None
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(420, 260)

    def mostra(self, quadros, conta=None, espelho=True):
        self.quadros, self.conta, self.espelho = quadros, conta, espelho
        self.update()

    def diz(self, titulo, detalhe, grave):
        self.titulo, self.detalhe, self.grave = titulo, detalhe, grave
        self.setAccessibleName(f"{titulo}. {detalhe}")

    def _legenda(self, p):
        """O aviso fica escrito embaixo da imagem, como legenda de filme, e cresce com a janela para ler do outro lado da sala. -> altura usada e o lugar do texto"""
        g = float(np.clip(self.height() * .05, 22, 60))
        a, b = QRectF(24, 0, self.width() - 48, 9999), int(Qt.AlignHCenter | Qt.TextWordWrap)
        fa, fb = fonte(g, QFont.DemiBold), fonte(g * .56)
        p.setFont(fa)
        ra = p.boundingRect(a, b, self.titulo)
        ha = ra.height()
        p.setFont(fb)
        rb = p.boundingRect(a, b, self.detalhe) if self.detalhe else QRectF()
        hb = rb.height()
        alto = ha + hb + g * .7
        y = self.height() - alto + g * .3
        if self.grave:
            p.fillRect(QRectF(0, self.height() - alto, self.width(), alto), QColor(RUIM))
        p.setPen(QColor(TEXTO))
        p.setFont(fa)
        p.drawText(QRectF(24, y, a.width(), ha), b, self.titulo)
        p.setFont(fb)
        p.drawText(QRectF(24, y + ha, a.width(), hb), b, self.detalhe)
        larg = max(ra.width(), rb.width())
        return alto, QRectF((self.width() - larg) / 2, self.height() - alto, larg, alto)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(PALCO))
        if not any(q and q[0] is not None for q in self.quadros):
            self._piso(p)
        legenda, texto = self._legenda(p)
        k, alto, ocupado = len(self.quadros), self.height() - legenda, []
        for i, q in enumerate(self.quadros):
            area = QRectF(i * self.width() / k, 0, self.width() / k, alto)
            if q is None:
                p.setPen(QColor(APAGADO))
                p.setFont(fonte(14))
                p.drawText(area, Qt.AlignCenter, T("Câmera {i} sem imagem", i=i + 1) if k > 1 else "")
            else:
                ocupado.append(self._quadro(p, area, *q))
        if self.window().isFullScreen() and self.quadros and self.conta is None and not self.grave:
            lugar = mascote.canto(QRectF(self.rect()), texto, ocupado)
            if lugar:
                mascote.desenha(p, *lugar, mocap.relogio())
        if self.conta:
            f, c = fonte(alto * .55, QFont.Bold), QPainterPath()
            c.addText(0, 0, f, str(self.conta))
            c.translate(QPointF(self.width() / 2, alto / 2) - c.boundingRect().center())
            p.strokePath(c, QPen(QColor(0, 0, 0, 170), 10, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.fillPath(c, QColor(TEXTO))

        if self.luz:  # o som, para quem não ouve
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(self.luz), 28))
            p.drawRect(self.rect())

    def _piso(self, p):
        """Sem imagem de câmera, um chão quadriculado no lugar do vazio."""
        w, h = self.width(), self.height()
        meio, longe = w / 2, h * .5
        for k in range(-14, 15):
            for i in range(8):
                a, b = (longe + (h - longe) * (x / 8) ** 1.6 for x in (i + .5, i + 1.5))
                cor = QColor(LINHA)
                cor.setAlphaF(min(.6, .06 + i * .07))
                p.setPen(QPen(cor, 1))
                ve = lambda y: QPointF(meio + k * w * .02 + k * w * .16 * (y - longe) / (h - longe), y)
                p.drawLine(ve(a), ve(b))
        for i in range(1, 11):
            y = longe + (h - longe) * (i / 10) ** 2
            cor = QColor(LINHA)
            cor.setAlphaF(min(.6, i * .06))
            p.setPen(QPen(cor, 1))
            p.drawLine(QPointF(0, y), QPointF(w, y))

    def _quadro(self, p, area, img, pts, extra):
        prop = img.shape[1] / img.shape[0] if img is not None else 3.4 / 1.9
        w = min(area.width(), area.height() * prop)
        r = QRectF(0, 0, w, w / prop)
        r.moveCenter(area.center())
        if img is not None:
            p.drawImage(round(r.x()), round(r.y()), imagem(img, r.width(), r.height(), self.espelho))
        lugar = lambda u: QPointF(r.x() + (1 - u[0] if self.espelho else u[0]) * r.width(), r.y() + u[1] * r.height())
        if isinstance(extra, list):  # calibração: cantos vistos agora e lugares já cobertos
            p.setPen(QPen(QColor(APAGADO), 2))
            for u in extra:
                p.drawEllipse(lugar(u), 9, 9)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(ESQ))
            for u in pts if pts is not None else []:
                p.drawEllipse(lugar(u), 4, 4)
            p.setBrush(Qt.NoBrush)
        elif pts is not None:
            esc = max(r.height() / 540, .6)
            for (a, b), cor, esp in LIGACOES:
                c = min(extra[a], extra[b])
                if c > .2:
                    cor = QColor(cor)
                    cor.setAlphaF(1. if c > .5 else .4)  # apagado = a IA está adivinhando
                    if img is None:
                        tubo(p, lugar(pts[a]), lugar(pts[b]), esp * esc * 2.6, cor)
                    else:
                        p.setPen(QPen(cor, esp * esc, Qt.SolidLine, Qt.RoundCap))
                        p.drawLine(lugar(pts[a]), lugar(pts[b]))
            p.setPen(QPen(QColor(PALCO), 1))  # marcadores, como os de um traje de captura
            p.setBrush(QColor("#FFFFFF"))
            for i in (0, 7, 8, 11, 12, 13, 14, 15, 16, 23, 24, 25, 26, 27, 28, 31, 32):
                if extra[i] > .2:
                    p.drawEllipse(lugar(pts[i]), *[(4 if img is not None else 5.5) * esc] * 2)
            p.setBrush(Qt.NoBrush)
        return r


def acao_da_mao(m, esquerda=False):
    if m["punho"]:
        return T("Usando") if m["gatilho"] else T("Agarrando")
    x, y = m["eixo"]
    if x or y:
        return T("Analógico")
    return T("Clique") if m["gatilho"] else T("Menu") if m["menu"] else (T("Mudo") if esquerda else T("Pulo")) if m["pulo"] else ""


class Maos(QWidget):
    """As duas mãos como o jogo as recebe, vistas pelas costas e com os ossos do rastreamento, e o gesto reconhecido."""
    # onde nasce cada dedo, para onde aponta (graus) e o tamanho dos três ossos
    DEDOS = ((-15, -14, -48, (15, 13, 11)), (-15, -40, -9, (19, 13, 10)), (-5, -43, -2, (21, 15, 11)), (5, -41, 5, (19, 14, 10)), (14, -35, 13, (15, 11, 9)))

    def __init__(self):
        super().__init__()
        self.d, self.botoes = None, True
        self.setFixedHeight(158)
        self.setAccessibleName(T("Dedos e gestos"))

    def mostra(self, d):
        self.d = d
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        meia = self.width() / 2
        for l, (nome, cor) in enumerate(((T("Esquerda"), ESQ), (T("Direita"), DIR))):
            m = self.d["maos"][l] if self.d else None
            x0, lado = meia * (l + .5), 1 if l else -1
            lugar = lambda x, y: QPointF(x0 + lado * x, 118 + y)
            cor, claro = (cor, CLARO) if m else (BOTAO, BOTAO)
            bases = [lugar(x, y) for x, y, *_ in self.DEDOS]
            pontas = []
            for k, (x, y, g, ossos) in enumerate(self.DEDOS):  # vista pelas costas: dedo fechado some atrás da palma
                fecha, a, dobra, q = 1 - (float(m["abertura"][k]) if m else .85), np.radians(g), 0., np.array([x, y], float)
                if not k:  # o polegar deita por cima dos outros
                    a += np.radians(75) * fecha
                for tam, junta in zip(ossos, (70, 95, 45)):
                    dobra += np.radians(junta) * fecha * (.2 if not k else 1)
                    novo = q + np.array([np.sin(a), -np.cos(a)]) * tam * np.cos(dobra)
                    tubo(p, lugar(*q), lugar(*novo), 7, QColor(cor).darker(int(100 + 55 * np.sin(min(dobra, np.pi / 2)))))
                    q = novo
                if fecha < .45:
                    pontas.append(lugar(*q))
            for a, b in ((lugar(0, 0), bases[1]), (lugar(0, 0), bases[4]), (lugar(0, 0), bases[0]), *zip(bases[1:], bases[2:])):
                tubo(p, a, b, 7, claro)
            for q in (lugar(0, 0), *bases[1:], *pontas):
                bola(p, q, 2.7) if m else None
            faz = m and self.botoes and acao_da_mao(m, not l)
            p.setPen(QColor(TEXTO if m else APAGADO))
            p.setFont(fonte(14, QFont.Bold if faz else QFont.Normal))
            p.drawText(QRectF(x0 - meia / 2, 130, meia, 24), Qt.AlignHCenter, faz or nome)


class Linha(QWidget):
    """Uma linha da lista: ícone, nome, estado e, quando dá para resolver dali, o botão. Vermelho e ! só para o que devia estar funcionando e parou: o que falta fazer não é erro."""

    def __init__(self, nome, figura_):
        super().__init__()
        self.nome, self.figura, self.faz, self.estado, self.b = nome, figura_, None, rotulo(px=13), botao("", lambda: self.faz and self.faz())
        self.b.setFocusPolicy(Qt.TabFocus)
        self.icone, self.marca, titulo = QLabel(), rotulo(px=16, peso=QFont.Bold), rotulo(nome, 15, peso=QFont.Bold)
        self.marca.setFixedWidth(16)
        g = QGridLayout(self)
        g.setContentsMargins(14, 7, 10, 7)
        g.setHorizontalSpacing(12)
        g.setVerticalSpacing(1)
        g.addWidget(self.icone, 0, 0, 2, 1, Qt.AlignTop)
        g.addWidget(titulo, 0, 1)
        g.addWidget(self.marca, 0, 2, Qt.AlignTop)
        g.addWidget(self.estado, 1, 1, 1, 2)
        g.addWidget(self.b, 2, 1, Qt.AlignLeft)
        g.setColumnStretch(1, 1)
        self.setAutoFillBackground(True)

    def poe(self, ok, estado, acao=None):
        if (ok, estado, acao and acao[0]) == getattr(self, "_ant", 0):
            return
        self._ant = (ok, estado, acao and acao[0])
        pinta(self, **({"Window": RUIM} if ok is False else {}))
        pinta(self.estado, WindowText=TEXTO if ok is False else APAGADO)
        self.icone.setPixmap(icone(self.figura, "#FFFFFF" if ok is not None else "#9C9C9C", 26))
        self.marca.setText("✓" if ok else "!" if ok is False else "")
        self.estado.setText(estado)
        self.setAccessibleName(f"{self.nome}: {estado}")
        self.b.setVisible(bool(acao))
        if acao:
            self.b.setText(acao[0])
            self.faz = acao[1]


ONDE = (("No monitor, sem headset", "steamvr", False, "monitor"), ("Celular no VR Box", "steamvr", True, "vrbox"),
        ("Headset ligado ao PC: Quest, Index, Vive", "headset_pc", False, "headset"), ("Quest sozinho, sem o jogo no PC", "quest", False, "quest"),
        ("Sem jogo: VSeeFace, Warudo, Blender", "vmc", False, "vmc"))


class Cartao(QAbstractButton):
    def __init__(self, txt, nome):
        super().__init__()
        self.nome = nome
        self.setText(txt)
        self.setAccessibleName(txt)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumSize(158, 158)

    def sizeHint(self):
        return QSize(172, 168)

    def paintEvent(self, _):
        p, c, sim = QPainter(self), QPainterPath(), self.isChecked()
        p.setRenderHint(QPainter.Antialiasing)
        c.addRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 5, 5)
        p.fillPath(c, QColor(ACESO if sim else "#4A4A4A" if self.underMouse() else CAMPO))
        if self.hasFocus():
            p.setPen(QPen(QColor("#1B1B1B" if sim else "#FFFFFF"), 2))
            p.drawPath(c)
        m = figura(f"onde_{self.nome}", 138)
        p.drawPixmap(int((self.width() - m.deviceIndependentSize().width()) / 2), 7, m)
        p.setPen(QColor("#1B1B1B" if sim else TEXTO))
        p.setFont(fonte(13, QFont.Bold if sim else QFont.Normal))
        p.drawText(QRectF(8, 113, self.width() - 16, 52), Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap, self.text())


class Onde(QWidget):
    """Onde a pessoa vai usar, em figuras."""
    mudou = Signal()

    def __init__(self, atual_):
        super().__init__()
        h, self.grupo, self.dados = QHBoxLayout(self), QButtonGroup(self), []
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)
        for txt, *v, nome in ONDE:
            if mocap.WINDOWS or v[0] != "steamvr":
                b = Cartao(T(txt), nome)
                b.setChecked(v == atual_)
                self.grupo.addButton(b, len(self.dados))
                self.dados.append(v)
                h.addWidget(b, 1)
        if self.grupo.checkedId() < 0:
            self.grupo.button(0).setChecked(True)
        self.grupo.idToggled.connect(lambda _, sim: sim and self.mudou.emit())

    def valor(self):
        return self.dados[self.grupo.checkedId()]

    def escolhe(self, i):
        self.grupo.button(i).setChecked(True)


class Configuracoes(QDialog):
    def __init__(self, dona):
        super().__init__(dona)
        self.setWindowTitle(T("Configurações"))
        c, self.dona = dona.cfg, dona

        def caixa(txt, sim, dica=""):
            x = QCheckBox(txt)
            x.setChecked(sim)
            x.setToolTip(dica)
            return x
        self.onde = Onde([c["destino"], c["headset"]])
        self.altura = QDoubleSpinBox(minimum=80, maximum=250, decimals=0, suffix=" cm", buttonSymbols=QDoubleSpinBox.NoButtons, value=c["altura"] * 100)
        self.altura.setAccessibleName(T("Sua altura"))
        self.modo = Opcoes(T("Como você joga"), dict(completo=T("Em pé"), tronco=T("Sentado")), c["modo"])
        self.modelo = Opcoes(T("Rastreamento"), dict(full=T("Preciso"), lite=T("Leve, para PC fraco")), c["modelo"])
        self.ip, linha_ip = QLineEdit(c["quest_ip"], placeholderText="192.168.0.12"), QHBoxLayout()
        self.ip.setAccessibleName(T("Endereço do Quest"))
        self.acha, self.achou = botao(T("Procurar"), self.procura), None
        linha_ip.addWidget(self.ip, 1)
        linha_ip.addWidget(self.acha)
        self.gestos = QComboBox()
        self.gestos.addItems([T("Simples: só clicar e agarrar"), T("Completos: também andar, menu e pular"), T("Desligados")])
        self.gestos.setCurrentIndex(mocap.GESTOS.index(c["gestos"]))
        self.gestos.setAccessibleName(T("Gestos da mão"))
        self.teclado = caixa(T("Jogar também com teclado e mouse"), c["teclado"], T("Só valem com a janela do jogo na frente."))
        self.rosto = caixa(T("Levar meu rosto: olhos, boca e sobrancelhas"), c["rosto"], T("No VRChat, precisa do OSC ligado."))
        self.avisos = caixa(T("Mostrar avisos dentro do jogo"), c["avisos_vr"], T("Contagem da calibração, câmera sem imagem e outros avisos, por cima do SteamVR."))
        self.vmc = caixa(T("Mandar também para VSeeFace, Warudo e Blender"), c["vmc"], T("Manda o corpo também para programas que recebem VMC, na porta 39540 deste PC."))
        self.quad = QDoubleSpinBox(minimum=5, maximum=300, decimals=1, suffix=" mm", buttonSymbols=QDoubleSpinBox.NoButtons, value=c["quadrado_mm"])
        self.quad.setAccessibleName(T("Quadrado do tabuleiro"))
        self.extras = {k: caixa(t, k in c["trackers"]) for k, t in dict(joelhos=T("Joelhos"), cotovelos=T("Cotovelos"), peito=T("Peito")).items()}
        extras = QHBoxLayout()
        extras.setSpacing(18)
        for x in self.extras.values():
            extras.addWidget(x)
        extras.addStretch()
        self.antes, vivo = {k: c[k] for k in ("suavizacao_ms", "inclinacao_mao")}, lambda k: lambda x: self.dona.cfg.__setitem__(k, x)
        lisa = Barra(T("Suavização"), (0, 150), round(c["suavizacao_ms"]), lambda x: f"{x} ms", vivo("suavizacao_ms"))
        lisa.setToolTip(T("Mais alto fica mais liso e responde mais devagar."))
        mao = Barra(T("Inclinação da mão"), (-90, 90), round(c["inclinacao_mao"]), lambda x: f"{x}°", vivo("inclinacao_mao"))
        mao.setToolTip(T("Mude se o laser do jogo apontar torto."))
        self.idioma = QComboBox()
        for k, x in IDIOMAS.items():
            self.idioma.addItem(x, k)
        self.idioma.setCurrentIndex(self.idioma.findData(atual()))
        self.idioma.setAccessibleName("Idioma / Language")

        tudo, lados, e, d, pe = QVBoxLayout(self), QHBoxLayout(), QVBoxLayout(), QVBoxLayout(), QHBoxLayout()
        tudo.setContentsMargins(18, 16, 18, 14)
        tudo.setSpacing(10)
        secao(tudo, T("Onde você vai usar"))
        tudo.addWidget(self.onde)
        for v in (e, d):
            v.setSpacing(8)
        lados.setSpacing(28)
        lados.addLayout(e, 1)
        lados.addLayout(d, 1)
        tudo.addSpacing(4)
        tudo.addLayout(lados)
        secao(e, T("Você"))
        campo(e, T("Sua altura"), self.altura)
        campo(e, T("Como você joga"), self.modo)
        q_ip = campo(e, T("Endereço do Quest"), linha_ip)
        campo(e, "Idioma / Language", self.idioma)
        campo(e, T("Quadrado do tabuleiro"), self.quad, T("Meça um quadrado do tabuleiro impresso com uma régua.")).setVisible(len(c["cameras"]) == 2)
        secao(d, T("Movimento"))
        campo(d, T("Rastreamento"), self.modelo)
        d.addWidget(lisa)
        q_gestos = campo(d, T("Gestos da mão"), self.gestos)
        d.addWidget(mao)
        q_extras = campo(d, T("Trackers extras"), extras)
        secao(e, T("Junto com o corpo"))
        for x in (self.teclado, self.rosto, self.avisos, self.vmc):
            e.addWidget(x)
        for v in (e, d):
            v.addStretch()

        def arruma(*_):  # com um headset, mãos, visão e rosto são dele: essas linhas não fariam nada
            destino, headset = self.onde.valor()
            for x, sim in ((q_ip, destino == "quest"), (q_gestos, destino == "steamvr"), (mao, destino == "steamvr"), (self.teclado, destino == "steamvr"), (q_extras, destino != "vmc"),
                           (self.vmc, destino != "vmc"), (self.avisos, destino in ("steamvr", "headset_pc")), (self.rosto, destino in ("steamvr", "vmc") and not headset)):
                x.setVisible(sim)
        self.onde.mudou.connect(arruma)
        arruma()
        pe.addWidget(rotulo(T("As barras valem na hora: mexa e veja o avatar responder."), 13, "apagado"), 1)
        pe.addWidget(botao(T("Cancelar"), self.reject))
        pe.addWidget(botao(T("Salvar"), self.aceita, "principal"))
        tudo.addStretch()
        tudo.addLayout(pe)
        self.resize(920, 640)
        cabe(self)

    def reject(self):
        self.dona.cfg.update(self.antes)
        super().reject()

    def procura(self):
        """O Quest se anuncia na rede quando o OSC do VRChat está ligado."""
        self.acha.setEnabled(False)
        self.acha.setText(T("Procurando"))
        res = []
        th = threading.Thread(target=lambda: res.append(procura_quest()), daemon=True)
        th.start()

        def ve():
            if th.is_alive():
                return
            passo.stop()
            self.acha.setEnabled(True)
            self.acha.setText(T("Procurar"))
            if res and res[0]:
                self.ip.setText(res[0])
            else:
                self.dona.avisa(T("Não achei o Quest"), T("No Quest, com o VRChat aberto, ligue o OSC: menu redondo, Opções, OSC, Ativado. Os dois precisam estar no mesmo Wi-Fi.\n\n"
                                "Se continuar sem achar, digite o endereço. Ele aparece no Quest em Configurações, Wi-Fi, na rede conectada."))
        passo = QTimer(self, interval=100)
        passo.timeout.connect(ve)
        passo.start()

    def aceita(self):
        if self.onde.valor()[0] == "quest" and not mocap.ip_vale(self.ip.text().strip()):
            return self.dona.avisa(T("Falta o endereço do Quest"), T("Use o botão Procurar, ou digite um endereço da sua rede, como 192.168.0.12."))
        self.accept()

    def novos(self):
        destino, headset = self.onde.valor()
        ip = self.ip.text().strip()
        return dict(idioma=self.idioma.currentData() if self.idioma.currentData() != atual() else self.dona.cfg["idioma"], destino=destino, headset=headset, quest_ip=ip if mocap.ip_vale(ip) else self.dona.cfg["quest_ip"], vmc=self.vmc.isChecked(), avisos_vr=self.avisos.isChecked(), altura=self.altura.value() / 100, modo=self.modo.valor(), modelo=self.modelo.valor(),
                    gestos=mocap.GESTOS[self.gestos.currentIndex()], teclado=self.teclado.isChecked(), rosto=self.rosto.isChecked(),
                    quadrado_mm=self.quad.value(), trackers=["quadril", "pes"] + [k for k, x in self.extras.items() if x.isChecked()])


# entre colchetes vai uma tecla ou botão, desenhado como tal
CONTROLES = (("Andar", "Analógico esquerdo", "[W] [A] [S] [D]"), ("Virar e mexer nos menus redondos", "Analógico direito", "[←] [→] [Q] [E] ou arrastar com o botão do meio"),
             ("Clicar", "Gatilho", "Botão esquerdo"), ("Agarrar", "[LB] [RB]", "Botão direito"), ("Abrir o menu", "[B] direita, [Y] esquerda", "[R]"),
             ("Pular", "[A]", "[Espaço]"), ("Mudo", "[X]", "[V]"), ("Mão esquerda", "Os botões da esquerda", "[F] clica, [G] agarra"))
GESTOS = (("pinca", "Clicar"), ("punho", "Agarrar"), ("usar", "Usar o que está segurando"))
GESTOS_COMPLETOS = (("pinca_medio", "Pinçar e arrastar: anda ou vira"), ("pinca_anelar", "Menu"), ("pinca_minimo", "Pular (mão direita)"))
CASA = "https://github.com/richard1410/VBT-Motion"
LINKS = dict(site_vrto3d="https://github.com/oneup03/VRto3D/releases", site_vmt="https://github.com/gpsnmeajp/VirtualMotionTracker/releases")

PASSOS = dict(site_vrto3d=("Instalar o VRto3D", "1. Na página que abriu, baixe o VRto3D-Installer.exe.\n2. Rode o instalador.\n3. Abra o SteamVR uma vez e volte aqui. Se faltar algum ajuste, aparece o botão Corrigir."),
              site_vmt=("Instalar o VMT", "1. Na página que abriu, baixe o VirtualMotionTrackerSetup, em Assets, e rode.\n2. Abra o VMT Manager, libere no firewall e clique em Install.\n3. Reinicie o SteamVR e feche o VMT Manager."))


class Teclas(QWidget):
    """Texto com teclas e botões desenhados no meio."""

    def __init__(self, txt, redondo=False):
        super().__init__()
        self.partes, self.redondo = [x for x in re.split(r"(\[[^\]]+\])", txt) if x.strip()], redondo
        self.setAccessibleName(re.sub(r"[\[\]]", "", txt))
        self.setFixedHeight(30)
        self.setMinimumWidth(int(self._poe(None)))

    def _poe(self, p):
        x = 0.
        for t in self.partes:
            tecla = t[0] == "["
            t = t.strip("[]") if tecla else t.strip()
            f = fonte(13 if tecla else 14, QFont.Bold if tecla else QFont.Normal)
            larg = QFontMetricsF(f).horizontalAdvance(t)
            if tecla:
                w = max(26., larg + 16)
                if p:
                    r, raio = QRectF(x + .5, 2.5, w - 1, 25), 13 if self.redondo else 5
                    p.setPen(QPen(QColor("#191919"), 1))
                    p.setBrush(QColor("#242424"))
                    p.drawRoundedRect(r, raio, raio)
                    p.setBrush(QColor("#6A6A6A"))
                    p.drawRoundedRect(r.adjusted(0, 0, 0, -3), raio, raio)
            else:
                w = larg + 4
            if p:
                p.setPen(QColor(TEXTO))
                p.setFont(f)
                p.drawText(QRectF(x, 1 if tecla else 2, w, 25 if tecla else 27), Qt.AlignCenter, t)
            x += w + 5
        return x

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        self._poe(p)


class Janela(QMainWindow):
    def __init__(self):
        super().__init__()
        self.cfg, aviso = mocap.carrega_cfg()
        self.sessao, self.trocando, self.proxima, self.instal, self.fechando, self.erro_reg, self._sit = None, None, None, {}, False, "", None
        self.quer_ver, self.volta, self.de_novo = threading.Event(), 0, False
        self.painel_vr = Painel()
        self.setWindowTitle("VBT-Motion")
        self.palco, self.maos = Palco(), Maos()
        self.titulo, self.detalhe = rotulo(px=28, peso=QFont.DemiBold), rotulo(px=16)  # só na escolha de câmera; no resto o palco escreve a legenda
        self.b1, self.b2 = botao("", lambda: self._f1(), "principal"), botao("", lambda: self._f2())
        self._f1 = self._f2 = lambda: None
        self.escolha = QWidget()  # miniaturas das câmeras, no lugar do palco
        self.escolha.setAutoFillBackground(True)
        pinta(self.escolha, Window=PALCO)
        self.grade, linha, ve = QGridLayout(), QHBoxLayout(), QVBoxLayout(self.escolha)
        self.grade.setSpacing(8)
        self.altura = QDoubleSpinBox(minimum=80, maximum=250, decimals=0, suffix=" cm", buttonSymbols=QDoubleSpinBox.NoButtons, value=self.cfg["altura"] * 100)
        self.altura.setAccessibleName(T("Sua altura"))
        self.pergunta = QWidget()
        self.pergunta.setLayout(linha)
        linha.setContentsMargins(0, 0, 0, 0)
        linha.addWidget(rotulo(T("Sua altura")))
        linha.addWidget(self.altura)
        self.b_gira = botao(T("Girar a imagem"), self.gira)
        self.b_gira.setToolTip(T("Para câmera de lado ou de cabeça para baixo. Celular em pé pega o corpo inteiro de mais perto."))
        linha.addSpacing(18)
        linha.addWidget(self.b_gira)
        ve.setContentsMargins(24, 20, 24, 20)
        ve.addStretch()
        self.gato = QLabel()  # faz companhia na tela vazia de quando não há câmera
        self.gato.setPixmap(QPixmap(str(mocap.AQUI / "gato.png")))
        ve.addWidget(self.gato, 0, Qt.AlignCenter)
        ve.addSpacing(6)
        ve.addWidget(self.titulo)
        ve.addWidget(self.detalhe)
        ve.addSpacing(14)
        ve.addLayout(self.grade)
        ve.addSpacing(10)
        ve.addWidget(self.pergunta, 0, Qt.AlignLeft)
        ve.addStretch()
        self.cheio = ve
        self.grade.setAlignment(Qt.AlignLeft)
        self.minis = []

        self.b_controles = botao(T("Controles"), self.controles)
        self.b_controles.setFocusPolicy(Qt.TabFocus)
        self.faixa = QWidget()
        faixa = QHBoxLayout(self.faixa)
        faixa.setContentsMargins(10, 8, 10, 8)
        for b in (self.b1, self.b2):
            b.setMinimumHeight(32)
            faixa.addWidget(b)
        faixa.addStretch()
        faixa.addWidget(self.b_controles)
        esq = QVBoxLayout()
        esq.setSpacing(0)
        esq.addWidget(self.palco, 1)
        esq.addWidget(self.escolha, 1)
        esq.addWidget(self.faixa)

        figuras = dict(steamvr="steam-logo", cabeca="eye", maos="hand-palm", quest="goggles", vmc="broadcast", camera="webcam", pose="person-simple", sensores="user-focus", celular="device-mobile", rosto="smiley", controle="game-controller")
        self.linhas = {k: Linha(t, figuras[k]) for k, t in dict(steamvr="SteamVR", cabeca=T("Visão"), maos=T("Mãos e corpo"), quest="VRChat", vmc=T("Saída"), camera=T("Câmera"), pose=T("Pose"), sensores=T("Sensores"), celular=T("Celular"), rosto=T("Rosto"), controle=T("Controles")).items()}
        lado = QVBoxLayout()
        lado.setContentsMargins(0, 6, 0, 8)
        lado.setSpacing(1)
        for x in self.linhas.values():
            lado.addWidget(x)
        lado.addStretch(1)
        lado.addWidget(self.maos)
        self.painel = QWidget()
        self.painel.setFixedWidth(300)
        self.painel.setLayout(lado)
        centro = QWidget()
        h = QHBoxLayout(centro)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        h.addLayout(esq, 1)
        h.addWidget(self.painel)
        self.setCentralWidget(centro)
        self._menus()
        tela = self.screen().availableSize()
        self.resize(min(1120, tela.width()), min(700, tela.height() - 40))
        self.setMinimumSize(min(860, tela.width()), min(620, tela.height() - 40))  # com letra grande, a tela do notebook encolhe

        self.passo = QTimer(self, interval=33)
        self.passo.timeout.connect(self.atualiza)
        self.passo.start()
        self.quer_ver.set()
        threading.Thread(target=self._verifica, daemon=True).start()
        self.voltar()
        centro.setFocusPolicy(Qt.ClickFocus)  # sem isto o foco nasce num botão qualquer do painel
        centro.setFocus()
        if aviso:
            QTimer.singleShot(300, lambda: self.avisa(T("Configuração"), aviso))

    def _menus(self):
        def item(menu, txt, faz, tecla=None):
            a = QAction(txt, self)
            if tecla:
                a.setShortcut(QKeySequence(tecla))
            a.triggered.connect(lambda *_: faz())
            menu.addAction(a)
            return a
        m = self.menuBar().addMenu("&Mocap")
        self.a_pose = item(m, T("Calibrar pose"), self.calibrar, "C")
        self.a_pausa = item(m, T("Pausar ou voltar"), lambda: self.pede("pausar"), "P")
        self.a_centro = item(m, T("Recentrar"), lambda: self.pede("recentrar"), "R")
        item(m, T("Testar sem câmera"), self.testar)
        self.a_grava = item(m, T("Gravar movimento (BVH)"), self.gravar, "Ctrl+R")
        m.addSeparator()
        item(m, T("Tela cheia, para ver de longe"), self.longe, "F11")
        item(m, T("Dispositivos"), lambda: self.abre(Dispositivos), "Ctrl+D")
        self.a_virar = item(m, T("Virar e andar"), lambda: self.abre(Virar), "Ctrl+T")
        item(m, T("Gestos"), self.gestos, "Ctrl+G")
        item(m, T("Acessibilidade"), lambda: self.abre(Acessibilidade), "Ctrl+B")
        item(m, T("Configurações"), self.configurar, "Ctrl+,")
        item(m, T("Guardar configurações em arquivo"), self.exporta)
        item(m, T("Abrir configurações de arquivo"), self.importa)
        m.addSeparator()
        item(m, T("Sair"), self.close, "Ctrl+Q")
        m = self.menuBar().addMenu(T("&Câmeras"))
        item(m, T("Escolher câmera"), self.procurar)
        m.addSeparator()
        item(m, T("Salvar tabuleiro para imprimir"), self.tabuleiro)
        self.a_calcam = item(m, T("Calibrar as duas câmeras"), lambda: self.abre(DuasCameras))
        self.a_sinc = item(m, T("Sincronizar as duas câmeras"), lambda: self.pede("sincronizar"), "S")
        m = self.menuBar().addMenu(T("&Ajuda"))
        item(m, T("Controles"), self.controles, "F1")
        item(m, T("Verificar instalação de novo"), self.quer_ver.set)
        item(m, T("Copiar relatório de erro"), self.relatorio)
        item(m, T("Abrir a pasta de configurações, sons e idiomas"), lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(mocap.DADOS))))
        m.addSeparator()
        item(m, T("Ver se há versão nova"), lambda: webbrowser.open(CASA + "/releases"))
        item(m, T("Contar um problema ou uma ideia"), lambda: webbrowser.open(CASA + "/issues"))
        m.addSeparator()
        item(m, T("Versão {v}", v=mocap.VERSAO), lambda: None).setEnabled(False)

    # --- sessões: só uma por vez usa as câmeras
    def troca(self, cria):
        """Fecha a sessão atual e abre outra fora da tela, porque soltar uma câmera pode levar segundos."""
        if self.fechando:
            return
        if self.trocando:  # clique durante a troca: atende assim que ela terminar
            self.proxima = cria
            return
        self._nao_perde()
        velha, self.sessao, res = self.sessao, None, {}

        def faz():
            try:
                if velha:
                    velha.fecha()
                res["nova"] = cria()
            except Exception as e:
                res["erro"] = f"{type(e).__name__}: {e}"
        self.trocando = (threading.Thread(target=faz, daemon=True), res)
        self.trocando[0].start()

    def usar(self):
        self.troca(lambda: mocap.Motor(self.cfg))

    def testar(self):
        self.troca(lambda: mocap.Motor(self.cfg, boneco=True))

    def procurar(self):
        self.marcadas = []
        self.altura.setValue(self.cfg["altura"] * 100)
        self.troca(lambda: mocap.Procura(self.cfg))

    def voltar(self):
        self.usar() if self.cfg["cameras"] else self.procurar()

    def abre(self, tela):
        """Uma tela de cada vez: pedir de novo traz a que já está aberta."""
        q = self.findChild(tela) or tela(self)
        q.show()
        q.raise_()
        q.activateWindow()

    def pede(self, x):
        if isinstance(self.sessao, mocap.Motor):
            self.sessao.pede(x)

    def calibrar(self):
        self.pede("calibrar")

    # --- ações
    def salva(self):
        try:
            mocap.grava(mocap.CFG, self.cfg)
        except OSError as e:
            self.avisa(T("Não consegui salvar"), mocap.explica(f"{e}"))

    def avisa(self, titulo, txt):
        q = QMessageBox(QMessageBox.NoIcon, titulo, txt, parent=self)
        q.addButton(T("Entendi"), QMessageBox.AcceptRole)
        q.open()

    def gestos(self):
        self.abre(Gestos)

    def controles(self):
        q = QDialog(self)
        q.setWindowTitle(T("Controles"))
        q.setAttribute(Qt.WA_DeleteOnClose)
        v, f, h, pe = QVBoxLayout(q), QGridLayout(), QHBoxLayout(), QHBoxLayout()
        v.setContentsMargins(20, 16, 20, 14)
        v.setSpacing(10)
        gestos = dict(desligados=(), simples=GESTOS, completos=GESTOS + GESTOS_COMPLETOS)[self.cfg["gestos"]]
        secao(v, T("Com as mãos"))
        if gestos:
            h.setSpacing(8)
            for nome, efeito in gestos:
                peca, fig, txt = QVBoxLayout(), QLabel(), rotulo(T(efeito))
                fig.setPixmap(figura(nome, 104))
                txt.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
                peca.addWidget(fig, 0, Qt.AlignHCenter)
                peca.addWidget(txt, 1)
                h.addLayout(peca, 1)
            v.addLayout(h)
        v.addWidget(rotulo(T("Com o controle de Xbox ligado, os gestos param sozinhos.") if gestos else T("Os gestos estão desligados. Ligue em Configurações."), 13, "apagado"))
        if not mocap.tampado(self.cfg) and self.cfg["virar"] == "corpo":
            v.addWidget(rotulo(T("Para virar, gire o tronco e continue olhando a tela.") + " " + T("Ajuste em Virar e andar, no menu.")))
        secao(v, T("Com controle ou teclado"))
        f.setHorizontalSpacing(30)
        f.setVerticalSpacing(5)
        for k, t in enumerate(("", T("Controle de Xbox"), T("Teclado e mouse"))):
            f.addWidget(rotulo(t, 13, "apagado"), 0, k)
        for i, (faz, xbox, tecla) in enumerate(CONTROLES, 1):
            f.addWidget(rotulo(T(faz), peso=QFont.Bold), i, 0)
            f.addWidget(Teclas(T(xbox), True), i, 1)
            f.addWidget(Teclas(T(tecla)), i, 2)
        f.setColumnMinimumWidth(0, 250)
        f.setColumnStretch(2, 1)
        v.addLayout(f)
        v.addWidget(rotulo(T("Menu redondo: abra, aponte com o analógico direito ou arraste com o botão do meio, e clique.\n"
                           "O teclado só vale com a janela do jogo na frente. Controle de PlayStation: abra antes o DS4Windows."), 13, "apagado"))
        pe.addWidget(botao(T("Escolher gestos"), self.gestos))
        pe.addStretch()
        pe.addWidget(botao(T("Fechar"), q.close, "principal"))
        v.addSpacing(4)
        v.addLayout(pe)
        cabe(q)
        q.show()

    def configurar(self):
        q = Configuracoes(self)
        q.setAttribute(Qt.WA_DeleteOnClose)

        def aceita():
            novos = q.novos()
            mudou = any(self.cfg[k] != v for k, v in novos.items() if k != "quadrado_mm")
            self.cfg.update(novos)
            self.salva()
            if novos["idioma"] not in ("", atual()):
                return self.reabre()
            if mudou and isinstance(self.sessao, mocap.Motor) and not self.sessao.boneco:
                self.usar()
        q.accepted.connect(aceita)
        q.show()

    def reabre(self):
        """Fecha tudo e abre de novo: é como idioma e tamanho das letras passam a valer em todas as telas."""
        self.de_novo = True
        self.close()

    def muda_modo(self):
        self.cfg["modo"] = "tronco" if self.cfg["modo"] == "completo" else "completo"
        self.salva()
        self.usar()

    def longe(self):
        cheia = not self.isFullScreen()
        self.painel.setVisible(not cheia)
        self.menuBar().setMaximumHeight(0 if cheia else 16777215)  # escondido de verdade, o menu perderia os atalhos
        self.showFullScreen() if cheia else self.showNormal()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape and self.isFullScreen():
            self.longe()
        super().keyPressEvent(e)

    def tabuleiro(self):
        arq = QFileDialog.getSaveFileName(self, T("Salvar tabuleiro"), T("tabuleiro.pdf"), "PDF (*.pdf)")[0]
        if arq:
            try:
                mocap.salva_tabuleiro(arq)
            except OSError as e:
                return self.avisa(T("Não consegui salvar"), mocap.explica(f"{e}"))
            self.avisa(T("Tabuleiro salvo"), T("Imprima em A4, paisagem, em tamanho real (100%), e cole em algo rígido.\n\n"
                                          "Meça um quadrado com a régua. Se não der 38 mm, informe o valor em Configurações."))

    def _nao_perde(self):
        """Trocar de sessão ou fechar no meio de uma gravação oferece salvar antes."""
        if getattr(self.sessao, "grava", None):
            self.gravar()

    def gravar(self):
        s = self.sessao
        if not s.grava:
            s.grava = Gravacao()
            return
        g, s.grava = s.grava, None
        if g.segundos() < .5:
            return self.avisa(T("Gravação vazia"), T("Fique na frente da câmera enquanto grava."))
        arq = QFileDialog.getSaveFileName(self, T("Salvar movimento"), T("movimento.bvh"), "BVH (*.bvh)")[0]
        if arq:
            self.tenta(lambda: g.salva(arq))

    def exporta(self):
        arq = QFileDialog.getSaveFileName(self, T("Guardar configurações em arquivo"), "mocap.json", "JSON (*.json)")[0]
        if arq:
            self.tenta(lambda: mocap.grava(Path(arq), self.cfg))

    def importa(self):
        """Troca tudo menos as câmeras, que são de cada computador. O que não servir é ignorado."""
        arq = QFileDialog.getOpenFileName(self, T("Abrir configurações de arquivo"), "", "JSON (*.json)")[0]
        if arq:
            novos = mocap.importa(arq)
            if not novos:
                return self.avisa(T("Esse arquivo não serve"), T("Escolha um arquivo guardado por Guardar configurações em arquivo."))
            self.cfg.update(novos)
            self.salva()
            self.reabre()

    def relatorio(self):
        log = mocap.DADOS / "mocap.log"
        fim = log.read_text("utf-8", errors="replace")[-6000:] if log.exists() else ""
        QApplication.clipboard().setText("\n".join([
            f"VBT-Motion {mocap.VERSAO}, {platform.platform()}, Python {platform.python_version()}", json.dumps(self.cfg, ensure_ascii=False),
            json.dumps(self.instal, ensure_ascii=False), f"Estado: {self._sit}", *(self.sessao.tempos() if isinstance(self.sessao, mocap.Motor) else ()), f"Erro: {getattr(self.sessao, 'erro', None) or self.erro_reg or 'nenhum'}", f"Controles: {getattr(getattr(self.sessao, 'entrada', None), 'erro', None) or 'ok'}", fim]))
        self.avisa(T("Relatório copiado"), T("Cole na conversa com Ctrl+V."))

    def conserta(self, o_que):
        if o_que == "abrir_steamvr":
            webbrowser.open("steam://run/250820")
        elif o_que == "conserta_vrto3d":
            mocap.conserta_vrto3d(self.cfg)
            self.avisa(T("VRto3D ajustado"), T("Feche e abra o SteamVR para valer. A configuração anterior está guardada em default_config.bak."))
        elif arq := mocap.baixado(o_que):  # o instalador do VBT-Motion já trouxe
            os.startfile(arq)
        else:
            webbrowser.open(LINKS[o_que])
            self.avisa(*(T(x) for x in PASSOS[o_que]))
        self.quer_ver.set()

    def tenta(self, faz):
        try:
            faz()
        except Exception as e:
            registra(traceback.format_exc())
            self.avisa(T("Não funcionou"), mocap.explica(f"{type(e).__name__}: {e}"))

    def _verifica(self):
        while not self.fechando:
            self.quer_ver.wait(8)
            self.quer_ver.clear()
            try:
                self.instal = mocap.verifica(self.cfg)
            except Exception:
                registra(traceback.format_exc())

    # --- tela
    def atualiza(self):
        if self.trocando and not self.trocando[0].is_alive():
            res, self.trocando = self.trocando[1], None
            self.sessao, self.erro_reg = res.get("nova"), res.get("erro", "")
            if self.proxima:
                cria, self.proxima = self.proxima, None
                self.troca(cria)
        s = self.sessao
        if s is None:
            sit = ("erro", T("Não consegui abrir"), mocap.explica(self.erro_reg)) if self.erro_reg else ("espera", T("Um momento"), T("Preparando a câmera."))
        else:
            sit = s.situacao()
        if sit != self._sit:
            if sit[0] == "erro" and (not self._sit or self._sit[0] != "erro"):
                registra(f"{sit[1]}: {getattr(s, 'erro', '') or self.erro_reg}")
            self._sit = sit
            self.titulo.setText(sit[1])
            self.detalhe.setText(sit[2])
            self.palco.diz(sit[1], sit[2], sit[0] in ("erro", "camera"))
        self._no_jogo(sit, s)
        self._botoes(sit[0], s)
        self._miniaturas(s)
        self.volta = (self.volta + 1) % 3
        if self.isVisible() and not self.isMinimized() and (self.isActiveWindow() or not self.volta):  # atrás do jogo, 10 quadros por segundo bastam
            motor = isinstance(s, mocap.Motor)
            if not isinstance(s, mocap.Procura):
                self.palco.mostra(s.quadros() if s else [], s.contagem() if motor else None, not (motor and s.boneco))
            toca = self.cfg["luz"] and mocap.relogio() - mocap.ultimo_som[1] < .4
            self.palco.luz = (RUIM if mocap.ultimo_som[0] == "errado" else "#FFFFFF") if toca else None
            self.maos.mostra(s.d if motor and not s.pausa else None)
            self._lista(s if motor else None)

    def _no_jogo(self, sit, s):
        """Os mesmos avisos, dentro do SteamVR: quem joga não está olhando para esta janela."""
        agora = mocap.relogio()
        quer = self.cfg["avisos_vr"] and self.cfg["destino"] not in ("quest", "vmc") and bool(self.instal.get("steamvr", (0,))[0])
        x = self.painel_vr.escolhe(sit, s.contagem() if isinstance(s, mocap.Motor) else None, agora)
        if self.painel_vr.cuida(quer, agora) and x:
            *txt, seg, grave = x
            self.painel_vr.mostra(cartaz(*txt, grave), seg)

    def _botoes(self, e, s):
        motor, um, dois = isinstance(s, mocap.Motor), None, None
        if e == "erro":
            um, dois = (T("Tentar de novo"), self.voltar), (T("Copiar relatório"), self.relatorio)
        elif isinstance(s, mocap.Procura):
            if s.fim:
                um = (T("Usar câmera") if len(self.marcadas) < 2 else T("Usar as duas"), self.confirma) if s.achadas else (T("Procurar de novo"), self.procurar)
                dois = (T("Cancelar"), self.usar) if self.cfg["cameras"] else (T("Testar sem câmera"), self.testar)
        elif isinstance(s, (mocap.CalibraCameras, mocap.CalibraPessoa)):
            um = (T("Usar"), self.usar) if s.pronto else (T("Cancelar"), self.usar)
            dois = (T("Refazer"), lambda: self.troca(lambda: type(s)(self.cfg))) if s.pronto else None
        elif motor and s.boneco:
            um = (T("Terminar teste"), self.voltar)
        elif e == "camera":
            um = (T("Escolher outra câmera"), self.procurar)
        elif s and (s.calib or s.sincr):
            um = (T("Cancelar"), lambda: self.pede("cancelar"))
        elif e in ("calibrar", "ninguem", "aviso") and motor and not s.corpo.pronto:
            um = (T("Calibrar pose"), self.calibrar)
            dois = (T("Jogar sentado") if self.cfg["modo"] == "completo" else T("Jogar em pé"), self.muda_modo)
        elif e == "aviso":
            um, dois = (T("Jogar sentado"), self.muda_modo), (T("Calibrar pose"), self.calibrar)
        elif motor and s.corpo.pronto:
            um = (T("Voltar") if s.pausa else T("Pausar"), lambda: self.pede("pausar"))
            dois = (T("Calibrar pose"), self.calibrar)
        if self.focusWidget() in (self.b1, self.b2) and not um:
            self.centralWidget().setFocus()
        for b, x, attr in ((self.b1, um, "_f1"), (self.b2, dois, "_f2")):
            b.setVisible(bool(x))
            if x:
                setattr(self, attr, x[1])
                if b.text() != x[0]:
                    b.setText(x[0])
        if isinstance(s, mocap.Procura) and s.achadas:
            self.b1.setEnabled(bool(self.marcadas))
            self.b_gira.setEnabled(bool(self.marcadas))
        else:
            self.b1.setEnabled(True)
        usando = motor and not s.boneco
        self.a_pose.setEnabled(bool(usando))
        self.a_pausa.setEnabled(motor)
        self.a_centro.setEnabled(bool(usando and s.corpo.pronto))
        self.a_calcam.setEnabled(len(self.cfg["cameras"]) == 2)
        self.a_sinc.setEnabled(bool(usando and s.ext))
        self.a_grava.setEnabled(bool(motor and s.corpo.pronto))
        grava = T("Parar e salvar a gravação") if motor and s.grava else T("Gravar movimento (BVH)")
        if self.a_grava.text() != grava:
            self.a_grava.setText(grava)

    def _miniaturas(self, s):
        proc = isinstance(s, mocap.Procura)
        self.escolha.setVisible(proc)
        self.palco.setVisible(not proc)
        achadas = list(s.achadas) if proc else []
        self.pergunta.setVisible(bool(achadas))
        so = bool(proc and s.fim and not achadas)
        self.gato.setVisible(so)
        self.cheio.setStretch(0, int(so))
        for x in (self.titulo, self.detalhe):
            x.setAlignment(Qt.AlignHCenter if so else Qt.AlignLeft)
        if len(achadas) < len(self.minis) or (self.minis and self.minis[0].de is not s):
            for b in self.minis:
                b.deleteLater()
            self.minis = []
        for a in achadas[len(self.minis):]:
            h, w = a["img"].shape[:2]
            b = QToolButton()
            b.setText(T("Imagem escura, acenda uma luz") if a["escura"] else f"{w} x {h}, {a['fps']:.0f} fps")
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            b.setCheckable(True)
            self._icone(b, a)
            b.setAccessibleName(T("Câmera {i}", i=a["id"]))
            b.de, b.id, b.achada = s, a["id"], a
            b.toggled.connect(lambda sim, i=a["id"]: self._marca(i, sim))
            self.grade.addWidget(b, len(self.minis) // 3, len(self.minis) % 3)
            self.minis.append(b)
        if s and proc and s.fim and len(achadas) == 1 and not self.marcadas and not getattr(s, "sugeriu", False):
            s.sugeriu = True
            self.minis[0].setChecked(True)

    def _icone(self, b, a):
        h, w = a["img"].shape[:2]
        k = min(240 / w, 180 / h)
        b.setIcon(QIcon(QPixmap.fromImage(imagem(a["img"], w * k, h * k))))
        b.setIconSize(QSize(240, 180))

    def gira(self):
        """Um quarto de volta em cada câmera marcada."""
        for b in self.minis:
            if b.isChecked():
                k = str(b.id)
                self.cfg["giros"][k] = (self.cfg["giros"].get(k, 0) + 90) % 360
                if not self.cfg["giros"][k]:
                    del self.cfg["giros"][k]
                b.achada["img"] = cv2.rotate(b.achada["img"], cv2.ROTATE_90_CLOCKWISE)
                self._icone(b, b.achada)

    def _marca(self, i, sim):
        if sim:
            self.marcadas.append(i)
            if len(self.marcadas) > 2:  # a terceira substitui a segunda
                next(b for b in self.minis if b.id == self.marcadas[1]).setChecked(False)
        elif i in self.marcadas:
            self.marcadas.remove(i)

    def confirma(self):
        self.cfg.update(cameras=list(self.marcadas), altura=self.altura.value() / 100)
        self.salva()
        self.usar()

    def _extras(self, m):
        """Rosto e controles: opcionais, por isso nunca aparecem como erro."""
        x, e = m and m.rosto, m and m.entrada
        if not self.cfg["rosto"]:
            ok, t = None, T("Desligado")
        elif not x or mocap.relogio() - x.visto > 1:
            ok, t = None, T("Não estou vendo") if x and m.ultimo else T("Depois da câmera")
        elif self.cfg["destino"] == "vmc":
            ok, t = True, T("Boca, olhos e sorriso")
        elif x.avatar is None:
            ok, t = True, T("Vendo. Ligue o OSC no menu do VRChat")
        else:
            ok, t = True, T("Olhos e expressões") if x.ends else T("Só olhos: este avatar não tem boca rastreada")
        self.linhas["rosto"].poe(ok, t, None)
        if e and e.controle:
            ok, t = True, T("Controle de Xbox")
        elif e and e.erro:
            ok, t = False, T("Não consegui ler controle nem teclado. Reabra o programa")
        elif self.cfg["teclado"]:
            ok, t = bool(e and e.no_jogo) or None, T("Teclado e mouse") if e and e.no_jogo else T("Teclado: clique na janela do jogo")
        else:
            ok, t = None, T("Só gestos da mão") if self.cfg["gestos"] != "desligados" else T("Nenhum ligado")
        self.linhas["controle"].poe(ok, t, None)

    def _destino(self, m):
        """Só as linhas que importam para onde a pessoa joga."""
        c = self.cfg
        quest, headset, vmc = mocap.por_osc(c), mocap.tampado(c), c["destino"] == "vmc"
        svr = not quest and not vmc
        ve = dict(steamvr=svr, cabeca=svr, maos=svr, quest=quest, vmc=vmc, rosto=not headset, controle=c["destino"] == "steamvr",
                  celular=bool(m and m.cel), sensores=bool(m and m.sensores and m.sensores.lista()))
        for k, x in ve.items():
            self.linhas[k].setVisible(x)
        self.maos.setVisible(c["destino"] in ("steamvr", "vmc"))
        self.maos.botoes = not vmc
        if vmc:
            manda = bool(m and m.d)
            self.linhas["vmc"].poe(manda or None, T("Enviando por VMC, porta 39540") if manda else T("Calibre a pose para começar a enviar"), None)
        self.b_controles.setVisible(c["destino"] == "steamvr")
        self.a_virar.setEnabled(c["destino"] == "steamvr" and not headset)  # com headset, quem vira é a cabeça de verdade
        if quest:
            ok = bool(m and m.d and m.vmt == "OK")
            onde = c["quest_ip"] if c["destino"] == "quest" else T("este PC")
            self.linhas["quest"].poe(ok or None, T("Enviando para {onde}. No jogo, ligue o OSC e calibre o corpo", onde=onde) if ok else T("Calibre a pose para começar a enviar"), None)
        if ve["celular"]:
            x = m.cel.headset() if c["headset"] else None
            if x:
                ok, t = (True, T("Na cabeça") + (T(", resposta em {ms:.0f} ms", ms=x.ping) if x.ping else "")) if m.cel.imagem else (False, T("Na cabeça, sem imagem. Abra o SteamVR"))
            else:
                ok, t = (None if c["headset"] else bool(m.cel.ligacoes) or None), m.cel.aviso or (T("Ligados: {k}", k=len(m.cel.ligacoes)) if m.cel.ligacoes and not c["headset"]
                                                                                                  else T("Abra a página pelo QR"))
            self.linhas["celular"].poe(ok, t, None if ok else (T("Mostrar QR"), lambda: self.abre(Dispositivos)))
        if ve["sensores"]:
            uso = m.sensores.usando(mocap.relogio())
            fraca = [a for a in uso.values() if a.bateria is not None and a.bateria < .15]
            sem = [a for a in m.sensores.lista() if m.sensores.parte(a) and a not in uso.values()]
            t = T("Funcionando: {k}", k=len(uso)) if uso else T("Escolha onde cada um está")
            t = T("{nome} com pouca bateria", nome=fraca[0].nome) if fraca else T("{estado}, sem sinal: {k}", estado=t, k=len(sem)) if sem else t
            self.linhas["sensores"].poe(not fraca and not sem if uso else None, t, (T("Ver sensores"), lambda: self.abre(Dispositivos)))

    def _lista(self, m):
        self._extras(m)
        self._destino(m)
        rot = dict(abrir_steamvr=T("Abrir SteamVR"), conserta_vrto3d=T("Corrigir"), site_vrto3d=T("Instalar VRto3D"), site_vmt=T("Instalar VMT"))
        for k in ("steamvr", "cabeca", "maos"):
            ok, txt, acao = self.instal.get(k, (None, T("Verificando"), None))
            if m and m.vmt == "OK" and k in ("steamvr", "maos"):  # o driver respondeu: vale mais que qualquer arquivo
                ok, txt, acao = True, T("Conectado"), None
            elif k == "maos" and ok and self.instal["steamvr"][0] and m and mocap.relogio() - m.nasceu > 8:
                ok, txt = False, T("O VMT não respondeu. Reinicie o SteamVR e veja o firewall")
            if k == "cabeca" and self.cfg["destino"] == "headset_pc":  # a visão é a do headset de verdade
                vendo = bool(m and m.t_hmd() < 2)
                ok, txt, acao = vendo or None, T("Usando o seu headset") if vendo else T("Ligue o headset ao PC e abra o SteamVR"), None
            self.linhas[k].poe(ok if m else ok or None, txt, acao and (rot[acao], lambda a=acao: self.tenta(lambda: self.conserta(a))))
        if m and m.erro:
            self.linhas["camera"].poe(None, T("Parada"), None)
            self.linhas["pose"].poe(None, T("Parada"), None)
            return
        if not m or m.boneco:
            self.linhas["camera"].poe(None, (T("Escolha uma das imagens") if self.sessao.achadas else T("Nenhuma encontrada") if self.sessao.fim else T("Procurando")) if isinstance(self.sessao, mocap.Procura) else T("Fora de uso"), None)
            self.linhas["pose"].poe(None, T("Não precisa neste teste") if m else T("Depois da câmera"), None)
            return
        fps = [r.fps for r in m.rs]
        if not m.rs or not m.rs[0].cam.conectada:
            self.linhas["camera"].poe(False, T("Sem imagem"), None)
        elif len(m.rs) > 1 and not m.rs[1].cam.conectada:
            self.linhas["camera"].poe(False, T("A segunda câmera está sem imagem. Usando a primeira"), None)
        elif m.ultimo and 0 < min(fps) < 12 and self.cfg["modelo"] == "full" and mocap.relogio() - m.ultimo < .5:
            self.linhas["camera"].poe(False, T("Lenta demais para jogar bem"), (T("Usar modelo leve"), self.leve))
        elif luz := next((r.vigia.luz for r in m.rs if r.vigia.luz), None):
            self.linhas["camera"].poe(None, T("Está escuro. Acenda uma luz na sua frente") if luz == "escuro" else T("Luz forte atrás de você. Feche a cortina ou vire a câmera"), None)
        else:
            self.linhas["camera"].poe(True, T("Profundidade medida por duas câmeras") if m.medida else T("Profundidade estimada por uma câmera"), None)
        self.linhas["pose"].poe(m.corpo.pronto or None, T("Calibrada") if m.corpo.pronto else T("Falta calibrar"), None)

    def leve(self):
        self.cfg["modelo"] = "lite"
        self.salva()
        self.usar()

    def closeEvent(self, e):
        """Só fecha depois de soltar os botões do avatar e a câmera."""
        self._nao_perde()
        self.fechando = True
        self.quer_ver.set()
        self.passo.stop()
        self.hide()
        self.painel_vr.fecha()
        if self.trocando:
            self.trocando[0].join(8)
            self.sessao = self.trocando[1].get("nova")
        if self.sessao:
            self.sessao.fecha()
        e.accept()


def registra(txt):
    try:
        with open(mocap.DADOS / "mocap.log", "a", encoding="utf8") as f:
            f.write(txt.rstrip() + "\n")
    except OSError:
        pass


def confere():
    """Usado pelo instalador: a IA carrega, a janela abre e a pasta de dados aceita escrita? Sem câmera e sem mexer na configuração."""
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    app = QApplication(sys.argv[:1])
    veste(app)
    d = mocap.Detector("full", True)
    d(np.zeros((360, 640, 3), np.uint8), np.array([[500., 0, 320], [0, 500, 180], [0, 0, 1]]), np.zeros(5))
    d.fecha()
    import openvr
    assert openvr.VRApplication_Overlay and LINGUAS["en"]["programa"] and len(cartaz("a", "b", False)) == LARGURA * ALTURA * 4
    p = Painel()
    p.cuida(True, mocap.relogio() + 1e6)
    proc = p.proc
    try:
        proc.wait(20)  # sem SteamVR ele sai sozinho
    except subprocess.TimeoutExpired:
        p.fecha()
    assert proc.returncode == 0, "avisos no SteamVR"
    registra(f"Conferido: {mocap.VERSAO}")
    return 0 if (mocap.DADOS / "mocap.log").exists() else 1


def main():
    if sys.stdout is None:  # pythonw não tem terminal, e bibliotecas que escrevem nele quebrariam
        sys.stdout = sys.stderr = open(os.devnull, "w")
    cfg = mocap.carrega_cfg()[0]  # escolhe também o idioma, antes do primeiro aviso
    os.environ["QT_SCALE_FACTOR"] = str(cfg["tamanho"] / 100)
    app = QApplication(sys.argv)
    veste(app)
    trava = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        trava.bind(("127.0.0.1", 39599))
    except OSError:
        QMessageBox(QMessageBox.NoIcon, "VBT-Motion", T("O VBT-Motion já está aberto em outra janela.")).exec()
        return 1
    try:
        if (mocap.DADOS / "mocap.log").stat().st_size > 1_000_000:
            (mocap.DADOS / "mocap.log").unlink()
    except OSError:
        pass

    def pegou(tipo, e, tb):  # erro na tela não derruba o rastreamento
        registra("".join(traceback.format_exception(tipo, e, tb)))
    sys.excepthook = pegou
    threading.excepthook = lambda a: pegou(a.exc_type, a.exc_value, a.exc_traceback)
    mocap.acorda_windows()
    j = Janela()
    j.show()
    codigo = app.exec()
    if j.de_novo:
        trava.close()
        subprocess.Popen([sys.executable, *sys.argv[getattr(sys, "frozen", False):]])
    return codigo


if __name__ == "__main__":
    sys.exit(main())
