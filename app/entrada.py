"""Controle de Xbox e teclado/mouse do Windows virando botões e analógicos das mãos."""
import os
import time

import numpy as np

from gestos import ACOES
from nucleo import NADA
from perfis import LETRAS, perfil

# Tecla virtual do Windows -> o que faz em qualquer jogo: (mão, eixo, sinal) no analógico ou (mão, campo) no botão. As outras são do perfil.
FIXAS = {0x57: (0, 1, 1), 0x53: (0, 1, -1), 0x41: (0, 0, -1), 0x44: (0, 0, 1), 0x51: (1, 0, -1), 0x45: (1, 0, 1),  # W S A D, Q E
         0x25: (1, 0, -1), 0x27: (1, 0, 1), 0x26: (1, 1, 1), 0x28: (1, 1, -1),  # setas: o analógico direito inteiro
         0x01: (1, "gatilho"), 0x02: (1, "punho")}  # mouse
INTERRUPTORES = dict(espaco=("Espaço", 0x20), enter=("Enter", 0x0D), **{f"f{i}": (f"F{i}", 0x6F + i) for i in range(1, 13)})  # teclas que os interruptores adaptados costumam mandar
STEAMVR = {"vrserver.exe", "vrcompositor.exe", "vrmonitor.exe"}  # a janela do VRto3D é do SteamVR


def eixo(x, y, morta=.2, cheio=1.):
    """Zona morta radial, sem tranco ao sair dela. `cheio`: daí para fora já é o máximo."""
    r = np.hypot(x, y)
    k = 0. if r < morta else (min(r, cheio) - morta) / (cheio - morta) / r
    return float(x * k), float(y * k)


def teclas(p):
    """Código de cada tecla -> o que aperta, no perfil `p`."""
    return {**FIXAS, **{LETRAS[t]: ACOES[a][1:] for a, t in p["teclas"].items() if t}}


def do_teclado(vks, mapa=FIXAS):
    """Teclas apertadas -> [mão esquerda, mão direita]"""
    m, e = [dict(NADA), dict(NADA)], np.zeros((2, 2))
    for vk in vks:
        a = mapa[vk]
        if len(a) == 3:
            e[a[0], a[1]] += a[2]
        else:
            m[a[0]][a[1]] = 1
    for l in (0, 1):
        m[l]["eixo"] = eixo(*e[l])
    return m


def do_mouse(dx, dy, curso=110):
    r = max(np.hypot(dx, dy) / curso, 1.)
    return eixo(dx / curso / r, -dy / curso / r)


def do_controle(b, lt, rt, lx, ly, rx, ry, folga=.2):
    """Estado do XInput -> [mão esquerda, mão direita]"""
    f = lambda bit: int(bool(b & bit))
    g = lambda v: 0. if v < 30 else v / 255
    return [dict(gatilho=g(lt), punho=float(f(0x100)), menu=f(0x8000), pulo=f(0x4000), aperta=f(0x40), eixo=eixo(lx / 32767, ly / 32767, folga)),  # LT LB Y X, apertar o analógico
            dict(gatilho=g(rt), punho=float(f(0x200)), menu=f(0x2000), pulo=f(0x1000), aperta=f(0x80), eixo=eixo(rx / 32767, ry / 32767, folga))]  # RT RB B A, apertar o analógico


CIMA, BAIXO, ESQUERDA, DIREITA, START, VIEW, LS, RS, A, B = 1, 2, 4, 8, 0x10, 0x20, 0x40, 0x80, 0x1000, 0x2000


