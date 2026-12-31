"""Avisos por cima do jogo, dentro do SteamVR. Aparecem quando importam e somem sozinhos.

O painel roda em outro processo: quando o SteamVR fecha, ele encerra quem está ligado a ele, e isso não pode derrubar o rastreamento."""
import os
import queue
import subprocess
import sys
import threading
from pathlib import Path

ARG = "--painel-vr"
LARGURA, ALTURA = 900, 210  # pontos da imagem; no jogo ela tem meio metro, a 1,2 m dos olhos
ESPERA = 10  # segundos até tentar de novo, com o SteamVR abrindo ou sem ele


class Escolhe:
    """O que merece aparecer sobre o jogo. Cada situação uma vez, só depois de durar um pouco."""

    def __init__(self):
        self.atual, self.desde, self.dito, self.visto = None, 0., None, {}

    def __call__(self, sit, conta, agora):
        """(título, detalhe, segundos na tela, grave) ou None"""
        estado, titulo, detalhe = sit
        if estado == "conta":
            chave = estado, titulo, conta
            if chave == self.dito:
                return None
            self.atual = self.dito = chave
            return f"{conta}  {titulo}" if conta else titulo, detalhe, 2., False
        if estado in ("espera", "escolher", "teste"):
            self.atual = None
            return None
        chave = estado, titulo
        if chave != self.atual:
            self.atual, self.desde = chave, agora
        grave = estado in ("erro", "camera")
        fala = chave if estado != "ativo" else (*chave, "" if detalhe[:1].isdigit() else detalhe)  # gravando: os segundos correndo não são novidade
        if fala == self.dito or agora - self.desde < (0 if estado in ("ativo", "pausa") else 1.5):
            return None
        antes, self.dito = self.dito, fala
        if estado == "ativo" and not detalhe and (antes is None or antes[0] not in ("ninguem", "camera", "pausa")):
            return None  # "Rastreando" só é notícia para quem estava parado
        if estado not in ("ativo", "pausa") and agora - self.visto.get(chave, -99) < 30:
            return None  # quem entra e sai da imagem toda hora já sabe
        self.visto[chave] = agora
        return titulo, detalhe, 7. if grave else 5., grave


class Painel:
    """Lado do programa: abre o outro processo quando há SteamVR e manda a imagem pronta."""

    def __init__(self):
        self.proc, self.fila, self.tenta, self.escolhe = None, None, 0., Escolhe()

    def cuida(self, quer, agora):
        """Liga, desliga ou religa. Devolve True se há para quem mandar."""
        vivo = self.proc and self.proc.poll() is None
        if quer and not vivo and agora > self.tenta:
            self.tenta = agora + ESPERA
            alvo = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, str(Path(__file__).with_name("abrir.py"))]
            try:
                self.proc = subprocess.Popen([*alvo, ARG], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            except OSError:
                return False
            self.fila = queue.Queue(4)
            threading.Thread(target=self._manda, args=(self.proc, self.fila), daemon=True).start()
            vivo = True
        elif not quer and vivo:
            self.fecha()
            vivo = False
        return bool(vivo)

    @staticmethod
    def _manda(proc, fila):
        try:
            while (x := fila.get()) is not None:
                proc.stdin.write(x)
                proc.stdin.flush()
            proc.stdin.close()
        except (OSError, ValueError):
            pass  # o SteamVR fechou e levou o painel junto

    def mostra(self, rgba, segundos):
        try:
            self.fila.put_nowait(f"{LARGURA} {ALTURA} {segundos}\n".encode() + rgba)
        except queue.Full:
            pass  # painel travado: melhor perder um aviso do que segurar a janela

    def fecha(self):
        if self.proc and self.proc.poll() is None:
            try:
                self.fila.put_nowait(None)
                self.proc.wait(2)
            except (queue.Full, subprocess.TimeoutExpired):
                self.proc.kill()
        self.proc = None


def _le(entra, fila):
    while cab := entra.readline():
        w, h, seg = cab.split()
        w, h = int(w), int(h)
        fila.put((w, h, float(seg), entra.read(w * h * 4)))
    fila.put(None)


def roda(vr, entra, relogio):
    """Lado do SteamVR. Termina quando o programa fecha ou o SteamVR pede para sair."""
    import ctypes
    fila = queue.Queue()
    vr.init(vr.VRApplication_Overlay)
    try:
        ov, sis, ev = vr.VROverlay(), vr.VRSystem(), vr.VREvent_t()
        q = ov.createOverlay("vbtmotion.avisos", "VBT-Motion")
        ov.setOverlayWidthInMeters(q, .5)
        m = vr.HmdMatrix34_t()
        for i, linha in enumerate(((1, 0, 0, 0), (0, 1, 0, -.34), (0, 0, 1, -1.2))):  # preso à visão, embaixo, fora do centro
            for j, x in enumerate(linha):
                m.m[i][j] = x
        ov.setOverlayTransformTrackedDeviceRelative(q, vr.k_unTrackedDeviceIndex_Hmd, m)
        threading.Thread(target=_le, args=(entra, fila), daemon=True).start()
        some = 0.
        while True:
            while sis.pollNextEvent(ev):
                if ev.eventType == vr.VREvent_Quit:
                    sis.acknowledgeQuit_Exiting()
                    return
            try:
                x = fila.get(timeout=.1)
            except queue.Empty:
                x = ()
            if x is None:
                return
            if x:
                w, h, seg, dados = x
                ov.setOverlayRaw(q, (ctypes.c_char * len(dados)).from_buffer_copy(dados), w, h, 4)
                ov.showOverlay(q)
                some = relogio() + seg
            if some:
                falta = some - relogio()
                ov.setOverlayAlpha(q, min(1., max(0., falta / .4)))
                if falta <= 0:
                    ov.hideOverlay(q)
                    some = 0.
    finally:
        vr.shutdown()


def main():
    import time

    falha = 0
    try:
        import openvr
        try:
            roda(openvr, sys.stdin.buffer, time.perf_counter)
        except openvr.error_code.OpenVRError:
            pass  # SteamVR ainda abrindo ou fechando: o programa tenta de novo
    except Exception as e:  # sem isto, o Windows abriria uma caixa de erro por cima do jogo
        from idioma import DADOS
        with open(DADOS / "mocap.log", "a", encoding="utf8") as f:
            f.write(f"Avisos no SteamVR: {e!r}\n")
        falha = 1
    os._exit(falha)  # a linha que lê a entrada ficaria esperando
