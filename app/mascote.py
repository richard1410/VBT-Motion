"""O boneco que faz companhia na tela cheia, só quando sobra um canto: deitado no chão da tela ou de pé, encostado na beirada."""
import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPen

from visual import CLARO, DIR, ESQ, bola, tubo

# Pontos com o chão em y=0 e a parede em x=0: o ombro, c cotovelo, m mão, q quadril, j joelho, t tornozelo, p ponta do pé; rosto são orelha, nariz e orelha.
DEITADO = dict(tam=(330, 112), rosto=[(24, -72), (44, -72), (53, -89)],
               e=dict(o=(88, -86), c=(120, -55), m=(107, -9), q=(172, -45), j=(214, -88), t=(238, -22), p=(258, -8)),
               d=dict(o=(63, -43), c=(38, -8), m=(27, -52), q=(162, -12), j=(230, -13), t=(296, -10), p=(313, -20)))
EM_PE = dict(tam=(98, 292), rosto=[(14, -274), (41, -266), (39, -277)],
             e=dict(o=(27, -228), c=(57, -197), m=(29, -192), q=(34, -143), j=(56, -76), t=(66, -11), p=(88, -6)),
             d=dict(o=(11, -230), c=(28, -187), m=(65, -205), q=(27, -141), j=(82, -104), t=(9, -91), p=(4, -68)))


def _pose(deitado, t):
    """A pose no instante t (s): respira devagar e, de vez em quando, balança um pé."""
    P = DEITADO if deitado else EM_PE
    ar, bate = np.sin(t * 1.5), max(0, np.sin(t * .35)) * np.sin(t * 6) * 5
    e, d = ({k: np.array(v, float) for k, v in P[l].items()} for l in "ed")
    rosto = np.array(P["rosto"], float) + (0, -ar)
    for m in (e, d):
        m["o"] = m["o"] + (0, -ar)
    e["c"] = e["c"] + (0, -.6 * ar)
    e["p"] = e["p"] + (0, min(bate, 0))
    return rosto, e, d


def desenha(p, r, deitado, t):
    """Desenha com o pé da imagem no pé de `r` e a parede na esquerda."""
    esc = r.height() / (DEITADO if deitado else EM_PE)["tam"][1]
    rosto, e, d = _pose(deitado, t)
    lugar = lambda q: QPointF(r.x() + (q[0] + (5 if deitado else 0)) * esc, r.bottom() + (q[1] - 5) * esc)

    osso = lambda a, b, g, cor: tubo(p, lugar(a), lugar(b), g * esc, cor)
    marca = lambda a, raio: bola(p, lugar(a), raio * esc)

    def perna(m, cor):
        for a, b, g in (("q", "j", 9), ("j", "t", 7.6), ("t", "p", 6)):
            osso(m[a], m[b], g, cor)
        for k, raio in (("j", 4.4), ("t", 4), ("p", 3.2)):
            marca(m[k], raio)

    def braco(m, cor):
        osso(m["o"], m["c"], 8, cor)
        osso(m["c"], m["m"], 6.8, cor)
        for k, raio in (("o", 4.6), ("c", 4.2), ("m", 6)):
            marca(m[k], raio)
    longe, perto = ((d, DIR), (e, ESQ)) if deitado else ((e, ESQ), (d, DIR))
    perna(*longe)
    braco(*longe)
    for a, b in ((e["o"], d["o"]), (e["q"], d["q"]), (e["o"], e["q"]), (d["o"], d["q"])):
        osso(a, b, 7, CLARO)
    p.setPen(QPen(QColor(CLARO), 4.5 * esc, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    p.drawPolyline([lugar(q) for q in rosto])
    for q in rosto:
        marca(q, 4.8)
    perna(*perto)
    marca(perto[0]["q"], 4.6)
    braco(*perto)


def canto(tela, texto, imagens):
    """(onde, deitado) no maior tamanho que não encosta em nada, ou None se não sobra canto. Tela deitada, boneco deitado."""
    deitado = tela.width() >= tela.height()
    w, h = (DEITADO if deitado else EM_PE)["tam"]
    maior = tela.height() * (.24 if deitado else .3)
    for chao in (tela.bottom(), texto.top()):  # legenda comprida não deixa lugar no chão: ele sobe nela
        for k in np.linspace(1, .4, 13):
            r = QRectF(0, chao - maior * k, maior * k * w / h, maior * k)
            if r.height() >= 90 and not any(r.adjusted(0, -10, 14, -1).intersects(o) for o in (texto, *imagens)):
                return r, deitado
    return None
