"""Envia os dispositivos para onde a pessoa joga: SteamVR sem headset (VRto3D e VMT), SteamVR com headset de verdade (só VMT),
VRChat do Quest pelo Wi-Fi (trackers OSC) e, se ligado, programas VMC."""
import socket
import struct
import threading
import time
import numpy as np
from entrada import Entrada, junta
import nucleo as n
from nucleo import Suavizador, euler, quat
from rede import redes
from sensores import VMC_PAI, le_osc, matriz

VMT, VMT_RETORNO, OPENTRACK = 39570, 39571, 4242
VRCHAT, VMC_SAIDA = 9000, 39540
OSC_ID = dict(quadril=1, pe_e=2, pe_d=3, joelho_e=4, joelho_d=5, peito=6, cotovelo_e=7, cotovelo_d=8)  # os mesmos números do SlimeVR
MAOS, MODO_MAO, TRACKERS = (1, 2), (5, 6), dict(
    quadril=3, pe_e=4, pe_d=5, peito=6, joelho_e=7, joelho_d=8, cotovelo_e=9, cotovelo_d=10)  # modos 5/6 = Index, 7 = Vive Tracker


def osc(end, *args):
    s = lambda x: x.encode() + b"\0" * (4 - len(x) % 4)
    tag = lambda a: "FT"[a] if isinstance(a, bool) else "i" if isinstance(a, int) else "f"
    return s(end) + s("," + "".join(map(tag, args))) + b"".join(
        struct.pack(">i" if isinstance(a, int) else ">f", a) for a in args if not isinstance(a, bool))


def osc_txt(end, texto, *args):
    """Mensagem OSC cujo primeiro valor é um texto."""
    b, t = osc(end, *args), texto.encode("ascii", "ignore")
    fim = len(end) + 4 - len(end) % 4
    tags = (",s" + b[fim + 1:b.index(b"\0", fim)].decode()).encode()
    corpo = b[fim + len(tags) - 1 + 4 - (len(tags) - 1) % 4:]
    return b[:fim] + tags + b"\0" * (4 - len(tags) % 4) + t + b"\0" * (4 - len(t) % 4) + corpo


def pacote_cabeca(pos, R, altura_hmd):
    """Inverso do que o OpenTrackThread do VRto3D faz ao receber (X, Y, Z em cm; Yaw, Pitch, Roll em graus)."""
    yaw, pitch, roll = np.degrees(euler(R))
    return struct.pack("<6d", -100 * pos[0], -100 * (pos[1] - altura_hmd), 100 * pos[2], -yaw, pitch, roll)


def pose(i, modo, p, R):
    return osc("/VMT/Raw/Driver", i, modo, 0., *map(float, p), *map(float, quat(R)))


def mensagens(d):
    for i, modo, m in zip(MAOS, MODO_MAO, d["maos"]):
        yield pose(i, modo, m["pos"], m["R"])
        for dedo, v in enumerate(m["abertura"]):
            yield osc("/VMT/Skeleton/Scalar", i, dedo + 1, float(v), 0, 0)
            if dedo:
                yield osc("/VMT/Input/Trigger", i, dedo + 2, 0., float(1 - v))
        yield osc("/VMT/Skeleton/Apply", i, 0.)
        yield osc("/VMT/Input/Trigger", i, 0, 0., m["gatilho"])
        yield osc("/VMT/Input/Trigger/Click", i, 0, 0., int(m["gatilho"] > .7))
        yield osc("/VMT/Input/Trigger", i, 1, 0., m["punho"])
        yield osc("/VMT/Input/Trigger", i, 2, 0., m["punho"])
        yield osc("/VMT/Input/Button", i, 3, 0., m["menu"])
        yield osc("/VMT/Input/Button", i, 1, 0., m["pulo"])
        yield osc("/VMT/Input/Joystick", i, 1, 0., *m["eixo"])
        yield osc("/VMT/Input/Joystick/Click", i, 1, 0., int(m["aperta"]))
    for nome, pr in d["trackers"].items():
        yield pose(TRACKERS[nome], 7, *pr)


def pacote(msgs, limite=4098):
    """Junta as mensagens num bundle OSC: um envio por atualização em vez de ~40. O VMT lê até 4098 bytes."""
    b = b"#bundle\0" + struct.pack(">Q", 1) + b"".join(struct.pack(">i", len(m)) + m for m in msgs)
    assert len(b) <= limite, len(b)
    return b


