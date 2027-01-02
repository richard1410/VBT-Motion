"""Cores, letra, sons e peças usadas por todas as telas."""
from functools import lru_cache

from PySide6.QtCore import QByteArray, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPainterPath, QPalette, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSlider, QVBoxLayout, QWidget

import mocap

# Cinza neutro de programa 3D. Cor só carrega informação: esquerda azul, direita laranja, vermelho para o que impede o uso. O que está escolhido fica branco.
FUNDO, PALCO, BOTAO, TEXTO, APAGADO = "#3B3B3B", "#262626", "#555555", "#F0F0F0", "#BDBDBD"
CAMPO, CHEIO, LINHA, CLARO, ACESO = "#2F2F2F", "#686868", "#5E5E5E", "#D9DDE2", "#EDEDED"
ESQ, DIR, RUIM = "#62B4FF", "#FFA64D", "#74302C"
LETRA = ["Atkinson Hyperlegible Next", "Segoe UI", "Noto Sans", "DejaVu Sans"]  # a primeira foi desenhada para quem enxerga pouco: I, l, 1 e O, 0 não se confundem

ESTILO = """
QPushButton, QToolButton {{ background: {BOTAO}; color: {TEXTO}; border: 1px solid #2A2A2A; border-radius: 4px; padding: 6px 15px; }}
QProgressBar {{ background: {CAMPO}; border: none; border-radius: 4px; }}
QProgressBar::chunk {{ background: {ACESO}; border-radius: 4px; }}
QPushButton:hover, QToolButton:hover {{ background: #646464; }}
QPushButton:pressed {{ background: #474747; }}
QPushButton:disabled {{ background: #434343; color: #8F8F8F; }}
QPushButton:focus, QToolButton:focus, QComboBox:focus, QLineEdit:focus, QDoubleSpinBox:focus {{ border: 1px solid #FFFFFF; }}
QPushButton[principal="true"] {{ background: {ACESO}; color: #1B1B1B; font-weight: bold; }}
QPushButton[principal="true"]:hover {{ background: #FFFFFF; }}
QPushButton[principal="true"]:focus {{ border: 2px solid #1B1B1B; padding: 5px 14px; }}
QPushButton[principal="true"]:disabled {{ background: #6B6B6B; color: #2A2A2A; }}
QPushButton[parte] {{ background: {CAMPO}; border: 1px solid #2A2A2A; border-radius: 0; padding: 7px 8px; }}
QPushButton[parte]:hover {{ background: #4A4A4A; }}
QPushButton[parte="0"] {{ border-top-left-radius: 4px; border-bottom-left-radius: 4px; }}
QPushButton[parte="9"] {{ border-top-right-radius: 4px; border-bottom-right-radius: 4px; }}
QPushButton[parte]:checked {{ background: {ACESO}; color: #1B1B1B; font-weight: bold; }}
QPushButton[parte]:focus {{ border: 1px solid #FFFFFF; }}
QPushButton[parte]:checked:focus {{ border: 2px solid #1B1B1B; }}
QToolButton {{ padding: 8px; }}
QToolButton:checked {{ background: {ACESO}; color: #1B1B1B; }}
QComboBox, QLineEdit, QDoubleSpinBox {{ background: {CAMPO}; color: {TEXTO}; border: 1px solid #2A2A2A; border-radius: 4px; padding: 6px 10px; min-height: 19px; selection-background-color: {ACESO}; selection-color: #1B1B1B; }}
QComboBox:hover, QLineEdit:hover, QDoubleSpinBox:hover {{ background: #353535; }}
QComboBox::drop-down {{ border: none; width: 28px; }}
QComboBox::down-arrow {{ image: url("{SETA}"); width: 13px; height: 13px; }}
QComboBox QAbstractItemView {{ background: {PALCO}; color: {TEXTO}; border: 1px solid #1B1B1B; outline: none; selection-background-color: {ACESO}; selection-color: #1B1B1B; }}
QComboBox QAbstractItemView::item {{ min-height: 30px; padding-left: 8px; }}
QCheckBox {{ spacing: 9px; padding: 3px 0; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border: 1px solid #8A8A8A; border-radius: 4px; background: {CAMPO}; }}
QCheckBox::indicator:hover, QCheckBox::indicator:focus {{ border: 1px solid #FFFFFF; }}
QCheckBox::indicator:checked {{ background: {ACESO}; border-color: {ACESO}; image: url("{CERTO}"); }}
QCheckBox:disabled {{ color: #8F8F8F; }}
QMenuBar {{ background: {FUNDO}; padding: 3px 4px; }}
QMenuBar::item {{ padding: 5px 11px; border-radius: 4px; background: transparent; }}
QMenuBar::item:selected {{ background: {BOTAO}; }}
QMenu {{ background: {PALCO}; border: 1px solid #1B1B1B; padding: 5px; }}
QMenu::item {{ padding: 7px 30px 7px 14px; border-radius: 4px; }}
QMenu::item:selected {{ background: {ACESO}; color: #1B1B1B; }}
QMenu::item:disabled {{ color: #8F8F8F; background: transparent; }}
QMenu::separator {{ height: 1px; background: #444444; margin: 5px 8px; }}
QToolTip {{ background: {PALCO}; color: {TEXTO}; border: 1px solid #6A6A6A; padding: 6px; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 11px; }}
QScrollBar::handle:vertical {{ background: {CHEIO}; border-radius: 4px; min-height: 40px; margin: 1px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
"""


