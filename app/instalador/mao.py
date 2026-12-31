"""A mão de perto. A malha com esqueleto é a mão genérica do WebXR (MIT); pele, dobras, unha e luz são calculadas aqui."""
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

M = dict(np.load(Path(__file__).with_name("mao.npz")))
OSSOS, NOMES = M["ossos"].astype(float), M["nomes"].tolist()
INDICADOR = NOMES.index("index-finger-tip")
# quantos graus cada junta dobra: indicador esticado, os outros fechados e o polegar por cima
DOBRA = {"index-finger-phalanx-proximal": 6, "index-finger-phalanx-intermediate": 11, "index-finger-phalanx-distal": 7,
         "thumb-metacarpal": 22, "thumb-phalanx-proximal": 28, "thumb-phalanx-distal": 38}
for i, dedo in enumerate(("middle", "ring", "pinky")):
    DOBRA |= {f"{dedo}-finger-phalanx-proximal": 74 + 5 * i, f"{dedo}-finger-phalanx-intermediate": 98, f"{dedo}-finger-phalanx-distal": 52}


def gira(eixo, graus):
    e, a = eixo / np.linalg.norm(eixo), np.radians(graus)
    k = np.array([[0, -e[2], e[1]], [e[2], 0, -e[0]], [-e[1], e[0], 0]])
    return np.eye(3) + np.sin(a) * k + (1 - np.cos(a)) * k @ k


def refina(v, f):
    """Subdivisão de Loop: a malha fica quatro vezes mais fina e arredondada."""
    pontas = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1)
    u, iv, vezes = np.unique(pontas, axis=0, return_inverse=True, return_counts=True)
    iv, dentro = iv.ravel(), vezes == 2
    oposto = np.zeros((len(u), v.shape[1]))
    np.add.at(oposto, iv, v[np.concatenate([f[:, 2], f[:, 0], f[:, 1]])])
    novo = np.where(dentro[:, None], 3 / 8 * (v[u[:, 0]] + v[u[:, 1]]) + oposto / 8, (v[u[:, 0]] + v[u[:, 1]]) / 2)
    soma, n = np.zeros_like(v), np.bincount(u.ravel(), minlength=len(v))[:, None]
    for a, b in ((0, 1), (1, 0)):
        np.add.at(soma, u[:, a], v[u[:, b]])
    velho = v * 5 / 8 + soma / n * 3 / 8
    velho[np.unique(u[~dentro])] = v[np.unique(u[~dentro])]
    a, b, c = iv.reshape(3, -1) + len(v)
    return np.concatenate([velho, novo]), np.concatenate([np.stack(x, 1) for x in ((f[:, 0], a, c), (a, f[:, 1], b), (c, b, f[:, 2]), (a, b, c))])


def normais(v, f):
    n = np.zeros_like(v)
    a, b, c = v[f].transpose(1, 0, 2)
    for k in range(3):
        np.add.at(n, f[:, k], np.cross(b - a, c - a))
    return n / (np.linalg.norm(n, axis=1)[:, None] + 1e-12)


def _malha():
    f, pesos = M["faces"].astype(int), np.zeros((len(M["pontos"]), len(NOMES)))
    np.put_along_axis(pesos, M["juntas"].astype(int), M["pesos"].astype(float), 1)
    x = np.c_[M["pontos"].astype(float), pesos]
    for _ in range(2):
        x, f = refina(x, f)
    v = x[:, :3]
    return v + normais(v, f) * .0011, f, x[:, 3:] / x[:, 3:].sum(1)[:, None]  # devolve o que a subdivisão afinou


V, F, PESOS = _malha()
N0 = normais(V, F)


def posa():
    g = []
    for i, nome in enumerate(NOMES):
        pai = np.eye(4) if not i else g[0] if nome.endswith("metacarpal") else g[i - 1]
        m = np.eye(4)
        m[:3, :3] = gira(OSSOS[i, :, 0], -DOBRA.get(nome, 0))
        m[:3, 3] = OSSOS[i, :, 3] - m[:3, :3] @ OSSOS[i, :, 3]
        g.append(pai @ m)
    g = np.array(g)
    return np.einsum("vj,jab,vb->va", PESOS, g, np.c_[V, np.ones(len(V))], optimize=True)[:, :3], (g @ np.c_[OSSOS[:, :, 3], np.ones(len(g))][..., None])[:, :3, 0]


