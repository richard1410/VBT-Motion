"""Janela do VBT-Motion. Abrir: python janela.py"""
import copy
import json
import os
import platform
import re
import socket
import subprocess
import sys
import threading
import time
import traceback
import webbrowser
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import QByteArray, QPointF, QRectF, QSize, QStandardPaths, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QColor, QDesktopServices, QFont, QFontMetricsF, QIcon, QImage, QKeySequence, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QAbstractButton, QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QGridLayout, QHBoxLayout, QLabel,
                               QLineEdit, QMainWindow, QMessageBox, QSizePolicy, QToolButton, QVBoxLayout, QWidget)

import mascote
import mocap
import nucleo as n
from atualiza import CASA, limpa, procura as procura_versao
from bvh import Gravacao
from celular import arruma, vira
from dialogos import Acessibilidade, Atualizar, Controles, Dispositivos, DuasCameras, Gestos, LigarCelular, Virar
from idioma import IDIOMAS, LINGUAS, T, atual
from painel_vr import ALTURA, LARGURA, Painel
from perfis import BOTOES, perfil
from saida import meus_ips, procura_quest
from sensores import PORTA_VMC
from visual import (ACESO, APAGADO, BOTAO, CAMPO, DIR, ESQ, LINHA, PALCO, RUIM, TEXTO, Barra, Opcoes, botao, cabe, campo, figura, fonte, icone, pinta, rotulo, secao,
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
        self.saida = 0.  # até quando dizer como sair da tela cheia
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
        if mocap.relogio() < self.saida:
            p.setFont(fonte(16))
            r = QRectF(p.fontMetrics().boundingRect(T("Esc sai da tela cheia"))).adjusted(-14, -7, 14, 7)
            r.moveCenter(QPointF(self.width() / 2, 34))
            p.fillRect(r, QColor(0, 0, 0, 170))
            p.setPen(QColor(TEXTO))
            p.drawText(r, Qt.AlignCenter, T("Esc sai da tela cheia"))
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


def acao_da_mao(m):
    """O que esta mão está apertando no controle."""
    q = [T(BOTOES[k][0]) for k in ("gatilho", "grip", "b", "a") if m[BOTOES[k][1]]] + ([T("Analógico")] if any(m["eixo"]) or m["aperta"] else [])
    return " + ".join(q)


class Maos(QWidget):
    """As duas mãos como o jogo as recebe, vistas pelas costas, e o gesto reconhecido."""
    DEDOS = ((-15, -6, -34, -21, 9), (-13, -26, -15, -58, 8), (-4.5, -28, -4.5, -64, 8), (4.5, -27, 5, -60, 8), (13, -23, 15, -48, 7))  # base x y, ponta x y, grossura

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
            cor, x0, lado = QColor(cor if m else BOTAO), meia * (l + .5), 1 if l else -1
            p.save()
            p.translate(x0, 116)
            p.scale(1.35 * lado, 1.35)
            p.setPen(Qt.NoPen)
            p.setBrush(cor)
            p.drawRoundedRect(QRectF(-18, -30, 36, 34), 9, 9)
            for k, (ax, ay, bx, by, g) in enumerate(self.DEDOS):
                v = .3 + .7 * float(m["abertura"][k]) if m else .75
                p.setPen(QPen(cor, g, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(ax, ay), QPointF(ax + (bx - ax) * v, ay + (by - ay) * v))
            p.restore()
            faz = m and self.botoes and acao_da_mao(m)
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
        p.drawText(QRectF(8, 113, self.width() - 16, 52), Qt.AlignCenter | Qt.TextWordWrap, self.text())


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
        self.modelo = Opcoes(T("Rastreamento"), dict(full=T("Preciso"), lite=T("Leve")), c["modelo"])
        self.ip, linha_ip = QLineEdit(c["quest_ip"], placeholderText="192.168.0.12"), QHBoxLayout()
        self.ip.setAccessibleName(T("Endereço do Quest"))
        self.acha, self.achou = botao(T("Procurar"), self.procura), None
        linha_ip.addWidget(self.ip, 1)
        linha_ip.addWidget(self.acha)
        self.teclado = caixa(T("Jogar também com teclado e mouse"), c["teclado"], T("Só com a janela do jogo na frente."))
        self.rosto = caixa(T("Enviar olhos, boca e sobrancelhas"), c["rosto"], T("No VRChat, ligue o OSC."))
        self.avisos = caixa(T("Avisos dentro do jogo"), c["avisos_vr"], T("Contagem da calibração, câmera sem imagem e outros, por cima do SteamVR."))
        self.vmc = caixa(T("Enviar para VSeeFace, Warudo e Blender"), c["vmc"], T("Pelo VMC. O endereço é o de Programa que recebe."))
        self.vmc_para = QLineEdit(c["vmc_para"], placeholderText="127.0.0.1:39540")
        self.vmc_para.setAccessibleName(T("Programa que recebe (VMC)"))
        self.quad = QDoubleSpinBox(minimum=5, maximum=300, decimals=1, suffix=" mm", buttonSymbols=QDoubleSpinBox.NoButtons, value=c["quadrado_mm"])
        self.quad.setAccessibleName(T("Quadrado do tabuleiro"))
        self.trackers = {k: caixa(t, k in c["trackers"], T("O VRChat precisa do quadril e dos pés.") if k in ("quadril", "pes") else "") for k, t in dict(quadril=T("Quadril"), pes=T("Pés"), joelhos=T("Joelhos"), cotovelos=T("Cotovelos"), peito=T("Peito")).items()}
        trackers = QGridLayout()
        trackers.setHorizontalSpacing(18)
        trackers.setColumnStretch(3, 1)
        for i, x in enumerate(self.trackers.values()):
            trackers.addWidget(x, i // 3, i % 3)
        imagens = {(w, h, f): T("{h}p a {f} fps", h=h, f=f) for w, h, f in ((1920, 1080, 60), (1920, 1080, 30), (1280, 720, 60), (1280, 720, 30), (640, 480, 30), (c["largura"], c["altura_img"], c["fps"]))}
        self.imagem = QComboBox()
        for k, x in imagens.items():
            self.imagem.addItem(x)
        self.imagens = list(imagens)
        self.imagem.setCurrentIndex(self.imagens.index((c["largura"], c["altura_img"], c["fps"])))
        self.imagem.setAccessibleName(T("Imagem da câmera"))
        self.imagem.setToolTip(T("Menor pesa menos no PC e no Wi-Fi. Com duas câmeras, calibre-as de novo depois de mudar."))
        self.antes, vivo = {k: c[k] for k in ("suavizacao_ms", "inclinacao_mao")}, lambda k: lambda x: self.dona.cfg.__setitem__(k, x)
        lisa = Barra(T("Suavização"), (0, 400), round(c["suavizacao_ms"]), lambda x: f"{x} ms", vivo("suavizacao_ms"))
        lisa.setToolTip(T("Mais alto: movimento liso, resposta mais lenta."))
        mao = Barra(T("Inclinação da mão"), (-90, 90), round(c["inclinacao_mao"]), lambda x: f"{x}°", vivo("inclinacao_mao"))
        mao.setToolTip(T("Para quando o laser do jogo aponta torto."))
        self.clarear = caixa(T("Clarear quando faltar luz"), c["clarear"], T("Só a imagem que o programa lê. A câmera não muda."))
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
        q_vmc = campo(e, T("Programa que recebe (VMC)"), self.vmc_para)
        q_vmc.setToolTip(T("Endereço e porta. 127.0.0.1 é este PC."))
        campo(e, "Idioma / Language", self.idioma)
        campo(e, T("Quadrado do tabuleiro"), self.quad, T("Meça um quadrado impresso com a régua.")).setVisible(len(c["cameras"]) == 2)
        secao(d, T("Movimento"))
        campo(d, T("Rastreamento"), self.modelo)
        campo(d, T("Imagem da câmera"), self.imagem)
        d.addWidget(self.clarear)
        d.addWidget(lisa)
        d.addWidget(mao)
        q_trackers = campo(d, T("Trackers"), trackers)
        secao(tudo, T("Junto com o corpo"))
        junto = QGridLayout()
        junto.setHorizontalSpacing(28)
        for k in (0, 1):
            junto.setColumnStretch(k, 1)
        tudo.addLayout(junto)
        for v in (e, d):
            v.addStretch()

        def arruma(*_):  # com um headset, mãos, visão e rosto são dele: essas linhas não fariam nada
            destino, headset = self.onde.valor()
            for x, sim in ((q_ip, destino == "quest"), (mao, destino == "steamvr"), (self.teclado, destino == "steamvr"), (q_trackers, destino != "vmc"), (q_vmc, destino == "vmc" or self.vmc.isChecked()),
                           (self.vmc, destino != "vmc"), (self.avisos, destino in ("steamvr", "headset_pc")), (self.rosto, destino in ("steamvr", "vmc") and not headset)):
                x.setVisible(sim)
            for i, x in enumerate(x for x in (self.teclado, self.rosto, self.avisos, self.vmc) if not x.isHidden()):  # sem buraco no lugar das que não valem
                junto.addWidget(x, i // 2, i % 2)
        self.onde.mudou.connect(arruma)
        self.vmc.toggled.connect(arruma)
        arruma()
        pe.addWidget(rotulo(T("As barras valem na hora."), 13, "apagado"), 1)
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
                self.dona.avisa(T("Não achei o Quest"), T("No Quest, com o VRChat aberto: menu redondo, Opções, OSC, Ativado. Os dois na mesma rede.\n\nSe não adiantar, digite o endereço. No Quest: Configurações, Wi-Fi, rede conectada."))
        passo = QTimer(self, interval=100)
        passo.timeout.connect(ve)
        passo.start()

    def aceita(self):
        if self.onde.valor()[0] == "quest" and not mocap.ip_vale(self.ip.text().strip()):
            return self.dona.avisa(T("Falta o endereço do Quest"), T("Clique em Procurar ou digite um endereço como 192.168.0.12."))
        para = mocap.vmc_vale(self.vmc_para.text().strip())
        if not para or para[1] == PORTA_VMC and para[0] in meus_ips():
            return self.dona.avisa(T("Endereço do VMC incompleto"), T("Use o endereço e a porta, como 127.0.0.1:39540 para este PC ou 192.168.0.20:39540 para outro. A porta 39539 deste PC já é do VBT-Motion."))
        self.accept()

    def novos(self):
        destino, headset = self.onde.valor()
        ip = self.ip.text().strip()
        largura, altura_img, fps = self.imagens[self.imagem.currentIndex()]
        return dict(largura=largura, altura_img=altura_img, fps=fps, vmc_para=self.vmc_para.text().strip(), idioma=self.idioma.currentData() if self.idioma.currentData() != atual() else self.dona.cfg["idioma"], destino=destino, headset=headset, quest_ip=ip if mocap.ip_vale(ip) else self.dona.cfg["quest_ip"], vmc=self.vmc.isChecked(), avisos_vr=self.avisos.isChecked(), altura=self.altura.value() / 100, modo=self.modo.valor(), modelo=self.modelo.valor(),
                    teclado=self.teclado.isChecked(), rosto=self.rosto.isChecked(), clarear=self.clarear.isChecked(),
                    quadrado_mm=self.quad.value(), trackers=[k for k, x in self.trackers.items() if x.isChecked()])


LINKS = dict(site_vrto3d="https://github.com/oneup03/VRto3D/releases", site_vmt="https://github.com/gpsnmeajp/VirtualMotionTracker/releases")

PASSOS = dict(site_vrto3d=("Instalar o VRto3D", "1. Na página que abriu, baixe o VRto3D-Installer.exe.\n2. Rode o instalador.\n3. Abra o SteamVR uma vez e volte aqui."),
              site_vmt=("Não deu para instalar sozinho", "1. Na página que abriu, baixe o VirtualMotionTrackerSetup, em Assets, e rode.\n2. Abra o VMT Manager, libere no firewall e clique em Install.\n3. Reinicie o SteamVR e feche o VMT Manager."))


class Janela(QMainWindow):
    def __init__(self):
        super().__init__()
        self.cfg, aviso = mocap.carrega_cfg()
        self.obra_vmt = None
        self.sessao, self.trocando, self.proxima, self.instal, self.fechando, self.erro_reg, self._sit = None, None, None, {}, False, "", None
        self.quer_ver, self.volta, self.de_novo = threading.Event(), 0, False
        self.nova, self.resposta = None, None  # a versão nova, se houver; e o que o GitHub acabou de responder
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
        linha.addSpacing(18)
        self.b_vira = {k: botao(t, lambda k=k: self.vira(k)) for k, t in dict(girar=T("Girar"), espelhar=T("Espelhar"), baixo=T("De cabeça para baixo")).items()}
        self.b_vira["girar"].setToolTip(T("Em pé, o celular pega o corpo inteiro de mais perto."))
        self.b_vira["espelhar"].setToolTip(T("Para quando a mão direita aparece como esquerda."))
        for b in self.b_vira.values():
            linha.addWidget(b)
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
        ve.addSpacing(6)
        self.b_celular = botao(T("Ligar o celular"), lambda: self.abre(LigarCelular))
        ve.addWidget(self.b_celular, 0, Qt.AlignLeft)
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
        self.restoreGeometry(QByteArray.fromBase64(self.cfg["janela"].encode()))  # o Qt traz para a tela a janela que ficou num monitor que não existe mais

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
        item(m, T("Tela cheia"), self.longe, "F11")
        item(m, T("Dispositivos"), lambda: self.abre(Dispositivos), "Ctrl+D")
        self.a_virar = item(m, T("Virar e andar"), lambda: self.abre(Virar), "Ctrl+T")
        item(m, T("Gestos"), self.gestos, "Ctrl+G")
        item(m, T("Acessibilidade"), lambda: self.abre(Acessibilidade), "Ctrl+B")
        item(m, T("Configurações"), self.configurar, "Ctrl+,")
        item(m, T("Salvar configurações em arquivo"), self.exporta)
        item(m, T("Abrir configurações de um arquivo"), self.importa)
        item(m, T("Voltar tudo ao padrão"), self.padrao)
        m.addSeparator()
        item(m, T("Sair"), self.close, "Ctrl+Q")
        m = self.menuBar().addMenu(T("&Câmeras"))
        item(m, T("Escolher, girar ou espelhar a câmera"), self.procurar)
        item(m, T("Ligar o celular"), lambda: self.abre(LigarCelular), "Ctrl+L")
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
        item(m, T("Procurar versão nova"), lambda: self.novidade(True))
        a = item(m, T("Avisar quando sair versão nova"), lambda: (self.cfg.update(avisa_versao=not self.cfg["avisa_versao"]), self.salva()))
        a.setCheckable(True)
        a.setChecked(self.cfg["avisa_versao"])
        item(m, T("Relatar um problema ou uma ideia"), lambda: webbrowser.open(CASA + "/issues"))
        item(m, T("Licenças e créditos"), lambda: webbrowser.open(CASA + "/blob/main/docs/AVISOS.md"))
        m.addSeparator()
        item(m, T("Versão {v}", v=mocap.VERSAO), lambda: None).setEnabled(False)
        self.b_nova = botao("", lambda: self.abre(Atualizar))
        self.menuBar().setCornerWidget(self.b_nova)
        self.b_nova.hide()

    # --- versão nova
    def novidade(self, pediu=False):
        """Pergunta ao GitHub fora da tela; a resposta aparece quando chegar."""
        def vai():
            try:
                r = procura_versao(mocap.VERSAO)
            except Exception as e:
                r = e
            self.resposta = r, pediu
        threading.Thread(target=vai, daemon=True).start()

    def _respondeu(self, r, pediu):
        if r and not isinstance(r, Exception):
            self.nova = r
            self.b_nova.setText(T("Atualizar para a {v}", v=r["versao"]))
            self.b_nova.show()
            self.menuBar().adjustSize()
            if pediu:
                self.abre(Atualizar)
        elif pediu and isinstance(r, Exception):
            self.avisa(T("Não deu para procurar"), T("O GitHub não respondeu. Confira a internet e tente de novo."))
        elif pediu:
            self.avisa(T("Tudo em dia"), T("A {v} é a versão mais nova.", v=mocap.VERSAO))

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
            self.avisa(T("Não foi salvo"), mocap.explica(f"{e}"))

    def avisa(self, titulo, txt):
        q = QMessageBox(QMessageBox.NoIcon, titulo, txt, parent=self)
        q.addButton(T("Entendi"), QMessageBox.AcceptRole)
        q.open()

    def gestos(self):
        self.abre(Gestos)

    def controles(self):
        self.abre(Controles)

    def configurar(self):
        if self.findChild(Configuracoes):
            return self.abre(Configuracoes)
        q = Configuracoes(self)
        q.setAttribute(Qt.WA_DeleteOnClose)

        def aceita():
            novos = q.novos()
            mudou = any(self.cfg[k] != v for k, v in novos.items() if k not in ("quadrado_mm", "clarear"))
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
        self.palco.saida = mocap.relogio() + 5 if cheia else 0.
        self.showFullScreen() if cheia else self.showNormal()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape and self.isFullScreen():
            self.longe()
        super().keyPressEvent(e)

    def tabuleiro(self):
        arq = QFileDialog.getSaveFileName(self, T("Salvar tabuleiro"), documentos(T("tabuleiro.pdf")), "PDF (*.pdf)")[0]
        if arq:
            try:
                mocap.salva_tabuleiro(arq)
            except OSError as e:
                return self.avisa(T("Não foi salvo"), mocap.explica(f"{e}"))
            self.avisa(T("Tabuleiro salvo"), T("Imprima em A4, paisagem, tamanho real (100%), e cole em algo rígido.\n\nMeça um quadrado com a régua. Se não der 38 mm, corrija em Configurações."))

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
            return self.avisa(T("Gravação vazia"), T("Fique na frente da câmera durante a gravação."))
        arq = QFileDialog.getSaveFileName(self, T("Salvar movimento"), documentos(time.strftime(T("movimento") + " %Y-%m-%d %H-%M.bvh")), "BVH (*.bvh)")[0]
        if arq:
            self.tenta(lambda: g.salva(arq))

    def exporta(self):
        arq = QFileDialog.getSaveFileName(self, T("Salvar configurações em arquivo"), documentos("VBT-Motion.json"), "JSON (*.json)")[0]
        if arq:
            self.tenta(lambda: mocap.grava(Path(arq), self.cfg))

    def importa(self):
        """Troca tudo menos as câmeras, que são de cada computador. O que não servir é ignorado."""
        arq = QFileDialog.getOpenFileName(self, T("Abrir configurações de um arquivo"), documentos(""), "JSON (*.json)")[0]
        if arq:
            novos = mocap.importa(arq)
            if not novos:
                return self.avisa(T("Esse arquivo não serve"), T("Escolha um arquivo criado em Salvar configurações em arquivo."))
            self.cfg.update(novos)
            self.salva()
            self.reabre()

    def certeza(self, titulo, texto, sim):
        q = QMessageBox(QMessageBox.NoIcon, titulo, texto, parent=self)
        b = q.addButton(sim, QMessageBox.AcceptRole)
        q.addButton(T("Cancelar"), QMessageBox.RejectRole)
        q.exec()
        return q.clickedButton() is b

    def padrao(self):
        """Tudo como veio, menos o que custou trabalho: câmeras, altura, idioma, letra e perfis de jogo."""
        if self.certeza(T("Voltar tudo ao padrão"), T("Câmeras, altura, idioma, tamanho da letra e perfis de jogo ficam como estão. O resto volta ao começo."), T("Voltar ao padrão")):
            self.cfg.update({k: v for k, v in copy.deepcopy(mocap.PADRAO).items() if k not in ("cameras", "giros", "espelhos", "altura", "quadrado_mm", "idioma", "tamanho", "perfil", "perfis", "destino", "headset", "quest_ip", "janela", "versao", "numeros")})
            self.salva()
            self.reabre()

    def relatorio(self):
        log = mocap.DADOS / "mocap.log"
        fim = log.read_text("utf-8", errors="replace")[-6000:] if log.exists() else ""
        QApplication.clipboard().setText(sem_nome("\n".join([
            f"VBT-Motion {mocap.VERSAO}, {platform.platform()}, Python {platform.python_version()}", json.dumps({k: len(v) if k in ("sensores", "pai", "quest_ip", "vmc_para", "giros", "espelhos", "numeros") else [mocap.nome_da(c) for c in v] if k == "cameras" else v for k, v in self.cfg.items() if k != "janela"}, ensure_ascii=False),
            json.dumps(self.instal, ensure_ascii=False), f"Estado: {self._sit}", *(self.sessao.tempos() if isinstance(self.sessao, mocap.Motor) else ()), f"Erro: {getattr(self.sessao, 'erro', None) or self.erro_reg or 'nenhum'}", f"Controles: {getattr(getattr(self.sessao, 'entrada', None), 'erro', None) or 'ok'}", fim])))
        self.avisa(T("Relatório copiado"), T("Cole com Ctrl+V."))

    def conserta(self, o_que):
        if o_que == "abrir_steamvr":
            webbrowser.open("steam://run/250820")
        elif o_que == "conserta_vrto3d":
            mocap.conserta_vrto3d(self.cfg)
            self.avisa(T("VRto3D ajustado"), T("Reabra o SteamVR. A configuração anterior está em default_config.bak."))
        elif o_que == "liga_drivers":
            mocap.liga_drivers(self.cfg)
            self.avisa(T("Ligado de novo"), T("Abra o SteamVR. Se ele desligar outra vez, foi porque travou ao abrir."))
        elif o_que == "site_vmt":
            if not self.obra_vmt:
                self.obra_vmt = [None, None]  # [thread, erro]
                self.obra_vmt[0] = threading.Thread(target=self._vmt, daemon=True)
                self.obra_vmt[0].start()
        elif arq := mocap.baixado(o_que):  # o instalador do VBT-Motion já trouxe
            os.startfile(arq)
        else:
            webbrowser.open(LINKS[o_que])
            self.avisa(*(T(x) for x in PASSOS[o_que]))
        self.quer_ver.set()

    def _vmt(self):
        try:
            mocap.instala_vmt()
        except Exception as e:
            registra(traceback.format_exc())
            self.obra_vmt[1] = e

    def _vmt_pronto(self):
        erro, self.obra_vmt = self.obra_vmt[1], None
        self.quer_ver.set()
        if not erro:
            self.avisa(T("VMT instalado"), T("Se o SteamVR estiver aberto, feche e abra de novo para ele aparecer."))
        elif not mocap.le_vrpath().get("runtime"):
            self.avisa(T("Falta abrir o SteamVR"), T("Abra o SteamVR uma vez, feche e clique de novo em Instalar VMT."))
        else:
            webbrowser.open(LINKS["site_vmt"])
            self.avisa(*(T(x) for x in PASSOS["site_vmt"]))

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
        if self.obra_vmt and self.obra_vmt[0] and not self.obra_vmt[0].is_alive():
            self._vmt_pronto()
        if self.trocando and not self.trocando[0].is_alive():
            res, self.trocando = self.trocando[1], None
            self.sessao, self.erro_reg = res.get("nova"), res.get("erro", "")
            if self.proxima:
                cria, self.proxima = self.proxima, None
                self.troca(cria)
        if self.resposta:
            x, self.resposta = self.resposta, None
            self._respondeu(*x)
        s = self.sessao
        if s is None:
            sit = ("erro", T("Não abriu"), mocap.explica(self.erro_reg)) if self.erro_reg else ("espera", T("Abrindo"), T("Preparando a câmera."))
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
            for b in self.b_vira.values():
                b.setEnabled(bool(self.marcadas))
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
        self.cheio.setAlignment(self.b_celular, Qt.AlignHCenter if so else Qt.AlignLeft)
        if len(achadas) < len(self.minis) or (self.minis and self.minis[0].de is not s):
            for b in self.minis:
                b.deleteLater()
            self.minis = []
        for a in achadas[len(self.minis):]:
            h, w = a["img"].shape[:2]
            b = QToolButton()
            do_celular = str(a["id"]).startswith("celular/")
            nome = mocap.nome_da(a["id"])
            b.setText((nome if len(nome) < 31 else nome[:29] + "…") + "\n" + (T("Imagem escura, acenda uma luz") if a["escura"] else f"{w} x {h}, {a['fps']:.0f} fps"))
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            b.setCheckable(True)
            self._icone(b, a)
            b.setAccessibleName(nome)
            b.de, b.id, b.achada = s, a["id"], a
            b.toggled.connect(lambda sim, i=a["id"]: self._marca(i, sim))
            self.grade.addWidget(b, len(self.minis) // 3, len(self.minis) % 3)
            self.minis.append(b)
            if do_celular:  # a pessoa acabou de ligar o celular para isto
                b.setChecked(True)
        if s and proc and s.fim and len(achadas) == 1 and not self.marcadas and not getattr(s, "sugeriu", False):
            s.sugeriu = True
            self.minis[0].setChecked(True)

    def _icone(self, b, a):
        h, w = a["img"].shape[:2]
        k = min(240 / w, 180 / h)
        b.setIcon(QIcon(QPixmap.fromImage(imagem(a["img"], w * k, h * k))))
        b.setIconSize(QSize(240, 180))

    def vira(self, faz):
        """Gira um quarto, espelha ou põe de cabeça para baixo cada câmera marcada."""
        for b in self.minis:
            if b.isChecked():
                k = str(b.id)
                giro, espelho = arruma(self.cfg["giros"].pop(k, 0), k in self.cfg["espelhos"], faz)
                self.cfg["giros"] |= {k: giro} if giro else {}
                self.cfg["espelhos"] = [x for x in self.cfg["espelhos"] if x != k] + [k] * espelho
                b.achada["img"] = vira(b.achada["img"], *arruma(0, False, faz))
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
            ok, t = None, T("Você não aparece na imagem") if x and m.ultimo else T("Depois da câmera")
        elif self.cfg["destino"] == "vmc":
            ok, t = True, T("Boca, olhos e sorriso")
        elif x.avatar is None:
            ok, t = True, T("Visto. Ligue o OSC no menu do VRChat")
        else:
            ok, t = True, T("Olhos e expressões") if x.ends else T("Só olhos: este avatar não tem boca rastreada")
        self.linhas["rosto"].poe(ok, t, None)
        if e and e.controle:
            ok, t = True, T("Controle de Xbox")
        elif e and e.erro:
            ok, t = False, T("Sem acesso ao teclado e ao controle. Reabra o programa")
        elif self.cfg["teclado"]:
            ok, t = bool(e and e.no_jogo) or None, T("Teclado e mouse") if e and e.no_jogo else T("Teclado: clique na janela do jogo")
        else:
            ok, t = None, T("Só gestos da mão") if perfil(self.cfg)["gestos"] != "desligados" else T("Nenhum ligado")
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
            self.linhas["vmc"].poe(manda or None, T("VMC para {para}", para=c["vmc_para"]) if manda else T("Calibre a pose para começar a enviar"), None)
        self.b_controles.setVisible(c["destino"] == "steamvr")
        self.a_virar.setEnabled(c["destino"] == "steamvr" and not headset)  # com headset, quem vira é a cabeça de verdade
        if quest:
            ok = bool(m and m.d and m.vmt == "OK")
            onde = c["quest_ip"] if c["destino"] == "quest" else T("este PC")
            self.linhas["quest"].poe(ok or None, T("Corpo indo para {onde}. No jogo, ligue o OSC e calibre. As mãos vêm dos controles do headset", onde=onde) if ok else T("Calibre a pose para começar a enviar"), None)
        if ve["celular"]:
            x = m.cel.headset() if c["headset"] else None
            if x:
                ok, t = (True, T("Na cabeça") + (T(", resposta em {ms:.0f} ms", ms=x.ping) if x.ping else "")) if m.cel.imagem else (False, T("Na cabeça, sem imagem. Abra o SteamVR"))
            else:
                ok, t = (None if c["headset"] else bool(m.cel.ligacoes) or None), m.cel.aviso or (T("Ligados: {k}", k=len(m.cel.ligacoes)) + (", " + T("Pela internet").lower() if m.cel.tunel else "") if m.cel.ligacoes and not c["headset"]
                                                                                                  else T("Abra a página pelo QR"))
            self.linhas["celular"].poe(ok, t, None if ok else (T("Mostrar QR"), lambda: self.abre(LigarCelular)))
        if ve["sensores"]:
            uso = m.sensores.usando(mocap.relogio())
            fraca = [a for a in uso.values() if a.bateria is not None and a.bateria < .15]
            sem = [a for a in m.sensores.lista() if m.sensores.parte(a) and a not in uso.values()]
            t = T("Funcionando: {k}", k=len(uso)) if uso else T("Escolha onde cada um está preso")
            t = T("{nome} com pouca bateria", nome=fraca[0].nome) if fraca else T("{estado}, sem sinal: {k}", estado=t, k=len(sem)) if sem else t
            self.linhas["sensores"].poe(not fraca and not sem if uso else None, t, (T("Ver sensores"), lambda: self.abre(Dispositivos)))

    def _lista(self, m):
        self._extras(m)
        self._destino(m)
        rot = dict(abrir_steamvr=T("Abrir SteamVR"), conserta_vrto3d=T("Corrigir"), site_vrto3d=T("Instalar VRto3D"), site_vmt=T("Instalar VMT"), liga_drivers=T("Ligar"))
        for k in ("steamvr", "cabeca", "maos"):
            ok, txt, acao = self.instal.get(k, (None, T("Verificando"), None))
            if m and m.vmt in ("OK", "SEM MÃOS") and k in ("steamvr", "maos"):  # o driver respondeu: vale mais que qualquer arquivo
                ok, txt, acao = True, T("Conectado"), None
                if k == "maos" and m.vmt == "SEM MÃOS":
                    ok, txt = False, T("O SteamVR não mostra as mãos. Feche e abra o SteamVR")
                elif k == "maos" and m.maos_chegam():
                    txt = T("O SteamVR recebeu as mãos")
            elif k == "maos" and ok and self.instal["steamvr"][0] and m and mocap.relogio() - m.nasceu > 8:
                ok, txt = False, T("VMT sem resposta. Reinicie o SteamVR e veja o firewall")
            if k == "maos" and self.obra_vmt:
                ok, txt, acao = None, T("Instalando o VMT. Leva menos de um minuto"), None
            if k == "maos" and ok and self.cfg["destino"] == "headset_pc":
                txt = T("Só o corpo. As mãos vêm dos controles do headset")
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
            self.linhas["camera"].poe(False, T("Segunda câmera sem imagem. Só a primeira em uso"), None)
        elif m.ultimo and 0 < min(fps) < 12 and self.cfg["modelo"] == "full" and mocap.relogio() - m.ultimo < .5:
            self.linhas["camera"].poe(False, T("Lento demais para jogar"), (T("Usar modelo leve"), self.leve))
        elif luz := next((r.vigia.luz for r in m.rs if r.vigia.luz), None):
            self.linhas["camera"].poe(None, T("Está escuro. Acenda uma luz na sua frente") if luz == "escuro" else T("Luz forte atrás de você. Feche a cortina ou vire a câmera"),
                                       None if self.cfg["clarear"] else (T("Clarear a imagem"), self.clareia))
        elif any(r.luz.age for r in m.rs):
            self.linhas["camera"].poe(True, T("Imagem clareada"), (T("Não clarear"), self.clareia))
        else:
            self.linhas["camera"].poe(True, T("Profundidade medida por duas câmeras") if m.medida else T("Profundidade estimada por uma câmera"), None)
        self.linhas["pose"].poe(m.corpo.pronto or None, T("Calibrada") if m.corpo.pronto else T("Falta calibrar"), None)

    def clareia(self):
        self.cfg["clarear"] = not self.cfg["clarear"]  # a câmera aberta lê isto a cada quadro
        self.salva()

    def leve(self):
        self.cfg["modelo"] = "lite"
        self.salva()
        self.usar()

    def closeEvent(self, e):
        """Só fecha depois de soltar os botões do avatar e a câmera."""
        self._nao_perde()
        if self.isFullScreen():
            self.longe()
        self.cfg["janela"] = self.saveGeometry().toBase64().data().decode()
        try:
            mocap.grava(mocap.CFG, self.cfg)
        except OSError:
            pass  # o lugar da janela não vale um aviso na saída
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
        if mocap.CEL:
            mocap.CEL.fecha()
        e.accept()


def documentos(nome):
    """Onde a pessoa procura os arquivos dela, e não a pasta do programa, que nem sempre aceita gravação."""
    return str(Path(QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation) or Path.home()) / nome)


def sem_nome(txt, casa=Path.home()):
    """O relatório vai para uma página pública: o nome de quem usa o computador não vai junto."""
    casa = str(casa)
    for x in {casa, casa.replace("\\", "\\\\"), casa.replace("\\", "/")} if len(casa) > 3 else ():
        txt = re.sub(re.escape(x), "~", txt, flags=re.I)
    return txt


def registra(txt, ant=[""]):
    if txt == ant[0]:  # o mesmo erro a cada volta encheria o arquivo
        return
    ant[0], txt = txt, time.strftime("%Y-%m-%d %H:%M:%S ") + txt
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
    import av
    av.CodecContext.create("h264", "r")  # a câmera do celular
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
        QMessageBox(QMessageBox.NoIcon, "VBT-Motion", T("O VBT-Motion já está aberto.")).exec()
        return 1
    try:
        log = mocap.DADOS / "mocap.log"
        if log.stat().st_size > 1_000_000:
            log.write_bytes(log.read_bytes()[-100_000:])  # o fim é o que ajuda a achar o defeito
    except OSError:
        pass

    def pegou(tipo, e, tb):  # erro na tela não derruba o rastreamento
        registra("".join(traceback.format_exception(tipo, e, tb)))
    sys.excepthook = pegou
    threading.excepthook = lambda a: pegou(a.exc_type, a.exc_value, a.exc_traceback)
    mocap.acorda_windows()
    if mocap.WINDOWS:
        import ctypes
        ctypes.windll.kernel32.CreateMutexW(None, False, "VBT-Motion")  # some quando o programa acaba de verdade: é o que o instalador espera
    j = Janela()
    j.show()
    limpa()
    antes, j.cfg["versao"] = j.cfg["versao"], mocap.VERSAO
    if antes != mocap.VERSAO:
        j.salva()
    if antes not in ("", mocap.VERSAO):
        j.avisa(T("Atualizado para a {v}", v=mocap.VERSAO), T("Suas câmeras, calibração e configurações continuam como estavam."))
    if j.cfg["avisa_versao"]:
        j.novidade()
    codigo = app.exec()
    if j.de_novo:
        trava.close()
        subprocess.Popen([sys.executable, *sys.argv[getattr(sys, "frozen", False):]])
    return codigo


if __name__ == "__main__":
    sys.exit(main())