class Menu:
    """O menu redondo do VRChat no controle de Xbox: View abre, o direcional ou o analógico aponta, A escolhe e B volta.
    O jogo abre com o analógico apertado e escolhe no gatilho da mesma mão, o que num controle comum dá nó nos dedos.
    Ele também não conta se o menu está aberto: por isso o analógico nunca fica preso aqui, e o modo acaba sozinho."""
    DURA = 8.

    def __init__(self):
        self.lado, self.ate, self.antes, self.usou, self.fora = None, -9., 0, False, False

    def __call__(self, m, b, t, redondo=True):
        """m: [mão esquerda, mão direita] de do_controle, mudadas aqui. redondo: o jogo tem esse menu."""
        novo, self.antes = b & ~self.antes, b
        if b & VIEW:
            m[0]["aperta"] = 1
        if b & START:
            m[0]["menu"] = 1
        if t > self.ate or novo & START or not redondo:
            self.lado = None
        for l, abre in enumerate((VIEW | LS, RS)):
            if novo & abre and redondo:
                fechou = self.lado == l and self.usou  # apertar de novo sem ter usado é de quem viu o menu fechar e quer abrir
                self.lado, self.ate, self.usou = None if fechou else l, t + self.DURA, False
        x, y = bool(b & DIREITA) - bool(b & ESQUERDA), bool(b & CIMA) - bool(b & BAIXO)
        l = self.lado or 0
        if x or y:
            m[l]["eixo"] = eixo(x, y)  # fora do menu, o direcional anda
        if self.lado is None:
            return m
        if any(m[1 - l]["eixo"]):  # virou ou andou com o outro analógico: voltou ao jogo
            self.lado = None
            return m
        if not (x or y):
            m[l]["eixo"] = eixo(*m[l]["eixo"], .2, .9)  # o analógico solto passa do centro e voltava a escolher do outro lado
        fora, antes = any(m[l]["eixo"]), self.fora
        self.fora = fora
        if b & A:
            m[1]["pulo"], m[l]["gatilho"] = 0, 1.
        if b & B:
            m[1]["menu"], m[l]["gatilho"], m[l]["eixo"] = 0, 1., (0., 0.)  # o gatilho com o analógico no centro volta
        if novo & (A | B | CIMA | BAIXO | ESQUERDA | DIREITA) or fora and not antes:
            self.ate, self.usou = t + self.DURA, True
        return m