MAO, JUNTAS = posa()


def pinta(p, atributos, largura, altura):
    """Preenche os triângulos do mais perto para o mais longe. `p`: x e y em pixels, z maior é mais perto."""
    z, o = np.full((altura, largura), -1e9), np.zeros((altura, largura, atributos.shape[1]))
    t = p[F]
    area = (t[:, 1, 0] - t[:, 0, 0]) * (t[:, 2, 1] - t[:, 0, 1]) - (t[:, 2, 0] - t[:, 0, 0]) * (t[:, 1, 1] - t[:, 0, 1])
    de, ate = np.maximum(np.floor(t[..., :2].min(1)).astype(int), 0), np.minimum(np.ceil(t[..., :2].max(1)).astype(int) + 1, (largura, altura))
    for i in np.nonzero((np.abs(area) > 1e-6) & (de < ate).all(1))[0]:
        (x0, y0), (x1, y1), q = de[i], ate[i], t[i]
        x, y = np.arange(x0, x1) + .5, np.arange(y0, y1)[:, None] + .5
        b = ((x - q[0, 0]) * (q[2, 1] - q[0, 1]) - (q[2, 0] - q[0, 0]) * (y - q[0, 1])) / area[i]
        c = ((q[1, 0] - q[0, 0]) * (y - q[0, 1]) - (x - q[0, 0]) * (q[1, 1] - q[0, 1])) / area[i]
        a = 1 - b - c
        prof, aqui = a * q[0, 2] + b * q[1, 2] + c * q[2, 2], z[y0:y1, x0:x1]
        m = (a >= -1e-4) & (b >= -1e-4) & (c >= -1e-4) & (prof > aqui)
        if m.any():
            aqui[m] = prof[m]
            o[y0:y1, x0:x1][m] = np.stack([a, b, c], -1)[m] @ atributos[F[i]]
    return o, z


ONDAS = np.random.default_rng(7).normal(size=(3, 26, 3))
FASES = np.random.default_rng(8).uniform(0, 6.3, (3, 26))


def ruido(p, k, escala):
    return np.sin(p @ ONDAS[k].T / escala + FASES[k]).mean(-1) * 2.4


def pele(p, n):
    """Relevo e unha de cada ponto da mão aberta. Devolve (altura, vermelhidão, unha)."""
    alto = ruido(p, 0, .00055) * .1 + ruido(p, 1, .0016) * .16 + ruido(p, 2, .009) * .5
    verm, unha = np.zeros(len(p)), np.zeros(len(p))
    torto = ruido(p, 1, .004) * .0007
    for i, nome in enumerate(NOMES):
        o = OSSOS[i]
        d, dorso = p - o[:, 3], n @ o[:, 1]
        lado, longo = d @ o[:, 0], d @ o[:, 2] + torto
        perto = np.exp(-(lado / .011) ** 2 - ((d @ o[:, 1]) / .014) ** 2)
        if nome.endswith(("intermediate", "distal", "thumb-phalanx-proximal")):
            forca = 1. if "intermediate" in nome else .6
            rugas = -np.abs(np.cos(longo / .00105 + 9 * (lado / .011) ** 2 * np.sign(longo))) ** 5 * np.exp(-(longo / (.0048 * forca + .0008)) ** 2)
            alto += perto * forca * (np.clip(dorso, 0, 1) * (rugas * .8 + .5 * np.exp(-(longo / .008) ** 2)) - np.clip(-dorso, 0, 1) * 1.1 * np.exp(-(longo / .0007) ** 2))
            verm += perto * np.exp(-(longo / .008) ** 2) * .5
        elif nome.endswith("phalanx-proximal"):
            verm += perto * np.exp(-(longo / .011) ** 2) * .5
        elif nome.endswith("tip"):
            r = (np.abs(lado) / (.0058 if "thumb" in nome else .0047)) ** 2.6 + (np.abs(longo - .0035) / .0068) ** 2.6
            e = np.clip((1.06 - r) / .12, 0, 1) * (dorso > .15)
            alto = alto * (1 - e) + e * .45 - np.exp(-((r - 1.12) / .16) ** 2) * (dorso > .15) * 1.1
            unha = np.maximum(unha, e * (1 + (longo < -.0012)))
            verm += np.exp(-(d ** 2).sum(1) / .009 ** 2) * .55
    return alto, verm, unha