F = np.diag([1., 1., -1.])  # OpenVR (z para trás) <-> Unity (z para a frente)


def trackers_osc(d):
    """Trackers do VRChat por OSC: posição em metros e ângulos em graus, nos eixos do Unity."""
    for nome, (p, R) in d["trackers"].items():
        g = np.degrees(euler(F @ R @ F))
        yield osc(f"/tracking/trackers/{OSC_ID[nome]}/position", *map(float, F @ p))
        yield osc(f"/tracking/trackers/{OSC_ID[nome]}/rotation", float(g[1]), float(g[0]), float(g[2]))
    p, R = d["cabeca"]  # o VRChat encosta este ponto no osso da cabeça do avatar: é o que alinha os dois mundos
    yield osc("/tracking/trackers/head/position", *map(float, F @ (p + R @ np.array([0, -.07, .08]))))


def parametro(nome, valor):
    return osc("/avatar/parameters/" + nome, valor)


def ossos_vmc(corpo):
    """Corpo inteiro como ossos do Unity: {nome: (posição, rotação)} no mundo. Tudo zero = pose em T olhando para a frente."""
    W, x, z = corpo.ultimo, np.array([1., 0, 0]), np.array([0, 0, 1.])
    b, meio = n._bases(W), lambda par: W[list(par)].mean(0)
    q, o = meio(n.QUADRIL), meio(n.OMBRO)
    r = dict(Hips=(q, b["quadril"]), Spine=(q + .2 * (o - q), b["quadril"]), Chest=(q + .5 * (o - q), b["peito"]), UpperChest=(q + .75 * (o - q), b["peito"]),
             Neck=(o + b["peito"] @ np.array([0, .03, 0]), b["peito"]), Head=(meio((n.ORELHA_E, n.ORELHA_D)) - [0, .05, 0], corpo.Rcab))
    for l, L in enumerate(("Left", "Right")):
        s = 2 * l - 1
        leva = lambda R, eixo, a, c: n.leva(R @ eixo, W[c] - W[a]) @ R
        braco = leva(b["peito"], s * x, n.OMBRO[l], n.COTOVELO[l])
        ante = leva(braco, s * x, n.COTOVELO[l], n.PULSO[l])
        coxa = leva(b["quadril"], np.array([0, -1., 0]), n.QUADRIL[l], n.JOELHO[l])
        canela = leva(coxa, np.array([0, -1., 0]), n.JOELHO[l], n.TORNOZELO[l])
        neutra = np.stack([[0, s, 0], [0, 0, -1], [-s, 0, 0]], 1)  # mão da pose em T nos eixos do controle
        mao = corpo.Rmao[l] @ n.rot("x", -np.radians(corpo.cfg["inclinacao_mao"])) @ neutra.T
        r |= {L + "Shoulder": (o + .3 * (W[n.OMBRO[l]] - o), b["peito"]), L + "UpperArm": (W[n.OMBRO[l]], braco), L + "LowerArm": (W[n.COTOVELO[l]], ante),
              L + "Hand": (W[n.PULSO[l]], mao), L + "UpperLeg": (W[n.QUADRIL[l]], coxa), L + "LowerLeg": (W[n.JOELHO[l]], canela),
              L + "Foot": (W[n.TORNOZELO[l]], b["pe_" + "ed"[l]] @ corpo.neutro["pe_" + "ed"[l]].T)}
        for d, dedo in enumerate(("Thumb", "Index", "Middle", "Ring", "Little")):
            flex, R = 1 - corpo.ab[l][d], mao
            p = W[n.PULSO[l]] + mao @ (np.array([s * .03, 0, -.03]) if d == 0 else np.array([s * .09, 0, .02 * d - .05]))
            for j, parte in enumerate(("Proximal", "Intermediate", "Distal")):
                R = R @ (n.rot("y", -s * flex * .5) if d == 0 else n.rot("z", -s * flex * np.radians((80, 90, 40)[j])))
                r[L + dedo + parte] = p, R
                p = p + R @ (np.array([s, 0, -1.]) * .023 if d == 0 else x * s * (.04, .025, .02)[j])
    return r


