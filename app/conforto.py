"""Virar e andar no jogo só com o corpo, sem tirar os olhos do monitor."""
import numpy as np

import nucleo as n

VIRAR = dict(corpo="Girando o tronco, de olho na tela", cabeca="Girando a cabeça", nao="Só com teclado, controle ou gesto")
ANDAR = dict(nao="Só com teclado, controle ou gesto", marchar="Marchando no lugar", inclinar="Inclinando o corpo")
SOBRA = 30  # graus além do limite até a velocidade cheia


def volta(a):
    """Ângulo em graus entre -180 e 180."""
    return (a + 180) % 360 - 180


class Conforto:
    def __init__(self, cfg):
        self.cfg = cfg
        self.zera()
        self.R, self.p = np.eye(3), np.zeros(3)  # quanto a sala já virou dentro do jogo

    def zera(self, corpo=None):
        """A posição de agora vira o centro. A sala continua virada como está: recentrar não pode dar um tranco na visão."""
        self.t, self.tronco, self.cabeca, self.vira, self.anda = None, 0., 0., 0., (0., 0.)
        self.pe, self.trocas = None, [-9., -9., -9.]
        self.centro = self._apoio(corpo) if corpo and corpo.ultimo is not None else None
        self.frente = corpo.giros.get("peito", 0.) if corpo else 0.

    def _apoio(self, corpo):
        """Cabeça em relação ao quadril; sentado, o quadril é chute e vale o lugar da cabeça."""
        W = corpo.ultimo
        cab = W[[n.ORELHA_E, n.ORELHA_D]].mean(0)
        return cab if corpo.tronco else cab - W[list(n.QUADRIL)].mean(0)

    def _vira(self):
        """Graus por segundo. Se a cabeça gira junto com o tronco, a pessoa virou de verdade e o jogo já acompanha."""
        a, b, modo = self.tronco, self.cabeca, self.cfg["virar"]
        x = b if modo == "cabeca" else a
        passa = abs(x) - self.cfg["virar_de"]
        if modo == "nao" or passa <= 0 or abs(x) > 120:
            return 0.
        olho = 1. if modo == "cabeca" else np.clip((abs(a) - max(0., b * np.sign(a))) / 20, 0, 1)
        return float(np.sign(x) * olho * min(passa / SOBRA, 1.) * self.cfg["virar_vel"])

    def _anda(self, corpo, t):
        """(lado, frente) do analógico esquerdo."""
        if self.cfg["andar"] == "inclinar":
            if self.centro is None:
                return 0., 0.
            e, de = (self._apoio(corpo) - self.centro)[[0, 2]] * (1, -1), self.cfg["andar_cm"] / 100
            r = np.linalg.norm(e)
            k = min((r - de) / .15, 1.) / r if r > de else 0.
            return float(e[0] * k), float(e[1] * k)
        if self.cfg["andar"] == "marchar" and not corpo.tronco:
            dif = corpo.ultimo[n.TORNOZELO[0], 1] - corpo.ultimo[n.TORNOZELO[1], 1]
            pe = 0 if dif > .07 else 1 if dif < -.07 else None
            if pe is not None and pe != self.pe:
                self.pe, self.trocas = pe, [*self.trocas[1:], t]
            a, _, c = self.trocas
            if t - c < .8 and c - a < 1.8:  # três pés trocados seguidos: não é só uma perna levantada
                return 0., 1. if c - a < .7 else .7
        return 0., 0.

    def __call__(self, d, corpo, t):
        """Muda `d`: gira cabeça, mãos e trackers em volta da pessoa e empurra o analógico esquerdo."""
        dt, self.t = min(t - self.t, .1) if self.t is not None else 0., t
        if self.centro is None:
            self.centro = self._apoio(corpo)
        if corpo.tampada:  # com headset, quem vira é a cabeça de verdade
            self.vira = 0.
        else:
            self.tronco = volta(np.degrees(corpo.giros["peito"] - self.frente))
            self.cabeca = volta(np.degrees(corpo.yaw - corpo.yaw0))
            self.vira = self._vira()
            g, eu = n.rot("y", np.radians(self.vira * dt)), self.R @ d["cabeca"][0] + self.p
            self.R, self.p = g @ self.R, g @ (self.p - eu) + eu
            leva = lambda p, R: (self.R @ p + self.p, self.R @ R)
            d["cabeca"] = leva(*d["cabeca"])
            d["trackers"] = {k: leva(*x) for k, x in d["trackers"].items()}
            for m in d["maos"]:
                m["pos"], m["R"] = leva(m["pos"], m["R"])
        self.anda = self._anda(corpo, t)
        if any(self.anda) and not any(d["maos"][0]["eixo"]):
            d["maos"][0]["eixo"] = self.anda
