"""Giroscópios no corpo: recebe trackers SlimeVR, owoTrack e VMC, casa cada um com um osso e o mistura com a câmera.
O protocolo dos trackers foi reescrito a partir da leitura do SlimeVR Server (MIT/Apache-2.0); veja AVISOS.md."""
import ipaddress
import re
import socket
import struct
import threading
import time

import cv2
import numpy as np

import nucleo as n
from idioma import T

PORTA, PORTA_VMC, SOME, MAXIMO = 6969, 39539, .5, 64
RESPOSTA = b"\x03Hey OVR =D 5".ljust(64, b"\0")
EIXOS = n.rot("x", -np.pi / 2)  # do sensor (z para cima) para o mundo (y para cima), como no servidor
# parte -> (texto, osso visto pela câmera, tracker que ela move)
PARTES = dict(cabeca=("Cabeça", None, None), peito=("Peito", None, "peito"), quadril=("Quadril", None, "quadril"))
for _l, _s, _t in ((0, "e", "esquerda"), (1, "d", "direita")):
    _o = _t[:-1] + "o"
    PARTES |= {"coxa_" + _s: (f"Coxa {_t}", (n.QUADRIL[_l], n.JOELHO[_l]), "joelho_" + _s), "canela_" + _s: (f"Canela {_t}", (n.JOELHO[_l], n.TORNOZELO[_l]), None),
               "pe_" + _s: (f"Pé {_o}", None, "pe_" + _s), "braco_" + _s: (f"Braço {_o}", (n.OMBRO[_l], n.COTOVELO[_l]), "cotovelo_" + _s),
               "antebraco_" + _s: (f"Antebraço {_o}", (n.COTOVELO[_l], n.PULSO[_l]), None), "mao_" + _s: (f"Mão {_t}", (n.MAO[_l], n.MAO[_l] + 9), None)}
ORDEM = [p for p in PARTES if p not in ("cabeca",)]
SUGERE = {1: "cabeca", 3: "peito", 4: "peito", 5: "quadril", 6: "quadril", 7: "coxa_e", 8: "coxa_d", 9: "canela_e", 10: "canela_d", 11: "pe_e", 12: "pe_d",
          13: "antebraco_e", 14: "antebraco_d", 15: "braco_e", 16: "braco_d", 17: "mao_e", 18: "mao_d"}  # TrackerPosition do SlimeVR
VMC_PAI = dict(Spine="Hips", Chest="Spine", UpperChest="Chest", Neck="UpperChest", Head="Neck")
VMC_PARTE = dict(Hips="quadril", UpperChest="peito", Head="cabeca")
for _L, _s in (("Left", "e"), ("Right", "d")):
    VMC_PAI |= {_L + "Shoulder": "UpperChest", _L + "UpperArm": _L + "Shoulder", _L + "LowerArm": _L + "UpperArm", _L + "Hand": _L + "LowerArm",
                _L + "UpperLeg": "Hips", _L + "LowerLeg": _L + "UpperLeg", _L + "Foot": _L + "LowerLeg"}
    VMC_PARTE |= {_L + "UpperArm": "braco_" + _s, _L + "LowerArm": "antebraco_" + _s, _L + "Hand": "mao_" + _s, _L + "UpperLeg": "coxa_" + _s,
                  _L + "LowerLeg": "canela_" + _s, _L + "Foot": "pe_" + _s}
# Parâmetros do próprio VRChat: uma parte custom não pode se chamar assim.
RESERVADOS = {x.lower() for x in "IsLocal Viseme Voice GestureLeft GestureRight GestureLeftWeight GestureRightWeight AngularY VelocityX VelocityY VelocityZ VelocityMagnitude "
              "Upright Grounded Seated AFK TrackingType VRMode MuteSelf InStation Earmuffs IsOnFriendsList AvatarVersion MocapGestoE MocapGestoD".split()}


def nome_custom(txt):
    """Nome que o VRChat aceita como parâmetro, ou ValueError com o motivo."""
    if not re.fullmatch(r"[A-Za-z0-9_]{1,32}", txt):
        raise ValueError(T("Use só letras sem acento, números e sublinhado, até 32."))
    if txt.lower() in RESERVADOS:
        raise ValueError(T("Esse nome já é usado pelo VRChat."))
    return txt


