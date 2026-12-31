"""Rosto -> VRChat por OSC. Olhar e piscar valem em qualquer avatar; boca e sobrancelha, nos que têm face tracking (padrão VRCFaceTracking)."""
import json
import re
import socket
import time
from pathlib import Path

import numpy as np

from saida import osc

PASTA = Path.home() / "AppData/LocalLow/VRChat/VRChat/OSC"


def expressoes(a):
    """52 formas ARKit do MediaPipe -> nomes que os avatares usam (Unified Expressions v2 e os antigos mais comuns)."""
    g = lambda k: float(a.get(k, 0.))
    v = dict(JawOpen=g("jawOpen"), JawLeft=g("jawLeft"), JawRight=g("jawRight"), JawForward=g("jawForward"), MouthClosed=g("mouthClose"),
             MouthRaiserUpper=g("mouthShrugUpper"), MouthRaiserLower=g("mouthShrugLower"),
             EyeTrackingActive=1., ExpressionTrackingActive=1., LipTrackingActive=1.)
    pares = dict(EyeWide="eyeWide", EyeSquint="eyeSquint", BrowOuterUp="browOuterUp", BrowLowerer="browDown", BrowPinch="browDown", BrowDown="browDown",
                 CheekSquint="cheekSquint", NoseSneer="noseSneer", MouthUpperUp="mouthUpperUp", MouthLowerDown="mouthLowerDown",
                 MouthCornerPull="mouthSmile", MouthCornerSlant="mouthSmile", MouthSmile="mouthSmile", MouthFrown="mouthFrown",
                 MouthStretch="mouthStretch", MouthDimple="mouthDimple", MouthPress="mouthPress")
    iguais = dict(BrowInnerUp="browInnerUp", CheekPuff="cheekPuff", LipPucker="mouthPucker", LipFunnel="mouthFunnel",
                  LipPuckerUpper="mouthPucker", LipPuckerLower="mouthPucker", LipFunnelUpper="mouthFunnel", LipFunnelLower="mouthFunnel",
                  LipSuckUpper="mouthRollUpper", LipSuckLower="mouthRollLower")
    for l in ("Left", "Right"):
        v |= {k + l: g(x + l) for k, x in pares.items()} | {k + l: g(x) for k, x in iguais.items()}
        v |= {"MouthUpper" + l: g("mouth" + l), "MouthLower" + l: g("mouth" + l), "EyeClosed" + l: g("eyeBlink" + l), "EyeOpen" + l: 1 - g("eyeBlink" + l)}
        v["BrowUp" + l] = .6 * v["BrowOuterUp" + l] + .4 * v["BrowInnerUp" + l]
        v["BrowExpression" + l] = .5 * (v["BrowInnerUp" + l] + v["BrowOuterUp" + l]) - v["BrowDown" + l]
        v["EyeLid" + l] = .75 * v["EyeOpen" + l] + .25 * v["EyeWide" + l]
        v["MouthSad" + l] = max(v["MouthFrown" + l], v["MouthStretch" + l])
        v["SmileSad" + l] = v["MouthSmile" + l] - v["MouthSad" + l]
        v["SmileFrown" + l] = v["MouthSmile" + l] - v["MouthFrown" + l]
        v["MouthCornerY" + l] = v["MouthCornerSlant" + l] - v["MouthFrown" + l]
        v["MouthTightenerStretch" + l], v["CheekPuffSuck" + l] = -v["MouthStretch" + l], v["CheekPuff" + l]
        v["LipSuckFunnelUpper" + l], v["LipSuckFunnelLower" + l] = (v["LipSuck" + p + l] - v["LipFunnel" + l] for p in ("Upper", "Lower"))
        fora, s = g("eyeLookOut" + l) - g("eyeLookIn" + l), 1 if l == "Right" else -1
        v["Eye" + l + "X"], v["Eye" + l + "Y"] = s * fora, g("eyeLookUp" + l) - g("eyeLookDown" + l)
        v |= {l + "EyeX": v["Eye" + l + "X"], l + "EyeY": v["Eye" + l + "Y"], l + "EyeLid": v["EyeOpen" + l], l + "EyeWiden": v["EyeWide" + l],
              l + "EyeSqueeze": v["EyeSquint" + l], l + "EyeLidExpanded": .8 * v["EyeOpen" + l] + .2 * v["EyeWide" + l]}
        v[l + "EyeLidExpandedSqueeze"] = v[l + "EyeLidExpanded"] - (v["EyeSquint" + l] if v["EyeOpen" + l] < .1 else 0)
    for k in [k[:-4] for k in v if k.endswith("Left")]:
        v.setdefault(k, (v[k + "Left"] + v[k + "Right"]) / 2)
    for e in "XY":
        v["Eye" + e] = v["Eyes" + e] = (v["EyeLeft" + e] + v["EyeRight" + e]) / 2
    v |= dict(EyesSquint=v["EyeSquint"], CombinedEyeLid=v["EyeOpen"], EyeWiden=v["EyeWide"], LipSuck=(v["LipSuckUpper"] + v["LipSuckLower"]) / 2,
              EyeLidExpanded=(v["LeftEyeLidExpanded"] + v["RightEyeLidExpanded"]) / 2, MouthOpen=(v["MouthUpperUp"] + v["MouthLowerDown"]) / 2,
              EyeLidExpandedSqueeze=(v["LeftEyeLidExpandedSqueeze"] + v["RightEyeLidExpandedSqueeze"]) / 2, MouthPout=v["LipPucker"],
              JawX=v["JawRight"] - v["JawLeft"], JawZ=v["JawForward"], MouthX=v["MouthUpperRight"] - v["MouthUpperLeft"])
    v["MouthUpperX"] = v["MouthLowerX"] = v["MouthX"]
    return v


