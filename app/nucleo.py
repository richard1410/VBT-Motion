"""Matemática do mocap. Mundo = OpenVR: metros, x direita, y cima, -z para onde o usuário olha (monitor)."""
import cv2
import numpy as np

from idioma import T
from perfis import perfil

# Índices MediaPipe Pose. Mãos vêm depois: 33..53 esquerda, 54..74 direita.
NARIZ, OLHO_E, OLHO_D, ORELHA_E, ORELHA_D = 0, 2, 5, 7, 8
OMBRO, COTOVELO, PULSO, QUADRIL, JOELHO, TORNOZELO, CALCANHAR, PONTA = [(a, a + 1) for a in (11, 13, 15, 23, 25, 27, 29, 31)]
MAO = (33, 54)
N = 75
CORPO_BASE = [11, 12, 23, 24]
PAI = {COTOVELO[l]: OMBRO[l] for l in (0, 1)} | {PULSO[l]: COTOVELO[l] for l in (0, 1)} | {JOELHO[l]: QUADRIL[l] for l in (0, 1)} | {
    TORNOZELO[l]: JOELHO[l] for l in (0, 1)} | {f[l]: TORNOZELO[l] for l in (0, 1) for f in (CALCANHAR, PONTA)}
ROSTO, PERNA = slice(0, 11), QUADRIL + JOELHO
OSSOS = [(p[l], f[l]) for l in (0, 1) for p, f in ((OMBRO, COTOVELO), (COTOVELO, PULSO), (QUADRIL, JOELHO), (JOELHO, TORNOZELO))]


def unit(v):
    return v / (np.linalg.norm(v) + 1e-9)


def base(x, y):
    """Rotação cujas colunas são x (exato), y (aproximado) e z = x × y."""
    x = unit(x)
    z = unit(np.cross(x, y))
    return np.stack([x, np.cross(z, x), z], 1)


def quat(R):
    """Matriz -> quaternion (x, y, z, w)."""
    v = cv2.Rodrigues(np.asarray(R, float))[0].ravel()
    a = np.linalg.norm(v)
    return np.array([*(v / a * np.sin(a / 2) if a > 1e-9 else np.zeros(3)), np.cos(a / 2)])


def euler(R):
    """R = Ry(yaw)·Rx(pitch)·Rz(roll), a mesma ordem do VRto3D. Radianos."""
    return np.arctan2(R[0, 2], R[2, 2]), -np.arcsin(np.clip(R[1, 2], -1, 1)), np.arctan2(R[1, 0], R[1, 1])


def rot(eixo, a):
    v = np.zeros(3)
    v["xyz".index(eixo)] = a
    return cv2.Rodrigues(v)[0]


# ---------- câmera -> 3D ----------

def normaliza(px, K, dist):
    return cv2.undistortPoints(np.asarray(px, float).reshape(-1, 1, 2), K, dist).reshape(-1, 2)


def mono(uv, mundo_mp, conf):
    """Pontos no referencial da câmera: pose métrica do MediaPipe + translação que melhor reprojeta em uv."""
    w = np.where(conf[:33] < .3, 1e-3, np.sqrt(np.clip(conf[:33], 0, 1)))  # membro invisível é chute: não puxa a posição
    X, Y, Z = mundo_mp[:33].T
    u, v = uv[:33].T
    um, ze = np.ones(33), np.zeros(33)
    A = np.concatenate([np.stack([um, ze, -u], 1), np.stack([ze, um, -v], 1)])
    b = np.concatenate([u * Z - X, v * Z - Y])
    W = np.concatenate([w, w])
    return mundo_mp + np.linalg.lstsq(A * W[:, None], b * W, rcond=None)[0]


JUNTAS = [*OMBRO, *COTOVELO, *PULSO, *QUADRIL, *JOELHO, *TORNOZELO]
ELOS = np.array(OSSOS + [OMBRO, QUADRIL] + list(zip(OMBRO, QUADRIL)))
_A, _B = (np.array([JUNTAS.index(i) for i in ELOS[:, k]]) for k in (0, 1))


def elos(P):
    """Comprimento de cada ligação do corpo (m)."""
    return np.linalg.norm(P[ELOS[:, 0]] - P[ELOS[:, 1]], axis=1)


def alonga(uv, P, conf, L):
    """Acerta a profundidade das 12 juntas para os ossos terem o comprimento L da pessoa. Cada junta só anda sobre o raio da
    câmera (a imagem é o que foi visto de verdade), e a profundidade da IA decide se o membro vai para a frente ou para trás."""
    U, z0, m = np.c_[uv[JUNTAS], np.ones(12)], P[JUNTAS, 2], len(ELOS)
    z, i, c = z0.copy(), np.arange(m), conf[JUNTAS]
    peso = (np.minimum(c[_A], c[_B]) > .5) / .03  # osso erra ~3 cm; profundidade da IA, ~12 cm
    for _ in range(6):
        D = z[_A, None] * U[_A] - z[_B, None] * U[_B]
        d, G = np.linalg.norm(D, axis=1) + 1e-9, np.zeros((m, 12))
        G[i, _A] = (D * U[_A]).sum(1) / d * peso
        G[i, _B] = -(D * U[_B]).sum(1) / d * peso
        g = G.T @ ((d - L) * peso) + (z - z0) / .12 ** 2
        z = z - np.clip(np.linalg.solve(G.T @ G + np.eye(12) * (1 / .12 ** 2 + 30), g), -.15, .15)
    Q, novo = P.copy(), z[:, None] * U
    visto = c > .5
    Q[np.array(JUNTAS)[visto]] = novo[visto]
    for l in (0, 1):  # mão e pé acompanham a ponta do membro
        Q[MAO[l]:MAO[l] + 21] += Q[PULSO[l]] - P[PULSO[l]]
        for f in (CALCANHAR[l], PONTA[l]):
            Q[f] += Q[TORNOZELO[l]] - P[TORNOZELO[l]]
    return Q