def pai_de(nome):
    """Osso do Unity ao qual este está preso, ou None no quadril."""
    return VMC_PAI.get(nome) or next((nome[:-len(a)] + c for a, c in (("Intermediate", "Proximal"), ("Distal", "Intermediate")) if nome.endswith(a)),
                                     ("Left" if nome.startswith("Left") else "Right") + "Hand" if nome != "Hips" else None)


def pacotes_vmc(corpo, t, rosto={}):
    r = ossos_vmc(corpo)
    msgs = [osc("/VMC/Ext/OK", 1), osc("/VMC/Ext/T", float(t)), osc_txt("/VMC/Ext/Root/Pos", "root", 0., 0., 0., 0., 0., 0., 1.)]
    for nome, (p, R) in r.items():
        pai = pai_de(nome)
        P0, R0 = r[pai] if pai else (np.zeros(3), np.eye(3))
        q = quat(R0.T @ R)
        msgs.append(osc_txt("/VMC/Ext/Bone/Pos", nome, *map(float, F @ (R0.T @ (p - P0))), float(q[0]), float(q[1]), float(-q[2]), float(-q[3])))
    if rosto:  # as expressões que todo avatar VRM tem
        v = lambda *ks: float(np.mean([rosto.get(k, 0.) for k in ks]))
        for nome, x in dict(A=v("jawOpen"), Blink_L=v("eyeBlinkLeft"), Blink_R=v("eyeBlinkRight"), Joy=v("mouthSmileLeft", "mouthSmileRight")).items():
            msgs.append(osc_txt("/VMC/Ext/Blend/Val", nome, x))
        msgs.append(osc("/VMC/Ext/Blend/Apply"))
    return [pacote(msgs[i:i + 14]) for i in range(0, len(msgs), 14)]


def meus_ips():
    return {i[4][0] for i in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)} | {"127.0.0.1", *redes()[0]}