def enderecos(params):
    """Parâmetros do avatar -> [(endereço, nome, tipo, bit, bits)]. Muitos avatares recebem o número em binário, um bool por bit."""
    achou, conhece = [], expressoes({})
    for p in params:
        i = p.get("input") or {}
        end, tipo = i.get("address", ""), i.get("type")
        nome = end.rsplit("/", 1)[-1]
        m = re.fullmatch(r"(.*?)(\d+)", nome)
        if nome in conhece and tipo in ("Float", "Bool"):
            achou.append([end, nome, "float" if tipo == "Float" else "bool", 0])
        elif tipo == "Bool" and nome.endswith("Negative") and nome[:-8] in conhece:
            achou.append([end, nome[:-8], "neg", 0])
        elif tipo == "Bool" and m and m[1] in conhece and int(m[2]).bit_count() == 1:
            achou.append([end, m[1], "bit", int(m[2]).bit_length() - 1])
    bits = lambda e: len({x[3] for x in achou if x[2] == "bit" and x[0][:-len(str(1 << x[3]))] == e[0][:-len(str(1 << e[3]))]}) if e[2] == "bit" else 0
    neg = {e[0][:-8] for e in achou if e[2] == "neg"}
    return [(*e, bits(e), e[0][:-len(str(1 << e[3]))] in neg) for e in achou]


def valor(v, tipo, bit, bits, tem_neg):
    if tipo == "float":
        return float(v)
    if tipo == "neg":
        return v < 0
    if tipo == "bool":
        return v > .5
    if v < 0 and not tem_neg:
        return False
    return abs(v) > .99999 or bool(int(abs(v) * (1 << bits)) >> bit & 1)


class Rosto:
    def __init__(self, porta=9000, retorno=9001):
        self.porta, self.s, self.avatar, self.ends, self.arq, self.checou = porta, socket.socket(socket.AF_INET, socket.SOCK_DGRAM), None, [], None, -9.
        self.v, self.neutro, self.ant, self.visto = {}, {}, {}, -9.
        self.r = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.r.setblocking(False)
        try:
            self.r.bind(("127.0.0.1", retorno))
        except OSError:  # outro programa de OSC já escuta: sobra o arquivo mais novo
            self.r.close()
            self.r = None

    def _avatar(self):
        """Lista de parâmetros do avatar em uso: pelo aviso do VRChat ou, sem ele, pelo arquivo mais recente."""
        try:
            while self.r:
                b = self.r.recv(4096)
                if b.startswith(b"/avatar/change\0"):
                    self.avatar, self.checou = b[20:].split(b"\0")[0].decode("ascii", "ignore"), -9.
        except OSError:
            pass
        if time.perf_counter() - self.checou < 3:
            return
        self.checou = time.perf_counter()
        try:
            arqs = {p.stem: p for p in sorted(PASTA.glob("*/Avatars/*.json"), key=lambda p: p.stat().st_mtime)}
            p = arqs.get(self.avatar) or (list(arqs.values()) or [None])[-1]
            chave = p and (p, p.stat().st_mtime)
            if chave != self.arq:
                self.ends = enderecos(json.loads(p.read_text("utf-8-sig")).get("parameters") or []) if p else []
                self.arq, self.ant = chave, {}
        except (OSError, ValueError, AttributeError):
            self.arq, self.ends = None, []

    def _manda(self, end, *x):
        self.s.sendto(osc(end, *x), ("127.0.0.1", self.porta))

    def envia(self, formas):
        self._avatar()
        self.visto = time.perf_counter()
        for k, x in formas.items():
            n = self.neutro.get(k, 0.)  # rosto parado da calibração = zero
            x = float(np.clip((x - n) / (1 - min(n, .6)), 0, 1))
            self.v[k] = self.v.get(k, x) + (.8 if "Blink" in k else .5) * (x - self.v.get(k, x))
        self._params(expressoes(self.v))

    def _params(self, v):
        tem = {e[1] for e in self.ends}
        for end, nome, *como in self.ends:
            x = valor(v[nome], *como)
            if x != self.ant.get(end):
                self.ant[end] = x
                self._manda(end, x)
        # O canal nativo só entra quando o avatar não tem o próprio, para os dois não brigarem.
        if not any("Eye" in k and k[-1] in "XY" for k in tem):
            self._manda("/tracking/eye/CenterPitchYaw", -25. * v["EyeY"], 30. * v["EyeX"])
        if not any("Eye" in k and ("Lid" in k or "Open" in k or "Closed" in k) for k in tem):
            self._manda("/tracking/eye/EyesClosedAmount", float(np.clip(v["EyeClosed"] * 1.5 - .15, 0, 1)))

    def solta(self):
        """Rosto perdido: volta ao neutro uma vez; o VRChat reassume os olhos sozinho em 10 s."""
        if self.v:
            self.v = {}
            self._params({**expressoes({}), "EyeTrackingActive": 0., "ExpressionTrackingActive": 0., "LipTrackingActive": 0.})

    def fecha(self):
        self.solta()
        self.s.close()
        if self.r:
            self.r.close()
