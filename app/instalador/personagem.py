"""O boneco da tela de boas-vindas: o rastreamento em pessoa, com as cores e os marcadores do programa.
A dança e o caminho da mão de movimentos.npz foram lidas de vídeo pelo VBT-Motion. A malha da cabeça é a do MediaPipe."""
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import mao

FUNDO, ESQ, DIR, CLARO, TOUCA = (43, 43, 43), (98, 180, 255), (255, 166, 77), (228, 230, 234), (92, 97, 106)
L, A, K = 246, 471, 4  # tamanho final e quantas vezes maior é desenhado, para as bordas saírem lisas
CENA = 96  # quadros de cada cena, 62 ms cada: perto de 6 segundos
VOLTA = 31  # quadros de uma volta da dança
M = dict(np.load(Path(__file__).with_name("movimentos.npz")))


def tom(cor, k):
    return tuple(int(min(255, max(0, c * k))) for c in cor)


def suave(x):
    x = min(1., max(0., x))
    return x * x * (3 - 2 * x)


class Tela:
    """Desenha com uma câmera: zoom `z` em volta de `foco`, que vai parar em `lugar`."""

    def __init__(self, z=1., foco=(0, 0), lugar=(0, 0)):
        self.img = Image.new("RGB", (L * K, A * K), FUNDO)
        self.d = ImageDraw.Draw(self.img)
        self.z, self.foco, self.lugar = z, np.asarray(foco, float), np.asarray(lugar, float)

    def ve(self, p):
        return ((np.asarray(p, float) - self.foco) * self.z + self.lugar) * K

    def tubo(self, a, b, ra, rb, cor):
        """Um pedaço de braço, perna ou dedo, com o lado da luz mais claro."""
        a, b, ra, rb = self.ve(a), self.ve(b), ra * self.z * K, rb * self.z * K
        n = b - a
        n = np.array([-n[1], n[0]]) / (np.linalg.norm(n) + 1e-6)
        for r, desl, k in ((1., 0, .6), (.82, -.15, 1.), (.28, -.45, 1.25)):
            p, q, r1, r2, c = a + desl * ra, b + desl * rb, ra * r, rb * r, tom(cor, k)
            self.d.polygon([tuple(p + n * r1), tuple(q + n * r2), tuple(q - n * r2), tuple(p - n * r1)], c)
            for o, x in ((p, r1), (q, r2)):
                self.d.ellipse((*(o - x), *(o + x)), c)

    def forma(self, pontos, cor):
        self.d.polygon([tuple(self.ve(p)) for p in pontos], cor)

    def marcador(self, p, r):
        p, r = self.ve(p), r * self.z * K
        self.d.ellipse((*(p - r * 1.35), *(p + r * 1.35)), (30, 30, 30))
        self.d.ellipse((*(p - r), *(p + r)), (255, 255, 255))

    def pronta(self):
        return self.img.resize((L, A), Image.Resampling.LANCZOS)


def malha(giro, inclina, queixo):
    """A cabeça em 3D. `queixo`: 0 é gente normal, 1 é a mandíbula que todo mundo queria ter."""
    V = M["rosto"].astype(float)
    baixo, lado = np.clip((-1.2 - V[:, 1]) / 6.5, 0, 1), np.clip(np.abs(V[:, 0]) / 6.5, 0, 1)
    V[:, 0] *= 1 + queixo * .42 * baixo ** .6 * lado ** .7
    V[:, 1] -= queixo * (2.1 * np.exp(-((V[:, 1] + 4.5) / 2.6) ** 2) * lado ** 2 + .9 * baixo ** 2)
    V[:, 2] += queixo * 1.5 * baixo ** 2 * (1 - lado)
    V[:, 0] -= queixo * np.sign(V[:, 0]) * .9 * np.exp(-((V[:, 1] + 1.6) / 1.4) ** 2) * lado  # bochecha funda
    c, s, ci, si = math.cos(giro), math.sin(giro), math.cos(inclina), math.sin(inclina)
    x, z = V[:, 0] * c + V[:, 2] * s, -V[:, 0] * s + V[:, 2] * c
    return np.stack([x * ci + V[:, 1] * si, x * si - V[:, 1] * ci, z], 1)


# contorno do rosto, da orelha de cá até o queixo
QUINA = 58  # onde a mandíbula faz a ponta
QUEIXADA = [234, 93, 132, 58, 172, 136, 150, 149, 176, 148, 152]


