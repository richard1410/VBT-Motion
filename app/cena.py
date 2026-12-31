"""A sala em 3D das telas de ajuste: chão, monitor, câmeras e um corpo que mostra o que cada opção faz. Metros; x para a direita de quem joga, y para cima, z para o monitor."""
import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QTransform
from PySide6.QtWidgets import QSizePolicy, QWidget

import mocap
from idioma import T, dec
from visual import APAGADO, CLARO, DIR, ESQ, LINHA, PALCO, TEXTO, bola, fonte, tubo

V = lambda *a: np.array(a, float)
frente = lambda graus: V(-np.sin(np.radians(graus)), 0, np.cos(np.radians(graus)))  # girar para a esquerda é positivo
lado = lambda graus: V(np.cos(np.radians(graus)), 0, np.sin(np.radians(graus)))


def suave(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def pessoa(t=0., tronco=0., cabeca=0., passo=None, inclina=(0., 0.), sentado=False, maos=None):
    """{junta: xyz} de alguém de 1,70 m. `passo`: fase da marcha em voltas. `maos`: onde está cada mão, ou None para os braços soltos na frente do corpo."""
    ar = .006 * np.sin(t * 1.6)
    baixo, meio = .3 if sentado else 0., tronco * (0. if sentado else .35)
    sobe = [max(0., np.sin(2 * np.pi * passo + l * np.pi)) if passo is not None else 0. for l in (0, 1)]
    quadril = V(0, .93 - baixo * 1.55, 0)
    leva = V(inclina[0], 0, inclina[1])
    peito = quadril + V(0, .5 + ar, 0) + leva
    J = dict(cabeca=peito + V(0, .24, .03) + leva * .3)
    for l, s in ((0, -1), (1, 1)):
        q = J["quadril", l] = quadril + lado(meio) * s * .1
        o = J["ombro", l] = peito + lado(tronco) * s * .19
        pe = V(s * .14, .07, .02) if not sentado else V(s * .13, .07, .46)
        joelho = (q + pe) / 2 + V(s * .015, 0, .05) if not sentado else V(s * .13, .47, .44)
        joelho, pe = joelho + V(0, .13, .24) * sobe[l], pe + V(0, .28, .02) * sobe[l]
        J["joelho", l], J["pe", l], J["ponta", l] = joelho, pe, pe + V(s * .03, -.045, .15 if not sobe[l] else .12)
        solta = o + V(0, -.3, 0) + lado(tronco) * s * .05 + frente(tronco) * (.3 + (.1 * (sobe[1 - l] - sobe[l]) if passo is not None else 0.))
        m = J["mao", l] = solta if maos is None or maos[l] is None else np.asarray(maos[l], float)
        r = m - o
        d = np.linalg.norm(r)
        sobra = np.sqrt(max(.29 ** 2 - (min(d, .56) / 2) ** 2, 0))
        fora = lado(tronco) * s * .45 + V(0, -1, 0) - frente(tronco) * .25  # o cotovelo cai para baixo e para fora
        fora = fora - r * (fora @ r) / max(d * d, 1e-6)
        J["cotovelo", l] = o + r / 2 + fora / np.linalg.norm(fora) * sobra
    c = J["cabeca"]
    J["orelha", 0], J["orelha", 1], J["nariz"] = c - lado(cabeca) * .085 + V(0, .03, 0), c + lado(cabeca) * .085 + V(0, .03, 0), c + frente(cabeca) * .11
    return J


class Cena(QWidget):
    """Quem herda diz o que desenhar em `monta(p)`. Nada aqui recebe clique: é só para ver."""
    olho, alvo, foco = V(1.15, 2.15, -3.), V(0, .85, .45), 1.35
    volta = None

    def __init__(self, dona):
        super().__init__()
        self.dona, self.diz, self.t0 = dona, "", mocap.relogio()
        self.setMinimumSize(380, 380)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.passo = QTimer(self, interval=33)
        self.passo.timeout.connect(self.update)
        self.passo.start()

    def t(self):
        return mocap.relogio() - self.t0

    def motor(self):
        s = self.dona.sessao
        return s if isinstance(s, mocap.Motor) and s.corpo.pronto and s.d and not s.pausa else None

    # --- câmera
    def _mira(self):
        z = self.alvo - self.olho
        z = z / np.linalg.norm(z)
        x = np.cross(V(0, 1, 0), z)
        x /= np.linalg.norm(x)
        self.eixos = np.stack([x, np.cross(z, x), z])
        self.lente = self.foco * min(self.height(), self.width() * 1.1)

    def ve(self, q):
        """(ponto na tela, pixels por metro ali)"""
        x, y, z = self.eixos @ (np.asarray(q, float) - self.olho)
        k = self.lente / max(z, .1)
        return QPointF(self.width() / 2 + x * k, self.height() / 2 - y * k), k

    def longe(self, q):
        return float(self.eixos[2] @ (np.asarray(q, float) - self.olho))

    def area(self, pontos):
        return QPolygonF([self.ve(q)[0] for q in pontos])

    # --- peças
    def chao(self, p, anda=0., gira=0.):
        """Quadriculado de meio metro que some ao longe. `anda` e `gira` mexem o chão em vez da pessoa, como o jogo faz."""
        c, s = np.cos(np.radians(gira)), np.sin(np.radians(gira))
        leva = lambda x, z: V(x * c - z * s, 0, x * s + z * c)
        desl = -(anda % .5)
        for i in range(-7, 8):
            for a, b in (((i * .5, -3.5), (i * .5, 3.5)), ((-3.5, i * .5 + desl), (3.5, i * .5 + desl))):
                for k in range(7):
                    u, v = (leva(*(np.array(a) + (np.array(b) - a) * x)) for x in (k / 7, (k + 1) / 7))
                    r = np.hypot(*((u + v) / 2)[[0, 2]] - (0, .3))
                    if r < 3 and min(self.longe(u), self.longe(v)) > .3:
                        cor = QColor(LINHA)
                        cor.setAlphaF(float(np.clip(1.15 - r / 2.6, 0, 1)))
                        p.setPen(QPen(cor, 1.2))
                        p.drawLine(self.ve(u)[0], self.ve(v)[0])

    def leque(self, p, de, ate, raio, cor, alfa, dentro=.32):
        """Fatia de rosca pintada no chão, de `de` a `ate` graus."""
        g = np.linspace(de, ate, max(3, int(abs(ate - de) / 3)))
        cor = QColor(cor)
        cor.setAlphaF(alfa)
        p.setPen(Qt.NoPen)
        p.setBrush(cor)
        p.drawPolygon(self.area([frente(a) * raio for a in g] + [frente(a) * dentro for a in g[::-1]]))

    def corpo(self, p, J, apaga=(), so=None):
        """O mesmo desenho do rastreamento: azul é a esquerda, laranja é a direita. `apaga`: partes que não contam."""
        for r, alfa in ((.36, 40), (.27, 60), (.18, 70)):  # sombra
            meio = (J["pe", 0] + J["pe", 1]) / 2
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, alfa))
            p.drawPolygon(self.area([V(meio[0] + r * np.cos(a), 0, meio[2] + .06 + r * .7 * np.sin(a)) for a in np.linspace(0, 2 * np.pi, 28)]))
        fila = []

        def osso(a, b, g, cor):
            fila.append((self.longe((J[a] + J[b]) / 2), lambda: tubo(p, self.ve(J[a])[0], self.ve(J[b])[0], g * self.ve((J[a] + J[b]) / 2)[1], cor)))

        def marca(a, r):
            fila.append((self.longe(J[a]) - .05, lambda: bola(p, self.ve(J[a])[0], r * self.ve(J[a])[1])))
        for l, cor in ((0, ESQ), (1, DIR)):
            for a, b, g, some in (("quadril", "joelho", .062, "pernas"), ("joelho", "pe", .052, "pernas"), ("pe", "ponta", .042, "pernas"),
                                  ("ombro", "cotovelo", .054, ("braco", l)), ("cotovelo", "mao", .046, ("braco", l))):
                osso((a, l), (b, l), g, "#5A5A5A" if some in apaga else cor)
            for a, r in (("quadril", .03), ("joelho", .03), ("pe", .027), ("ponta", .02), ("ombro", .031), ("cotovelo", .028), ("mao", .042)):
                marca((a, l), r)
            osso(("ombro", l), ("quadril", l), .048, CLARO)
            osso(("orelha", l), "nariz", .034, CLARO)
            marca(("orelha", l), .032)
        for a in ("ombro", "quadril"):
            osso((a, 0), (a, 1), .048, CLARO)
        marca("nariz", .032)
        for _, faz in sorted(fila, key=lambda x: -x[0]):
            faz()

    def monitor(self, p, pan, meio=V(0, 1.12, 1.55), larg=1.25):
        """O monitor com o jogo dentro. `pan`: para onde a visão aponta, em graus."""
        alt, borda = larg * .5625, .028
        q = lambda x, y: meio + V(x * larg / 2, y * alt / 2, 0)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#1B1B1B"))
        p.drawPolygon(self.area([V(-.2, 0, 1.62), V(.2, 0, 1.62), V(.26, 0, 1.85), V(-.26, 0, 1.85)]))
        p.setBrush(QColor("#4B4B4B"))
        pe = meio[1] - alt / 2
        p.drawPolygon(self.area([V(-.045, pe, 1.6), V(.045, pe, 1.6), V(.06, 0, 1.7), V(-.06, 0, 1.7)]))
        b = [meio + V(x * (larg / 2 + borda), y * (alt / 2 + borda), .03) for x, y in ((-1, 1), (1, 1), (1, -1), (-1, -1))]
        p.setPen(QPen(QColor("#4B4B4B"), 5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(QColor("#4B4B4B"))
        p.drawPolygon(self.area(b))
        t = QTransform()
        if not QTransform.quadToQuad(QPolygonF([QPointF(0, 0), QPointF(320, 0), QPointF(320, 180), QPointF(0, 180)]), self.area([q(-1, 1), q(1, 1), q(1, -1), q(-1, -1)]), t):
            return
        p.save()
        p.setTransform(t, True)
        p.setClipRect(QRectF(0, 0, 320, 180))
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        volta = QPixmap(str(mocap.AQUI / "poses" / "campo.jpg")) if self.volta is None else self.volta  # 360 graus de um campo de verdade
        self.volta = volta
        x = 160 + ((pan + 180) % 360 - 180) * 1296 / 360
        for k in (-1, 0, 1):
            p.drawPixmap(QRectF(x - 648 + k * 1296, 0, 1296.5, 180), volta, QRectF(volta.rect()))
        p.restore()

    def camera(self, p, q, para, cor):
        """Webcam num tripé, com o que ela enxerga."""
        d = para - q
        d = d / np.linalg.norm(d)
        x = np.cross(V(0, 1, 0), d)
        x /= np.linalg.norm(x)
        y = np.cross(d, x)
        p.setPen(QPen(QColor("#6A6A6A"), 2.5, Qt.SolidLine, Qt.RoundCap))
        for a in (0, 2.1, 4.2):
            p.drawLine(self.ve(q - V(0, .1, 0))[0], self.ve(V(q[0] + .3 * np.cos(a), 0, q[2] + .3 * np.sin(a)))[0])
        longe = np.linalg.norm(para - q) * .92
        cantos = [q + d * longe + x * a * .62 * longe * .75 + y * b * .42 * longe * .75 for a, b in ((-1, 1), (1, 1), (1, -1), (-1, -1))]
        fraca = QColor(cor)
        fraca.setAlphaF(.09)
        p.setBrush(fraca)
        p.setPen(Qt.NoPen)
        for a, b in zip(cantos, cantos[1:] + cantos[:1]):
            p.drawPolygon(self.area([q, a, b]))
        fraca.setAlphaF(.55)
        p.setPen(QPen(fraca, 1.4))
        p.setBrush(Qt.NoBrush)
        for a in cantos:
            p.drawLine(self.ve(q)[0], self.ve(a)[0])
        p.drawPolygon(self.area(cantos))
        c = [q + x * a * .1 + y * b * .06 + d * e for e in (-.07, .05) for a, b in ((-1, 1), (1, 1), (1, -1), (-1, -1))]
        faces = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (3, 2, 6, 7), (0, 3, 7, 4), (1, 2, 6, 5)]
        for f in sorted(faces, key=lambda f: -self.longe(np.mean([c[i] for i in f], 0))):
            n = np.cross(c[f[1]] - c[f[0]], c[f[2]] - c[f[0]])
            p.setPen(QPen(QColor(PALCO), 1))
            p.setBrush(QColor(cor).darker(int(100 + 55 * (1 - abs(n[1]) / np.linalg.norm(n)))))
            p.drawPolygon(self.area([c[i] for i in f]))

    def texto(self, p, q, txt, px=14, peso=QFont.Normal, cor=TEXTO, dx=0, dy=0):
        """Letra sempre de frente, presa a um lugar da sala."""
        u = (self.ve(q)[0] if isinstance(q, np.ndarray) else q) + QPointF(dx, dy)
        p.setFont(fonte(px, peso))
        r = QRectF(p.fontMetrics().boundingRect(txt))
        r.moveCenter(u)
        r.moveLeft(float(np.clip(r.x(), 8, max(8, self.width() - r.width() - 8))))
        p.setPen(QColor(cor))
        p.drawText(r.adjusted(-4, -2, 4, 2), Qt.AlignCenter, txt)

    def legenda(self, p, txt):
        p.setPen(QColor(TEXTO))
        p.setFont(fonte(17, QFont.DemiBold))
        p.drawText(QRectF(16, self.height() - 58, self.width() - 32, 48), Qt.AlignCenter | Qt.TextWordWrap, txt)
        if txt != self.diz:
            self.diz = txt
            self.setAccessibleName(txt)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = QPainterPath()
        c.addRoundedRect(QRectF(self.rect()), 5, 5)
        p.setClipPath(c)
        p.fillRect(self.rect(), QColor(PALCO))
        self._mira()
        self.monta(p)


class SalaVirar(Cena):
    """Você de costas, o monitor na frente e, no chão, até onde dá para girar sem a visão virar. Sem calibração, o boneco ensina."""

    def __init__(self, dona):
        super().__init__(dona)
        self.pan = self.chegou = self.ant = 0.

    def _aula(self, t):
        """Alguém fazendo o movimento: gira, segura, volta e, se andar com o corpo estiver ligado, anda. -> tronco, cabeça, virando, andando"""
        c = self.dona.cfg
        anda = c["andar"] != "nao"
        t %= 7 + 4 * anda
        k = suave((t - .8) / .9) - suave((t - 5) / .9)
        g = -k * (c["virar_de"] + 22) if c["virar"] != "nao" else 0.
        passa = max(0., abs(g) - c["virar_de"])
        return (g if c["virar"] == "corpo" else g * .2, g if c["virar"] == "cabeca" else 0., np.sign(g) * min(passa / 20, 1) * c["virar_vel"], (0., 1. if anda and t > 7.4 else 0.))

    def monta(self, p):
        c, m, t = self.dona.cfg, self.motor(), self.t()
        dt, self.ant = min(t - self.ant, .1), t
        if m:
            x = m.conforto
            tronco, cabeca, vira, anda = x.tronco, x.cabeca, x.vira, x.anda
        else:
            tronco, cabeca, vira, anda = self._aula(t)
        self.pan, self.chegou = self.pan + vira * dt, self.chegou + anda[1] * dt * 1.1
        manda = cabeca if c["virar"] == "cabeca" else tronco
        self.chao(p, self.chegou)
        self.monitor(p, self.pan + cabeca * c["giro_cabeca"])
        de = c["virar_de"]
        if c["virar"] != "nao":
            self.leque(p, -de, de, 1.15, "#FFFFFF", .1)
            for s in (-1, 1):  # a beirada acende do lado que está virando
                quente = vira * s > 0
                self.leque(p, s * de, s * (de + 5), 1.15, "#FFFFFF", .95 if quente else .32)
                if quente:
                    for k in range(3):  # divisas correndo para o lado da virada
                        a = s * (de + 14 + k * 11)
                        self.leque(p, a, a + s * 5, 1.1, "#FFFFFF", .25 + .6 * max(0., np.sin(t * 7 - k * 1.1)), .8)
            self.leque(p, manda - 1.6, manda + 1.6, 1.25, "#FFFFFF", .9)
        inclina = (0., 0.)
        if any(anda) and c["andar"] == "inclinar":
            inclina = (anda[0] * .16, anda[1] * .16)
        self.corpo(p, pessoa(t, float(np.clip(tronco, -80, 80)), float(np.clip(cabeca, -80, 80)), t * 1.1 if any(anda) and c["andar"] == "marchar" else None, inclina, c["modo"] == "tronco"))
        if m:
            diz = T("Virando para a esquerda") if vira > 0 else T("Virando para a direita") if vira < 0 else T("Andando") if any(anda) else T("Parado")
        elif c["virar"] == "nao" and c["andar"] == "nao":
            diz = T("Virar e andar com o corpo estão desligados")
        elif any(anda):
            diz = T("Marche no lugar para andar") if c["andar"] == "marchar" else T("Incline o corpo para andar")
        else:
            diz = {"corpo": T("Gire o tronco, sem tirar os olhos da tela"), "cabeca": T("Gire a cabeça para a visão virar")}.get(c["virar"], T("Parado"))
        self.legenda(p, diz)


class SalaCameras(Cena):
    """Onde pôr as duas câmeras, com alguém andando devagar entre elas."""
    olho, alvo, foco = V(-2.9, 3.4, -3.3), V(.75, .45, 1.05), 1.32
    CORES = "#78C4EB", "#F0B0C8"  # azul na frente e rosa ao lado, como no desenho do guia: laranja é a mão direita

    def monta(self, p):
        t = self.t() * .55
        self.setAccessibleName(T("Desenho da sala: uma câmera na sua frente e outra a 60 graus para a direita, as duas a cerca de dois metros e meio"))
        self.chao(p)
        um, dois = V(0, 1.25, 2.5), frente(-60) * 2.5 + V(0, 1.25, 0)
        for g in (0, -60):
            for k in range(12):
                self.leque(p, g - .5, g + .5, .5 + k * .165 + .09, "#FFFFFF", .5, .5 + k * .165)
        self.leque(p, 0, -60, .98, "#FFFFFF", .55, .95)
        x, z = .22 * np.sin(t), .16 * np.sin(2 * t)
        J = {k: v + V(x, 0, z) for k, v in pessoa(self.t(), 25 * np.cos(t), 25 * np.cos(t), self.t() * .8).items()}
        for q, cor in zip((um, dois), self.CORES):
            self.camera(p, q, V(0, .95, 0), cor)
        self.corpo(p, J)
        self.texto(p, frente(-52) * 1.3, "60°", 19, QFont.DemiBold, dx=12)
        self.texto(p, um + V(0, .3, 0), T("Câmera 1, na sua frente"), 14, QFont.DemiBold)
        self.texto(p, dois + V(0, .3, 0), T("Câmera 2, à direita"), 14, QFont.DemiBold)
        self.texto(p, frente(0) * 1.75, f"{dec(2.5)} m", 13, cor=APAGADO, dx=-26)


class CorpoSensores(Cena):
    """O corpo com os lugares onde dá para prender sensor, e quem está em cada um."""
    olho, alvo, foco = V(0, 1.25, -3.6), V(0, .86, 0), 1.68

    def __init__(self, dona):
        super().__init__(dona)
        self.usados = {}  # parte -> (nome, funcionando, mexendo)

    def monta(self, p):
        self.chao(p)
        J = pessoa(self.t(), maos=(V(-.42, .92, .05), V(.42, .92, .05)))
        self.corpo(p, J)
        meio = lambda a, b: (J[a] + J[b]) / 2
        onde = dict(cabeca=J["cabeca"], peito=meio(("ombro", 0), ("ombro", 1)) + V(0, -.12, 0), quadril=meio(("quadril", 0), ("quadril", 1)))
        for l, s in enumerate("ed"):
            onde |= {"coxa_" + s: meio(("quadril", l), ("joelho", l)), "canela_" + s: meio(("joelho", l), ("pe", l)), "pe_" + s: J["pe", l], "mao_" + s: J["mao", l],
                     "braco_" + s: meio(("ombro", l), ("cotovelo", l)), "antebraco_" + s: meio(("cotovelo", l), ("mao", l))}
        letreiros = {-1: [], 1: []}
        for k, q in onde.items():
            u, uso = self.ve(q)[0], self.usados.get(k)
            if not uso:
                p.setPen(QPen(QColor(PALCO), 5))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(u, 9, 9)
                p.setPen(QPen(QColor("#E8E8E8"), 1.6, Qt.DotLine))
                p.drawEllipse(u, 9, 9)
                continue
            nome, bom, mexe = uso
            p.setPen(QPen(QColor(PALCO), 3))  # a caixinha do tracker
            p.setBrush(QColor("#FFFFFF" if bom else "#8A8A8A"))
            r = 12 + (2.5 * abs(np.sin(self.t() * 9)) if mexe else 0)
            p.drawRoundedRect(QRectF(u.x() - r, u.y() - r * .8, 2 * r, 1.6 * r), 4, 4)
            letreiros[-1 if q[0] < 0 or (q[0] == 0 and len(letreiros[-1]) <= len(letreiros[1])) else 1].append((u, nome, bom))
        for s, itens in letreiros.items():
            y = -99
            for u, nome, bom in sorted(itens, key=lambda i: i[0].y()):
                y = max(u.y(), y + 24)
                p.setFont(fonte(14, QFont.DemiBold))
                larg = self.width() * .27
                nome = p.fontMetrics().elidedText(nome, Qt.ElideRight, int(larg))
                fim = QPointF(self.width() / 2 + s * self.width() * .235, y)
                p.setPen(QPen(QColor("#FFFFFF" if bom else APAGADO), 1.4))
                p.drawPolyline([u + QPointF(s * 14, 0), QPointF(fim.x() - s * 12, y), QPointF(fim.x() - s * 4, y)])
                p.drawText(QRectF(fim.x() if s > 0 else fim.x() - larg, y - 12, larg, 24), Qt.AlignVCenter | (Qt.AlignLeft if s > 0 else Qt.AlignRight), nome)


class Exemplo(Cena):
    """O corpo mostrando o que o ajuste em que a pessoa mexeu por último faz."""
    olho, alvo, foco = V(.7, 1.55, -2.7), V(0, .86, .1), 1.5

    def __init__(self, dona):
        super().__init__(dona)
        self.o_que, self.rastro = "maos", []

    def mostra(self, o_que):
        if o_que != self.o_que:
            self.o_que, self.rastro, self.t0 = o_que, [], mocap.relogio()

    def _trilha(self, p, pontos, cor, larg):
        p.setBrush(Qt.NoBrush)
        for k, (a, b) in enumerate(zip(pontos, pontos[1:])):
            q = QColor(cor)
            q.setAlphaF((k + 1) / len(pontos))
            p.setPen(QPen(q, larg, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(self.ve(a)[0], self.ve(b)[0])

    def _relogio(self, p, q, k, r=34):
        u = self.ve(q)[0]
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 60), 5))
        p.drawEllipse(u, r, r)
        p.setPen(QPen(QColor("#FFFFFF"), 5, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(QRectF(u.x() - r, u.y() - r, 2 * r, 2 * r), 90 * 16, -int(360 * 16 * np.clip(k, 0, 1)))

    def monta(self, p):
        c, t, o = self.dona.cfg, self.t(), self.o_que
        sentado, sem = c["modo"] == "tronco", c["ausentes"]
        l = 0 if "braco_d" in sem or (o == "alcance" and c["alcance_lado"] == "e") else 1  # a mão que mostra
        s = 1 if l else -1
        base = V(s * .36, (1.28 if not sentado else .85), .3)
        apaga = {("braco", i) for i, b in enumerate(("braco_e", "braco_d")) if b in sem} | ({"pernas"} if sentado else set())
        maos, extra, diz = [None, None], None, ""
        if o == "tremor":
            volta = V(.13 * np.cos(t * 1.7), .13 * np.sin(t * 1.7), 0)
            treme = V(*(sum(np.sin(t * f + g * k) for f, g in ((31, 1), (43, 2), (57, 5))) * .014 for k in (1, 2, 3)))
            maos[l] = base + volta + treme
            self.rastro = (self.rastro + [(maos[l], base + volta + treme * (1 - c["tremor"] / 108))])[-46:]
            extra = lambda: (self._trilha(p, [a for a, _ in self.rastro], "#8E8E8E", 1.6), self._trilha(p, [b for _, b in self.rastro], DIR if l else ESQ, 5))
            diz = T("Cinza é a sua mão. Colorido é o que o jogo recebe")
        elif o == "alcance":
            ombro = pessoa(t, sentado=sentado)["ombro", l]
            maos[l] = ombro + V(s * .16, .02, .26 + .05 * np.sin(t * 1.6))
            longe = ombro + (maos[l] - ombro) * c["alcance"]
            extra = lambda: (self._trilha(p, [maos[l] + (longe - maos[l]) * k for k in np.linspace(0, 1, 12)], "#FFFFFF", 3), bola(p, self.ve(longe)[0], .06 * self.ve(longe)[1]))
            diz = T("A bola branca é a mão no jogo. Ela vai {x} vezes mais longe", x=dec(c['alcance'])) if c["alcance"] > 1 else T("A mão no jogo vai até onde a sua vai")
        elif o == "brusco":
            k = t % 2.6
            pulo = np.exp(-((k - 1.3) / .09) ** 2) * V(s * .18, .3, 0)
            maos[l] = base + pulo
            fica = {0: 1., 1.5: .45, .7: .15}.get(c["brusco"], .5)
            self.rastro = (self.rastro + [(maos[l], base + pulo * fica)])[-30:]
            extra = lambda: (self._trilha(p, [a for a, _ in self.rastro], "#8E8E8E", 1.6), self._trilha(p, [b for _, b in self.rastro], DIR if l else ESQ, 5))
            diz = T("Cinza é o susto da mão. Colorido é o que o jogo recebe")
        elif o == "parado":
            maos[l] = base
            s_, k = c["clique_parado_s"], t % ((c["clique_parado_s"] or 1) + 1.2)
            if s_:
                extra = lambda: self._relogio(p, base, k / s_)
                diz = T("Clique!") if k > s_ else T("Mão parada: o círculo enche e clica")
            else:
                diz = T("Desligado. Escolha um tempo para clicar só parando a mão")
        elif o == "tempo":
            falta = c["contagem_s"] - t % (c["contagem_s"] + 1.5)
            extra = lambda: self.texto(p, QPointF(self.width() * .8, self.height() * .3), str(max(0, int(np.ceil(falta)))), 84, QFont.Bold)
            diz = T("O tempo que você tem para chegar no lugar depois de apertar Calibrar")
        elif o == "interruptor":
            aperta = t % 1.6 < .35
            mesa = V(s * .32, .98 if not sentado else .62, .42)
            maos[l] = mesa + V(0, .07 if aperta else .19, 0)

            def extra():
                aro = lambda y, r: self.area([mesa + V(r * np.cos(a), y, r * np.sin(a)) for a in np.linspace(0, 6.3, 30)])
                p.setPen(Qt.NoPen)
                for y, r, cor in ((-.05, .15, "#565656"), (.0 if aperta else .035, .11, "#FFFFFF" if aperta else "#C9C9C9")):
                    p.setBrush(QColor(cor).darker(150))
                    p.drawPolygon(aro(y - .03, r))
                    p.setBrush(QColor(cor))
                    p.drawPolygon(aro(y, r))
            diz = T("Um botão grande já basta para jogar")
        elif o == "descanso":
            k = suave(np.sin(t * .9) * .5 + .5)
            alto = 1.95 if not sentado else 1.5
            maos = [V(-.12 - .25 * (1 - k), alto - .75 * (1 - k), .1), V(.12 + .25 * (1 - k), alto - .75 * (1 - k), .1)]
            diz = T("De tempos em tempos, um lembrete para esticar o corpo") if c["descanso_min"] else T("Sem lembrete de descanso")
        elif o == "luz":
            if c["luz"] and t % 1.8 < .3:
                extra = lambda: (p.setBrush(Qt.NoBrush), p.setPen(QPen(QColor("#FFFFFF"), 22)), p.drawRect(self.rect()))
            diz = T("Cada som também acende a borda da tela") if c["luz"] else T("Os avisos são só com som")
        elif o == "letras":
            extra = lambda: self.texto(p, QPointF(self.width() * .5, 58), "Aa", 38 * c["tamanho"] / 100, QFont.DemiBold)
            diz = T("As letras mudam ao fechar esta tela")
        else:
            diz = (T("Sentado: as pernas não contam") if sentado else T("Só o braço que você usa conta") if sem else T("Todos os botões ficam na mão direita") if c["mao_unica"]
                   else T("Corpo inteiro, com as duas mãos"))
        self.chao(p)
        for i in (0, 1):
            if ("braco", i) in apaga:
                maos[i] = None
        if sentado:  # cadeira de rodas, vista de trás
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#4E4E4E"))
            p.drawPolygon(self.area([V(-.23, .44, -.16), V(.23, .44, -.16), V(.23, .44, .3), V(-.23, .44, .3)]))
        self.corpo(p, pessoa(t, maos=maos, sentado=sentado), apaga)
        if sentado:
            p.setBrush(Qt.NoBrush)
            for x in (-.3, .3):
                for r, g, cor in ((.3, 7, "#777777"), (.24, 2, "#9A9A9A")):
                    p.setPen(QPen(QColor(cor), g))
                    p.drawPolygon(self.area([V(x, .31 + r * np.sin(a), .02 + r * np.cos(a)) for a in np.linspace(0, 2 * np.pi, 48)]))
            p.setPen(QPen(QColor("#777777"), 6, Qt.SolidLine, Qt.RoundCap))
            for a, b in ((V(-.23, .44, -.16), V(-.23, .92, -.22)), (V(.23, .44, -.16), V(.23, .92, -.22)), (V(-.23, .8, -.2), V(.23, .8, -.2))):
                p.drawLine(self.ve(a)[0], self.ve(b)[0])
        if extra:
            extra()
        self.legenda(p, diz)