def veste(app):
    app.setStyle("Fusion")
    pal, P = QPalette(), QPalette
    for papel, cor in ((P.Window, FUNDO), (P.Base, PALCO), (P.AlternateBase, FUNDO), (P.Button, BOTAO), (P.Text, TEXTO), (P.WindowText, TEXTO), (P.ButtonText, TEXTO),
                       (P.BrightText, TEXTO), (P.Highlight, ACESO), (P.HighlightedText, "#1B1B1B"), (P.ToolTipBase, PALCO), (P.ToolTipText, TEXTO),
                       (P.PlaceholderText, "#9A9A9A"), (P.Light, "#6E6E6E"), (P.Mid, "#383838"), (P.Dark, "#2E2E2E"), (P.Shadow, "#1C1C1C")):
        pal.setColor(papel, QColor(cor))
    for papel in (P.Text, P.WindowText, P.ButtonText):
        pal.setColor(P.Disabled, papel, QColor("#8F8F8F"))
    app.setPalette(pal)
    for x in ("Regular", "Bold"):  # sem o arquivo, vale a letra do sistema
        QFontDatabase.addApplicationFont(str(mocap.AQUI / "letra" / f"AtkinsonHyperlegibleNext-{x}.ttf"))
    app.setFont(fonte(14))
    app.setWindowIcon(QIcon(str(mocap.AQUI / "mocap.ico")))
    app.setStyleSheet(ESTILO.format(**globals(), SETA=(mocap.AQUI / "icones" / "caret-down.svg").as_posix(), CERTO=(mocap.AQUI / "icones" / "check.svg").as_posix()))


def pinta(w, **papeis):
    """Muda cores de uma peça só. Ex.: pinta(r, WindowText="#BBB")."""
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


def rotulo(txt="", px=14, nome=None, peso=QFont.Normal):
    r = QLabel(txt)
    r.setFont(fonte(px, peso))
    r.setWordWrap(True)
    r.setTextFormat(Qt.PlainText)
    return pinta(r, WindowText=APAGADO) if nome == "apagado" else r


def botao(txt, faz, nome=None):
    b = QPushButton(txt)
    b.clicked.connect(lambda *_: faz())
    if nome == "principal":
        b.setProperty("principal", True)
    return b


@lru_cache(64)
def icone(nome, cor=TEXTO, px=22):
    """Ícone da biblioteca Phosphor na cor pedida."""
    svg = (mocap.AQUI / "icones" / f"{nome}.svg").read_bytes().replace(b"currentColor", cor.encode())
    m = QPixmap(px * 2, px * 2)
    m.fill(Qt.transparent)
    p = QPainter(m)
    QSvgRenderer(QByteArray(svg)).render(p)
    p.end()
    m.setDevicePixelRatio(2)
    return m