def matriz(x, y, z, w):
    """Quaternion -> matriz. ValueError se não for uma rotação."""
    q = np.array([x, y, z, w], float)
    k = np.linalg.norm(q)
    if not .5 < k < 2:  # também recusa nan
        raise ValueError
    x, y, z, w = q / k
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def le_osc(b, fundo=0):
    """Pacote OSC -> [(endereço, argumentos)]"""
    if b.startswith(b"#bundle\0") and fundo < 4:
        i, achou = 16, []
        while i + 4 <= len(b):
            k = struct.unpack_from(">i", b, i)[0]
            if k <= 0:
                break
            achou += le_osc(b[i + 4:i + 4 + k], fundo + 1)
            i += 4 + k
        return achou

    def texto(i):
        f = b.index(b"\0", i)
        return b[i:f].decode("ascii", "ignore"), f + 4 - f % 4
    end, i = texto(0)
    tags, i = texto(i)
    args = []
    for c in tags[1:]:
        if c in "TF":
            args.append(c == "T")
        elif c == "s":
            x, i = texto(i)
            args.append(x)
        else:
            args.append(struct.unpack_from(">f" if c == "f" else ">i", b, i)[0])
            i += 4
    return [(end, args)]


def pacotes(b):
    """Bytes de um tracker SlimeVR -> (número do pacote, [(tipo, dados)])"""
    tipo, num = struct.unpack_from(">iq", b)
    b = b[12:]
    if tipo not in (100, 101):
        return num, [(tipo, b)]
    achou, i, cab = [], 0, (">Hi" if tipo == 100 else ">BB")
    while i + struct.calcsize(cab) <= len(b):
        k, t = struct.unpack_from(cab, b, i)
        ini = i + struct.calcsize(cab[:2])
        if k:
            achou.append((t, b[i + struct.calcsize(cab):ini + k]))
        i = ini + k
    return num, achou


class Aparelho:
    """Um giroscópio. Sabe sua rotação; onde está preso e para que lado olha, quem descobre é a câmera."""

    def __init__(self, id, nome):
        self.id, self.nome, self.sugerida, self.R, self.t, self.bateria = id, nome, "", None, -9., None
        self.flex, self.toque, self.mexe, self.ta = None, -9., 0., -9.
        self.solta()

    def solta(self):
        """Esquece a referência: ligou de novo, mudou de lugar ou a pessoa pediu."""
        self.S0, self.B0, self.psi, self.delta, self.peso, self.amostras, self.tentou, self.B = None, None, None, 0., 0., [], -9., None

    def gira(self, R, t):
        if self.R is not None and t > self.t:
            v = np.linalg.norm(cv2.Rodrigues(R @ self.R.T)[0]) / max(t - self.t, 1e-3)
            self.mexe += .15 * (min(v, 10) - self.mexe)
        self.R, self.t = R, t

    @property
    def casado(self):
        return self.psi is not None

    def atual(self):
        """Rotação do osso no mundo desde que a referência foi tirada."""
        D = self.R @ self.S0.T
        if self.psi is None:  # ainda não sei para onde está virado: só o giro em torno da vertical vale de qualquer jeito
            return n.rot("y", _giro(D) + self.delta) @ self.B0
        return n.rot("y", self.psi + self.delta) @ D @ n.rot("y", -self.psi) @ self.B0

    def aprende(self, Bcam, eixos, t):
        """Compara o próprio movimento com o osso visto pela câmera para achar para que lado está preso."""
        D = self.R @ self.S0.T
        if D[1, 1] > .94 or len(self.amostras) > 400:  # menos de 20 graus de inclinação não informa nada
            return
        self.amostras.append((D, Bcam[:, eixos]))
        if len(self.amostras) < 25 or t - self.tentou < .3:
            return
        self.tentou = t
        am = self.amostras[-200:]
        Ds, C, d0 = np.array([a[0] for a in am]), np.array([a[1] for a in am]), self.B0[:, eixos]
        ang = np.radians(np.arange(0, 360, 5))
        Y = np.array([n.rot("y", a) for a in ang])
        P = np.einsum("aij,njk,alk,lm->anim", Y, Ds, Y, d0)
        custo = np.sqrt(np.mean(np.sum((P - C) ** 2, 2), (1, 2)))
        k = custo.argmin()
        # Só vale se um lado explica bem o movimento e o lado oposto explica mal.
        if custo[k] < .3 and custo[(k + 36) % 72] > 2 * custo[k] + .1:
            self.psi, self.delta = float(ang[k]), 0.


def _giro(R):
    """Quanto a rotação gira em torno da vertical."""
    return float(np.arctan2(R[0, 2] - R[2, 0], R[0, 0] + R[2, 2]))


