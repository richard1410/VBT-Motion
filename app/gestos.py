"""Poses da mão, expressões do rosto e mão parada virando ações. A pinça e o punho de sempre ficam em nucleo.Gestos."""
import numpy as np

from nucleo import NADA, unit
from perfis import BOTOES, LADOS, perfil

# Dedos esticados (polegar, indicador, médio, anelar, mínimo). None = tanto faz.
POSES = dict(punho=(0, 0, 0, 0, 0), aberta=(1, 1, 1, 1, 1), apontar=(0, 1, 0, 0, 0), paz=(0, 1, 1, 0, 0), rock=(0, 1, 0, 0, 1),
             arminha=(1, 1, 0, 0, 0), joinha=(1, 0, 0, 0, 0), joinha_baixo=(1, 0, 0, 0, 0), hang_loose=(1, 0, 0, 0, 1), tres=(None, 1, 1, 1, 0),
             quatro=(0, 1, 1, 1, 1), te_amo=(1, 1, 0, 0, 1), ok=(None, None, 1, 1, 1), mindinho=(0, 0, 0, 0, 1))
NOMES = dict(punho="Punho", aberta="Mão aberta", apontar="Apontar", paz="Paz", rock="Rock", arminha="Arminha", joinha="Joinha", joinha_baixo="Joinha para baixo",
             hang_loose="Hang loose", tres="Três", quatro="Quatro", te_amo="Te amo", ok="Ok", mindinho="Mindinho",
             boca="Boca bem aberta", bochecha="Bochechas cheias", sobrancelha="Sobrancelhas para cima", sorriso="Sorriso largo", bico="Bico", olhos="Olhos fechados")
NUMERO = {k: i + 1 for i, k in enumerate(POSES)}
ROSTO = dict(boca=("jawOpen",), bochecha=("cheekPuff",), sobrancelha=("browInnerUp",), sorriso=("mouthSmileLeft", "mouthSmileRight"),
             bico=("mouthPucker",), olhos=("eyeBlinkLeft", "eyeBlinkRight"))
# ação -> (texto, mão que aperta: None = a que fez a pose, campo). Sem campo, dispara uma vez por pose.
ACOES = dict(nada=("Nada", None, None), **{k: (t, None, c) for k, (t, c) in BOTOES.items()},
             mexe=("Analógico: mexer com a mão", None, "mexe"), radial=("Analógico: apertar e mexer com a mão", None, "radial"),
             **{f"{k}_{l}": (LADOS[l].format(botao=t), "ed".index(l), c) for k, (t, c) in BOTOES.items() for l in LADOS},
             pausar=("Pausar o rastreamento", None, None), calibrar=("Calibrar a pose", None, None), recentrar=("Recentrar a visão", None, None))


def pose(m, ab, antes=None):
    """Nome da pose da mão (21 pontos no mundo, y para cima) ou None. Dedo no meio do caminho mantém o que era em `antes`."""
    palma = np.linalg.norm(m[9] - m[0]) + 1e-6
    polegar = (np.linalg.norm(m[4] - m[5]) / palma - .45) / .3  # o ângulo do polegar sozinho engana a IA: a distância até o indicador ajuda
    v = np.array([(np.clip(polegar, 0, 1) + ab[0]) / 2, *ab[1:]])
    meio = np.array([.05, .1, .1, .1, .1])
    pinca = np.linalg.norm(m[4] - m[8]) / palma < .35
    cabe = {}
    for nome, dedos in POSES.items():
        folga = .15 if nome == antes else 0.
        if (nome == "ok") != pinca and nome in ("ok", "aberta", "quatro", "te_amo", "arminha", "tres"):
            continue
        if all(d is None or (x > .5 + f - folga if d else x < .5 - f + folga) for d, x, f in zip(dedos, v, meio)):
            cabe[nome] = sum(abs(d - x) for d, x in zip(dedos, v) if d is not None)
    if "joinha" in cabe or "joinha_baixo" in cabe:
        y = unit(m[4] - m[2])[1]  # os dedos são os mesmos: quem decide é para onde o polegar aponta
        cabe = {"joinha": 0} if y > .5 else {"joinha_baixo": 0} if y < -.5 else {}
    return min(cabe, key=cabe.get) if cabe else None


class Segura:
    """Vale só depois de `tempo` segundos na mesma pose; uma falha curta da detecção não zera a contagem."""

    def __init__(self):
        self.nome, self.desde, self.visto, self.valeu = None, 0., -9., False

    def __call__(self, nome, t, tempo):
        """-> (pose que está valendo ou None, começou agora)"""
        if nome is not None and nome == self.nome:
            self.visto = t
        elif t - self.visto > .15 or not self.valeu and nome is not None:
            self.nome, self.desde, self.visto, self.valeu = nome, t, t, False
        novo = bool(self.nome) and not self.valeu and t - self.desde >= tempo
        self.valeu = self.valeu or novo
        return (self.nome if self.valeu else None), novo