def z_mao(uv, m):
    """Distância do pulso à câmera pelo tamanho aparente da mão: 21 pontos com medidas conhecidas."""
    X, Y, Z = (m - m[0]).T
    u, v = uv.T
    um, ze = np.ones(21), np.zeros(21)
    A = np.concatenate([np.stack([um, ze, -u], 1), np.stack([ze, um, -v], 1)])
    return float(np.linalg.lstsq(A, np.concatenate([u * Z - X, v * Z - Y]), rcond=None)[0][2])


def dobra(S, E, W, a, b):
    """Braço de dois ossos (a, b): mantém o pulso onde foi medido e acha o cotovelo mais perto do observado."""
    u, d = unit(W - S), np.linalg.norm(W - S)
    d = float(np.clip(d, abs(a - b) + .01, (a + b) * .999))
    x = (a * a - b * b + d * d) / (2 * d)
    lado = E - S - u * ((E - S) @ u)
    if np.linalg.norm(lado) < .01:  # braço reto: o cotovelo cai para baixo
        lado = np.array([0, -1., 0]) + u * u[1]
    return S + u * x + unit(lado) * np.sqrt(max(a * a - x * x, 0)), S + u * d


def triangula(ua, ub, R, t, wa=None, wb=None):
    """Pontos no referencial da câmera A e erro de reprojeção (coordenadas normalizadas)."""
    wa, wb = (np.ones(len(ua)) if w is None else w for w in (wa, wb))
    P = [np.eye(3, 4), np.hstack([R, np.reshape(t, (3, 1))])]
    A = np.stack([w[:, None] * (u[:, k, None] * p[2] - p[k]) for u, p, w in ((ua, P[0], wa), (ub, P[1], wb)) for k in (0, 1)], 1)
    h = np.linalg.svd(A)[2][:, -1]
    X = h[:, :3] / np.where(np.abs(h[:, 3:]) < 1e-9, 1e-9, h[:, 3:])
    Xb = X @ R.T + np.ravel(t)
    erro = np.maximum(*[np.linalg.norm(Q[:, :2] / np.where(np.abs(Q[:, 2:]) < 1e-6, 1e-6, Q[:, 2:]) - u, axis=1)
                        for Q, u in ((X, ua), (Xb, ub))])
    erro[(X[:, 2] < .2) | (Xb[:, 2] < .2)] = np.inf
    return X, erro


def _epipolar(p, a, b):
    """Distância de cada par à geometria p = (giro 3, direção 3, foco A, foco B), em unidades de imagem (Sampson)."""
    R, t = cv2.Rodrigues(p[:3])[0], unit(p[3:6])
    E = np.array([[0, -t[2], t[1]], [t[2], 0, -t[0]], [-t[1], t[0], 0]]) @ R
    a, b = np.c_[a / p[6], np.ones(len(a))], np.c_[b / p[7], np.ones(len(b))]
    ea, eb = a @ E.T, b @ E
    # Dividir pelo foco: sem isto aumentar o foco encolhe o próprio erro, e a conta foge para cima.
    return (b * ea).sum(1) / np.sqrt((ea[:, :2] ** 2).sum(1) / p[7] ** 2 + (eb[:, :2] ** 2).sum(1) / p[6] ** 2 + 1e-12)


def geometria(pares):
    """Posição da câmera B em relação à A, só com uma pessoa andando na frente das duas. pares: [(leitura A, leitura B)].
    Devolve (R, direção de t, focos, erro médio); a escala não sai daqui."""
    U = [[], [], [], []]
    for (ua, wa, ca), (ub, wb, cb) in pares:
        ok = 11 + np.flatnonzero((ca[11:29] > .6) & (cb[11:29] > .6))
        if len(ok) >= 8:
            for lista, x in zip(U, (ua[ok], ub[ok], wa[ok] - wa[ok].mean(0), wb[ok] - wb[ok].mean(0))):
                lista.append(x)
    if len(U[0]) < 20:
        raise ValueError(T("Você quase não apareceu nas duas câmeras ao mesmo tempo."))
    a, b, wa, wb = map(np.concatenate, U)
    R = alinha(wa, wb, np.ones(len(a)))  # a forma 3D que cada câmera estimou já dá um bom começo
    meio = lambda x: mono(*x)[CORPO_BASE].mean(0)
    t = np.median([meio(y) - R @ meio(x) for x, y in pares], 0)
    p, lam = np.r_[cv2.Rodrigues(R)[0].ravel(), unit(t), 1, 1], 1e-3
    fixo = lambda q: np.r_[(q[6:] - 1) / .02, np.linalg.norm(q[3:6]) - 1]

    def res(q):
        r = _epipolar(q, a, b)
        return np.r_[r * np.sqrt(np.minimum(1, .004 / (np.abs(r) + 1e-12))) / .0002 / np.sqrt(len(a)), fixo(q)]
    r = res(p)
    for _ in range(25):
        J = np.stack([(res(p + e) - r) / 1e-5 for e in np.eye(8) * 1e-5], 1)
        H = J.T @ J
        q = p + np.linalg.solve(H + lam * np.diag(np.diag(H) + 1e-9), -J.T @ r)
        rq = res(q)
        p, r, lam = (q, rq, lam * .3) if rq @ rq < r @ r else (p, r, lam * 5)
    return cv2.Rodrigues(p[:3])[0], unit(p[3:6]), p[6:], float(np.minimum(np.abs(_epipolar(p, a, b)), .03).mean())