class Sensores:
    def __init__(self, cfg, pede=lambda x: None, porta=PORTA, porta_vmc=PORTA_VMC):
        self.cfg, self.pede, self.ap, self.donos, self.vivo, self.t = cfg, pede, {}, {}, True, None
        self.trava, self.ossos, self.enviado = threading.Lock(), {}, {}
        self.aberta = {}
        self.portas = [(nome, s) for nome, p in (("slime", porta), ("vmc", porta_vmc)) if (s := self._abre(nome, p))]
        self.th = [threading.Thread(target=self._ouve, args=x, daemon=True) for x in self.portas]
        for th in self.th:
            th.start()

    def _abre(self, nome, porta):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.bind(("", porta))
        except OSError:  # o SlimeVR Server já está aberto: tudo bem, ele manda por VMC
            s.close()
            self.aberta[nome] = False
            return None
        s.settimeout(.25)
        self.aberta[nome] = True
        return s

    def fecha(self):
        self.vivo = False
        for th in self.th:
            th.join(1)
        for _, s in self.portas:
            s.close()

    def _ouve(self, nome, s):
        batida = 0.
        while self.vivo:
            agora = time.perf_counter()
            if nome == "slime" and agora - batida > .5:  # sem isto o tracker desiste em 3 s
                batida = agora
                for end in list(self.donos):
                    self._manda(s, struct.pack(">iq", 1, 0), end)
            try:
                b, end = s.recvfrom(2048)
            except (TimeoutError, OSError):
                continue
            if not ipaddress.ip_address(end[0]).is_private:
                continue
            try:
                if nome == "vmc":
                    self.vmc(b, time.perf_counter())
                else:
                    for r in self.slime(b, end, time.perf_counter()):
                        self._manda(s, r, end)
            except (ValueError, struct.error, IndexError):
                pass  # pacote quebrado ou de outro programa

    @staticmethod
    def _manda(s, b, end):
        try:
            s.sendto(b, end)
        except OSError:
            pass

    def _pega(self, id, nome):
        with self.trava:
            if id not in self.ap and len(self.ap) < MAXIMO:
                self.ap[id] = Aparelho(id, nome)
            return self.ap.get(id)

    # --- o que chega
    def slime(self, b, end, t):
        """Trata um datagrama de tracker e devolve as respostas."""
        num, lista = pacotes(b)
        dono = self.donos.get(end)
        if lista and lista[0][0] == 3:
            mac = lista[0][1][29 + (lista[0][1][28] if len(lista[0][1]) > 28 else 0):][:6]
            mac = mac.hex() if len(mac) == 6 and any(mac) else end[0]
            if not dono and len(self.donos) >= MAXIMO:
                return []
            if dono is None or num <= dono["num"]:  # ligou agora: a rotação dele recomeçou de outro lugar
                for a in list(self.ap.values()):
                    if a.id.startswith(mac + "/"):
                        a.solta()
            self.donos = {k: v for k, v in self.donos.items() if v["mac"] != mac} | {end: dict(mac=mac, num=num)}
            return [RESPOSTA]
        if dono is None:
            return []
        if num <= dono["num"] and num:  # atrasado: usá-lo faria o membro voltar no tempo
            return []
        dono["num"], respostas = max(num, dono["num"]), []
        ap = lambda i: self._pega(f"{dono['mac']}/{i}", f"Tracker {dono['mac'].replace(':', '')[-4:].upper()}" + (T(", extensão {i}", i=i) if i else ""))
        for tipo, d in lista:
            if tipo in (1, 16):
                self._gira(ap(int(tipo == 16)), struct.unpack_from(">4f", d), t)
            elif tipo == 17:
                self._gira(ap(d[0]), struct.unpack_from(">4f", d, 2), t)
            elif tipo == 23:
                self._gira(ap(d[0]), np.array(struct.unpack_from(">4h", d, 1)) / 32768, t)
            elif tipo == 10:
                respostas.append(b)
            elif tipo == 12:
                nivel = struct.unpack_from(">f", d, 4 if len(d) >= 8 else 0)[0]
                for a in list(self.ap.values()):
                    if a.id.startswith(dono["mac"] + "/") and np.isfinite(nivel):
                        a.bateria = float(np.clip(nivel, 0, 1))
            elif tipo == 13:
                if a := ap(d[0]):
                    a.toque = t
            elif tipo == 15:
                if (a := ap(d[0])) and len(d) >= 7:
                    a.sugerida = SUGERE.get(d[6], "")
                respostas.append(struct.pack(">iBB", 15, d[0], d[1]))
            elif tipo == 21:
                if d[0] in (2, 3):
                    self.pede("recentrar")
                elif d[0] == 4:
                    for a in list(self.ap.values()):
                        a.solta()
                elif d[0] == 5:
                    self.pede("pausar")
            elif tipo == 26:
                if (a := ap(d[0])) and np.isfinite(v := struct.unpack_from(">f", d, 1)[0]):
                    a.flex, a.t = float(v), t
        return respostas

    @staticmethod
    def _gira(a, q, t):
        if a:
            a.gira(EIXOS @ matriz(*q), t)

    def vmc(self, b, t):
        """Ossos (rotação local, Unity) e trackers soltos de um programa VMC."""
        chegou = False
        for end, x in le_osc(b):
            if end == "/VMC/Ext/Bone/Pos" and len(x) >= 8:
                self.ossos[x[0]], chegou = matriz(x[4], x[5], -x[6], -x[7]), True
            elif end == "/VMC/Ext/Root/Pos" and len(x) >= 8:
                self.ossos["root"] = matriz(x[4], x[5], -x[6], -x[7])
            elif end in ("/VMC/Ext/Tra/Pos", "/VMC/Ext/Hmd/Pos", "/VMC/Ext/Con/Pos") and len(x) >= 8:
                if a := self._pega(f"vmc/{str(x[0])[:40]}", f"VMC {str(x[0])[:24]}"):
                    a.gira(matriz(x[4], x[5], -x[6], -x[7]), t)
        if chegou:
            I, mundo = np.eye(3), {}

            def global_(o):
                if o not in mundo:
                    mundo[o] = (global_(VMC_PAI[o]) if o in VMC_PAI else self.ossos.get("root", I)) @ self.ossos.get(o, I)
                return mundo[o]
            for o, parte in VMC_PARTE.items():
                if o in self.ossos and (a := self._pega("vmc/" + o, "VMC " + o)):
                    a.sugerida = parte
                    a.gira(global_(o), t)

    def celular(self, id, nome, R, t):
        if a := self._pega(id, nome):
            a.gira(R, t)

    # --- quem está onde
    def parte(self, a):
        return self.cfg["sensores"].get(a.id, a.sugerida)

    def lista(self):
        with self.trava:
            return list(self.ap.values())

    def usando(self, agora):
        """{parte: aparelho vivo}. Dois na mesma parte: vale o que a pessoa escolheu."""
        ap = sorted(self.lista(), key=lambda a: a.id in self.cfg["sensores"])
        return {p: a for a in ap if (p := self.parte(a)) and agora - a.t < SOME and (a.R is not None or p.startswith("custom:"))}

    def trackers(self, agora):
        """Trackers do VRChat que passam a existir por causa dos sensores."""
        return [t for p in self.usando(agora) if p in PARTES and (t := PARTES[p][2])]

    def solta(self):
        for a in self.lista():
            a.solta()

    # --- junta com a câmera
    def funde(self, W, conf, t, neutro, bases0, Rcab, agora=None):
        """Troca em W a direção dos ossos com sensor e devolve {tracker ou parte: (rotação, peso)}. Rcab: rotação da cabeça vista."""
        usa, saida = self.usando(time.perf_counter() if agora is None else agora), {}
        dt, self.t = min(t - self.t, .2) if self.t else .03, t
        if not usa:
            return saida
        yaw = _giro(n.base(W[n.OMBRO[1]] - W[n.OMBRO[0]], np.array([0, 1., 0])))
        brutas = n._bases(W)
        for p in [x for x in ("cabeca", *ORDEM) if x in usa]:
            a, osso = usa[p], PARTES[p][1]
            if osso:
                i, f = osso
                visto, d0, eixos = min(conf[i], conf[f]) > .6, n.unit(neutro[f] - neutro[i]), None
                Y = n.rot("y", yaw)
                Bcam = Y @ n.leva(d0, Y.T @ (W[f] - W[i]))
            else:
                i = f = None
                if p == "cabeca":
                    visto, Bcam = conf[[n.ORELHA_E, n.ORELHA_D]].min() > .6, Rcab
                else:
                    pts = {"peito": n.CORPO_BASE, "quadril": list(n.QUADRIL)}.get(p) or [n.TORNOZELO["ed".index(p[-1])], n.PONTA["ed".index(p[-1])]]
                    visto, Bcam = conf[pts].min() > .6, brutas[p] @ bases0[p].T
                    visto = visto and abs(np.linalg.det(Bcam) - 1) < .01
            if a.S0 is None:
                if not visto:
                    continue
                a.S0, a.B0 = a.R.copy(), Bcam.copy()
            if visto and not a.casado:
                # Base alinhada ao osso: a primeira coluna é a direção dele, que é o que a câmera vê bem.
                Q = n.base(d0, np.array([.3, .2, .9])) if osso else np.eye(3)
                self._aprende(a, Bcam, Q, [0] if osso else [0, 1, 2], t)
            B = a.atual()
            if visto:  # o giro do sensor escorrega; a câmera não. Corrige devagar, para o erro dela não contaminar
                if osso:
                    v, c = B @ d0, n.unit(W[f] - W[i])
                    hv, hc = v[[0, 2]], c[[0, 2]]
                    e = np.arctan2(hv[1] * hc[0] - hv[0] * hc[1], hv @ hc) if min(np.linalg.norm(hv), np.linalg.norm(hc)) > .5 else 0.
                else:
                    e = _giro(Bcam @ B.T)
                a.delta += float(e) * min(dt / (4. if a.casado else 1.5), .3)
                B = a.atual()
            firme = a.casado or not osso
            alvo = (.75 if visto else 1.) if firme else 0.
            a.peso += np.clip(alvo - a.peso, -dt / .3, dt / .3)
            if not a.casado and not osso:  # giro do sensor, inclinação da câmera
                B = n.rot("y", _giro(B @ Bcam.T)) @ Bcam if visto else B
            a.B = B
            if osso and a.peso > 0 and not p.startswith("mao"):
                novo = W[i] + n.unit((1 - a.peso) * n.unit(W[f] - W[i]) + a.peso * (B @ d0)) * np.linalg.norm(neutro[f] - neutro[i])
                self._leva(W, conf, f, novo - W[f], usa)
                W[f] = novo
            if a.peso > 0:
                saida[PARTES[p][2] or p] = (B, a.peso)
        return saida

    @staticmethod
    def _aprende(a, Bcam, Q, eixos, t):
        B0, a.B0 = a.B0, a.B0 @ Q
        a.aprende(Bcam @ Q, eixos, t)
        a.B0 = B0

    @staticmethod
    def _leva(W, conf, f, d, usa):
        """O resto do membro acompanha a junta, se não estiver bem visto ou se também tiver sensor."""
        for l, s in enumerate("ed"):
            if f == n.JOELHO[l] and (conf[n.TORNOZELO[l]] < .5 or "canela_" + s in usa):
                W[[n.TORNOZELO[l], n.CALCANHAR[l], n.PONTA[l]]] += d
            elif f == n.TORNOZELO[l]:
                W[[n.CALCANHAR[l], n.PONTA[l]]] += d
            elif f == n.COTOVELO[l] and (conf[n.PULSO[l]] < .5 or "antebraco_" + s in usa):
                W[n.PULSO[l]] += d

    # --- partes que só existem no avatar
    def custom(self, corpo, agora, manda):
        """Cauda, orelha, asa: três ângulos em relação ao corpo, nos eixos do próprio aparelho. manda(nome, valor)."""
        for p, a in self.usando(agora).items():
            if not p.startswith("custom:"):
                continue
            nome, vals = p[7:], {p[7:] + "_Toque": agora - a.toque < .3}
            pai = corpo.giros.get(self.cfg["pai"].get(a.id, "quadril"), 0.)
            if a.R is not None:
                if a.S0 is None:
                    a.S0, a.B0, a.pai0 = a.R.copy(), np.eye(3), pai
                rel = a.S0.T @ n.rot("y", a.pai0 - pai) @ a.R
                vals |= {f"{nome}_{e}": float(x) for e, x in zip("XYZ", np.clip(np.degrees(cv2.Rodrigues(rel)[0].ravel()) / 90, -1, 1))}
            if a.flex is not None:
                vals[nome + "_Flex"] = float(a.flex)
            for k, x in vals.items():
                ant, quando = self.enviado.get(k, (None, -9.))
                muda = ant is None or (x != ant if isinstance(x, bool) else abs(x - ant) > .005)
                if muda or agora - quando > 1:  # reenvio: trocar de avatar zera os parâmetros
                    self.enviado[k] = (x, agora)
                    manda(k, x)