def cabeca(tela, centro, giro=0., inclina=0., queixo=.35, esc=2.35, luz=0.):
    V = malha(giro, inclina, queixo)
    P = V[:, :2] * esc + np.asarray(centro)
    atras = np.asarray(centro) + np.array([-math.sin(giro) * 3.4 + math.sin(inclina) * 1.5, -2.2]) * esc
    for rx, ry, desl, cor in ((8.3, 9.2, 0, tom(TOUCA, .55)), (7.7, 8.6, -.5, tom(TOUCA, .85)), (4.6, 4., -2.6, tom(TOUCA, 1.12))):  # a touca
        c = atras + np.array([desl, desl * 1.2]) * esc
        a, b = tela.ve(c - np.array([rx + 1.6 * abs(math.sin(giro)), ry]) * esc), tela.ve(c + np.array([rx + 1.6 * abs(math.sin(giro)), ry]) * esc)
        tela.d.ellipse((*a, *b), cor)
    F = M["faces"].astype(int)
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    n = np.cross(b - a, c - a)
    n /= np.linalg.norm(n, axis=1)[:, None] + 1e-9
    n *= np.sign(np.median(n[:, 2]) or 1)
    perto = tela.z * esc > 7
    claro = np.clip(n @ np.array([-.52, -.6, .6]), 0, 1)
    borda = np.clip(1 - np.abs(n[:, 2]), 0, 1) ** 2
    ordem = np.argsort((a + b + c)[:, 2])
    for i in ordem:
        if n[i, 2] <= 0:
            continue
        cor = np.array(CLARO) * (.3 + .78 * claro[i])
        cor = cor * (1 - .45 * borda[i]) + np.array(ESQ if n[i, 0] < 0 else DIR) * .45 * borda[i]
        cor = tom(cor, 1)
        tela.forma(P[F[i]], cor)
        if perto:  # de perto aparece a malha do rastreamento
            tela.d.line([tuple(tela.ve(P[j])) for j in (*F[i], F[i, 0])], tom(cor, .82), max(1, int(.05 * esc * tela.z * K)))
    grossura = max(1, int(.2 * esc * tela.z * K))
    if perto:
        for i, j in M["tracos"]:
            tela.d.line((*tela.ve(P[i]), *tela.ve(P[j])), (62, 64, 70), grossura)
    if luz:
        q = [tuple(tela.ve(P[i])) for i in QUEIXADA]
        tela.d.line(q, tuple(int(x + (255 - x) * luz) for x in (150, 154, 160)), int(grossura * (1 + luz)), "curve")
        for i in QUEIXADA:
            tela.marcador(P[i], .24 * esc * (.6 + .4 * luz))
    return P


def corpo(tela, P, giro=0., inclina=0., queixo=None, luz=0.):
    """P: {marcador: (x, y)}, com a numeração do MediaPipe. A cabeça são os três marcadores dela; o rosto só aparece quando há `queixo`."""
    P = {k: np.asarray(p, float) for k, p in P.items()}
    chao = max(P[29][1], P[30][1], P[31][1], P[32][1], 424)
    som = Image.new("L", (L, A))
    meio = (P[27] + P[28]) / 2
    a, b = tela.ve((meio[0] - 62, chao - 5)) / K, tela.ve((meio[0] + 62, chao + 8)) / K
    ImageDraw.Draw(som).ellipse((*a, *b), 120)
    tela.img.paste((20, 20, 20), mask=som.filter(ImageFilter.GaussianBlur(6)).resize(tela.img.size))
    for l, cor in ((0, ESQ), (1, DIR)):
        tela.tubo(P[23 + l], P[25 + l], 4.4, 3.7, cor)
        tela.tubo(P[25 + l], P[27 + l], 3.7, 3., cor)
        tela.tubo(P[27 + l], P[31 + l], 3., 2.6, cor)
    pesc, cab, F = (P[11] + P[12]) / 2, P[0], None
    if queixo is not None:
        for de, ate, k in ((-10, 10, .4), (-9, 7.5, .62), (-7, -1, .76)):  # o pescoço, em faixas de luz
            tela.forma([pesc + (de * 1.15, 0), pesc + (ate * 1.15, 0), cab + (ate - 2, 6), cab + (de - 2, 6)], tom(CLARO, k))
    for a, b in ((11, 23), (12, 24), (23, 24), (11, 12)):
        tela.tubo(P[a], P[b], 3.4, 3.4, CLARO)
    if queixo is not None:
        F = cabeca(tela, cab + (0, -4), giro, inclina, queixo, luz=luz)
    else:
        c, s = math.cos(inclina), math.sin(inclina)
        tres = [cab + (x * c - y * s, x * s + y * c) for x, y in ((-15, -9), (14 * math.sin(giro), 0), (15, -9))]
        tela.d.line([tuple(tela.ve(x)) for x in tres], CLARO, int(4.5 * tela.z * K), "curve")
        for x in tres:
            tela.marcador(x, 4.6)
    for l, cor in ((0, ESQ), (1, DIR)):
        tela.tubo(P[11 + l], P[13 + l], 4.2, 3.5, cor)
        tela.tubo(P[13 + l], P[15 + l], 3.5, 2.9, cor)
        for j, r in ((11, 4.4), (13, 4), (15, 6), (23, 4.4), (25, 4.2), (27, 3.8), (31, 3)):  # a mão, de longe, é uma bolinha
            tela.marcador(P[j + l], r)
    return F