def calibra_pessoa(ha, hb, altura):
    """Históricos das duas câmeras + altura da pessoa -> dict(R, t, angulo, erro, atraso, focos, area). ValueError diz o que faltou."""
    ha = ha[::max(1, len(ha) // 250)]

    def tenta(d):
        pares = [(a, b) for t, a in ha if (b := interpola(hb, t + d)) is not None]
        return (*geometria(pares), pares)
    R, u, *_ = tenta(0.)
    d0 = estima_atraso(ha, hb, dict(R=R, t=u)) or 0.
    # A geometria absorve parte do atraso: só refazendo a conta inteira em cada valor o melhor aparece.
    ds = d0 + np.arange(-.08, .081, .02)
    rs = [tenta(d) for d in ds]
    k = int(np.clip(np.argmin([r[3] for r in rs]), 1, len(ds) - 2))
    x, y, z = (rs[k + i][3] for i in (-1, 0, 1))
    atraso = float(ds[k] + .02 * np.clip(.5 * (x - z) / max(x - 2 * y + z, 1e-9), -1, 1))
    R, u, f, erro, pares = tenta(atraso)
    altos, meios = [], []
    for a, b in pares:
        X, e = triangula(a[0] / f[0], b[0] / f[1], R, u)
        usa = [ORELHA_E, ORELHA_D, *TORNOZELO, *QUADRIL]
        if min(a[2][usa].min(), b[2][usa].min()) > .5 and e[usa].max() < .03:
            altos.append(np.linalg.norm(X[[ORELHA_E, ORELHA_D]].mean(0) - X[list(TORNOZELO)].mean(0)))
            meios.append(X[list(QUADRIL)].mean(0))
    if len(altos) < 20:
        raise ValueError(T("O corpo inteiro não apareceu nas duas câmeras ao mesmo tempo."))
    esc = (.93 * altura - .08) / np.percentile(altos, 80)  # em pé é quando fica mais alto
    area = np.std(np.array(meios) * esc, 0)
    ang = float(np.degrees(np.arccos(np.clip(R[2, 2], -1, 1))))
    if erro > .012:
        raise ValueError(T("As imagens não combinam. Fique sozinho na imagem e não mexa nas câmeras."))
    if np.sort(area)[-2] < .12:
        raise ValueError(T("Pouco movimento. Ande para a frente, para trás e para os lados."))
    if not 12 < ang < 168:
        raise ValueError(T("Câmeras a {ang:.0f} graus uma da outra. Mude a segunda de lugar até perto de 60.", ang=ang))
    return dict(R=R.tolist(), t=(u * esc).tolist(), angulo=ang, erro=erro, atraso=atraso, focos=f.tolist())


ERRO_MAX = .02  # ~25 px em 1080p


def funde(a, b, ext):
    """Leituras (uv, mundo_mp, conf) das duas câmeras -> pontos 3D na câmera A, confiança, fração medida por triangulação."""
    R, t = np.asarray(ext["R"]), np.ravel(ext["t"])
    X, erro = triangula(a[0], b[0], R, t, a[2] + .01, b[2] + .01)
    ok = (a[2] > .5) & (b[2] > .5) & (erro < ERRO_MAX)
    ma, mb = mono(*a), (mono(*b) - t) @ R  # b levado para o referencial de A
    usa_a = a[2] >= b[2]
    est, saida = np.where(usa_a[:, None], ma, mb), X.copy()
    tronco = [i for i in CORPO_BASE if ok[i]]
    if tronco:
        est = est + np.where(usa_a[:, None], (X[tronco] - ma[tronco]).mean(0), (X[tronco] - mb[tronco]).mean(0))
    for i in range(33):  # visto por uma câmera só: forma estimada por ela, presa à articulação de cima já resolvida
        if not ok[i]:
            m, p = (ma if usa_a[i] else mb), PAI.get(i)
            saida[i] = est[i] if p is None else saida[p] + m[i] - m[p]
    for l, k in enumerate(MAO):
        f = slice(k, k + 21)
        if ok[f].sum() < 19:  # misturar dedo medido com estimado deforma a mão: ou tudo, ou nada
            m = ma if (a[2][k], a[2][k + 9]) >= (b[2][k], b[2][k + 9]) else mb  # empate: a câmera que não leu a palma pelo avesso
            saida[f] = saida[PULSO[l]] + m[f] - m[k]
    return saida, np.maximum(a[2], b[2]), float(ok[:33].mean())


def interpola(hist, t):
    """Leitura no instante t a partir do histórico [(t, (uv, mundo, conf)), ...]; None se t está fora dele."""
    for (t0, a), (t1, b) in zip(hist, hist[1:]):
        if t0 <= t <= t1:
            if t1 - t0 > .3:  # buraco grande: inventar o meio do caminho é pior que não ter
                return None
            k = (t - t0) / max(t1 - t0, 1e-6)
            return tuple((1 - k) * x + k * y for x, y in zip(a[:2], b[:2])) + (np.minimum(a[2], b[2]),)
    return None


def estima_atraso(ha, hb, ext):
    """Quanto a câmera B está atrasada em relação à A (s): o valor em que as duas vistas concordam melhor."""
    idx, R, t = [*COTOVELO, *PULSO], np.asarray(ext["R"]), ext["t"]
    curva = []
    for d in np.arange(-.4, .401, .01).round(3):
        ps = [(a, b) for ta, a in ha if (b := interpola(hb, ta + d)) is not None]
        if not ps:
            continue
        ua, ca, ub, cb = (np.concatenate([p[i][k][idx] for p in ps]) for i, k in ((0, 0), (0, 2), (1, 0), (1, 2)))
        bom = (ca > .5) & (cb > .5)
        e = triangula(ua[bom], ub[bom], R, t)[1] if bom.sum() >= 60 else []
        if len(e):
            curva.append((float(np.mean(np.minimum(e, .1))), float(d)))
    if len(curva) < 10:
        return None
    (e, d), tipico = min(curva), np.median([c[0] for c in curva])
    # Sem mínimo nítido (braços parados) ou mínimo na borda da busca: não é resposta, é chute.
    return None if e > .7 * tipico or abs(d) > .38 else d


class OneEuro:
    """Filtro que segura o tremor parado e solta em movimento rápido (Casiez et al., 2012)."""

    def __init__(self, corte=1.5, beta=1.2):
        self.corte, self.beta, self.x = corte, beta, None

    def __call__(self, x, t):
        if self.x is None:
            self.x, self.dx, self.t = x.copy(), np.zeros_like(x), t
            return x
        dt = max(t - self.t, 1e-3)
        alfa = lambda fc: 1 / (1 + 1 / (2 * np.pi * fc * dt))
        self.dx += alfa(1.) * ((x - self.x) / dt - self.dx)
        vel = np.linalg.norm(self.dx, axis=-1, keepdims=True)
        self.x = self.x + alfa(self.corte + self.beta * vel * 5) * (x - self.x)
        self.t = t
        return self.x


class Suavizador:
    """Transforma leituras esparsas em movimento contínuo: segue a velocidade entre leituras e amortece a correção."""
    PREVE_MAX = .1  # teto da previsão (s): mais que isso passa do ponto em parada brusca

    def __init__(self):
        self.t = None

    @staticmethod
    def _poses(d):
        return [d["cabeca"], *d["trackers"].values()] + [(m["pos"], m["R"]) for m in d["maos"]]

    def novo(self, t, d):
        P, R = (np.array(x) for x in zip(*self._poses(d)))
        if self.t is not None and len(P) != len(self.P):  # um tracker entrou ou saiu
            self.t = None
        if self.t is None or t - self.t > .5:  # começo ou volta de uma perda: sem velocidade herdada
            self.V = self.W = np.zeros_like(P)
            if self.t is None:
                self.p, self.r, self.agora = P, R, None
                self.ab = [m["abertura"] for m in d["maos"]]
        else:
            dt = max(t - self.t, .015)
            giro = np.array([cv2.Rodrigues(a @ b.T)[0].ravel() for a, b in zip(R, self.R)])
            self.V = .5 * self.V + .5 * (P - self.P) / dt
            self.W = .5 * self.W + .5 * giro / dt
        self.t, self.P, self.R, self.d = t, P, R, d

    def solta(self):
        if self.t is not None:
            self.d = {**self.d, "maos": [{**m, **NADA} for m in self.d["maos"]]}

    def __call__(self, agora, tau):
        if self.t is None:
            return None
        k = 1. if self.agora is None else 1 - np.exp(-(agora - self.agora) / max(tau, 1e-4))
        self.agora = agora
        idade = agora - self.t
        # Leitura velha demais: a previsão se desfaz e a pose repousa na última posição medida.
        h = min(max(idade, 0), self.PREVE_MAX) * np.clip(2 - idade / .15, 0, 1)
        self.p = self.p + k * (self.P + self.V * h - self.p)
        alvo = [cv2.Rodrigues(w * h)[0] @ R for w, R in zip(self.W, self.R)]
        self.r = np.array([cv2.Rodrigues(k * cv2.Rodrigues(a @ r.T)[0])[0] @ r for a, r in zip(alvo, self.r)])
        self.ab = [a + k * (m["abertura"] - a) for a, m in zip(self.ab, self.d["maos"])]
        s = list(zip(self.p, self.r))
        return dict(cabeca=s[0], trackers=dict(zip(self.d["trackers"], s[1:-2])),
                    maos=[{**m, "pos": p, "R": R, "abertura": ab} for m, (p, R), ab in zip(self.d["maos"], s[-2:], self.ab)])


# ---------- mãos ----------

def _ang(a, b):
    return np.degrees(np.arccos(np.clip(unit(a) @ unit(b), -1, 1)))


def abertura(m):
    """5 valores (polegar..mínimo): 0 = punho, 1 = aberta (polaridade do /VMT/Skeleton/Scalar)."""
    pol = 1 - np.clip((_ang(m[2] - m[1], m[4] - m[3]) - 15) / 50, 0, 1)
    return np.array([pol] + [1 - np.clip((_ang(m[b] - m[0], m[b + 3] - m[b + 1]) - 25) / 120, 0, 1) for b in (5, 9, 13, 17)])


NADA = dict(gatilho=0., punho=0., menu=0, pulo=0, aperta=0, eixo=(0., 0.))  # menu é o botão B, pulo o A, aperta o clique do analógico


class Gestos:
    """Pinça: indicador = gatilho, médio = analógico por arraste, anelar = menu (B), mínimo = A. Punho = agarrar;
    segurando com o indicador esticado, dobrá-lo = gatilho (usar o objeto)."""
    LIGA, DESLIGA, CURSO, ZONA = .28, .45, .15, .15
    LIGA1, DESLIGA1 = .34, .55  # só o indicador em jogo: dá para aceitar uma pinça mais frouxa

    def __init__(self, firme=2):
        self.firme = firme  # leituras seguidas para ligar ou desligar
        self.solta()

    def solta(self):
        self.dedo, self.origem, self.punho, self.armado, self.cont = None, None, False, False, 0
        return dict(NADA)

    def __call__(self, m, ab, ombro=0., modo="completos", facil=1., curso=CURSO):
        """facil: acima de 1, a pinça vale com os dedos mais longe. curso: quantos metros de arraste enchem o analógico. modo: completos, simples (só clicar e agarrar) ou desligados. m: 21 pontos no mundo; ombro: referência do arraste, para andar com o corpo não mexer o analógico."""
        if modo == "desligados":
            return self.solta()
        simples = modo == "simples"
        self.punho = (ab[1:] < .35).all() or (self.punho and (ab[2:] < .55).sum() >= 2)
        d = np.linalg.norm(m[[8, 12, 16, 20]] - m[4], axis=1) / (np.linalg.norm(m[9] - m[0]) + 1e-6)
        if simples:
            d[1:] = 9.
        liga, desliga = (self.LIGA1 * facil, self.DESLIGA1 * facil) if simples else (self.LIGA * facil, self.DESLIGA * facil)
        rel = m[0] - ombro
        # Ligar e desligar pedem leituras seguidas: uma detecção ruim isolada não clica nem interrompe a caminhada.
        if self.punho:
            self.dedo, self.cont = None, 0
            self.armado = self.armado or ab[1] > .6
        else:
            self.armado = False
            muda = d[self.dedo] > desliga if self.dedo is not None else d.min() < liga
            self.cont = self.cont + 1 if muda else 0
            if self.cont >= self.firme:
                self.cont = 0
                self.dedo, self.origem = (int(d.argmin()), rel.copy()) if self.dedo is None else (None, None)
        eixo = np.zeros(2)
        if self.dedo == 1:  # cima = frente; a zona morta é descontada para o analógico não dar tranco ao sair dela
            e = np.clip((rel - self.origem)[:2] / curso, -1, 1)
            eixo = np.sign(e) * np.maximum(np.abs(e) - self.ZONA, 0) / (1 - self.ZONA)
        gat = self.dedo == 0 or (self.punho and self.armado and ab[1] < .35)
        return dict(gatilho=float(gat), punho=float(self.punho), menu=int(self.dedo == 2), pulo=int(self.dedo == 3), aperta=0,
                    eixo=tuple(map(float, eixo)))


# ---------- corpo -> dispositivos ----------

def referencial(P, altura=None):
    """Pose neutra (câmera) -> (R, t) câmera→mundo: olhando o monitor, pés no chão.
    Com `altura` (sentado) só cabeça e ombros contam, e a câmera é tida como nivelada: quadril atrás da mesa é chute."""
    cab, dir_ = P[[ORELHA_E, ORELHA_D]].mean(0), P[OMBRO[1]] - P[OMBRO[0]]
    if altura is None:
        pes = P[list(TORNOZELO)].mean(0)
        dir_ = dir_ + P[QUADRIL[1]] - P[QUADRIL[0]]
    else:
        lado = unit(dir_)
        cima = unit(np.array([0, -1., 0]) + lado * lado[1])
        pes = cab - cima * (.93 * altura - .08)
    cima = unit(cab - pes)
    R = base(dir_ - cima * (dir_ @ cima), cima).T
    return R, np.array([0, .08, 0]) - R @ pes  # tornozelo a ~8 cm do chão


def alinha(A, B, w):
    """Rotação que melhor leva a nuvem A à nuvem B (Kabsch): usa todos os pontos, então treme bem menos que 3 deles."""
    w = w[:, None] / (w.sum() + 1e-9)
    U, _, Vt = np.linalg.svd(((A - (A * w).sum(0)) * w).T @ (B - (B * w).sum(0)))
    return Vt.T @ np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))]) @ U.T