@lru_cache(64)
def figura(nome, px):
    """Imagem da pasta `poses` já no tamanho, nítida também em tela de alta densidade."""
    m = QPixmap(str(mocap.AQUI / "poses" / f"{nome}.png")).scaled(px * 2, px * 2, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    m.setDevicePixelRatio(2)
    return m


def cabe(q):
    """Em notebook pequeno ou com letra grande, a janela para na beirada da tela e o que sobrar rola. Os botões do rodapé, última linha do desenho, ficam sempre à vista."""
    livre, dentro = q.screen().availableGeometry().size(), q.layout()
    larg, alt = livre.width() - 16, livre.height() - 40  # 40: a barra de título
    pede = dentro.totalMinimumSize()
    quer = min(max(q.width(), dentro.totalSizeHint().width()), larg)
    precisa = max(pede.height(), dentro.totalHeightForWidth(quer))
    if precisa > alt or pede.width() > larg:
        if getattr(q, "cena", None):  # o desenho cede espaço antes de a tela precisar rolar para o lado
            q.cena.setMinimumSize(180, 300)
        miolo, rola, fora, pe, m = QWidget(), QScrollArea(q), QVBoxLayout(), dentro.takeAt(dentro.count() - 1).layout(), dentro.contentsMargins()
        pe.setParent(None)
        miolo.setLayout(dentro)
        rola.setWidget(miolo)
        rola.setWidgetResizable(True)
        rola.viewport().setAutoFillBackground(False)
        miolo.setAutoFillBackground(False)
        fora.setContentsMargins(0, 0, 0, 0)
        fora.setSpacing(0)
        fora.addWidget(rola)
        quer = min(quer + rola.verticalScrollBar().sizeHint().width(), larg)
        pe.setSpacing(8)
        pe.setContentsMargins(m.left(), 12, m.right(), m.bottom())
        fora.addLayout(pe)
        q.setLayout(fora)
        rola.lower()
        q.setMinimumSize(0, 0)  # o do desenho antigo ainda valeria
    q.resize(quer, min(max(q.height(), precisa), alt))


def tubo(p, a, b, g, cor):
    """Um osso do boneco, de `a` a `b`, com a luz vindo de cima e da esquerda."""
    cor = QColor(cor)
    for c, larg, sobe in ((cor.darker(150), g, 0), (cor, g * .74, -.09), (cor.lighter(125), g * .2, -.22)):
        p.setPen(QPen(c, larg, Qt.SolidLine, Qt.RoundCap))
        d = QPointF(sobe * g, sobe * g)
        p.drawLine(a + d, b + d)


def bola(p, a, raio):
    """Marcador branco de traje de captura."""
    p.setPen(QPen(QColor(PALCO), max(1., raio * .26)))
    p.setBrush(QColor("#FFFFFF"))
    p.drawEllipse(a, raio, raio)


class Barra(QSlider):
    """Barra que se enche ao arrastar, com o nome e o valor escritos dentro, como nos programas 3D."""

    def __init__(self, nome, lim, valor, texto, muda):
        super().__init__(Qt.Horizontal)
        self.nome, self.texto = nome, texto
        self.setRange(*lim)
        self.setValue(valor)
        self.setAccessibleName(nome)
        self.setAccessibleDescription(texto(valor))
        self.setFixedHeight(34)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.SizeHorCursor)
        self.valueChanged.connect(lambda x: (self.setAccessibleDescription(texto(x)), muda(x)))

    def wheelEvent(self, e):
        e.ignore()  # rolar a tela não pode mudar um ajuste

    def _vai(self, e):
        k = (e.position().x() - 3) / max(1, self.width() - 6)
        self.setValue(round(self.minimum() + min(1, max(0, k)) * (self.maximum() - self.minimum())))

    def mousePressEvent(self, e):
        self._vai(e)

    def mouseMoveEvent(self, e):
        self._vai(e)

    def mouseReleaseEvent(self, e):
        pass

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r, c = QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), QPainterPath()
        c.addRoundedRect(r, 4, 4)
        p.fillPath(c, QColor(CAMPO))
        p.save()
        p.setClipPath(c)
        x = r.width() * (self.value() - self.minimum()) / max(1, self.maximum() - self.minimum())
        p.fillRect(QRectF(r.x(), r.y(), x, r.height()), QColor(CHEIO if self.isEnabled() else "#444444"))
        if x > 4:  # no mínimo, o risco pareceria uma borda torta
            p.fillRect(QRectF(r.x() + min(x - 1, r.width() - 2), r.y(), 2, r.height()), QColor("#A8A8A8" if self.isEnabled() else "#666666"))
        p.restore()
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor("#FFFFFF" if self.hasFocus() else "#2A2A2A"), 1))
        p.drawPath(c)
        p.setPen(QColor(TEXTO if self.isEnabled() else "#8F8F8F"))
        dentro = r.adjusted(12, 0, -12, 0)
        p.setFont(fonte(14, QFont.Bold))
        valor = self.texto(self.value())
        p.drawText(dentro, Qt.AlignVCenter | Qt.AlignRight, valor)
        larg = p.fontMetrics().horizontalAdvance(valor)
        p.setFont(fonte(14))
        p.drawText(dentro, Qt.AlignVCenter | Qt.AlignLeft, p.fontMetrics().elidedText(self.nome, Qt.ElideRight, int(dentro.width() - larg - 10)))


class Opcoes(QWidget):
    """Duas a quatro escolhas curtas lado a lado, todas à vista. {valor: texto}"""
    mudou = Signal(object)

    def __init__(self, nome, itens, atual, muda=lambda v: None):
        super().__init__()
        h, self.grupo, self.botoes = QHBoxLayout(self), QButtonGroup(self), {}
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        for i, (v, t) in enumerate(itens.items()):
            b = QPushButton(t)
            b.setCheckable(True)
            b.setAccessibleName(f"{nome}: {t}")
            b.setProperty("parte", "0" if not i else "9" if i == len(itens) - 1 else "5")
            b.setChecked(v == atual)
            b.clicked.connect(lambda _, v=v: (muda(v), self.mudou.emit(v)))
            self.grupo.addButton(b)
            self.botoes[v] = b
            h.addWidget(b, 1)
        if not self.grupo.checkedButton():
            next(iter(self.botoes.values())).setChecked(True)

    def valor(self):
        return next(v for v, b in self.botoes.items() if b.isChecked())

    def escolhe(self, v):
        self.botoes[v].click()


def campo(v, nome, w, dica=None):
    """Nome em cima, controle embaixo. Devolve a peça inteira, para poder esconder."""
    q = QWidget()
    c = QVBoxLayout(q)
    c.setContentsMargins(0, 0, 0, 0)
    c.setSpacing(5)
    if nome:
        c.addWidget(rotulo(nome))
    c.addWidget(w) if isinstance(w, QWidget) else c.addLayout(w)
    if dica:
        c.addWidget(rotulo(dica, 13, "apagado"))
    v.addWidget(q)
    return q


def secao(v, titulo):
    if v.count():
        v.addSpacing(14)
    v.addWidget(rotulo(titulo, 17, peso=QFont.Bold))