class Entrada:
    def __init__(self, cfg, pede=lambda x: None):
        self.pede, self.presas, self.menu = pede, set(), Menu()
        self.motor, self.tremendo = [(0., -9.), (0., -9.)], (0, 0)  # por mão: força e até quando
        self.cfg, self.controle, self.no_jogo = cfg, False, False
        self.x = self.u = self.k = None
        self.ponteiro, self.t_ent, self.t_tecla, self.t_esq = None, None, -9., -9.
        self.pad, self.t_pad, self.t_jan, self.origem, self.erro = 0, -9., -9., None, None
        if os.name != "nt":
            return
        import ctypes
        self.c, self.u, self.k = ctypes, ctypes.windll.user32, ctypes.windll.kernel32

        class Estado(ctypes.Structure):
            _fields_ = [("n", ctypes.c_uint32), ("b", ctypes.c_uint16), ("lt", ctypes.c_uint8), ("rt", ctypes.c_uint8),
                        *((k, ctypes.c_int16) for k in ("lx", "ly", "rx", "ry"))]
        self.Estado = Estado
        self.k.OpenProcess.restype = self.u.GetForegroundWindow.restype = ctypes.c_void_p
        for dll in ("xinput1_4", "xinput1_3", "xinput9_1_0"):
            try:
                self.x = ctypes.WinDLL(dll)
                break
            except OSError:
                pass

    def _controle(self, t):
        if not self.controle and t - self.t_pad < 2:  # perguntar por controle ausente é lento
            return None
        self.t_pad, e = t, self.Estado()
        for i in ([self.pad] if self.controle else range(4)):
            if self.x.XInputGetState(i, self.c.byref(e)) == 0:
                self.pad, self.controle = i, True
                return self.menu(do_controle(e.b, e.lt, e.rt, e.lx, e.ly, e.rx, e.ry, self.cfg["folga"] / 100), e.b, t, "vrchat.exe" in perfil(self.cfg)["exe"])
        self.controle = False
        return None

    def treme(self, l, forca, dura):
        """O jogo pediu para a mão vibrar. Pulso curto demais o motor nem sente."""
        if self.cfg["vibra"]:
            self.motor[l] = forca and min(max(forca, .25), 1.), time.perf_counter() + min(max(dura, .06), 2.)

    def motores(self, para=False):
        v = tuple(int(65535 * f) if not para and time.perf_counter() < ate else 0 for f, ate in self.motor)
        if v != self.tremendo and self.x and self.controle:
            self.x.XInputSetState(self.pad, self.c.byref((self.c.c_uint16 * 2)(*v)))
        self.tremendo = v

    def _janela(self):
        """Só ouve o teclado com o jogo na frente: digitar no Discord não pode mover o avatar."""
        c, pid, n = self.c, self.c.c_uint32(), self.c.c_uint32(512)
        self.u.GetWindowThreadProcessId(c.c_void_p(self.u.GetForegroundWindow()), c.byref(pid))
        h, nome = self.k.OpenProcess(0x1000, False, pid), c.create_unicode_buffer(512)
        if not h:
            return False
        self.k.QueryFullProcessImageNameW(c.c_void_p(h), 0, nome, c.byref(n))
        self.k.CloseHandle(c.c_void_p(h))
        return nome.value.rsplit("\\", 1)[-1].lower() in {*STEAMVR, *perfil(self.cfg)["exe"]}

    def le(self):
        """(controle ou None, teclado ou None)"""
        t = time.perf_counter()
        pad = self._controle(t) if self.x else None
        if not self.u or not self.cfg["teclado"]:
            self.no_jogo = False
            return pad, None
        if t - self.t_jan > .1:
            self.t_jan, self.no_jogo = t, self._janela()
        if not self.no_jogo:
            self.origem = None
            return pad, None
        meus = {INTERRUPTORES[k][1] for k in self.cfg["interruptores"]}
        mapa = teclas(perfil(self.cfg))
        tec = do_teclado([v for v in mapa if v not in meus and self.u.GetAsyncKeyState(v) & 0x8000], mapa)
        if self.u.GetAsyncKeyState(0x04) & 0x8000:  # botão do meio segurado: arrastar o mouse vira o analógico, bom para os radiais
            p = (self.c.c_long * 2)()
            self.u.GetCursorPos(self.c.byref(p))
            self.origem = self.origem or (p[0], p[1])
            tec[1]["eixo"] = do_mouse(p[0] - self.origem[0], p[1] - self.origem[1])
        else:
            self.origem = None
        return pad, tec

    def _digitando(self):
        """Teclou algo há pouco? O Windows só diz quando foi a última entrada, nunca qual tecla; se o ponteiro andou, era o mouse."""
        c, p = self.c, (self.c.c_long * 2)()
        ult = (c.c_uint32 * 2)(8, 0)  # LASTINPUTINFO: tamanho e hora
        self.u.GetLastInputInfo(c.byref(ult))
        self.u.GetCursorPos(c.byref(p))
        andou, self.ponteiro = (p[0], p[1]) != self.ponteiro, (p[0], p[1])
        if ult[1] != self.t_ent:
            self.t_ent = ult[1]
            self.t_tecla = -9. if andou else time.perf_counter()
        return time.perf_counter() - self.t_tecla < .7

    def interruptores(self, d, apertada):
        """Tecla de interruptor -> ação de gesto. A de botão vale enquanto segura; pausar, calibrar e recentrar, uma vez por aperto."""
        agora = {k for k in self.cfg["interruptores"] if apertada(INTERRUPTORES[k][1])}
        for k in agora:
            acao = self.cfg["interruptores"][k]
            _, mao, campo = ACOES[acao]
            if campo:
                d["maos"][1 if mao is None else mao][campo] = 1
            elif acao != "nada" and k not in self.presas:
                self.pede(acao)
        self.presas = agora

    def aplica(self, d):
        try:
            pad, tec = self.le()
            jogando = bool(self.u) and (self.no_jogo or self._janela())
            digita = bool(self.u) and not jogando and self._digitando()
        except Exception as e:  # controle é opcional: não pode derrubar o rastreamento
            self.x = self.u = None
            self.controle = self.no_jogo = False
            self.erro = f"{type(e).__name__}: {e}"
            return
        if tec and tec[0] != do_teclado([])[0]:
            self.t_esq = time.perf_counter()
        for l, m in enumerate(d["maos"]):  # dedos no teclado parecem pinça e punho: digitar numa conversa ou andar no WASD não pode clicar
            if digita or l == 0 and time.perf_counter() - self.t_esq < .5:
                m.update({k: v for k, v in NADA.items() if k != "eixo"})
        junta(d, pad, tec)
        if jogando and self.cfg["interruptores"]:
            self.interruptores(d, lambda vk: self.u.GetAsyncKeyState(vk) & 0x8000)


def junta(d, pad, tec):
    for l, m in enumerate(d["maos"]):
        if pad:  # segurando o controle, a câmera só veria punhos fechados e pinças falsas
            m.update(NADA)
            m["abertura"] = np.full(5, .85)
        for f in filter(None, (pad, tec)):
            for k in ("gatilho", "punho", "menu", "pulo", "aperta"):
                m[k] = max(m[k], f[l][k])
            if any(f[l]["eixo"]):
                m["eixo"] = f[l]["eixo"]
            if f[l]["punho"]:
                m["abertura"] = np.zeros(5)
            elif f[l]["gatilho"]:
                m["abertura"] = np.where(np.arange(5) == 1, 1 - f[l]["gatilho"], m["abertura"])