def leva(a, b):
    """Menor rotação que leva a direção a à direção b."""
    a, b = unit(a), unit(b)
    v, c = np.cross(a, b), a @ b
    s = np.linalg.norm(v)
    return np.eye(3) if s < 1e-6 else cv2.Rodrigues(v / s * np.arctan2(s, c))[0]


def mistura(A, B, k):
    """Rotação a uma fração k do caminho de A até B."""
    return cv2.Rodrigues(k * cv2.Rodrigues(B @ A.T)[0])[0] @ A


def _bases(P):
    """Orientações brutas dos trackers."""
    lado, tronco = P[QUADRIL[1]] - P[QUADRIL[0]], P[list(OMBRO)].mean(0) - P[list(QUADRIL)].mean(0)
    b = dict(quadril=base(lado, tronco), peito=base(P[OMBRO[1]] - P[OMBRO[0]], tronco))
    for l, s in enumerate("ed"):
        pe, canela = P[PONTA[l]] - P[CALCANHAR[l]], P[JOELHO[l]] - P[TORNOZELO[l]]
        b["pe_" + s] = base(np.cross(canela, -pe), canela)
        coxa, braco = P[QUADRIL[l]] - P[JOELHO[l]], P[OMBRO[l]] - P[COTOVELO[l]]
        b["joelho_" + s] = base(lado - unit(coxa) * (lado @ unit(coxa)), coxa)
        ante = P[COTOVELO[l]] - P[PULSO[l]]
        b["cotovelo_" + s] = base(np.cross(braco, ante), braco)
    return b