def procura_quest(limite=2.):
    """IP do VRChat ligado em outro aparelho da rede, ou None. Ele se anuncia por mDNS (OSCQuery) quando o OSC está ligado."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.settimeout(.3)
        nome = b"".join(bytes([len(x)]) + x for x in (b"_oscjson", b"_tcp", b"local")) + b"\0"
        fim, prox = time.perf_counter() + limite, 0.
        meus = meus_ips()
        while time.perf_counter() < fim:
            if time.perf_counter() > prox:
                prox = time.perf_counter() + .7
                s.sendto(struct.pack(">6H", 0, 0, 1, 0, 0, 0) + nome + struct.pack(">2H", 12, 0x8001), ("224.0.0.251", 5353))
            try:
                b, (ip, _) = s.recvfrom(9000)
            except TimeoutError:
                continue
            if b"VRChat-Client" in b and ip not in meus:
                return ip
    except OSError:
        pass
    finally:
        s.close()
    return None


class Saida:
    def __init__(self, altura_hmd, porta=OPENTRACK):
        self.porta, self.altura_hmd, self.s, self.vivo = porta, altura_hmd, socket.socket(socket.AF_INET, socket.SOCK_DGRAM), None
        self.r = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.r.setblocking(False)
        try:
            self.r.bind(("127.0.0.1", VMT_RETORNO))
        except OSError:
            self.r = None
        self.eco, self.pediu, self.desde = [-9., -9.], -9., None  # quando o SteamVR devolveu cada mão; último pedido; desde quando espera
        self.treme = lambda l, forca, dura: None

    def envia_cabeca(self, p, R):
        self.s.sendto(pacote_cabeca(p, R, self.altura_hmd), ("127.0.0.1", self.porta))

    def envia(self, d):
        self.envia_cabeca(*d["cabeca"])
        self.s.sendto(pacote(mensagens(d)), ("127.0.0.1", VMT))
        agora = time.perf_counter()
        if self.vmt() in ("OK", "SEM MÃOS"):
            self.desde = self.desde or agora
            if agora - min(self.eco) > 2 and agora - self.pediu > 2:  # o VMT devolve a posição que o SteamVR tem de cada mão
                self.pediu = agora
                for i in MAOS:
                    self.s.sendto(osc_txt("/VMT/Subscribe/Device", f"VMT_{i}"), ("127.0.0.1", VMT))
        else:
            self.desde = None

    def chega(self):
        """As duas mãos estão mesmo dentro do SteamVR?"""
        return time.perf_counter() - min(self.eco) < 2

    def recentra(self, yaw):
        pass

    def vmt(self):
        """Texto de estado do driver VMT, que manda /VMT/Out/Alive enquanto o SteamVR está aberto."""
        if self.r is None:
            return "? (feche o VMT Manager)"
        for _ in range(50):
            try:
                b = self.r.recv(8192)
                if b.startswith(b"/VMT/Out/Alive"):
                    self.vivo = time.perf_counter()
                elif b.startswith(b"/VMT/Out/Haptic\0"):
                    i, _, forca, dura = le_osc(b)[0][1]
                    if i in MAOS:
                        self.treme(MAOS.index(i), forca, dura)
                elif b.startswith(b"/VMT/Out/Unavailable\0") and le_osc(b)[0][1][0] == 1:  # recém-instalado, ele recusa toda posição até ter uma Room Matrix; /Raw não a usa, então serve a neutra, sem gravar
                    self.s.sendto(osc("/VMT/Set/RoomMatrix/Temporary", 1., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1., 0.), ("127.0.0.1", VMT))
                elif b.startswith(b"/VMT/Out/SubscribedDevice\0"):
                    self._headset(le_osc(b)[0][1])
            except (BlockingIOError, ConnectionResetError):
                break
            except (ValueError, struct.error, IndexError):
                pass
        agora = time.perf_counter()
        if not self.vivo or agora - self.vivo > 5:
            return "SEM RESPOSTA"
        return "SEM MÃOS" if self.desde and agora - max(self.desde, min(self.eco)) > 8 else "OK"

    def _headset(self, args):
        for l, i in enumerate(MAOS):
            if args[0] == f"VMT_{i}":
                self.eco[l] = time.perf_counter()


class SaidaHeadset(Saida):
    """Quest ou outro headset ligado ao PC: o SteamVR já tem a cabeça e as mãos; daqui vão só os trackers do corpo, no lugar certo.
    O mundo da câmera é encaixado no do headset pela cabeça, que os dois veem."""

    def __init__(self):
        super().__init__(0.)
        self.hmd, self.t_hmd, self.pediu, self.psi, self.t, self.pares, self.par, self.antes = None, -9., -9., None, None, [], -9., None

    def _headset(self, args):
        if args[0] == "HMD":
            self.hmd, self.t_hmd = (np.array(args[1:4]), matriz(*args[4:8])), time.perf_counter()

    def recentra(self, yaw):
        """A pessoa está de frente: o lado para onde o headset olha é o lado para onde o corpo está."""
        if self.hmd:
            self.psi, self.pares = euler(self.hmd[1])[0] - yaw, []

    def encaixa(self, cab, agora):
        """Atualiza giro e deslocamento entre os dois mundos."""
        if agora - self.par > .1:
            self.par = agora
            self.pares = (self.pares + [(cab[[0, 2]], self.hmd[0][[0, 2]])])[-600:]
            A, B = (np.array(x) for x in zip(*self.pares))
            A, B = A - A.mean(0), B - B.mean(0)
            # Andou o bastante: o próprio caminho da cabeça diz o giro, sem depender de estar olhando para a frente.
            if len(A) > 50 and np.linalg.norm(A.std(0)) > .2:
                giro = np.arctan2((A[:, 1] * B[:, 0] - A[:, 0] * B[:, 1]).sum(), (A * B).sum())
                sobra = B - A @ n.rot("y", giro)[np.ix_([0, 2], [0, 2])].T
                if np.sqrt((sobra ** 2).sum(1).mean()) < .35 * np.linalg.norm(A.std(0)):
                    self.psi = giro if self.psi is None else self.psi + .02 * ((giro - self.psi + np.pi) % (2 * np.pi) - np.pi)
        Y = n.rot("y", self.psi or 0.)
        alvo = self.hmd[0] - Y @ cab
        k = 1. if self.t is None or agora - self.antes > .5 else 1 - np.exp(-(agora - self.antes) / .15)
        self.t, self.antes = alvo if k == 1. else self.t + k * (alvo - self.t), agora
        return Y, self.t

    def envia(self, d):
        agora = time.perf_counter()
        self.vmt()
        if agora - self.t_hmd > 2:
            if agora - self.pediu > 2:  # pede de novo se o SteamVR reiniciou
                self.pediu = agora
                self.s.sendto(osc_txt("/VMT/Subscribe/Device", "HMD"), ("127.0.0.1", VMT))
            return
        Y, t = self.encaixa(d["cabeca"][0], agora)
        self.s.sendto(pacote([pose(TRACKERS[k], 7, Y @ p + t, Y @ R) for k, (p, R) in d["trackers"].items()]), ("127.0.0.1", VMT))


class SaidaQuest:
    """VRChat rodando no próprio Quest: trackers por OSC no Wi-Fi. Cabeça e mãos são as do Quest."""

    def __init__(self, ip, porta=VRCHAT):
        self.alvo, self.s, self.k, self.giros, self.ok = (ip, porta), socket.socket(socket.AF_INET, socket.SOCK_DGRAM), 0, [], False

    def recentra(self, yaw):
        """Uma rotação avulsa gira os trackers na hora (menos de 300 ms entre elas seria fluxo contínuo). Três, porque o Wi-Fi perde pacote."""
        agora = time.perf_counter()
        self.giros = [(agora + i * .5, float(np.degrees(-yaw))) for i in range(3)]

    def envia(self, d):
        self.k += 1
        if self.k % 2:  # 45 por segundo
            return
        msgs = list(trackers_osc(d))
        if self.giros and time.perf_counter() > self.giros[0][0]:
            msgs.append(osc("/tracking/trackers/head/rotation", 0., self.giros.pop(0)[1], 0.))
        try:
            self.s.sendto(pacote(msgs, 1400), self.alvo)
            self.ok = True
        except OSError:  # Wi-Fi caiu: segue tentando
            self.ok = False

    def vmt(self):
        return "OK" if self.ok else "SEM RESPOSTA"


class SaidaNenhuma:
    """Só outros programas: o Motor já manda o VMC, e não há jogo para receber mais nada."""

    def envia(self, d):
        pass

    def vmt(self):
        return "OK"


class Transmissor:
    """Envia a 90 Hz em thread própria, suavizando entre as leituras (que chegam a 15-40 por segundo)."""

    def __init__(self, saida, cfg, pede=lambda x: None):
        self.saida, self.cfg, self.suave, self.trava, self.erro = saida, cfg, Suavizador(), threading.Lock(), None
        self.vmt, self.ativo, self.pausado, self.entrada = saida.vmt, True, False, Entrada(cfg, pede)
        saida.treme = self.entrada.treme
        self.cabeca = self.mandos = lambda: None  # o celular, quando há um: rotação da cabeça e joystick
        self.recentra = saida.recentra if hasattr(saida, "recentra") else lambda yaw: None
        self.th = threading.Thread(target=self._loop, daemon=True)
        self.th.start()

    def novo(self, t, d):
        with self.trava:
            self.suave.novo(t, d)

    def solta(self):
        with self.trava:
            self.suave.solta()

    def _loop(self):
        prox = time.perf_counter()
        try:
            while self.ativo:
                with self.trava:
                    d = self.suave(time.perf_counter(), self.cfg["suavizacao_ms"] / 1000)
                R = self.cabeca()  # direto do giroscópio, sem filtro: na cabeça, atraso enjoa
                if d:
                    if R is not None:
                        d["cabeca"] = d["cabeca"][0], R
                    if not self.pausado and self.cfg["destino"] == "steamvr":
                        self.entrada.aplica(d)
                        m = self.mandos()
                        if m:
                            junta(d, None, m)
                    self.saida.envia(d)
                elif R is not None:  # ainda sem câmera: já dá para olhar em volta
                    self.saida.envia_cabeca(np.array([0, .93 * self.cfg["altura"], 0]), R)
                self.entrada.motores()
                prox = max(prox + 1 / 90, time.perf_counter() - .05)
                time.sleep(max(prox - time.perf_counter(), 0))
        except Exception as e:
            self.erro = f"{type(e).__name__}: {e}"

    def para(self):
        self.ativo = False
        self.th.join(1)
        self.entrada.motores(para=True)
        with self.trava:
            self.suave.solta()
            d = self.suave(time.perf_counter(), self.cfg["suavizacao_ms"] / 1000)
        if d:
            self.saida.envia(d)
        for x in filter(None, (getattr(self.saida, k, None) for k in "sr")):  # presa aqui, a porta do VMT falta à próxima sessão
            x.close()