def desenha(tamanho, ponta, inclina, vira, escala, tom=(226, 220, 218)):
    """Imagem RGBA da mão com o indicador tocando em `ponta`. `vira` roda em volta do dedo. Devolve também o pulso em pixels."""
    y = np.radians(vira)
    c, s = np.cos(inclina), np.sin(inclina)
    olho = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]]) @ np.stack([[np.sin(y), 0, np.cos(y)], [0, 1, 0], [np.cos(y), 0, -np.sin(y)]]) @ gira(np.array([0, 0, 1.]), -8)
    ve = lambda q: (q - JUNTAS[INDICADOR]) @ olho.T * escala + (*ponta, 0)
    p = ve(MAO)
    x0, y0 = np.maximum(np.floor(p[:, :2].min(0)).astype(int) - 6, 0)
    x1, y1 = np.minimum(np.ceil(p[:, :2].max(0)).astype(int) + 6, tamanho)
    pulso = ve(JUNTAS)[0, :2]
    img = Image.new("RGBA", tamanho)
    if x0 >= x1 or y0 >= y1:
        return img, pulso
    o, z = pinta(p - (x0, y0, 0), np.c_[normais(MAO, F) @ olho.T, V, N0], x1 - x0, y1 - y0)
    m = z > -1e8
    n, alto, verm, unha = o[..., :3], np.zeros(m.shape), np.zeros(m.shape), np.zeros(m.shape)
    alto[m], verm[m], unha[m] = pele(o[m][:, 3:6], o[m][:, 6:])
    gy, gx = np.gradient(alto * escala * .00028)
    falha = np.hypot(gx, gy) > 1.6  # emenda entre dedos, não relevo
    n = n - np.stack([np.where(falha, 0, gx), np.where(falha, 0, gy), 0 * gx], -1)
    n /= np.linalg.norm(n, axis=-1)[..., None] + 1e-9
    # sombra nas dobras: quanto a vizinhança está na frente deste ponto
    fundo = np.where(m, z, z[m].min())
    sombra = np.ones(m.shape)
    for r in (.0025, .006, .013):
        k = max(1, int(r * escala))
        passo = [(int(round(k * np.cos(a))), int(round(k * np.sin(a)))) for a in np.arange(8) * np.pi / 4]
        tapa = sum(np.clip((np.where(np.roll(m, q, (1, 0)), np.roll(fundo, q, (1, 0)), fundo) - fundo) / (r * escala) - .25, 0, 1.2) for q in passo) / 8
        sombra *= 1 - .62 * tapa
    sombra = np.asarray(Image.fromarray((sombra * 255).clip(0, 255).astype("u1")).filter(ImageFilter.GaussianBlur(.0011 * escala))) / 255
    luz, meio = np.array([-.4, -.55, .75]), np.array([-.31, -.34, .89])
    luz /= np.linalg.norm(luz)
    d = n @ luz
    # a luz entra na pele e volta mais vermelha perto da sombra
    difusa = np.stack([np.clip((d + w) / (1 + w), 0, 1) ** e for w, e in ((.8, .9), (.68, .95), (.65, .95))], -1)
    borda = np.clip(1 - n[..., 2], 0, 1) ** 2.5
    cor = np.array(tom) / 255 * (1 - verm[..., None].clip(0, 1) * (.02, .13, .12)) * (1 + .03 * alto[..., None].clip(-1, 1))
    cor = np.where(unha[..., None] > 0, cor * (1 - np.minimum(unha, 1)[..., None]) + np.minimum(unha, 1)[..., None] * np.where(unha[..., None] > 1, (.93, .91, .88), (.92, .8, .79)), cor)
    saida = (cor * (difusa * .74 + (.27, .25, .25)) + cor * np.clip(n[..., :1] * .8 + .2, 0, 1) * (.2, .17, .14)) * sombra[..., None] ** (.8, .95, .95)
    brilho = np.clip(n @ meio, 0, 1)
    saida += (.08 * brilho ** 26 + np.minimum(unha, 1) * .5 * brilho ** 70)[..., None] * sombra[..., None]
    saida += borda[..., None] * np.clip(n[..., :1], 0, 1) * np.array([255, 166, 77]) / 255 * .3
    alfa = Image.fromarray((m * 255).astype("u1"))
    img.paste(Image.merge("RGBA", (*Image.fromarray((saida * 255).clip(0, 255).astype("u1")).split(), alfa)), (int(x0), int(y0)))
    return img, pulso
