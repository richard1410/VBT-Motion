"""Cores, letras, sons e peças usadas por todas as telas. O desenho dos botões e campos é o do próprio Qt (Fusion)."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPalette
from PySide6.QtWidgets import QLabel, QPushButton

import mocap

# Cinza neutro de programa 3D. Cor só carrega informação: esquerda azul, direita laranja, vermelho para o que impede o uso.
FUNDO, PALCO, BOTAO, TEXTO, APAGADO, REALCE = "#444444", "#2B2B2B", "#5D5D5D", "#EEEEEE", "#BDBDBD", "#2C5A78"
ESQ, DIR, RUIM = "#62B4FF", "#FFA64D", "#74302C"
LETRA = ["Segoe UI", "Noto Sans", "DejaVu Sans"]


def veste(app):
    app.setStyle("Fusion")
    pal, P = QPalette(), QPalette
    for papel, cor in ((P.Window, FUNDO), (P.Base, PALCO), (P.AlternateBase, FUNDO), (P.Button, BOTAO), (P.Text, TEXTO), (P.WindowText, TEXTO), (P.ButtonText, TEXTO),
                       (P.BrightText, TEXTO), (P.Highlight, "#5285A6"), (P.HighlightedText, "#FFFFFF"), (P.ToolTipBase, PALCO), (P.ToolTipText, TEXTO),
                       (P.PlaceholderText, "#9A9A9A"), (P.Light, "#6E6E6E"), (P.Mid, "#383838"), (P.Dark, "#2E2E2E"), (P.Shadow, "#1C1C1C")):
        pal.setColor(papel, QColor(cor))
    for papel in (P.Text, P.WindowText, P.ButtonText):
        pal.setColor(P.Disabled, papel, QColor("#8C8C8C"))
    app.setPalette(pal)
    app.setFont(fonte(13))
    app.setWindowIcon(QIcon(str(mocap.AQUI / "mocap.ico")))


def pinta(w, **papeis):
    """Muda cores de uma peça só, sem folha de estilo, que desligaria o desenho nativo. Ex.: pinta(b, Button="#333")."""
    pal = QPalette()
    for papel, cor in papeis.items():
        pal.setColor(getattr(QPalette, papel), QColor(cor))
    w.setPalette(pal)
    return w


def fonte(px, peso=QFont.Normal):
    f = QFont()
    f.setFamilies(LETRA)
    f.setPixelSize(int(px))
    f.setWeight(peso)
    return f


def rotulo(txt="", px=13, nome=None, peso=QFont.Normal):
    r = QLabel(txt)
    r.setFont(fonte(px, peso))
    r.setWordWrap(True)
    r.setTextFormat(Qt.PlainText)
    return pinta(r, WindowText=APAGADO) if nome == "apagado" else r


def botao(txt, faz, nome=None):
    b = QPushButton(txt)
    b.clicked.connect(lambda *_: faz())
    if nome == "principal":
        pinta(b, Button=REALCE, ButtonText="#FFFFFF")
    return b