class Acoes:
    """Pose da mão, rosto ou mão parada -> botões. `pede` recebe pausar, calibrar e recentrar."""

    def __init__(self, cfg, pede=lambda x: None, avisa=lambda: None):
        self.cfg, self.pede, self.avisa = cfg, pede, avisa
        self.segura, self.rosto, self.poses, self.radial = [Segura(), Segura()], Segura(), [None, None], [None, None]
        self.parada = [None, None]

    def _aplica(self, d, l, nome, novo, t, m=None):
        acao = perfil(self.cfg)["acoes"].get(nome, "nada")
        if acao not in ACOES or acao == "nada":
            return
        _, mao, campo = ACOES[acao]
        if novo:
            self.avisa()
            if campo is None:
                self.pede(acao)
        if campo in ("radial", "mexe"):
            self._empurra(d["maos"][l], l, t, m, campo == "radial")
        elif campo:
            d["maos"][l if mao is None else mao][campo] = 1

    def _empurra(self, mao, l, t, m, aperta):
        """A mão vira o analógico: a origem é onde ela estava. No menu redondo, primeiro ele é apertado, para o menu abrir."""
        r = self.radial[l] = self.radial[l] or (t, m)
        if aperta and t - r[0] < .3:
            mao["aperta"], self.radial[l] = int(t - r[0] < .15), (r[0], m)  # a mão ainda não conta: a origem é onde ela estiver quando abrir
            return
        e = np.clip((m - r[1])[:2] / (.008 * self.cfg["arraste_cm"] / self.cfg["alcance"]), -1, 1)
        mao["eixo"] = tuple(float(x) for x in np.sign(e) * np.maximum(np.abs(e) - .2, 0) / .8)

    def _parada(self, d, l, p, t):
        """Clique parado: mão erguida e quieta clica uma vez; precisa sair do lugar para clicar de novo."""
        r, tempo = self.parada[l], self.cfg["clique_parado_s"]
        if r is None or np.linalg.norm(p - r[0]) > .05:
            self.parada[l] = (p, t)
        elif tempo <= t - r[1] < tempo + .15:
            d["maos"][l]["gatilho"] = 1.

    def __call__(self, d, corpo, formas, t):
        """Muda os botões de `d`. corpo: nucleo.Corpo já atualizado neste quadro."""
        W, tempo, acoes = corpo.ultimo, self.cfg["segurar_s"], perfil(self.cfg)["acoes"]
        usa = any(a != "nada" for a in acoes.values())
        for l in (0, 1):
            k = 33 + 21 * l
            viva = t - corpo.visto[l] < .05
            self.poses[l] = pose(W[k:k + 21], corpo.ab[l], self.poses[l]) if viva else None
            nome, novo = self.segura[l](self.poses[l] if usa else None, t, tempo)
            pulso = W[15 + l] - W[11 + l]  # em relação ao ombro: andar não mexe o menu
            if acoes.get(nome, "nada") != "nada":
                d["maos"][l].update(NADA)  # joinha também é punho: com ação própria, não agarra junto
                self._aplica(d, l, nome, novo, t, pulso)
            if acoes.get(nome) not in ("radial", "mexe"):
                self.radial[l] = None
            if self.cfg["clique_parado_s"] and viva and pulso[1] > -.28:
                self._parada(d, l, W[15 + l], t)
            else:
                self.parada[l] = None
        cara = None
        if formas:  # exagerada de propósito: falar e sorrir não pode clicar
            forte = {k: min(formas.get(x, 0.) for x in v) for k, v in ROSTO.items() if acoes.get(k, "nada") != "nada"}
            cara = max(forte, key=forte.get) if forte and max(forte.values()) > self.cfg["expressao"] / 100 else None
        nome, novo = self.rosto(cara, t, tempo)
        if nome:
            l = 0 if "braco_d" in self.cfg["ausentes"] else 1
            self._aplica(d, l, nome, novo, t, W[15 + l] - W[11 + l])
        if self.cfg["mao_unica"]:
            uma_mao(d, self.cfg["ausentes"], any(self.radial))


def uma_mao(d, ausentes, radial=False):
    """Joga com um braço só: os botões de qualquer mão valem na que existe, e o analógico dela anda e vira."""
    l = 0 if "braco_d" in ausentes else 1
    a, b = d["maos"][l], d["maos"][1 - l]
    for k in ("gatilho", "punho", "menu", "aperta"):
        a[k] = max(a[k], b[k])
        b[k] = NADA[k]
    if any(a["eixo"]) and not radial:  # frente e trás é do analógico esquerdo; virar, do direito
        x, y = a["eixo"]
        d["maos"][0]["eixo"], d["maos"][1]["eixo"] = (0., y), (x, 0.)
