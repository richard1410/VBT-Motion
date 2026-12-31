"""Grava o corpo num arquivo BVH, que o Blender, o Unity e quase todo programa de animação abrem."""
import numpy as np

import nucleo as n
from saida import ossos_vmc, pai_de

FPS = 30
VIRA = np.diag([-1., 1., -1.])  # aqui a pessoa olha para -z; no BVH o costume é +z


def angulos(R):
    """Rotação -> graus em Z, X, Y, a ordem mais aceita em BVH."""
    x = np.arcsin(np.clip(R[2, 1], -1, 1))
    return np.degrees([np.arctan2(-R[0, 1], R[1, 1]), x, np.arctan2(-R[2, 0], R[2, 2])])


class Gravacao:
    def __init__(self):
        self.t, self.quadros, self.base = [], [], None

    def __call__(self, corpo, t):
        r = ossos_vmc(corpo)
        if self.base is None:
            self.ordem = self._ordem(r)
            self.base = {k: VIRA @ (r[p][1].T @ (r[k][0] - r[p][0])) if (p := pai_de(k)) else np.zeros(3) for k in self.ordem}
        linha = [100 * VIRA @ r["Hips"][0]]
        for k in self.ordem:
            p = pai_de(k)
            linha.append(angulos(VIRA @ (r[p][1].T if p else np.eye(3)) @ r[k][1] @ VIRA))
        self.t.append(t)
        self.quadros.append(np.concatenate(linha).astype(np.float32))

    @staticmethod
    def _ordem(r):
        """Cada osso logo depois do pai, como o arquivo exige."""
        def desce(k):
            return [k] + [x for f in r if pai_de(f) == k for x in desce(f)]
        return desce("Hips")

    def segundos(self):
        return self.t[-1] - self.t[0] if self.t else 0.

    def texto(self):
        def osso(k, nivel):
            a, filhos = "\t" * nivel, [f for f in self.ordem if pai_de(f) == k]
            eixo = lambda v: " ".join(f"{100 * x:.4f}" for x in v)
            canais = "CHANNELS 3 Zrotation Xrotation Yrotation" if nivel else "CHANNELS 6 Xposition Yposition Zposition Zrotation Xrotation Yrotation"
            yield f"{a}{'JOINT' if nivel else 'ROOT'} {k}\n{a}{{\n{a}\tOFFSET {eixo(self.base[k])}\n{a}\t{canais}"
            for f in filhos:
                yield from osso(f, nivel + 1)
            if not filhos:
                yield f"{a}\tEnd Site\n{a}\t{{\n{a}\t\tOFFSET {eixo(self.base[k] * .5)}\n{a}\t}}"
            yield a + "}"
        t = np.array(self.t) - self.t[0]
        quais = np.searchsorted(t, np.arange(int(t[-1] * FPS) + 1) / FPS, "right") - 1  # a câmera varia de ritmo; o arquivo não pode
        yield from ("HIERARCHY", *osso("Hips", 0), f"MOTION\nFrames: {len(quais)}\nFrame Time: {1 / FPS:.6f}")
        for i in quais:
            yield " ".join(f"{x:.3f}" for x in self.quadros[i])

    def salva(self, arq):
        with open(arq, "w", encoding="ascii", newline="\n") as f:
            f.writelines(x + "\n" for x in self.texto())