GRUPOS = dict(quadril=["quadril"], pes=["pe_e", "pe_d"], joelhos=["joelho_e", "joelho_d"], cotovelos=["cotovelo_e", "cotovelo_d"], peito=["peito"])
PERNAS = [np.array(p) for p in zip(JOELHO, TORNOZELO, CALCANHAR, PONTA)]
CORTE = np.full((N, 1), 1.5)  # Hz do filtro parado: mãos respondem mais, tronco e rosto tremem menos
CORTE[ROSTO], CORTE[list(OMBRO + QUADRIL)], CORTE[list(JOELHO + TORNOZELO + CALCANHAR + PONTA)] = 1., 1., 1.2


def tampada(cfg):
    """Há um headset na frente dos olhos?"""
    return cfg["headset"] or cfg["destino"] in ("headset_pc", "quest")


class Corpo:
    def __init__(self, cfg):
        self.cfg, self.pronto, self.tronco = cfg, False, cfg["modo"] != "completo"
        self.ancora = list(OMBRO if self.tronco else QUADRIL)
        self.nomes = [x for g in cfg["trackers"] for x in GRUPOS[g]] if cfg["modo"] == "completo" else []
        self.sensores, self.giros, self.Bmao = None, {}, [None, None]
        self.tampada, self.cabeca_fora = tampada(cfg), None  # headset cobre os olhos; cabeca_fora() dá a rotação dele
        self.firmeza = 1 - .8 * cfg["tremor"] / 100  # 1 = filtro normal
        self.gestos = [Gestos(2 + round(cfg["tremor"] / 25)) for _ in (0, 1)]
        self.reinicia_filtro()

    def reinicia_filtro(self):
        self.filtro, self.ultimo, self.t_ult, self.visto = OneEuro(CORTE * self.firmeza, 1.2 * self.firmeza), None, -9., [-9., -9.]
        self.braco = [-9., -9.]
        self.salto, self.yaw, self.yaw0, self.trava = np.zeros(N, int), 0., 0., [None, None]
        self.Rmao, self.ab = [np.eye(3), np.eye(3)], [np.ones(5), np.ones(5)]
        self.palma = [None, None]  # de cada mão, o que o _vira lembra
        self.g_ant = [g.solta() for g in self.gestos]
        self.Rb, self.freio = {}, [None, None]

    def calibra(self, P, medido):
        """P: mediana da pose neutra na câmera. Devolve a altura medida (m); sem triangulação, a escala vem da altura informada."""
        tronco = self.tronco
        esc = 1.
        if not medido and tronco:  # sentado: a largura entre os ombros da IA é ~20% da altura e não depende do que está escondido
            esc = float(np.clip(.2 * self.cfg["altura"] / np.linalg.norm(P[OMBRO[1]] - P[OMBRO[0]]), .7, 1.4))
        R, t = referencial(P * esc, self.cfg["altura"] if tronco else None)
        medida = ((P * esc)[[ORELHA_E, ORELHA_D]].mean(0) @ R.T + t)[1] / .93
        if not medido and not tronco:
            k = self.cfg["altura"] / medida
            esc, t = k, t * k
        L = elos(P)
        if tronco:  # braços e pernas podem estar escondidos: proporções médias, na escala da câmera
            L[:8] = np.tile((.186, .146, .245, .246), 2) * self.cfg["altura"] / esc
        self.carrega(dict(R=(R * esc).tolist(), t=t.tolist(), P=(P @ (R * esc).T + t).tolist(), elos=L.tolist()))
        return medida

    def carrega(self, estado):
        """Restaura uma calibração de pose salva."""
        self.estado, self.R, self.t = estado, np.array(estado["R"]), np.array(estado["t"])
        W = self.neutro_P = np.array(estado["P"])
        self.ossos = [np.linalg.norm(W[f] - W[p]) for p, f in OSSOS]
        if self.tronco:  # braço pode estar escondido ao calibrar: proporções médias do corpo humano
            self.ossos[:2] = self.ossos[4:6] = .186 * self.cfg["altura"], .146 * self.cfg["altura"]
        self.neutro = _bases(W)
        self.reinicia_filtro()
        self.pronto = True

    def recentra(self):
        """O lado para onde a cabeça olha agora vira a frente."""
        self.yaw0 = self.yaw

    def _limpa(self, W, conf, t):
        """Desfaz erros grosseiros da IA antes do filtro: pernas trocadas, saltos impossíveis e membros invisíveis."""
        U, dt = self.ultimo, t - self.t_ult
        e, d = PERNAS
        dist = lambda a, b: np.linalg.norm(W[a] - U[b], axis=1).mean()
        certo, trocado = dist(e, e) + dist(d, d), dist(e, d) + dist(d, e)
        if certo > .15 and trocado < .4 * certo:
            W[np.r_[e, d]] = W[np.r_[d, e]]
            conf[np.r_[e, d]] = conf[np.r_[d, e]]
        pulo = np.linalg.norm(W - U, axis=1) > .12 + 9 * dt  # 9 m/s: mais rápido que um soco
        pulo[33:] = False
        self.salto = np.where(pulo, self.salto + 1, 0)
        some = (conf < .2) | (pulo & (self.salto <= 3))
        some[33:] = False
        anc = self.ancora
        if some[anc].any():
            some[anc] = True
            anda = 0.
        else:
            anda = W[anc].mean(0) - U[anc].mean(0)
        W[some] = U[some] + anda  # segura o membro em relação ao corpo, não solto no lugar antigo da sala
        yaw = base(W[OMBRO[1]] - W[OMBRO[0]], np.array([0, 1., 0]))
        for l in (0, 1):  # braço escondido (debaixo da mesa, fora do quadro): baixa aos poucos para um repouso natural
            if conf[PULSO[l]] >= .2:
                self.braco[l] = t
            elif t - self.braco[l] > .7:
                cot = W[OMBRO[l]] + yaw @ np.array([(l * 2 - 1) * .04, -.3, 0])
                for i, alvo in ((COTOVELO[l], cot), (PULSO[l], cot + yaw @ np.array([0, .03, -.25]))):
                    W[i] = U[i] + anda + .12 * (alvo - U[i] - anda)

    def __call__(self, P, conf, t):
        """Pontos na câmera -> dict de dispositivos no mundo."""
        if t - self.t_ult > .5 and self.ultimo is not None:  # voltou de uma perda: não arrastar a pose velha
            self.reinicia_filtro()
        W, conf = P @ self.R.T + self.t, conf.copy()
        for l, s in enumerate("ed"):  # membro que não existe ou não mexe: a IA inventa um, tremendo
            if "braco_" + s in self.cfg["ausentes"]:
                conf[[COTOVELO[l], PULSO[l]]] = conf[MAO[l]:MAO[l] + 21] = 0
        for m in MAO:  # mão relativa ao pulso, para acompanhar a correção dos ossos
            W[m:m + 21] -= W[m].copy()
        if self.ultimo is not None:
            self._limpa(W, conf, t)
        F = self.neutro_P[ROSTO]
        firme = self.sensores.funde(W, conf, t, self.neutro_P, self.neutro, alinha(F, W[ROSTO], conf[ROSTO] + .05)) if self.sensores else {}
        for l in (0, 1):  # o pulso manda: é ele que a pessoa vê no jogo
            W[COTOVELO[l]], W[PULSO[l]] = dobra(W[OMBRO[l]], W[COTOVELO[l]], W[PULSO[l]], *self.ossos[4 * l:4 * l + 2])
        for (p, f), c in zip(OSSOS, self.ossos):
            if p not in PERNA:
                continue
            novo = W[p] + unit(W[f] - W[p]) * c
            for filho in {TORNOZELO[0]: (CALCANHAR[0], PONTA[0]), TORNOZELO[1]: (CALCANHAR[1], PONTA[1])}.get(f, ()):
                W[filho] += novo - W[f]
            W[f] = novo
        for l in (0, 1):
            self._vira(l, W, conf, t)
        antes = self.ultimo
        W = self.filtro(W, t).copy()
        dt, self.ultimo, self.t_ult = max(t - self.t_ult, 1e-3), W, t

        Rcab = alinha(F, W[ROSTO], conf[ROSTO] + .05)
        if "cabeca" in firme:
            Rcab = mistura(Rcab, *firme["cabeca"])
        self.Rcab = Rcab
        yaw, pitch, roll = euler(Rcab)
        self.yaw += (yaw - self.yaw + np.pi) % (2 * np.pi) - np.pi  # contínuo: dar meia-volta não faz a visão saltar
        y = self.yaw - self.yaw0  # o ajuste do giro some numa volta completa: senão a visão terminaria de costas para o corpo
        giro = rot("y", y + (self.cfg["giro_cabeca"] - 1) * np.sin(y)) @ rot("x", pitch) @ rot("z", roll)
        self.giros = dict(cabeca=self.yaw, peito=euler(base(W[OMBRO[1]] - W[OMBRO[0]], [0, 1., 0]))[0], quadril=euler(base(W[QUADRIL[1]] - W[QUADRIL[0]], [0, 1., 0]))[0])
        olhos = W[[OLHO_E, OLHO_D]].mean(0)
        if self.tampada:  # os olhos que a IA inventa atrás do headset pulam: parte das orelhas
            V, Rf = self.neutro_P, self.cabeca_fora and self.cabeca_fora()
            olhos = W[[ORELHA_E, ORELHA_D]].mean(0) + (Rcab if Rf is None else Rf) @ (V[[OLHO_E, OLHO_D]].mean(0) - V[[ORELHA_E, ORELHA_D]].mean(0))
        disp = dict(cabeca=(olhos, giro), trackers={}, maos=[])
        self.nomes += [k for k in firme if k in self.neutro and k not in self.nomes]  # sensor na coxa cria o tracker do joelho

        brutas = _bases(W) if self.nomes else {}
        onde = dict(quadril=W[list(QUADRIL)].mean(0), peito=.75 * W[list(OMBRO)].mean(0) + .25 * W[list(QUADRIL)].mean(0))
        for l, s in enumerate("ed"):
            onde |= {"joelho_" + s: W[JOELHO[l]], "cotovelo_" + s: .3 * W[OMBRO[l]] + .7 * W[COTOVELO[l]],
                     "pe_" + s: self._pe(l, W[TORNOZELO[l]], antes, dt)}
        for k in self.nomes:
            R = brutas[k] @ self.neutro[k].T
            if abs(np.linalg.det(R) - 1) < .01:  # degenerada (membro esticado): mantém a anterior
                self.Rb[k] = R
            if k in firme:
                self.Rb[k] = mistura(self.Rb.get(k, np.eye(3)), *firme[k])
            disp["trackers"][k] = (onde[k], self.Rb.get(k, np.eye(3)))

        for l, i in enumerate(MAO):
            m, ante = W[i:i + 21], W[PULSO[l]] - W[COTOVELO[l]]
            solto = self.g_ant[l]
            Bmao, self.Bmao[l] = self.Bmao[l], firme.get("mao_" + "ed"[l], (None,))[0]
            if self.palma[l] and (conf[i] > .5 or Bmao is None or self.Bmao[l] is None):  # dedos sumiram, braço não: _vira girou a mão junto com ele
                lado = m[5] - m[17]  # mínimo -> indicador = "cima" do controle em pose de aperto de mão
                self.Rmao[l] = base(np.cross(lado, m[0] - m[9]), lado) @ rot("x", np.radians(self.cfg["inclinacao_mao"]))
            elif Bmao is not None and self.Bmao[l] is not None:  # a câmera perdeu a mão, o sensor não
                self.Rmao[l] = self.Bmao[l] @ Bmao.T @ self.Rmao[l]
            if conf[i] > .5:
                self.visto[l] = t
                self.ab[l] = abertura(m)
                self.g_ant[l] = self.gestos[l](m + W[PULSO[l]], self.ab[l], W[OMBRO[l]], perfil(self.cfg)["gestos"], self.cfg["pinca"] / 100, self.cfg["arraste_cm"] / 100)
                if l == 0:
                    self.g_ant[l]["pulo"] = 0  # em muito jogo é o microfone: nunca por acidente
            else:
                if t - self.visto[l] > .3:  # solta tudo, senão o avatar sai andando sozinho
                    self.g_ant[l] = self.gestos[l].solta()
            pos = W[PULSO[l]] - self.Rmao[l] @ np.array([0, 0, .07])
            if self.cfg["alcance"] != 1 and self.cfg["alcance_lado"] in ("", "ed"[l]):  # amplia a partir do repouso: braço parado continua no lugar
                repouso = self.neutro_P[PULSO[l]] - self.neutro_P[OMBRO[l]]
                pos = pos + (self.cfg["alcance"] - 1) * (W[PULSO[l]] - W[OMBRO[l]] - repouso)
            if self.cfg["brusco"]:
                pos = self._freia(l, pos, W[OMBRO[l]], solto, dt)
            disp["maos"].append(dict(pos=pos, R=self.Rmao[l], abertura=self.ab[l], **self.g_ant[l]))
        return disp

    PERTO, PROVA, SOME = 60., 1.5, .4  # meia-volta passa de PERTO (graus) e pede PROVA (certezas somadas), menos depois de SOME (s) sem ver bem
    GIRO, BRACO, LENTO = 1200., 600., .12  # graus/s que a mão gira pela leitura e pelo antebraço; s de filtro numa leitura sem certeza

    def _vira(self, l, W, conf, t):
        """A IA às vezes lê a palma pelo avesso, e a mão daria meia-volta num quadro. Orientação sem confiança vira a anterior, levada
        pelo antebraço; os dedos continuam os da leitura."""
        f = slice(MAO[l], MAO[l] + 21)
        m, ante, vista = W[f].copy(), W[PULSO[l]] - W[COTOVELO[l]], conf[MAO[l]] > .5
        certeza = float(np.clip(2 * conf[MAO[l] + 9] / conf[MAO[l]] - 1, .05, 1)) if vista else 0.  # nunca zero: numa mão diferente a IA pode errar o lado sempre
        Rn = base(np.cross(m[5] - m[17], m[0] - m[9]), m[5] - m[17]) if vista else None
        if self.palma[l] is None:
            if vista:
                self.palma[l] = Rn, m, ante, t, Rn, 0., t
            return
        R, forma, a0, t0, outra, prova, ok = self.palma[l]
        dt = t - t0
        v = cv2.Rodrigues(leva(a0, ante))[0]
        v = cv2.Rodrigues(v * min(1, np.radians(self.BRACO * dt) / max(np.linalg.norm(v), 1e-6)))[0]  # cotovelo que pula não chicoteia a mão
        R, forma, outra = v @ R, forma @ v.T, v @ outra
        longe = lambda A: np.degrees(np.linalg.norm(cv2.Rodrigues(Rn @ A.T)[0]))
        if vista:
            g = longe(R)
            if g < self.PERTO:
                prova = 0.
            else:  # meia-volta: só acredita se as leituras seguintes concordam com ela
                prova, outra = certeza + (prova if longe(outra) < 45 else 0.), Rn
            if prova == 0 or prova > self.PROVA - (certeza > .05) * (t - ok) / self.SOME:  # faz tempo que não a via bem: aceita antes
                ok = t
                k = 1 - np.exp(-dt / (.02 + self.LENTO * (1 - certeza)))
                R = mistura(R, Rn, min(k, self.GIRO * dt / max(g, 1e-6)))
        if vista:
            forma = m @ (R @ Rn.T).T
        W[f], self.palma[l] = forma, (R, forma, ante, t, outra, prova, ok)

    def _freia(self, l, pos, ombro, botoes, dt):
        """Movimento brusco sem querer: a mão do avatar tem velocidade máxima e, enquanto ela corre atrás, os botões ficam como estavam."""
        rel, ant = pos - ombro, self.freio[l]
        if ant is not None:
            d, lim = rel - ant, self.cfg["brusco"] * dt
            corre = np.linalg.norm(d)
            if corre > lim:
                rel, self.g_ant[l] = ant + d * lim / corre, botoes
        self.freio[l] = rel
        return ombro + rel

    def _pe(self, l, p, antes, dt):
        """Pé de apoio fica cravado: sem isto o avatar patina parado."""
        p = np.array([p[0], max(p[1], .05), p[2]])
        if self.trava[l] is not None and np.linalg.norm(p - self.trava[l]) > .035:
            self.trava[l] = None
        elif self.trava[l] is None and antes is not None and p[1] < .13 and np.linalg.norm(p - antes[TORNOZELO[l]]) / dt < .1:
            self.trava[l] = p
        return p if self.trava[l] is None else self.trava[l]