def passo(k):
    d = M["danca"][k % len(M["danca"])].astype(float)
    x = (d - (388, 520)) * (-.335, .4) + (121, 266)  # espelhado, para o azul ficar do mesmo lado
    P = dict(zip(M["quais"].tolist(), x))
    ombro, quadril = (P[11] + P[12]) / 2, (P[23] + P[24]) / 2
    P[0] = P[0] + (0, 2)
    a = 4 * math.pi * k / len(M["danca"])
    return P, .35 * math.sin(a / 2), .5 * math.atan2(ombro[0] - quadril[0], quadril[1] - ombro[1])


PARADO = {0: (123, 140), 11: (92, 178), 12: (154, 178), 13: (84, 222), 14: (162, 222), 15: (82, 264), 16: (164, 264), 23: (106, 268), 24: (140, 268),
          25: (99, 340), 26: (147, 340), 27: (95, 408), 28: (151, 408), 29: (95, 414), 30: (151, 414), 31: (80, 420), 32: (166, 420)}


def pose(t):
    """O zoom na mandíbula: o rosto surge, o dedo percorre e termina no gesto de silêncio. `t` em quadros."""
    P = {k: np.array(p, float) for k, p in PARADO.items()}
    perto = suave(t / 11)
    foco = P[0] + (0, -4)
    camera = 1 + 4.3 * perto, foco, foco + (np.array([121, 190]) - foco) * perto
    if t < 6:
        tela = Tela(*camera)
        corpo(tela, P)
        return tela.pronta()
    m = max(0, t - 11) * .56  # a mão do vídeo, mais devagar
    aperta = suave(m / 16)
    tela = Tela(*camera)
    F = corpo(tela, P, .74 * perto, -.1 * aperta, queixo=.3 + .8 * aperta, luz=aperta)
    if t < 11:  # as três bolinhas viram rosto
        antes = Tela(*camera)
        corpo(antes, P)
        tela.img = Image.blend(antes.img, tela.img, (t - 5) / 6)
    if m:
        i = min(m, 46.99)
        k = M["mao"][int(i)] * (1 - i % 1) + M["mao"][int(i) + 1] * (i % 1)
        de = np.array([(105, 330, 1), (190, 335, 1), (198, 290, 1)], float) * (2, 2, 1)  # no vídeo: canto da mandíbula, queixo e boca
        ponta = np.r_[k[8], 1] @ np.linalg.solve(de, np.array([F[172], F[152], F[13]]))
        dedo, cala = k[8] - k[5], suave((m - 26) / 8)
        img, pulso = mao.desenha(tela.img.size, tela.ve(ponta + (0, 60 * (1 - suave(m / 7)))), math.atan2(dedo[0], -dedo[1]) * .6 - .1, -80 + 18 * cala, 960 * K)
        punho, manga = (pulso / K - tela.lugar) / tela.z + tela.foco, (-15 - 5 * cala, 34)
        tela.img.paste(img, mask=img)
        tela.tubo(punho + np.array(manga) * .1, punho + manga, 6.4, 6.6, ESQ)
        if 26 <= m < 42:  # o brilho sai da quina da mandíbula
            x = (m - 26) / 16
            c, r = tela.ve(F[QUINA]), 62 * math.sin(math.pi * x) * K
            aura = Image.new("L", (L, A))
            ImageDraw.Draw(aura).ellipse((*(c / K - r / K * .5), *(c / K + r / K * .5)), 150)
            tela.img.paste((255, 255, 255), mask=aura.filter(ImageFilter.GaussianBlur(9)).resize(tela.img.size))
            for g, f in ((x * .7, 1.), (x * .7 + math.pi / 4, .42)):
                for h in range(4):
                    u = np.array([math.cos(g + h * math.pi / 2), math.sin(g + h * math.pi / 2)])
                    n = np.array([-u[1], u[0]]) * r * .08
                    tela.d.polygon([tuple(c + n), tuple(c + u * r * f), tuple(c - n)], (255, 255, 255))
    return tela.pronta()


def danca(k):
    tela = Tela()
    corpo(tela, *passo(k))
    return tela.pronta()