# ---------- boneco sintético (modo "testar" e testes) ----------

def mao_sintetica(l, flex, pinca=None):
    """21 pontos relativos ao pulso, dedos para -z, polegar para cima; flex[5] de 0 (aberta) a 1 (punho)."""
    s = 1 if l == 0 else -1  # palma da esquerda aponta para +x
    m = np.zeros((21, 3))
    for d, y in enumerate((.03, .01, -.01, -.03)):
        p = np.array([0, y, -.09])
        m[5 + 4 * d], a = p, 0.
        for j, c in enumerate((.04, .025, .02)):
            a += np.radians((80, 90, 40)[j]) * flex[d + 1]
            p = p + c * np.array([s * np.sin(a), 0, -np.cos(a)])
            m[6 + 4 * d + j] = p
    p, a = np.array([s * .01, .03, -.02]), 0.
    m[1] = p
    for j in range(3):
        a += np.radians(35) * flex[0] * (j > 0)
        p = p + .032 * np.array([s * np.sin(a), .6 * np.cos(a), -.8 * np.cos(a)])
        m[2 + j] = p
    if pinca is not None:
        m[4] = m[8 + 4 * pinca] + .005
    return m


def boneco(t=0., parado=False):
    """Pessoa de 1,75 m em pé no mundo; em movimento, acena, vira a cabeça e fecha os dedos um a um."""
    k = 0. if parado else 1.
    P = np.zeros((N, 3))
    yaw = k * .5 * np.sin(t)
    cab = {NARIZ: (0, 0, -.12), OLHO_E: (-.03, .04, -.09), OLHO_D: (.03, .04, -.09), ORELHA_E: (-.075, .02, 0), ORELHA_D: (.075, .02, 0)}
    for i, v in cab.items():
        P[i] = np.array([0, 1.6, 0]) + rot("y", yaw) @ np.array(v)
    for i in (1, 3, 4, 6, 9, 10):
        P[i] = P[NARIZ]
    for l, s in enumerate((-1, 1)):
        P[OMBRO[l]], P[QUADRIL[l]] = (s * .19, 1.42, 0), (s * .12, .93, 0)
        passo = k * .06 * max(0, np.sin(t * 1.5 + l * np.pi))
        P[JOELHO[l]], P[TORNOZELO[l]] = (s * .12, .5 + passo, -.03 - passo), (s * .12, .08 + passo, 0)
        P[CALCANHAR[l]], P[PONTA[l]] = (s * .12, .03 + passo, .05), (s * .12, .02 + passo, -.17)
        P[COTOVELO[l]] = (s * .28, 1.15, -.05)
        alvo = np.array([s * (.3 + k * .1 * np.sin(t * 2)), 1.25 + k * .12 * np.sin(t * 3 + l), -.32])
        P[PULSO[l]] = P[COTOVELO[l]] + .25 * unit(alvo - P[COTOVELO[l]])
        f = np.zeros(5) if parado else np.clip(1.5 * np.sin(t * 1.2 - np.arange(5) * .5), 0, 1)
        P[MAO[l]:MAO[l] + 21] = P[PULSO[l]] + mao_sintetica(l, f)
        for i in (17, 19, 21):
            P[i + l] = P[PULSO[l]]
    return P
