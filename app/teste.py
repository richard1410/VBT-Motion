"""Autoteste sem câmera nem SteamVR: python teste.py"""
import base64
import copy
import hashlib
import json
import os
import platform
import re
import socket
import ssl
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path
from types import SimpleNamespace
import cv2
import numpy as np
import atualiza
import celular
import gestos
import idioma
import mocap
import nucleo as n
import perfis
import rede
import saida
import sensores

idioma.do_sistema = lambda: "pt"
rng = np.random.default_rng(0)


def joga(cfg, **k):
    """Configuração com um perfil de jogo só deste teste."""
    return {**cfg, "perfil": "t", "perfis": dict(t={**perfis.PRONTOS["outro"], **k})}


CFG = joga(dict(mocap.PADRAO, giro_cabeca=1., rosto=False), gestos="completos")
K = np.array([[1370., 0, 960], [0, 1370, 540], [0, 0, 1]])


def camera(ang, dist=2.6, alt=1.2):
    """Mundo -> câmera a `ang` graus do lado, olhando o usuário (que olha para -z)."""
    a = np.radians(ang)
    c = np.array([dist * np.sin(a), alt, -dist * np.cos(a)])
    z = n.unit(np.array([0, .95, 0]) - c)
    x = n.unit(np.cross(z, [0, 1, 0]))
    R = np.stack([x, np.cross(z, x), z])
    return R, -R @ c


def ve(P, cam, ruido=0.):
    """Leitura simulada de uma câmera: uv com ruído em px, pontos métricos centrados no quadril."""
    C = P @ cam[0].T + cam[1]
    px = C[:, :2] / C[:, 2:] * 1370 + (960, 540) + rng.normal(0, ruido, (len(P), 2))
    return n.normaliza(px, K, np.zeros(5)), C - C[list(n.QUADRIL)].mean(0), np.full(len(P), .9)


CA, CB = camera(-45), camera(45)
EXT = dict(R=CB[0] @ CA[0].T, t=CB[1] - CB[0] @ CA[0].T @ CA[1])


def decodifica(b):
    """OSC -> (endereço, tags, args), como o oscpack do VMT lê."""
    def s(i):
        f = b.index(b"\0", i)
        return b[i:f].decode(), f + 4 - f % 4
    end, i = s(0)
    tags, i = s(i)
    assert len(b) == i + 4 * (len(tags) - 1)
    return end, tags[1:], [struct.unpack_from(">" + c, b, i + 4 * k)[0] for k, c in enumerate(tags[1:])]


def quat_R(x, y, z, w):
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def vrto3d(pct, altura):
    """Cópia de OpenTrackThread + HmdQuaternion_FromEulerAngles + PoseUpdateThread do VRto3D."""
    X, Y, Z, Yaw, Pitch, Roll = struct.unpack("<6d", pct)
    r, p, y = np.radians([Roll, Pitch, -Yaw]) / 2
    cr, sr, cp, sp, cy, sy = np.cos(r), np.sin(r), np.cos(p), np.sin(p), np.cos(y), np.sin(y)
    q = (cr * sp * cy + sr * cp * sy, cr * cp * sy - sr * sp * cy, sr * cp * cy - cr * sp * sy, cr * cp * cy + sr * sp * sy)
    return np.array([-X / 100, altura - Y / 100, Z / 100]), quat_R(*q)


def novo_corpo(**kw):
    c = n.Corpo({**CFG, **kw})
    P = n.boneco(parado=True)
    c.calibra(P @ CA[0].T + CA[1], True)
    return c


def t_protocolos():
    for _ in range(50):
        R = n.rot("y", rng.uniform(-3, 3)) @ n.rot("x", rng.uniform(-1.4, 1.4)) @ n.rot("z", rng.uniform(-3, 3))
        p = rng.uniform(-2, 2, 3)
        pos, Rr = vrto3d(saida.pacote_cabeca(p, R, 1.), 1.)
        assert np.allclose(pos, p) and np.allclose(Rr, R, atol=1e-6)
        assert np.allclose(quat_R(*n.quat(R)), R)
    tipos = {"/VMT/Raw/Driver": "iifffffff" + "f", "/VMT/Skeleton/Scalar": "iifii", "/VMT/Skeleton/Apply": "if", "/VMT/Input/Trigger": "iiff",
             "/VMT/Input/Trigger/Click": "iifi", "/VMT/Input/Button": "iifi", "/VMT/Input/Joystick": "iifff", "/VMT/Input/Joystick/Click": "iifi"}
    d = novo_corpo()(n.boneco(1.) @ CA[0].T + CA[1], np.ones(n.N), 0.)
    msgs = [decodifica(m) for m in saida.mensagens(d)]
    assert all(tipos[e] == t for e, t, _ in msgs) and {e for e, *_ in msgs} == set(tipos)
    assert [(a[0], a[1]) for e, _, a in msgs if "Raw" in e] == [(1, 5), (2, 6), (3, 7), (4, 7), (5, 7)]


def t_profundidade():
    """Triangulação com 2 px de ruído: erro mediano abaixo de 1 cm, também no eixo de profundidade."""
    erros = []
    for t in np.arange(0, 6, .1):
        P = n.boneco(t)
        X, conf, med = n.funde(ve(P, CA, 2), ve(P, CB, 2), EXT)
        W = (X - CA[1]) @ CA[0]
        assert med > .95
        erros.append(np.abs(W - P)[:33])
    e = np.median(np.concatenate(erros), 0)
    assert e.max() < .01, e
    return f"erro mediano x/y/z = {e[0] * 1000:.1f}/{e[1] * 1000:.1f}/{e[2] * 1000:.1f} mm"


def t_oclusao():
    """Pulso visto por uma câmera só: continua perto do lugar, sem voar."""
    P = n.boneco(1.)
    a, b = ve(P, CA), ve(P, CB)
    b[2][n.PULSO[0]] = .1
    b[0][n.PULSO[0]] += .3
    X = n.funde(a, b, EXT)[0]
    assert np.linalg.norm(((X - CA[1]) @ CA[0] - P)[n.PULSO[0]]) < .02


def t_uma_camera():
    P = n.boneco(parado=True)
    c = n.Corpo(CFG)
    uv, W, conf = ve(P, CA)
    c.calibra(n.mono(uv, W * .8, conf), False)  # MediaPipe erra a escala: a altura corrige
    d = c(n.mono(uv, W * .8, conf), conf, 0.)
    assert abs(d["cabeca"][0][1] - 1.64) < .05, d["cabeca"][0]
    assert np.allclose(d["cabeca"][1], np.eye(3), atol=1e-6)


def t_sincronia():
    for atraso in (.12, -.07):
        ha = [(t, ve(n.boneco(t), CA, 1)) for t in np.arange(0, 6, 1 / 28)]
        hb = [(t + atraso, ve(n.boneco(t), CB, 1)) for t in np.arange(.01, 6, 1 / 24)]
        d = n.estima_atraso(ha, hb, EXT)
        assert abs(d - atraso) < .021, (d, atraso)


def t_direcoes():
    """Olhar para a direita/cima e andar para a frente chegam ao SteamVR no sentido certo."""
    c = novo_corpo()
    P = n.boneco(parado=True)
    centro = P[[n.ORELHA_E, n.ORELHA_D]].mean(0)
    for eixo, ang in (("y", -.5), ("x", .4)):
        Q = P.copy()
        Q[:11] = (Q[:11] - centro) @ n.rot(eixo, ang).T + centro
        c.reinicia_filtro()
        R = vrto3d(saida.pacote_cabeca(*c(Q @ CA[0].T + CA[1], np.ones(n.N), 0.)["cabeca"], 1.), 1.)[1]
        olhar = R @ [0, 0, -1]
        assert olhar[0] > .4 if eixo == "y" else olhar[1] > .3, olhar
    c.reinicia_filtro()
    d = c(P @ CA[0].T + CA[1], np.ones(n.N), 0.)
    for m, s in zip(d["maos"], (-1, 1)):  # dedos para a frente, polegar para cima, cada mão do seu lado
        assert (m["R"] @ [0, 0, -1])[2] < -.9 and (m["R"] @ [0, 1, 0])[1] > .9 and m["pos"][0] * s > .1
    pe_e, pe_d = d["trackers"]["pe_e"][0], d["trackers"]["pe_d"][0]
    assert abs(pe_e[1] - .08) < .01 and pe_e[0] < 0 < pe_d[0]


def t_gestos():
    ab, fe = n.mao_sintetica(1, np.zeros(5)), n.mao_sintetica(1, np.ones(5))
    assert n.abertura(ab).min() > .9 and n.abertura(fe).max() < .1, (n.abertura(ab), n.abertura(fe))
    for l in (0, 1):
        for dedo in range(5):
            f = np.zeros(5)
            f[dedo] = 1
            assert n.abertura(n.mao_sintetica(l, f)).argmin() == dedo
    um = np.ones(5)
    g = n.Gestos()
    pin = [n.mao_sintetica(1, np.zeros(5), k) for k in range(3)]
    assert g(pin[0], um)["gatilho"] == 0 and g(pin[0], um)["gatilho"] == 1  # só na 2ª leitura
    assert g(ab, um)["gatilho"] == 1 and g(ab, um)["gatilho"] == 0  # e solta só na 2ª
    g(pin[1], um), g(pin[1], um)
    assert g(pin[1] + [0, .15, 0], um)["eixo"] == (0., 1.)
    assert g(pin[1] + [.5, .15, 0], um, np.array([.5, 0, 0]))["eixo"] == (0., 1.)  # corpo andou junto: nada muda
    assert g(ab, um)["eixo"][1] == 0 and g(ab, um)["eixo"] == (0., 0.)
    g(pin[2], um)
    assert g(pin[2], um)["menu"] == 1
    assert g(ab, np.array([0, 1., 0, 0, 0]))["punho"] == 0  # apontar não agarra
    r = g(fe, n.abertura(fe))
    assert r["punho"] == 1 and r["gatilho"] == 0
    assert g(fe, np.array([0, 1., 0, 0, 0]))["gatilho"] == 0 and g(fe, np.zeros(5))["gatilho"] == 1  # segurar e usar


def t_mao_perdida_solta_botoes():
    c, P = novo_corpo(), n.boneco(parado=True)
    P[54:75] = P[n.PULSO[1]] + n.mao_sintetica(1, np.zeros(5), 1)
    conf, cam = np.ones(n.N), lambda P: P @ CA[0].T + CA[1]
    for k in range(3):
        c(cam(P), conf, k / 30)
    Q = P.copy()
    Q[[15, 16, 13, 14]] += [0, .1, 0]
    Q[33:] += [0, .1, 0]
    for k in range(3, 20):
        d = c(cam(Q), conf, k / 30)
    assert d["maos"][1]["eixo"][1] > .3
    conf[54:75] = 0
    assert c(cam(Q), conf, .7)["maos"][1]["eixo"][1] > .3  # falha curta não solta
    assert c(cam(Q), conf, 1.2)["maos"][1]["eixo"] == (0., 0.)


def t_tremor():
    """Parado com 2 px de ruído: o filtro tem de reduzir o tremor; em movimento, atrasar pouco."""
    c = novo_corpo()
    bruto, filt = [], []
    for k in range(150):
        X, conf, _ = n.funde(ve(n.boneco(parado=True), CA, 2), ve(n.boneco(parado=True), CB, 2), EXT)
        bruto.append(X[n.PULSO[0]])
        filt.append(c(X, conf, k / 30)["maos"][0]["pos"])
    b, f = (np.linalg.norm(np.std(v[30:], 0)) for v in (bruto, filt))
    assert f < b * .8, (b, f)
    o = n.OneEuro()  # vai e vem de mão: 2 m/s de pico
    ts = np.arange(0, 6, 1 / 30)
    x = .3 * np.sin(ts * 6.67)
    y = np.array([o(np.array([[v, 0, 0]]), t)[0, 0] for v, t in zip(x, ts)])
    at = min(np.arange(0, .2, .005), key=lambda a: np.sum((y[30:] - .3 * np.sin((ts[30:] - a) * 6.67)) ** 2))
    assert at < .035, at
    return f"tremor {b * 1000:.1f} -> {f * 1000:.1f} mm, atraso do filtro {at * 1000:.0f} ms"


def t_calibracao():
    """Tabuleiro desenhado em perspectiva para duas câmeras: recupera K e a posição relativa."""
    q = .038
    img = mocap.tabuleiro().generateImage((1400, 1000), marginSize=0, borderBits=1)
    det = cv2.aruco.CharucoDetector(mocap.tabuleiro())
    Ra, Rb = n.rot("y", -.35), n.rot("y", .35)
    pa, pb = np.array([-.45, 0, 0]), np.array([.45, 0, 0])  # 40° entre as câmeras
    vistas = []
    for k in range(18):
        Rq = n.rot("y", rng.uniform(-.35, .35)) @ n.rot("x", rng.uniform(-.5, .5)) @ n.rot("z", rng.uniform(-.4, .4))
        cen = np.array([rng.uniform(-.2, .2), rng.uniform(-.15, .15), 1.2 + rng.uniform(-.2, .3)])
        v = {}
        for i, (Rc, pc) in enumerate(((Ra, pa), (Rb, pb))):
            R, t = Rc @ Rq, Rc @ (cen - Rq @ np.array([3.5 * q, 2.5 * q, 0]) - pc)
            H = K @ np.stack([R[:, 0] * q / 200, R[:, 1] * q / 200, t], 1)
            quadro = cv2.warpPerspective(img, H, (1920, 1080), borderValue=128, flags=cv2.INTER_AREA)
            a = mocap.acha(det, cv2.cvtColor(quadro, cv2.COLOR_GRAY2BGR))
            if len(a) >= 8:
                v[i] = a
        vistas.append(v)
    cal = mocap.resolve(vistas, [(1920, 1080)] * 2, q)
    f = [c["K"][0][0] for c in cal["cameras"].values()]
    R, t = np.array(cal["ext"]["R"]), np.array(cal["ext"]["t"])
    ang = np.degrees(np.linalg.norm(cv2.Rodrigues(R @ (Rb @ Ra.T).T)[0]))
    et = np.linalg.norm(t - Rb @ (pa - pb))
    assert max(abs(np.array(f) - 1370)) < 15 and ang < .6 and et < .012, (f, ang, et)
    return f"erro: {ang:.2f} graus, {et * 1000:.1f} mm"


def simples(p, R=np.eye(3), **b):
    return dict(cabeca=(p, R), trackers=dict(quadril=(p, R)), maos=[dict(pos=p, R=R, abertura=np.ones(5), **{**n.NADA, **b})] * 2)


def t_suavidade():
    """Detecção a 19 fps com ruído e 70 ms de atraso, saída a 90 Hz: bem mais lisa que os degraus e sem atrasar mais."""
    gesto = lambda t: np.array([.25 * np.sin(5 * t), .1 * np.sin(3 * t), 0])
    s, o, cap, fila, atual = n.Suavizador(), n.OneEuro(), 0., [], None
    degrau, liso, real = [], [], []
    for a in np.arange(0, 5, 1 / 90):
        while cap <= a:
            fila.append((cap + .07, cap, gesto(cap) + rng.normal(0, .0035, 3)))
            cap += 1 / 19 + rng.normal(0, .004)
        while fila and fila[0][0] <= a:
            _, t, p = fila.pop(0)
            atual = o(p[None], t)[0].copy()
            s.novo(t, simples(atual))
        if atual is not None:
            degrau.append(atual), liso.append(s(a, .04)["cabeca"][0]), real.append(gesto(a))
    degrau, liso, real = (np.array(x) for x in (degrau, liso, real))
    tranco = lambda x: np.sqrt(np.mean(np.diff(x[60:], 2, axis=0) ** 2))
    erro = lambda x: np.sqrt(np.mean(np.sum((x - real)[60:] ** 2, 1)))
    assert tranco(liso) < tranco(degrau) / 4 and erro(liso) < erro(degrau), (tranco(degrau) / tranco(liso), erro(liso), erro(degrau))
    return f"trancos {tranco(degrau) / tranco(liso):.1f}x menores, erro {erro(degrau) * 1000:.0f} -> {erro(liso) * 1000:.0f} mm"


def t_suavizador_bordas():
    """Gira pelo caminho curto, repousa quando a leitura para, botão passa na hora e solta() vence."""
    s = n.Suavizador()
    assert s(0., .04) is None
    for k in range(20):
        s.novo(k / 19, simples(np.array([k / 19, 0, 0]), n.rot("y", 3 + k * .05), gatilho=1.))
        d = s(k / 19 + .01, .04)
        assert abs(np.linalg.det(d["cabeca"][1]) - 1) < 1e-6 and d["maos"][0]["gatilho"] == 1
    ang = np.degrees(np.linalg.norm(cv2.Rodrigues(d["cabeca"][1] @ n.rot("y", 3.95).T)[0]))
    assert ang < 10, ang
    for a in np.arange(1.01, 3, 1 / 90):
        d = s(a, .04)
    assert np.allclose(d["cabeca"][0], [1, 0, 0], atol=1e-3)
    s.solta()
    assert s(3., .04)["maos"][0]["gatilho"] == 0


def t_transmissor():
    class Falsa:
        vmt, env = None, []

        def envia(self, d):
            self.env.append(d)
    f = Falsa()
    f.vmt = lambda: "OK"
    tr = saida.Transmissor(f, CFG)
    tr.novo(time.perf_counter(), simples(np.zeros(3), punho=1.))
    time.sleep(.5)
    k = len(f.env)
    tr.para()
    assert k > 25 and f.env[0]["maos"][0]["punho"] == 1 and f.env[-1]["maos"][0]["punho"] == 0, k
    tudo = novo_corpo(trackers=list(n.GRUPOS))(n.boneco(1.) @ CA[0].T + CA[1], np.ones(n.N), 0.)
    b, i, ends = saida.pacote(saida.mensagens(tudo)), 16, []  # pior caso cabe no buffer do VMT
    assert b[:8] == b"#bundle\0" and len(tudo["trackers"]) == 8
    while i < len(b):
        k = struct.unpack_from(">i", b, i)[0]
        ends.append(decodifica(b[i + 4:i + 4 + k])[0])
        i += 4 + k
    assert ends.count("/VMT/Raw/Driver") == 10
    return f"pacote completo {len(b)} de 4098 bytes"


def t_envio_real():
    """Pelo socket de verdade: a cabeça chega na porta e com a altura pedidas."""
    r = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    r.bind(("127.0.0.1", 0))
    r.settimeout(2)
    saida.Saida(1.5, r.getsockname()[1]).envia(simples(np.array([.1, 1.6, -.2])))
    assert np.allclose(vrto3d(r.recv(4096), 1.5)[0], [.1, 1.6, -.2])


def t_erros_da_ia():
    """Pernas trocadas, ponto que voa e membro invisível não chegam ao avatar."""
    cam = lambda P: P @ CA[0].T + CA[1]
    P = n.boneco(parado=True)
    ref = novo_corpo()(cam(P), np.ones(n.N), 0.)
    for caso in ("troca", "voo", "sumiu"):
        c, Q, conf = novo_corpo(), P.copy(), np.ones(n.N)
        for k in range(5):
            c(cam(P), conf, k / 30)
        if caso == "troca":
            Q[np.r_[25:33]] = P[[26, 25, 28, 27, 30, 29, 32, 31]]
        elif caso == "voo":
            Q[27] += [.8, .5, 0]
        else:
            Q[25:33] += [.5, .4, 0]
            conf[25:33] = .05
        d = c(cam(Q), conf, 5 / 30)
        for k in ("pe_e", "pe_d"):
            assert np.linalg.norm(d["trackers"][k][0] - ref["trackers"][k][0]) < .03, (caso, k, d["trackers"][k][0])


def t_meia_volta():
    """Girar 360° com giro_cabeca 0.5 não pode fazer a visão saltar."""
    c, P, ant = novo_corpo(giro_cabeca=.5), n.boneco(parado=True), None
    for k in range(120):
        R = c((P @ n.rot("y", 2 * np.pi * k / 119).T) @ CA[0].T + CA[1], np.ones(n.N), k / 30)["cabeca"][1]
        if ant is not None:
            assert np.linalg.norm(cv2.Rodrigues(R @ ant.T)[0]) < .1
        ant = R
    assert np.linalg.norm(cv2.Rodrigues(R)[0]) < .1  # deu a volta inteira: a visão termina de frente, com o corpo


def t_conforto():
    """Virar com o tronco de olho na tela, girar de verdade, girar com a cabeça, marchar e inclinar."""
    from conforto import Conforto
    P = n.boneco(parado=True)
    tronco = np.r_[11:17, 23:n.N]

    def joga(corpo_g=0., cabeca_g=0., seg=2., mexe=None, **cfg):
        c = novo_corpo(giro_cabeca=1., **cfg)
        x = Conforto(c.cfg)
        for k in range(int(seg * 30) + 1):
            Q = P.copy()
            meio = Q[[11, 12]].mean(0)
            Q[tronco] = (P[tronco] - meio) @ n.rot("y", np.radians(corpo_g)).T + meio
            Q[:11] = (P[:11] - meio) @ n.rot("y", np.radians(cabeca_g)).T + meio
            if mexe:
                mexe(Q, k / 30)
            d = c(Q @ CA[0].T + CA[1], np.ones(n.N), k / 30)
            antes = d["cabeca"][0].copy(), d["maos"][0]["pos"] - d["cabeca"][0], np.linalg.norm(d["trackers"]["pe_e"][0] - d["cabeca"][0])
            x(d, c, k / 30)
        virou = np.degrees(n.euler(x.R)[0])
        assert np.allclose(d["cabeca"][0], antes[0], atol=.03) and np.allclose(d["maos"][0]["pos"] - d["cabeca"][0], x.R @ antes[1])  # vira no lugar, tudo junto
        assert abs(np.linalg.norm(d["trackers"]["pe_e"][0] - d["cabeca"][0]) - antes[2]) < 1e-6
        return virou, d["maos"][0]["eixo"]
    assert 60 < joga(45)[0] < 160 and -160 < joga(-45)[0] < -60  # para o lado do ombro
    assert abs(joga(15)[0]) < 1 and abs(joga(45, 45)[0]) < 1 and abs(joga(45, virar="nao")[0]) < 1
    assert joga(0, 45, virar="cabeca")[0] > 60 and abs(joga(45, 0, virar="cabeca")[0]) < 1

    def perna(Q, l, a):  # coxa sobe `a` radianos para a frente, canela na vertical
        novo = Q[23 + l] + np.linalg.norm(Q[25 + l] - Q[23 + l]) * np.array([0, -np.cos(a), -np.sin(a)])
        Q[[25 + l, 27 + l, 29 + l, 31 + l]] += novo - Q[25 + l]

    def marcha(Q, t):
        for l in (0, 1):
            perna(Q, l, max(0, np.sin(2 * np.pi * 1.2 * t + l * np.pi)))

    def uma(Q, t):
        perna(Q, 0, 1.)

    def inclina(Q, t):
        Q[:23, 2] -= .25 * min(t, 1)
        Q[33:, 2] -= .25 * min(t, 1)
    assert joga(mexe=marcha, andar="marchar")[1][1] >= .7 and joga(mexe=marcha)[1] == (0., 0.)
    assert joga(mexe=uma, andar="marchar")[1] == (0., 0.)
    e = joga(mexe=inclina, andar="inclinar")[1]
    assert e[1] > .5 and abs(e[0]) < .2, e


def t_mascote():
    """Deitado na tela larga, de pé na tela alta, sem encostar no texto nem na imagem; sem canto, não aparece."""
    from PySide6.QtCore import QRectF as R

    from mascote import canto
    larga, alta = R(0, 0, 1920, 1000), R(0, 0, 1080, 1860)
    for tela, texto, img, deitado in ((larga, R(700, 860, 520, 140), R(200, 0, 1520, 860), True), (alta, R(300, 1700, 480, 160), R(0, 550, 1080, 607), False),
                                      (alta, R(10, 1700, 1060, 160), R(0, 550, 1080, 607), False)):
        r, d = canto(tela, texto, [img])
        assert d == deitado and tela.contains(r) and not r.intersects(texto) and not r.intersects(img)
    assert canto(larga, R(10, 860, 1900, 140), [R(0, 0, 1920, 860)]) is None


def t_figuras():
    """Toda figura que as telas pedem existe, todo exemplo se desenha, e a cena de carregar aparece uma vez só e dá para pular."""
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QApplication, QDialog, QHBoxLayout, QPushButton, QVBoxLayout

    import cena
    import dialogos
    import janela
    import visual
    _app = QApplication.instance() or QApplication([])
    nomes = [*gestos.NOMES, *(f"onde_{o[3]}" for o in janela.ONDE), *dialogos.MAOS, *(f"veste_{i}" for i in range(1, 5))]
    assert not [x for x in nomes if janela.figura(x, 40).isNull()]
    guarda = mocap.CFG, mocap.Procura, mocap.verifica
    mocap.CFG, mocap.verifica = Path(tempfile.mkdtemp()) / "c.json", lambda *a: {}
    mocap.Procura = type("Falsa", (), dict(achadas=[], fim=True, fecha=lambda s: None, situacao=lambda s: ("espera", "", ""), __init__=lambda s, *a: None))
    try:
        j = janela.Janela()
        e = cena.Exemplo(j)
        e.resize(400, 500)
        for x in ("maos", "modo", "tremor", "alcance", "brusco", "parado", "tempo", "interruptor", "descanso", "luz", "letras"):
            e.mostra(x)
            e.grab()
            assert e.diz, x
        dialogos.Vestindo.visto = False
        g = dialogos.Gestos(j)
        g.vestindo.grab()
        g.vestindo.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Space, Qt.NoModifier))
        g2 = dialogos.Gestos(j)
        assert g.vestindo is None and g2.vestindo is None
        for x in (j, g, g2):
            x.passo.stop()
        q = QDialog()  # tela alta demais: cabe no monitor e o botão do rodapé continua à vista
        v, pe, b = QVBoxLayout(q), QHBoxLayout(), QPushButton("x")
        for _ in range(60):
            v.addWidget(QPushButton("linha"))
        pe.addWidget(b)
        v.addLayout(pe)
        visual.cabe(q)
        q.show()
        _app.processEvents()
        assert q.height() <= q.screen().availableGeometry().height() - 40 and b.mapTo(q, b.rect().bottomRight()).y() < q.height()
        q.close()
        m = mocap.Motor.__new__(mocap.Motor)  # sem abrir câmera: só o que a tela de sensores lê
        m.cel, m.sensores = None, sensores.Sensores(j.cfg, porta=0, porta_vmc=0)
        m.sensores.celular("a", "Tracker", np.eye(3), mocap.relogio())
        j.cfg["sensores"]["a"], guardada, j.sessao = "pe_e", j.sessao, m
        d = dialogos.Dispositivos(j)
        d.show()
        for _ in range(3):
            _app.processEvents()
            j.sessao = m
            d.atualiza()
        assert d.linhas["a"].isVisible() and d.linhas["a"].parte.currentData() == "pe_e" and d.cena.usados["pe_e"][0] == "Tracker"
        d.passo.stop()
        d.hide()
        m.sensores.fecha()
        j.sessao = guardada
        j.close()
    finally:
        mocap.CFG, mocap.Procura, mocap.verifica = guarda


def t_modo_tronco():
    """Sentado ou com os pés fora do quadro: calibra só com o tronco e não manda trackers inventados."""
    c = n.Corpo({**CFG, "modo": "tronco"})
    uv, W, conf = ve(n.boneco(parado=True), CA)
    conf[25:33] = .05
    c.calibra(n.mono(uv, W * .9, conf), False)
    d = c(n.mono(uv, W * .9, conf), conf, 0.)
    assert not d["trackers"] and abs(d["cabeca"][0][1] - 1.64) < .08, d["cabeca"][0]


def t_queda_de_camera():
    """Uma câmera para: a outra assume no mesmo lugar, sem o avatar pular."""
    class R:
        def __init__(self):
            self.h = []

        def historico(self, k=None):
            return self.h
    a, b, agora = R(), R(), time.perf_counter()
    P = n.boneco(parado=True)
    L = mocap.Leitor([a, b], EXT, 0.)
    for k in range(40):
        t = agora - .3 + k * .005
        for r, cam in ((a, CA), (b, CB)):
            uv, W, c = ve(P, cam)
            r.h = r.h[-5:] + [(t, (uv, W * .9, c))]
        lt = L()
    assert lt[3] > .9 and L() is None  # sem leitura nova não refaz a conta
    a.h = []
    b.h.append((agora, b.h[-1][1]))
    t, X, _, med = L()
    e = np.linalg.norm((X - CA[1]) @ CA[0] - P, axis=1)[list(n.QUADRIL + n.OMBRO)].max()
    assert med == 0 and e < .05, e


def t_config():
    """Valor inválido volta sozinho ao padrão; arquivo ilegível é guardado e não impede de abrir."""
    assert not mocap.problemas(dict(mocap.PADRAO))
    for ruim in (dict(altura=175), dict(altura="1.75"), dict(cameras=[1, 1]), dict(cameras=[0, 1, 2]), dict(trackers=["cauda"]), dict(modelo="x"),
                 dict(perfis=dict(x={**perfis.PRONTOS["outro"], "acoes": {"paz": "voar"}})), dict(perfis=dict(x={})), dict(perfil="nada"), dict(sensores={"a": "custom:tem espaço"}), dict(quest_ip="8.8.8.8"), dict(quest_ip="casa"), dict(destino="x"), dict(virar="pe"), dict(virar_de=5), dict(andar="voar"),
                 dict(ausentes=["braco_e", "braco_d"]), dict(alcance=0), dict(headset=1.5), dict(pai={"a": "pe_e"})):
        assert list(mocap.problemas({**mocap.PADRAO, **ruim})) == list(ruim)
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "c.json"
        mocap.grava(p, dict(a="ção"))
        assert mocap.le(p, dict(b=1)) == (dict(a="ção", b=1), None)
        p.write_text("{ruim", "utf8")
        dados, aviso = mocap.le(p, dict(b=1))
        assert dados == dict(a="ção", b=1) and "cópia boa" in aviso and p.with_suffix(".ruim").exists()
        assert mocap.le(p, dict(b=1)) == (dados, None)  # o conserto ficou no disco
        p.write_text("{ruim", "utf8")
        p.with_suffix(".boa").write_text("[]", "utf8")
        dados, aviso = mocap.le(p, dict(b=1))
        assert dados == dict(b=1) and "padrão" in aviso
        velho, mocap.CFG = mocap.CFG, p
        mocap.grava(p, dict(altura=175, cameras=[2]))
        cfg, aviso = mocap.carrega_cfg()
        mocap.CFG = velho
        assert cfg["altura"] == 1.75 and cfg["cameras"] == [2] and "altura" in aviso
        guarda = mocap.WINDOWS
        try:
            for win, destino in ((True, "steamvr"), (False, "headset_pc")):  # sem VMT no Linux, o padrão vira o que funciona lá
                mocap.WINDOWS, mocap.CFG = win, Path(d) / "novo.json"
                cfg = mocap.carrega_cfg()[0]
                assert cfg["destino"] == destino and mocap.por_osc(cfg) != win
            jeito, mocap.jeito_do_instalador = mocap.jeito_do_instalador, lambda: mocap.JEITOS[4]
            assert mocap.carrega_cfg()[0]["destino"] == "vmc"  # o que a pessoa disse ao instalar vale só na primeira vez
            mocap.grava(mocap.CFG, dict(destino="quest"))
            assert mocap.carrega_cfg()[0]["destino"] == "quest"
            mocap.jeito_do_instalador = jeito
            assert all(not mocap.problemas({**mocap.PADRAO, **j}) for j in mocap.JEITOS)
            assert mocap.ip_vrchat({**cfg, "quest_ip": "192.168.0.9"}) == "127.0.0.1"
        finally:
            mocap.WINDOWS, mocap.CFG = guarda, velho
    for nome in ("conta", "certo", "errado", "passo", "centro", "gesto"):
        assert (mocap.AQUI / "sons" / f"{nome}.wav").read_bytes()[:4] == b"RIFF"


def t_conserto_vrto3d():
    """O botão Corrigir muda só o necessário e guarda o original."""
    velho = mocap.pasta_steam
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "config/vrto3d/default_config.json"
        p.parent.mkdir(parents=True)
        mocap.pasta_steam = lambda: Path(d)
        mocap.grava(p, dict(output_mode="SbS", hmd_height=1.2))
        mocap.conserta_vrto3d()
        mocap.conserta_vrto3d()
        novo = mocap.config_vrto3d()
        mocap.conserta_vrto3d({**CFG, "headset": True})
        vrbox = mocap.config_vrto3d()
        assert vrbox["output_mode"] == "SbS" and vrbox["fov"] == celular.FOV and vrbox["aspect_ratio"] == 1.
        mocap.conserta_vrto3d()
        assert mocap.config_vrto3d()["aspect_ratio"] == 1.77778 and mocap.config_vrto3d()["output_mode"] == "Mono"  # voltou ao monitor
        mocap.pasta_steam = velho
        assert novo["output_mode"] == "Mono" and novo["use_open_track"] and novo["hmd_height"] == 1.2
        assert mocap.le(p.with_suffix(".bak"), {})[0] == dict(output_mode="SbS", hmd_height=1.2)


def espera(cond, s=8.):
    fim = time.perf_counter() + s
    while not cond() and time.perf_counter() < fim:
        time.sleep(.02)
    assert cond()


def t_motor():
    """Boneco transmite, pausa solta; câmera ausente avisa; IA quebrada vira erro explicado, e tudo fecha."""
    m = mocap.Motor(dict(CFG), boneco=True)
    espera(lambda: m.d and m.quadros())
    for destino, vmt, diz in (("steamvr", "OK", "mãos"), ("steamvr", "", "Falta algo"), ("headset_pc", "OK", "SteamVR, os trackers" if mocap.WINDOWS else "VRChat"), ("quest", "", "VRChat")):
        x = mocap.Motor.__new__(mocap.Motor)  # só o texto: manda olhar onde o boneco aparece de verdade
        x.__dict__.update(erro=None, boneco=True, pausa=False, grava=None, cfg={**CFG, "destino": destino}, vmt=vmt)
        assert diz in x.situacao()[2], x.situacao()
    m.pede("pausar")
    espera(lambda: m.situacao()[0] == "pausa")
    m.fecha()
    m = mocap.Motor({**CFG, "cameras": ["nao_existe.mp4"]})
    espera(lambda: m.situacao()[0] == "camera")
    m.fecha()
    assert not m.th.is_alive() and m.erro is None

    class Cam:
        def __init__(self, nome, cfg):
            self.nome, self.viva, self.conectada, self.falhas = nome, True, True, 0

        def espera(self, depois=0., limite=0.):
            time.sleep(.01)
            return np.zeros((90, 160, 3), np.uint8), time.perf_counter()

        def fecha(self):
            self.viva = False
    guarda = mocap.Camera, mocap.Detector
    mocap.Camera, mocap.Detector = Cam, lambda *a: 1 / 0
    try:
        m = mocap.Motor({**CFG, "cameras": [0]})
        espera(lambda: m.erro)
        tom, titulo, texto = m.situacao()
        assert tom == "erro" and "ZeroDivision" in m.erro and "ZeroDivision" not in texto
        m.fecha()
    finally:
        mocap.Camera, mocap.Detector = guarda


def t_maos_para_cima():
    """De longe do teclado: mãos acima da cabeça começam a calibração; a câmera que volta reassume."""
    class Falso:
        def __init__(self, nome, cfg, cal):
            self.cam = type("C", (), dict(nome=nome, conectada=True, falhas=0))()
            self.tam, self.erro, self.vista, self.formas, self.sobe, self.vigia = (1920, 1080), None, None, None, False, mocap.Vigia()
            self.luz = mocap.Luz()

        def historico(self, k=None):
            P = n.boneco(parado=True)
            if self.sobe:
                for l, k in enumerate(n.MAO):
                    P[k:k + 21, 1] += 1.95 - P[n.PULSO[l], 1]
                    P[n.PULSO[l], 1] = 1.95
            return [(time.perf_counter(), ve(P, camera(0)))]

        def fecha(self):
            pass
    guarda, mocap.Rastreador = mocap.Rastreador, Falso
    cal, mocap.CAL = mocap.CAL, Path(tempfile.mkdtemp()) / "cal.json"
    try:
        m = mocap.Motor({**CFG, "cameras": [0], "contagem_s": 1})
        espera(lambda: m.situacao()[0] == "calibrar")
        time.sleep(1.6)
        assert not m.calib  # braços baixos não disparam
        m.rs[0].sobe = True
        espera(lambda: m.calib)
        m.rs[0].sobe = False
        espera(lambda: m.situacao()[0] == "ativo")
        m.rs[0].cam.conectada = False
        assert m.situacao()[0] == "camera"
        m.rs[0].cam.conectada = True
        assert m.situacao()[0] == "ativo"
        m.fecha()
        assert "corpo" in mocap.le(mocap.CAL, {})[0]
    finally:
        mocap.Rastreador, mocap.CAL = guarda, cal


def t_mao_esticada():
    """Uma câmera, braço apontado para ela e a pose encolhendo esse eixo pela metade: a mão chega na frente mesmo assim."""
    P0, cam = n.boneco(parado=True), camera(0)
    P0[list(n.COTOVELO)] = P0[list(n.OMBRO)] + [[-.05, -.28, 0], [.05, -.28, 0]]
    P0[list(n.PULSO)] = P0[list(n.COTOVELO)] + [0, -.25, -.02]
    for l, k in enumerate(n.MAO):
        P0[k:k + 21] = P0[n.PULSO[l]] + n.mao_sintetica(l, np.zeros(5))
    P = P0.copy()
    P[14], P[16] = P[12] + [0, -.02, -.28], P[12] + [0, -.02, -.53]
    P[54:75] = P[16] + n.mao_sintetica(1, np.zeros(5))

    class R:
        pass
    a, falta = R(), {}
    for modo in ("completo", "tronco"):
        L, c = mocap.Leitor([a], None, 0., modo == "tronco"), n.Corpo({**CFG, "modo": modo})
        for k in range(60):
            Q = P0 if k < 20 else P
            uv, W, conf = ve(Q, cam, 1.)
            falso = W.copy()
            for i in (14, 16):
                falso[i, 2] = W[12, 2] + .5 * (W[i, 2] - W[12, 2])
            falso[54:75] = falso[16] + W[54:75] - W[54]
            a.historico = lambda _=None, x=(time.perf_counter(), (uv, falso, conf)): [x]
            t, X, conf, _ = L()
            if k == 19:
                c.calibra(X, False)
            elif k > 19:
                d = c(X, conf, k / 30)
            time.sleep(.012)
        falta[modo] = c.ultimo[12, 2] - c.ultimo[16, 2]
        assert falta[modo] > .42, falta
    return f"alcance real 0.53 m, medido {falta['completo']:.2f} m (sentado {falta['tronco']:.2f} m)"


def t_sentado():
    """Quadril e pernas invisíveis e inventados: calibra, segue o corpo e guarda o braço escondido em repouso."""
    c, P = n.Corpo({**CFG, "modo": "tronco"}), n.boneco(parado=True)
    cal = mocap.Calibrador(0, "tronco")

    def le(P, some=()):
        uv, W, conf = ve(P, camera(0, 1.1, 1.4))
        W[23:33] += rng.normal(0, .15, (10, 3))
        conf[23:33] = .1
        conf[list(some)] = .05
        return n.mono(uv, W, conf), conf
    time.sleep(.01)
    for _ in range(20):
        cal.poe(*le(P), 0.)
    cal.ini -= 2
    ok, msg = cal.fim(c, c.cfg)
    assert ok, msg
    a = c(*le(P), 0.)
    b = [c(*le(P + [.2, 0, 0]), k / 30) for k in range(1, 40)][-1]
    anda = b["cabeca"][0] - a["cabeca"][0]
    assert abs(anda[0] - .2) < .04 and abs(a["cabeca"][0][1] - 1.64) < .08 and not a["trackers"], (anda, a["cabeca"][0])
    d = [c(*le(P, (13, 15, *range(33, 54))), 1.4 + k / 30) for k in range(60)][-1]
    omb, mao = c.ultimo[11], d["maos"][0]["pos"]
    assert mao[1] < omb[1] - .15 and np.linalg.norm(mao - omb) < .6, mao - omb


def t_controles():
    """Controle e teclado viram mãos do VMT; com controle na mão os gestos da câmera não valem."""
    import entrada
    e, d = entrada.do_controle(0x1000 | 0x100, 0, 255, 0, 32767, 0, 0)
    assert e["punho"] == 1 and e["eixo"][1] > .99 and d["gatilho"] == 1 and d["pulo"] == 1 and d["eixo"] == (0., 0.)
    e, d = entrada.do_teclado([0x57, 0x44, 0x01, 0x26])
    assert abs(np.hypot(*e["eixo"]) - 1) < 1e-6 and d["gatilho"] == 1 and d["eixo"] == (0., 1.)
    assert entrada.do_mouse(0, -300) == (0., 1.) and entrada.do_mouse(5, 5) == (0., 0.) and entrada.do_mouse(110, 0)[0] > .99
    q = simples(np.zeros(3), punho=1., menu=1)
    q["maos"] = [dict(m) for m in q["maos"]]
    entrada.junta(q, entrada.do_controle(0, 0, 0, 0, 0, 0, 0), None)
    assert q["maos"][0]["punho"] == 0 and q["maos"][0]["menu"] == 0
    entrada.junta(q, None, entrada.do_teclado([0x02]))
    assert q["maos"][1]["punho"] == 1 and q["maos"][1]["abertura"].max() == 0 and q["maos"][0]["punho"] == 0
    g, pin = n.Gestos(), n.mao_sintetica(1, np.zeros(5), 1)
    for _ in range(3):
        r = g(pin, np.ones(5), modo="simples")
    assert r["eixo"] == (0., 0.) and not r["menu"] and not r["pulo"]  # no simples, nenhuma pinça anda nem abre menu
    assert g(pin, np.zeros(5), modo="desligados") == n.NADA


def t_menu_redondo():
    """No Xbox, View abre o menu do VRChat, o direcional aponta, A escolhe e B volta. Se o jogo fechar o menu sozinho, ninguém fica preso."""
    import entrada as e
    t = [0.]

    def aperta(menu, b, lx=0, rx=0, ly=0, dt=.05, redondo=True):
        t[0] += dt
        return menu(e.do_controle(b, 0, 0, lx, ly, rx, 0), b, t[0], redondo)
    m = e.Menu()
    a, d = aperta(m, e.A)
    assert d["pulo"] and not a["gatilho"]  # fora do menu, A pula
    assert aperta(m, e.CIMA)[0]["eixo"] == (0., 1.)
    assert aperta(m, e.VIEW)[0]["aperta"] == 1
    a, d = aperta(m, e.DIREITA | e.A)
    assert a["eixo"] == (1., 0.) and a["gatilho"] == 1 and not d["pulo"] and not a["aperta"]
    a, d = aperta(m, e.B, lx=32767)
    assert a["gatilho"] == 1 and a["eixo"] == (0., 0.) and not d["menu"]
    assert aperta(m, 0, lx=-9000)[0]["eixo"] == (0., 0.) and aperta(m, 0, lx=31000)[0]["eixo"][0] == 1  # o repique do analógico solto não escolhe; perto do fim já é o fim
    aperta(m, e.VIEW)
    assert aperta(m, e.A)[1]["pulo"]  # fechou: A volta a pular
    aperta(m, e.VIEW)
    aperta(m, 0)
    aperta(m, e.VIEW)
    assert aperta(m, e.A)[0]["gatilho"]  # apertou de novo sem usar: o jogo tinha fechado, e agora abriu
    aperta(m, 0, rx=32767)
    assert aperta(m, e.A)[1]["pulo"]  # virou: voltou ao jogo
    aperta(m, 0)
    aperta(m, e.VIEW)
    for _ in range(200):
        aperta(m, 0, ly=32767)
    assert aperta(m, e.A)[1]["pulo"]  # andando há 10 s: também
    aperta(m, e.RS)
    a, d = aperta(m, e.ESQUERDA | e.A)
    assert d["eixo"] == (-1., 0.) and d["gatilho"] == 1 and not a["gatilho"] and not d["pulo"]  # o menu da direita, pelo analógico direito
    assert aperta(m, e.START)[0]["menu"] == 1 and aperta(m, e.B)[1]["menu"] == 1
    aperta(m, e.VIEW, redondo=False)
    assert aperta(m, e.A, redondo=False)[1]["pulo"]  # jogo sem esse menu


def t_instala_vmt():
    """Um clique instala o VMT: confere a soma, instala e liga ao SteamVR. É o mesmo arquivo que o instalador traz."""
    iss = (mocap.AQUI / "instalador/VBT-Motion.iss").read_text("utf-8-sig")
    assert all(x in iss for x in mocap.VMT)
    base, feito, guarda = Path(tempfile.mkdtemp()), [], (mocap.le_vrpath, mocap.PASTA_VMT, mocap.baixa, mocap.subprocess)
    try:
        mocap.PASTA_VMT, mocap.baixa = base / "vmt", lambda abre, url, arq, *_: feito.append(url)
        mocap.subprocess = SimpleNamespace(run=lambda cmd, **_: feito.append(cmd[1:]))
        mocap.le_vrpath = lambda: {}
        try:
            mocap.instala_vmt(base)
            raise AssertionError("instalou sem o SteamVR")
        except RuntimeError:
            assert not feito
        mocap.le_vrpath = lambda: dict(runtime=[str(base)], external_drivers=["outro"])
        mocap.instala_vmt(base)
        assert feito[0] == mocap.VMT[0] and "/VERYSILENT" in feito[1] and feito[2] == ["adddriver", str(base / "vmt")]
        (base / "vmt").mkdir()
        (base / "vmt/driver.vrdrivermanifest").write_text("{}")
        mocap.le_vrpath = lambda: dict(runtime=[str(base)], external_drivers=[str(base / "vmt")])
        feito.clear()
        mocap.instala_vmt(base)
        assert not feito  # já estava tudo no lugar
    finally:
        mocap.le_vrpath, mocap.PASTA_VMT, mocap.baixa, mocap.subprocess = guarda


def t_ajustes_finos():
    """Pinça, arraste, expressão, folga do controle, trackers e endereço do VMC mudam de verdade o que o programa faz."""
    import entrada
    import gestos
    um, longe = np.ones(5), n.mao_sintetica(1, np.zeros(5))
    longe[4] = longe[8] + np.array([0, 0, .4]) * np.linalg.norm(longe[9] - longe[0])  # dedos que não chegam a encostar
    for facil, certo in ((1., 0), (1.6, 1)):
        g = n.Gestos()
        g(longe, um, facil=facil)
        assert g(longe, um, facil=facil)["gatilho"] == certo
    g, aberta = n.Gestos(), n.mao_sintetica(1, np.zeros(5))
    g(aberta, um, facil=1.6)
    assert g(aberta, um, facil=1.6) == n.NADA, "mão aberta não pode virar pinça nem no máximo"
    g, pin = n.Gestos(), n.mao_sintetica(1, np.zeros(5), 1)
    g(pin, um), g(pin, um)
    assert g(pin + [0, .05, 0], um, curso=.05)["eixo"] == (0., 1.) and g(pin + [0, .05, 0], um)["eixo"][1] < .5
    drift = lambda folga: entrada.do_controle(0, 0, 0, 9000, 0, 0, 0, folga)[0]["eixo"][0]
    assert drift(.2) > 0 and drift(.3) == 0
    x = entrada.Entrada({**CFG, "vibra": False})
    x.treme(1, 1., 1.)
    assert x.motor[1][0] == 0
    cfg = joga({**CFG, "segurar_s": 0.}, acoes={"sorriso": "gatilho"})
    c = novo_corpo()
    c(n.boneco(1.) @ CA[0].T + CA[1], np.ones(n.N), 0.)
    for forca, certo in ((30, 1.), (60, 0.)):
        a, d = gestos.Acoes({**cfg, "expressao": forca}), {"maos": [dict(n.NADA), dict(n.NADA)]}
        a(d, c, {"mouthSmileLeft": .4, "mouthSmileRight": .4}, 0.)
        assert d["maos"][1]["gatilho"] == certo
    for quais, certo in ((["quadril"], ["quadril"]), ([], [])):
        assert list(novo_corpo(trackers=quais)(n.boneco(1.) @ CA[0].T + CA[1], np.ones(n.N), 0.)["trackers"]) == certo
    assert mocap.vmc_vale("192.168.0.20:39539") == ("192.168.0.20", 39539)
    for ruim in ("127.0.0.1:39539", "127.0.0.1", "8.8.8.8:39540", "127.0.0.1:80", "a:b", None, "127.0.0.1:99999"):
        assert not mocap.vmc_vale(ruim) and "vmc_para" in mocap.problemas({**mocap.PADRAO, "vmc_para": ruim}), ruim


def t_vibra():
    """O jogo pede para a mão vibrar, e o controle vibra do lado certo, pelo tempo pedido, e para quando o programa fecha."""
    import ctypes
    import entrada
    fez, x = [], entrada.Entrada(dict(CFG))
    x.c, x.controle, x.x = ctypes, True, SimpleNamespace(XInputSetState=lambda i, v: fez.append(tuple(v._obj)))
    chega = iter([saida.osc("/VMT/Out/Haptic", 2, 0., .5, .05), saida.osc("/VMT/Out/Haptic", 4, 0., 1., 9.)])
    s = saida.Saida(1.)
    de_verdade, s.treme = s.r, x.treme
    try:
        def recv(*_):
            for b in chega:
                return b
            raise BlockingIOError
        s.r = SimpleNamespace(recv=recv)
        s.vmt()
        x.motores()
        x.motores()
        assert fez == [(0, 32767)], fez
        time.sleep(.08)
        x.motores()
        assert fez[1:] == [(0, 0)], fez
        x.treme(0, 1., 9.)
        x.motores()
        x.motores(para=True)
        assert fez[2:] == [(65535, 0), (0, 0)], fez
    finally:
        s.s.close()
        if de_verdade:
            de_verdade.close()


def t_entrada_windows():
    """O caminho do Windows com DLLs de mentira: controle, teclado só com o jogo na frente e falha que não derruba nada."""
    import ctypes
    import entrada
    e, est = entrada.Entrada(dict(mocap.PADRAO)), dict(pad=None, exe="Discord.exe", vk={0x57}, mouse=(0, 0))

    class Estado(ctypes.Structure):
        _fields_ = [("n", ctypes.c_uint32), ("b", ctypes.c_uint16), ("lt", ctypes.c_uint8), ("rt", ctypes.c_uint8),
                    *((k, ctypes.c_int16) for k in ("lx", "ly", "rx", "ry"))]

    class Dll:
        def XInputGetState(self, i, r):
            if est["pad"] != i:
                return 1167
            r._obj.b, r._obj.rt = 0x1000, 255
            return 0

        def GetAsyncKeyState(self, v):
            return -32768 if v in est["vk"] else 0

        def GetForegroundWindow(self):
            return 7

        def GetWindowThreadProcessId(self, h, p):
            p._obj.value = 9

        def OpenProcess(self, *a):
            return 5

        def QueryFullProcessImageNameW(self, h, f, nome, tam):
            nome.value = "C:\\x\\" + est["exe"]

        def CloseHandle(self, h):
            pass

        def GetLastInputInfo(self, p):
            p._obj[1] = est.get("hora", 0)

        def GetCursorPos(self, p):
            p._obj[0], p._obj[1] = est["mouse"]
    e.c, e.Estado, e.x = ctypes, Estado, Dll()
    e.u = e.k = e.x
    assert e.le() == (None, None) and not e.controle
    est.update(exe="VRChat.exe", pad=2)
    e.t_pad = e.t_jan = -9.
    pad, tec = e.le()
    assert e.controle and pad[1]["pulo"] and pad[1]["gatilho"] == 1 and tec[0]["eixo"] == (0., 1.)
    est["vk"] = {4}
    e.le()
    est["mouse"] = (200, 0)
    assert e.le()[1][1]["eixo"] == (1., 0.)
    est["pad"] = None
    assert e.le()[0] is None and not e.controle
    for exe, vk, hora, rato, quer in (("VRChat.exe", {0x57}, 1, 0, [0, 1]), ("Discord.exe", set(), 1, 0, [1, 1]), ("Discord.exe", set(), 2, 9, [1, 1]), ("Discord.exe", set(), 3, 9, [0, 0])):
        est.update(exe=exe, vk=vk, hora=hora, mouse=(rato, 0))  # andar no WASD; nada; mexeu o mouse; digitou
        e.t_jan = e.t_esq = -9.
        d = dict(maos=[{**n.NADA, "punho": 1., "abertura": np.ones(5)} for _ in (0, 1)])
        e.aplica(d)
        assert [m["punho"] for m in d["maos"]] == quer and not e.erro, (exe, hora, e.erro)
    e.k = None
    e.t_jan = -9.
    d = simples(np.zeros(3))
    e.aplica(d)
    assert e.erro and e.le() == (None, None)


def t_rosto():
    """Valores em float, em binário e pelo canal nativo, conferidos num receptor OSC."""
    import rosto
    par = lambda n, t: dict(name=n, input=dict(address="/avatar/parameters/" + n, type=t))
    r = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    r.bind(("127.0.0.1", 0))
    r.settimeout(.3)
    x = rosto.Rosto(r.getsockname()[1], 0)
    velha, rosto.PASTA = rosto.PASTA, Path(tempfile.mkdtemp())
    pasta = rosto.PASTA / "usr_1/Avatars"
    pasta.mkdir(parents=True)
    (pasta / "avtr_1.json").write_text("\ufeff" + mocap.json.dumps(dict(id="avtr_1", parameters=[
        par("v2/JawOpen", "Float"), par("FT/v2/SmileSadLeft1", "Bool"), par("FT/v2/SmileSadLeft2", "Bool"), par("FT/v2/SmileSadLeftNegative", "Bool"),
        par("LipTrackingActive", "Bool"), par("Roupa", "Int"), dict(name="so_saida")])), "utf-8")

    def ouve():
        achou = {}
        try:
            while True:
                b = r.recv(2048)
                f = b.index(b"\0")
                i = f + 4 - f % 4
                tag = b[i + 1:b.index(b"\0", i)].decode()
                achou[b[:f].decode()] = tag == "T" if tag in "TF" else struct.unpack(">" + tag, b[-4 * len(tag):])
        except TimeoutError:
            return achou
    x.neutro = dict(jawOpen=.2)
    x.envia(dict(jawOpen=.6, mouthFrownLeft=.6, eyeBlinkLeft=1., eyeBlinkRight=1., eyeLookOutRight=.5, eyeLookInLeft=.5))
    m, p = ouve(), "/avatar/parameters/"
    assert abs(m[p + "v2/JawOpen"][0] - .5) < 1e-6 and m[p + "LipTrackingActive"] is True and "Roupa" not in str(m)
    assert m[p + "FT/v2/SmileSadLeftNegative"] is True and m[p + "FT/v2/SmileSadLeft2"] is True and m[p + "FT/v2/SmileSadLeft1"] is False  # 0,6 x 4 = 2
    assert m["/tracking/eye/EyesClosedAmount"] == (1.,) and m["/tracking/eye/CenterPitchYaw"][1] == 15.
    x.solta()
    m = ouve()
    assert m[p + "v2/JawOpen"] == (0.,) and m[p + "LipTrackingActive"] is False
    x.fecha()
    rosto.PASTA = velha


def t_ossos():
    """Uma câmera com a IA encolhendo a profundidade para 40%: o comprimento dos ossos conserta braço esticado e sentar."""
    cam, P0 = camera(0), n.boneco(parado=True)
    L, saida_ = n.elos(P0), []
    braco, sentado = P0.copy(), P0.copy()
    braco[14] = braco[12] + [.02, -.05, -.27]
    braco[16] = braco[14] + [0, .03, -.25]
    for l in (0, 1):
        sentado[25 + l] = sentado[23 + l] + [(l * 2 - 1) * .06, -.06, -.42]
        sentado[27 + l] = sentado[25 + l] + [0, -.42, .03]
    for nome, P, junta in (("braço esticado", braco, 16), ("sentado", sentado, 25), ("parado", P0, 16)):
        e = []
        for _ in range(60):
            uv, W, c = ve(P, cam, 3)
            meio = W[n.CORPO_BASE].mean(0)[2]
            W[11:33, 2] = meio + .4 * (W[11:33, 2] - meio)
            m = n.mono(uv, W, c)
            T = P @ cam[0].T + cam[1]
            e.append([np.linalg.norm((X[junta] - X[n.CORPO_BASE].mean(0)) - (T[junta] - T[n.CORPO_BASE].mean(0))) for X in (m, n.alonga(uv, m, c, L))])
        a, b = np.mean(e, 0) * 1000
        assert b < (.45 * a if nome != "parado" else a + 15), (nome, a, b)
        saida_.append(f"{nome} {a:.0f} -> {b:.0f} mm")
    escondido = n.alonga(uv, m, np.zeros(n.N), L)
    assert np.allclose(escondido, m)  # sem ver nada, não inventa
    return ", ".join(saida_)


def anda(cams, atraso=0., ruido=3, vies=.01, passo=1., seg=20):
    """Históricos de duas câmeras vendo a mesma pessoa andar; a segunda chega `atraso` segundos depois."""
    vs = [rng.normal(0, vies, (n.N, 3)) for _ in cams]
    hs = [[], []]
    for quadro in np.arange(0, seg, 1 / 15):
        for i, cam in enumerate(cams):
            t = quadro + i * .02 + rng.uniform(-.012, .012)  # câmera nenhuma tem relógio perfeito, e o perfeito engana a busca do atraso
            tt = t - (atraso if i else 0)
            P = n.boneco(tt) @ n.rot("y", .5 * np.sin(tt * .7) * passo).T + passo * np.array([.45 * np.sin(tt * .5), 0, .45 * np.cos(tt * .4)])
            uv, W, c = ve(P + vs[i], cam, ruido)
            hs[i].append((t, (uv, W, c)))
    return hs


def t_calibra_pessoa():
    """As duas câmeras se acham vendo só a pessoa andar: ângulo, distância e atraso, sem tabuleiro."""
    txt = []
    for ang in (60, 90):
        cams = camera(0), camera(ang)
        R, t = cams[1][0] @ cams[0][0].T, cams[1][1] - cams[1][0] @ cams[0][0].T @ cams[0][1]
        P = n.boneco(parado=True)
        alt = (np.linalg.norm(P[[7, 8]].mean(0) - P[[27, 28]].mean(0)) + .08) / .93
        ext = n.calibra_pessoa(*anda(cams, .08), alt)
        giro = np.degrees(np.linalg.norm(cv2.Rodrigues(np.array(ext["R"]) @ R.T)[0]))
        assert giro < 4 and abs(np.linalg.norm(ext["t"]) / np.linalg.norm(t) - 1) < .06 and abs(ext["atraso"] - .08) <= .02, (ang, giro, ext)
        txt.append(f"{ang} graus: erro de {giro:.1f} graus e {abs(np.linalg.norm(ext['t']) - np.linalg.norm(t)) * 100:.0f} cm, atraso {ext['atraso'] * 1000:.0f} de 80 ms")
    for hs, motivo in ((anda(cams, passo=.05), "Pouco"), (anda((camera(0), camera(5))), ""), ([[], []], "")):
        try:
            n.calibra_pessoa(*hs, alt)
            raise AssertionError("aceitou calibração impossível")
        except ValueError as e:
            assert motivo in str(e), e
    return "; ".join(txt)


def mao_em(nome, l=1):
    dedos = gestos.POSES[nome]
    m = n.mao_sintetica(l, 1. - np.array([1. if d is None else d for d in dedos]))
    if nome == "ok":
        m[4] = m[8] = m[5] + [0, 0, -.03]
    elif dedos[0] == 0:  # polegar dobrado de verdade: a ponta descansa sobre os dedos, como nas fotos (0,4 a 0,55 da palma)
        m[4] = (m[5] + m[9]) / 2 + [(1 if l == 0 else -1) * .03, 0, .02]
    return m


def t_poses():
    """As 14 poses, nas duas mãos, com o braço em várias direções e 3 mm de tremor."""
    certo = total = 0
    for nome in gestos.POSES:
        for l in (0, 1):
            for _ in range(25):
                m = mao_em(nome, l)
                R = n.rot("z", rng.uniform(-.3, .3)) @ n.rot("y", rng.uniform(-1, 1))
                m = (m + rng.normal(0, .003, m.shape)) @ (R @ n.rot("z", np.pi) if nome == "joinha_baixo" else R).T
                certo += gestos.pose(m, n.abertura(m)) == nome
                total += 1
    assert certo / total > .93, certo / total
    s = gestos.Segura()
    r = [s("paz" if not .3 < t < .4 else None, t, .5) for t in np.arange(0, 1, .05)]
    assert sum(x[1] for x in r) == 1 and r[-1] == ("paz", False) and r[5][0] is None  # falha curta não zera, e dispara uma vez
    assert s("rock", 1.05, .5)[0] == "paz" and s("rock", 1.3, .5)[0] is None  # soltou: começa outra contagem
    return f"{100 * certo / total:.0f}% certas"


def corpo_com(cfg, **pose):
    """Corpo calibrado mais uma função que o avança com as mãos dadas."""
    c = n.Corpo({**CFG, **cfg})
    c.calibra(n.boneco(parado=True) @ CA[0].T + CA[1], True)

    def passo(t, maos=(None, None), desloca=((0, 0, 0), (0, 0, 0))):
        P = n.boneco(parado=True)
        for l, m in enumerate(maos):
            P[n.PULSO[l]] = P[n.OMBRO[l]] + [0, -.1, -.35] + np.array(desloca[l])
            P[n.COTOVELO[l]] = P[n.OMBRO[l]] + [0, -.25, -.12]
            P[n.MAO[l]:n.MAO[l] + 21] = P[n.PULSO[l]] + (m if m is not None else n.mao_sintetica(l, np.zeros(5)))
        conf = np.ones(n.N)
        return c(P @ CA[0].T + CA[1], conf, t)
    return c, passo


def t_acoes():
    """Pose segurada vira botão; menu redondo pela mão; rosto; clique parado; uma mão só."""
    cfg = joga(CFG, acoes=dict(hang_loose="radial", paz="a_d", rock="pausar", boca="gatilho", tres="mexe"))
    c, passo = corpo_com(cfg)
    pedidos, mao = [], mao_em
    a = gestos.Acoes(cfg, pedidos.append)

    def roda(t0, dur, maos, formas=None, desloca=lambda t: ((0, 0, 0), (0, 0, 0))):
        for t in np.arange(t0, t0 + dur, 1 / 30):
            d = passo(t, maos, desloca(t - t0))
            a(d, c, formas, t)
        return d
    d = roda(0, .4, (None, mao("paz")))
    assert d["maos"][1]["pulo"] == 0
    assert roda(.4, .3, (None, mao("paz")))["maos"][1]["pulo"] == 1
    roda(1, 1, (None, mao("rock")))
    assert pedidos == ["pausar"], pedidos
    roda(2, .6, (None, None))
    d = roda(3, .62, (None, mao("hang_loose")))
    assert d["maos"][1]["aperta"] == 1 and d["maos"][1]["eixo"] == (0., 0.)
    d = roda(3.62, .6, (None, mao("hang_loose")))
    assert d["maos"][1]["aperta"] == 0  # soltou: no jogo, segurar poderia ser outra coisa
    d = roda(4.3, .6, (None, mao("hang_loose")), desloca=lambda t: ((0, 0, 0), (.15 * min(t / .3, 1), 0, 0)))
    assert d["maos"][1]["eixo"][0] > .8 and abs(d["maos"][1]["eixo"][1]) < .2, d["maos"][1]
    roda(4.9, .3, (None, None))
    roda(5.2, .6, (None, mao("tres")))
    d = roda(5.8, .2, (None, mao("tres")), desloca=lambda t: ((0, 0, 0), (0, .15 * min(t / .1, 1), 0)))
    assert d["maos"][1]["eixo"][1] > .8 and not d["maos"][1]["aperta"]  # só o analógico, sem apertar
    roda(6, .3, (None, None))
    assert roda(6.3, .65, (None, None), dict(jawOpen=.9))["maos"][1]["gatilho"] == 1
    assert roda(7, .8, (None, None), dict(jawOpen=.4))["maos"][1]["gatilho"] == 0  # falar não clica
    # clique parado: uma vez, e só de novo depois de mexer
    cfg = {**joga(CFG, gestos="desligados"), "clique_parado_s": 1.}
    c, passo = corpo_com(cfg)
    a, cliques = gestos.Acoes(cfg), []
    for t in np.arange(0, 5, 1 / 30):
        d = passo(t, (None, None), ((0, 0, 0), (.15 * (t > 3), 0, 0)))
        a(d, c, None, t)
        cliques.append(d["maos"][1]["gatilho"])
    assert np.sum(np.diff(cliques) > 0) == 2, np.sum(np.diff(cliques) > 0)
    d = dict(maos=[dict(n.NADA, eixo=(0., 0.)), dict(n.NADA, eixo=(.3, .9))])
    gestos.uma_mao(d, ["braco_e"])
    assert d["maos"][0]["eixo"] == (0., .9) and d["maos"][1]["eixo"] == (.3, 0.)


def t_acessibilidade():
    """Alcance maior, braço ausente quieto e estabilização de tremor."""
    c, passo = corpo_com({"alcance": 2.})
    c1, passo1 = corpo_com({})
    for t in np.arange(0, 2, 1 / 30):
        a, b = passo(t), passo1(t)
    rep = c.neutro_P[16] - c.neutro_P[12]
    mexeu = c1.ultimo[16] - c1.ultimo[12] - rep
    assert np.allclose(a["maos"][1]["pos"] - b["maos"][1]["pos"], mexeu, atol=.01)
    c, _ = corpo_com({"ausentes": ["braco_e"]})
    P, pos = n.boneco(parado=True), []
    for t in np.arange(0, 4, 1 / 30):
        Q = P.copy()
        Q[[13, 15]] += rng.normal(0, .15, (2, 3))  # a IA inventando um braço
        pos.append(c(Q @ CA[0].T + CA[1], np.ones(n.N), t)["maos"][0]["pos"])
    assert np.std(pos[60:], 0).max() < .005, np.std(pos[60:], 0)

    def treme(nivel):
        c, _ = corpo_com({"tremor": nivel})
        z = []
        for t in np.arange(0, 4, 1 / 30):
            Q = P.copy()
            Q[[14, 16]] += .02 * np.sin(2 * np.pi * 5 * t)  # tremor de 5 Hz e 2 cm
            z.append(c(Q @ CA[0].T + CA[1], np.ones(n.N), t)["maos"][1]["pos"][1])
        return np.ptp(z[60:]) * 1000
    a, b = treme(0), treme(100)
    assert b < .5 * a, (a, b)
    return f"tremor de 40 mm: {a:.0f} mm normal, {b:.0f} mm com estabilização"


class Slime:
    """Tracker SlimeVR de mentira: monta os bytes como o firmware."""

    def __init__(self, s, mac=b"\xaa\xbb\xcc\x01\x02\x03", end=("192.168.0.50", 5000)):
        self.s, self.mac, self.end, self.num = s, mac, end, 0

    def manda(self, tipo, dados, t=0.):
        self.num += 1
        return self.s.slime(struct.pack(">iq", tipo, self.num) + dados, self.end, t)

    def liga(self):
        self.num = 0
        return self.manda(3, struct.pack(">7i", 1, 2, 3, 0, 0, 0, 19) + b"\x050.5.0" + self.mac)


def t_sensores_protocolo():
    """Pacotes do SlimeVR byte a byte, owoTrack, VMC e lixo."""
    pedidos = []
    s = sensores.Sensores({**CFG}, pedidos.append, 0, 0)
    try:
        a = Slime(s)
        assert a.manda(17, b"\0" * 19) == []  # sem se apresentar não entra
        r = a.liga()
        assert len(r[0]) == 64 and r[0][0] == 3 and r[0][1:13] == b"Hey OVR =D 5"
        assert a.manda(15, struct.pack(">BBBHBBB", 0, 1, 14, 0, 1, 7, 0)) == [struct.pack(">iBB", 15, 0, 1)]
        q = n.quat(n.rot("z", .5))
        a.manda(17, struct.pack(">BB4fB", 0, 1, *q, 0), 1.)
        ap = s.ap["aabbcc010203/0"]
        assert ap.sugerida == "coxa_e" and s.parte(ap) == "coxa_e" and np.allclose(ap.R, n.rot("x", -np.pi / 2) @ n.rot("z", .5), atol=1e-6)
        assert ap.nome == "Tracker 0203"
        rot23 = struct.pack(">B4h3h", 1, *(np.array(q) * 32767).astype(int), 0, 0, 0)
        a.manda(101, bytes([len(rot23) + 1, 23]) + rot23 + bytes([9, 12]) + struct.pack(">2f", 3.9, .8), 1.1)
        assert np.allclose(s.ap["aabbcc010203/1"].R, ap.R, atol=1e-3) and abs(ap.bateria - .8) < 1e-6
        a.manda(100, struct.pack(">Hi", 4 + 16, 1) + struct.pack(">4f", 0, 0, 0, 1), 1.2)
        assert np.allclose(ap.R, n.rot("x", -np.pi / 2))
        velho = ap.R.copy()
        a.num = 1
        a.manda(17, struct.pack(">BB4fB", 0, 1, *q, 0), 1.3)
        assert np.allclose(ap.R, velho)  # fora de ordem
        a.num = 50
        assert a.manda(10, struct.pack(">i", 77))[0][-4:] == struct.pack(">i", 77)
        a.manda(13, b"\0\1", 5.)
        a.manda(26, struct.pack(">Bf", 0, .4), 5.)
        a.manda(21, b"\2"), a.manda(21, b"\5")
        assert ap.toque == 5. and abs(ap.flex - .4) < 1e-6 and pedidos == ["recentrar", "pausar"]
        ap.S0 = np.eye(3)
        a.liga()
        assert ap.S0 is None  # religou: referência nova
        for _ in range(3000):
            lixo = struct.pack(">iq", int(rng.integers(0, 30) if rng.random() < .7 else rng.integers(98, 103)), int(rng.integers(0, 1 << 40))) + rng.bytes(int(rng.integers(0, 60)))
            try:
                s.slime(lixo, a.end, 6.)
            except (ValueError, struct.error, IndexError):
                pass
        assert all(x.R is None or np.isfinite(x.R).all() for x in s.lista())
        # VMC: rotação local vira global subindo a árvore
        gira = lambda nome, R: saida.osc_txt("/VMC/Ext/Bone/Pos", nome, 0., 0., 0., *(lambda q: (q[0], q[1], -q[2], -q[3]))(tuple(map(float, n.quat(R)))))
        A, B = n.rot("y", .7), n.rot("x", .4)
        s.vmc(saida.pacote([gira("Hips", A), gira("LeftUpperLeg", B)], 65000), 7.)
        assert np.allclose(s.ap["vmc/LeftUpperLeg"].R, A @ B, atol=1e-5) and s.ap["vmc/LeftUpperLeg"].sugerida == "coxa_e"
        for i in range(200):
            Slime(s, bytes([1, 1, 1, 1, 1, i]), ("192.168.1.9", i)).liga()
            s.slime(struct.pack(">iq4f", 1, 9, 0, 0, 0, 1), ("192.168.1.9", i), 8.)
        assert len(s.ap) <= sensores.MAXIMO and len(s.donos) <= sensores.MAXIMO
    finally:
        s.fecha()


def t_sensores_rede():
    """Pela rede de verdade: apresenta, recebe a batida e o movimento chega."""
    s = sensores.Sensores({**CFG}, porta=0, porta_vmc=0)
    c = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    c.settimeout(2)
    try:
        porta = s.portas[0][1].getsockname()[1]
        c.sendto(struct.pack(">iq7i", 3, 1, 1, 2, 3, 0, 0, 0, 19) + b"\x010" + b"\1\2\3\4\5\6", ("127.0.0.1", porta))
        assert c.recv(100)[1:4] == b"Hey" and struct.unpack(">iq", c.recv(100)) == (1, 0)
        c.sendto(struct.pack(">iqBB4fB", 17, 2, 0, 1, 0, 0, 0, 1, 0), ("127.0.0.1", porta))
        espera(lambda: s.lista())
        ocupada = sensores.Sensores({**CFG}, porta=porta, porta_vmc=0)
        assert ocupada.aberta["slime"] is False and ocupada.aberta["vmc"]  # SlimeVR Server aberto: segue por VMC
        ocupada.fecha()
    finally:
        s.fecha()
        c.close()


def t_sensores_fusao():
    """Sensores tortos e virados para qualquer lado: a câmera descobre como estão, corrige o escorregamento, e eles seguram a perna escondida."""
    cfg = {**CFG, "sensores": {"a": "coxa_d", "b": "canela_d"}}
    s = sensores.Sensores(cfg, porta=0, porta_vmc=0)
    try:
        c = n.Corpo(cfg)
        P0 = n.boneco(parado=True)
        c.calibra(P0 @ CA[0].T + CA[1], True)
        c.sensores = s
        mont = {k: (rng.uniform(-3, 3), n.rot("x", rng.uniform(-3, 3)) @ n.rot("z", rng.uniform(-3, 3))) for k in "ab"}
        erros = {"visto": [], "escondido": [], "sem": []}
        so_camera = n.Corpo(CFG)
        so_camera.calibra(P0 @ CA[0].T + CA[1], True)
        for t in np.arange(0, 40, 1 / 30):
            coxa = n.rot("x", .55 * (1 - np.cos(t * 1.3))) @ n.rot("z", .3 * np.sin(t * .9))
            canela = coxa @ n.rot("x", -(1 - np.cos(t * 1.3)))
            P = P0.copy()
            P[26] = P[24] + coxa @ (P0[26] - P0[24])
            P[28] = P[26] + canela @ (P0[28] - P0[26])
            P[[30, 32]] = P[28] + (P0[[30, 32]] - P0[28])
            for k, R in (("a", coxa), ("b", canela)):
                yaw0, M = mont[k]
                s.celular(k, k, n.rot("y", yaw0 + np.radians(1.) * t) @ R @ M, t)  # escorrega 1 grau por segundo: dez vezes pior que um BMI270
            Q, conf = P + rng.normal(0, .012, P.shape), np.ones(n.N)
            sumiu = t > 25 and t % 5 < 2
            if sumiu:
                conf[[26, 28, 30, 32]] = .05
                Q[[26, 28, 30, 32]] += rng.normal(0, .3, (4, 3))
            real = s.usando
            s.usando = lambda agora, real=real, t=t: real(t)
            c(Q @ CA[0].T + CA[1], conf, t)
            s.usando = real
            so_camera(Q @ CA[0].T + CA[1], conf, t)
            if t > 12:
                e = np.linalg.norm(c.ultimo[28] - c.ultimo[24] - (P[28] - P[24]))
                erros["escondido" if sumiu else "visto"].append(e)
                if sumiu:
                    erros["sem"].append(np.linalg.norm(so_camera.ultimo[28] - so_camera.ultimo[24] - (P[28] - P[24])))
        assert s.ap["a"].casado and s.ap["b"].casado
        v, e, sem = (np.median(erros[k]) * 1000 for k in ("visto", "escondido", "sem"))
        assert v < 60 and e < 90 and e < .5 * sem, (v, e, sem)
        return f"pé visto {v:.0f} mm; escondido {e:.0f} mm, contra {sem:.0f} mm só com a câmera"
    finally:
        s.fecha()


def t_partes_custom():
    """Cauda: ângulo relativo ao quadril, toque, flexão, nome seguro e reenvio."""
    cfg = {**CFG, "sensores": {"r": "custom:Cauda"}, "pai": {"r": "quadril"}}
    s, m = sensores.Sensores(cfg, porta=0, porta_vmc=0), {}
    try:
        class C:
            giros = dict(quadril=0.)
        M, manda = n.rot("x", 1.) @ n.rot("y", .4), lambda k, v: m.__setitem__(k, v)
        s.celular("r", "r", M, 0.)
        s.custom(C, 0., manda)
        assert m == dict(Cauda_X=0., Cauda_Y=0., Cauda_Z=0., Cauda_Toque=False)
        m.clear()
        s.custom(C, .1, manda)
        assert not m  # nada mudou, nada vai
        C.giros = dict(quadril=1.)
        s.celular("r", "r", n.rot("y", 1.) @ M, .2)
        s.custom(C, .2, manda)
        assert all(abs(v) < .01 for v in m.values()), m  # o corpo virou inteiro: a cauda não mexeu
        s.celular("r", "r", n.rot("y", 1.) @ M @ n.rot("z", np.radians(45)), .3)
        s.ap["r"].toque, s.ap["r"].flex = .3, .7
        s.custom(C, .35, manda)
        assert abs(m["Cauda_Z"] - .5) < 1e-6 and m["Cauda_Toque"] is True and m["Cauda_Flex"] == .7
        m.clear()
        s.ap["r"].t = 1.6
        s.custom(C, 1.6, manda)
        assert len(m) == 5  # reenvio
        for ruim in ("minha cauda", "Orelhã", "", "GestureLeft", "x" * 40, "a/b"):
            try:
                sensores.nome_custom(ruim)
                raise AssertionError(ruim)
            except ValueError:
                pass
    finally:
        s.fecha()


def abre_pacote(b):
    return sensores.le_osc(b)


def t_quest():
    """Quest sozinho: trackers nos eixos do Unity, ângulos na ordem do VRChat, giro avulso e tamanho que cabe no Wi-Fi."""
    d = novo_corpo(trackers=list(n.GRUPOS))(n.boneco(1.) @ CA[0].T + CA[1], np.ones(n.N), 0.)
    m = dict(abre_pacote(saida.pacote(saida.trackers_osc(d), 1400)))
    assert len(m) == 17
    p, R = d["trackers"]["pe_d"]
    x, y, z = np.radians(m["/tracking/trackers/3/rotation"])
    # Unity aplica Z, depois X, depois Y; espelhar z tem de devolver a rotação original
    assert np.allclose(saida.F @ (n.rot("y", y) @ n.rot("x", x) @ n.rot("z", z)) @ saida.F, R, atol=1e-5)
    assert np.allclose(m["/tracking/trackers/3/position"], p * [1, 1, -1], atol=1e-6)
    r = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    r.bind(("127.0.0.1", 0))
    r.settimeout(1)
    q = saida.SaidaQuest("127.0.0.1", r.getsockname()[1])
    q.recentra(.5)
    chegou = []
    for _ in range(130):
        q.envia(d)
        if q.k % 2 == 0:
            chegou += [(time.perf_counter(), v) for e, v in abre_pacote(r.recv(2000)) if e == "/tracking/trackers/head/rotation"]
        time.sleep(1 / 90)
    r.close()
    q.s.close()
    assert len(chegou) == 3 and chegou[1][0] - chegou[0][0] > .35 and abs(chegou[0][1][1] + np.degrees(.5)) < 1e-4


def t_headset_pc():
    """Quest no SteamVR: os trackers encaixam no mundo do headset, qualquer que seja o giro e a origem dele, e com a câmera errando a distância."""
    s = saida.SaidaHeadset()
    try:
        giro, orig = 2.1, np.array([1.3, .1, -.7])
        Y = n.rot("y", giro)
        erros = []
        for i in range(1200):
            t = i / 30
            cab = np.array([.6 * np.sin(t * .5), 1.65, .5 * np.sin(t * .83)])
            pe = cab + [.1, -1.55, .05]
            s._headset(["HMD", *(Y @ cab + orig), *n.quat(Y)])
            erra = np.array([0, 0, .15 * np.sin(t * .2)])  # uma câmera só erra a distância do corpo inteiro junto
            Yv, tv = s.encaixa(cab + erra + rng.normal(0, .01, 3), t)
            erros.append(np.linalg.norm(Yv @ (pe + erra) + tv - (Y @ pe + orig)))
        assert np.median(erros[-300:]) < .04, np.median(erros[-300:])
        s.recentra(0.)
        assert abs(s.psi - giro) < 1e-3
        return f"pé a {1000 * np.median(erros[-300:]):.0f} mm do lugar certo no mundo do headset"
    finally:
        s.s.close()
        if s.r:
            s.r.close()


def t_vmc():
    """O que mandamos por VMC, lido de volta pelo nosso próprio receptor, dá a mesma pose; em T, tudo zero."""
    c, passo = corpo_com({})
    passo(0.)
    P = c.ultimo.copy()
    for l, s in ((0, -1), (1, 1)):
        P[n.COTOVELO[l]], P[n.PULSO[l]] = P[n.OMBRO[l]] + [s * .3, 0, 0], P[n.OMBRO[l]] + [s * .55, 0, 0]
        c.Rmao[l] = np.stack([[0, s, 0], [0, 0, -1], [-s, 0, 0]], 1).astype(float)
        P[n.JOELHO[l]] = P[n.QUADRIL[l]] - [0, .4, 0]
        P[n.TORNOZELO[l]] = P[n.QUADRIL[l]] - [0, .8, 0]
        P[[n.CALCANHAR[l], n.PONTA[l]]] = P[n.TORNOZELO[l]] + np.array([[0, -.05, .05], [0, -.05, -.15]])
    c.ultimo, c.Rcab, c.neutro = P, np.eye(3), n._bases(P)
    for nome, (_, R) in saida.ossos_vmc(c).items():
        assert np.allclose(R, np.eye(3), atol=.06), (nome, R)
    c, passo = corpo_com({})
    for t in range(5):
        passo(t / 30, (n.mao_sintetica(0, np.ones(5)), None))
    s = sensores.Sensores({**CFG}, porta=0, porta_vmc=0)
    try:
        certo = saida.ossos_vmc(c)
        pacotes = saida.pacotes_vmc(c, 1., dict(jawOpen=.5, eyeBlinkLeft=1.))
        assert all(x in b"".join(pacotes) for x in (b"Blink_L", struct.pack(">f", .5))) and b"/VMC/Ext/Blend/Apply" in pacotes[-1]
        for b in pacotes:
            assert len(b) < 4098
            s.vmc(b, 1.)
        for osso in ("Hips", "Head", "LeftUpperArm", "RightLowerArm", "LeftHand", "RightFoot"):
            assert np.allclose(s.ap["vmc/" + osso].R, certo[osso][1], atol=1e-4), osso
        assert len(s.ossos) == 51  # 20 do corpo, 30 dos dedos e a raiz
    finally:
        s.fecha()


class PaginaFalsa:
    """Cliente WebSocket mínimo, no lugar do navegador."""

    def __init__(self, porta, origem=None, ctx=None, mais=""):
        self.s = socket.create_connection(("127.0.0.1", porta), 3)
        if ctx:
            self.s = ctx.wrap_socket(self.s)
        host = f"127.0.0.1:{porta}"
        self.s.sendall(f"GET /ws HTTP/1.1\r\nHost: {host}\r\nOrigin: {origem or 'http://' + host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n{mais}\r\n".encode())
        self.f = self.s.makefile("rb")
        self.linha = self.f.readline().decode()
        self.cab = {}
        while (x := self.f.readline().strip()):
            k, v = x.decode().split(": ", 1)
            self.cab[k] = v

    def manda(self, x):
        b, op = (x, 2) if isinstance(x, bytes) else (json.dumps(x).encode(), 1)
        cab = bytes([128 | op, 128 | len(b)]) if len(b) < 126 else bytes([128 | op, 254]) + struct.pack(">H", len(b)) if len(b) < 65536 else bytes([128 | op, 255]) + struct.pack(">Q", len(b))
        self.s.sendall(cab + b"\1\2\3\4" + bytes(c ^ (1 + i % 4) for i, c in enumerate(b)))

    def le(self):
        a = self.f.read(2)
        if len(a) < 2 or a[0] & 15 == 8:
            return None
        k = a[1] if a[1] < 126 else struct.unpack(">H", self.f.read(2))[0] if a[1] == 126 else struct.unpack(">Q", self.f.read(8))[0]
        b = self.f.read(k)
        return json.loads(b) if a[0] & 15 == 1 else b

    def entra(self, chave, papel="sensor", id="abcdef0123456789", **mais):
        self.manda(dict(chave=chave, papel=papel, id=id, **mais))
        return self.le()

    def gira(self, R):
        """R: rotação no nosso mundo; vai como o navegador manda, com z para cima."""
        self.manda(b"\1" + struct.pack("<4f", *n.quat(sensores.EIXOS.T @ R)))


def t_celular():
    """Página, chave, origem, sensor no corpo, headset com recentrar, joystick, imagem no ritmo do celular e lixo."""
    pedidos, vezes = [], []

    def tela():
        vezes.append(1)
        return np.full((108, 192, 3), (200, 30, 10), np.uint8)
    s = sensores.Sensores({**CFG}, porta=0, porta_vmc=0)
    c = celular.Celular(s, pedidos.append, 0, 0, tela, Path(tempfile.mkdtemp()))
    try:
        assert len(c.servidores) == 2 and not c.aviso
        p, ps = (x.server_address[1] for x in c.servidores)
        with urllib.request.urlopen(f"http://127.0.0.1:{p}/") as r:
            assert b"VBT-Motion" in r.read() and r.headers["X-Frame-Options"] == "DENY"
        assert re.fullmatch(r"https://[\d.]+:\d+/(\?o=[\d.,]+)?#[\w-]+\.[\w-]{43}", c.url()), c.url()
        # endereço fixo: o leitor do OpenCV erra 1 em cada 40 QR que o celular lê, e a chave muda a cada vez
        fixo = "https://192.168.0.10:8766/#Zk3vQ9sLx2_Tn8Rb." + "aB3-dE6_gH9" * 3 + "kLmNoPqRsT"
        assert cv2.QRCodeDetector().detectAndDecode(cv2.copyMakeBorder(cv2.resize(cv2.QRCodeEncoder.create().encode(fixo), None, fx=6, fy=6, interpolation=cv2.INTER_NEAREST), 30, 30, 30, 30, cv2.BORDER_CONSTANT, value=255))[0] == fixo
        for x in celular.ARQUIVOS:
            with urllib.request.urlopen(f"http://127.0.0.1:{p}{x}") as r:
                assert len(r.read()) > 5000
        assert " 403 " in PaginaFalsa(p, "https://site-ruim.com").linha
        a = PaginaFalsa(p)
        assert a.cab["Sec-WebSocket-Accept"] == "s3pPLMBiTxaQ9kYGzzhZRbK+xOo="  # exemplo da RFC 6455
        assert a.entra("errada") == {"erro": "chave"} and a.le() is None
        ctx = ssl.create_default_context(cafile=None)
        ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE  # certificado nosso, só neste teste local
        a = PaginaFalsa(ps, f"https://127.0.0.1:{ps}", ctx)
        assert base64.urlsafe_b64encode(hashlib.sha256(a.s.getpeercert(True)).digest()).decode().rstrip("=") == c.url().split(".")[-1]  # o aplicativo só fala com este certificado
        assert a.entra(c.chave)["ok"]
        R = n.rot("y", .7) @ n.rot("x", .3)
        a.gira(R)
        espera(lambda: s.lista())
        assert np.allclose(s.lista()[0].R, R, atol=1e-5) and not vezes  # sem headset ninguém captura a tela
        h = PaginaFalsa(p)
        assert h.entra(c.chave, "headset", "f" * 16)["fov"] == celular.FOV
        h.gira(n.rot("y", 1.) @ n.rot("x", .2))
        espera(lambda: c.cabeca() is not None)
        assert np.allclose(c.cabeca(), n.rot("x", .2), atol=1e-5)
        h.gira(n.rot("y", 1.5) @ n.rot("x", .2))
        espera(lambda: abs(n.euler(c.cabeca() if c.cabeca() is not None else np.eye(3))[0] - .5) < 1e-4)
        q1 = [h.le(), h.le()]
        assert all(b[0] == 1 and cv2.imdecode(np.frombuffer(b[17:], np.uint8), 1).shape == (108, 192, 3) for b in q1)
        antes = len(vezes)
        for _ in range(10):
            h.gira(np.eye(3))
            time.sleep(.03)
        assert len(vezes) == antes  # dois quadros sem confirmação: não empilha
        h.manda({"ack": 1})
        assert h.le()[0] == 1
        h.manda({"recentrar": 1})
        h.manda({"j": [.5, -2], "b": {"gatilho": 1, "nada": 1}})
        espera(lambda: c.mandos())
        assert c.mandos()[0]["eixo"] == (.5, -1.) and c.mandos()[1]["gatilho"] == 1 and np.allclose(c.cabeca(), np.eye(3), atol=1e-5)
        h.manda({"j": [.5, 0], "b": {"virar": 1}})
        espera(lambda: c.mandos() and c.mandos()[1]["eixo"] == (.5, 0.))
        time.sleep(.35)
        assert c.mandos() is None  # silêncio: solta tudo
        h.manda({"j": ["x", None]})
        while h.le() is not None:
            pass
        espera(lambda: len(c.ligacoes) == 1)
        try:
            a.manda(b"x" * 70000)
        except OSError:  # o servidor pode cortar antes de receber tudo
            pass
        espera(lambda: not c.ligacoes)
        feito = []
        r = lambda cmd, **k: (feito.append(cmd), type("R", (), dict(returncode=len(feito) > 5, stdout="Error: unable to resolve Intent" if len(feito) == 4 else "", stderr=""))())[1]
        assert c.cabo(r) == "" and feito[0][1] == "reverse" and any(c.chave in x for x in feito[1]) and feito[1][-1] == celular.APP and len(feito) == 2
        assert c.cabo(r) == "" and len(feito) == 5 and celular.APP not in feito[4]  # sem o aplicativo, abre no navegador
        assert "depuração USB" in c.cabo(r)
    finally:
        c.fecha()
        s.fecha()


def t_rede():
    """Com VPN, máquina virtual ou dois cabos, o QR leva o endereço que o celular alcança. E o aplicativo acha o PC que mudou de endereço."""
    casa, wifi, vpn = ("enp3s0", False, True, ["192.168.0.10"]), ("wlp2s0 Wi-Fi", False, True, ["192.168.0.11"]), ("proton0", True, False, ["10.2.0.2"])
    docker, sem_ip = ("docker0", False, True, ["172.17.0.1"]), ("eth1", False, True, ["169.254.3.4"])
    assert rede.separa([casa], "192.168.0.10") == (["192.168.0.10"], False)
    assert rede.separa([docker, vpn, casa], "10.2.0.2") == (["192.168.0.10"], True)
    assert rede.separa([sem_ip, casa, wifi], "192.168.0.11") == (["192.168.0.11", "192.168.0.10", "169.254.3.4"], False)
    assert rede.separa([("Ethernet 3 vEthernet (WSL)", False, True, ["172.20.0.1"]), ("tun0", False, False, ["10.8.0.2"]), ("lo", False, False, ["127.0.0.1"])], "") == ([], True)
    net = Path(tempfile.mkdtemp())
    for nome, driver in (("usb0", "rndis_host"), ("enp3s0", "r8169")):  # o celular no cabo, e a placa do PC
        (net / nome / "device").mkdir(parents=True)
        (net / "drivers" / driver).mkdir(parents=True)
        if os.name != "nt":
            (net / nome / "device/driver").symlink_to(net / "drivers" / driver)
    if os.name != "nt":
        assert rede.no_cabo(("usb0", "usb0"), pasta=net) and not rede.no_cabo(("enp3s0", "enp3s0"), pasta=net) and not rede.no_cabo(("lo", "lo"), pasta=net)
    else:  # os nomes do Windows e os do Qt são os mesmos
        from PySide6.QtNetwork import QNetworkInterface
        desc = rede._descricoes()
        assert any(desc.get(p.humanReadableName()) for p in QNetworkInterface.allInterfaces()), desc
    win = {"Ethernet": "Realtek PCIe GbE Family Controller", "Ethernet 3": "Remote NDIS based Internet Sharing Device", "Ethernet 4": "UsbNcm Host Device"}
    assert [rede.no_cabo(("", k), win) for k in (*win, "outra")] == [False, True, True, False]
    conf = Path(tempfile.mkdtemp()) / "ufw.conf"
    assert rede.muro(8766, conf) == ""
    conf.write_text("# ufw\nENABLED=yes\n", "utf8")
    assert rede.muro(8766, conf) == "sudo ufw allow 8766"
    conf.write_text("ENABLED=no\n", "utf8")
    assert rede.muro(8766, conf) == ""
    viva, sock, eu = [True], socket.socket(socket.AF_INET, socket.SOCK_DGRAM), socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", 0))
    eu.settimeout(.4)
    th = threading.Thread(target=rede.responde, args=("minha-digital", 8766, lambda: viva[0], sock), daemon=True)
    onde = sock.getsockname()
    th.start()
    eu.sendto(b"VBT outra-digital", onde)
    try:
        assert not eu.recv(99)
    except TimeoutError:
        pass
    eu.sendto(b"VBT minha-digital", onde)
    assert eu.recv(99) == b"VBT 8766"
    viva[0] = False
    th.join(2)
    eu.close()
    assert not th.is_alive()


def t_internet():
    """O caminho pela internet: confere o que baixou, diz o que está fazendo, volta sozinho quando cai e some quando a pessoa desliga."""
    import io
    pasta, bom, pediu = Path(tempfile.mkdtemp()), b"programa" * 99, []
    guarda, antes = dict(rede.TUNEL), celular.Tunel
    rede.TUNEL[sys.platform, platform.machine()] = "ponte", hashlib.sha256(bom).hexdigest()

    def abre(req, timeout):
        url = req if isinstance(req, str) else req.full_url
        pediu.append(url)
        r = io.BytesIO(b'{"Answer": [1]}' if "dns-query" in url else dado[0])
        r.headers = {"Content-Length": str(len(dado[0]))}
        return r

    def roda(cmd, **k):
        assert cmd[-1].startswith("http://127.0.0.1:") and "--config" in cmd
        cod = "import sys, time; print('INF |  https://tres-palavras-aqui.trycloudflare.com  |', file=sys.stderr, flush=True); print('INF Registered tunnel connection', file=sys.stderr, flush=True); time.sleep(60)"
        return subprocess.Popen([sys.executable, "-c", cod], **k)
    try:
        dado = [b"trocado no caminho"]
        t = rede.Tunel(1, pasta, abre, roda)
        t.th.join(5)
        assert "defeito" in t.estado() and not t.url and not list(pasta.glob("*ponte"))
        dado = [bom]
        ts, nasceu, quedas = [], [], [1]

        def roda_tarde(cmd, **k):  # desligaram no instante em que ele abria: não pode sobrar ponte aberta
            espera(lambda: ts)
            ts[0].viva = False
            nasceu.append(roda(cmd, **k))
            return nasceu[0]

        def abre_mal(req, timeout):  # sem internet na primeira vez
            if quedas:
                quedas.pop()
                raise OSError
            return abre(req, timeout)
        ts.append(rede.Tunel(1, pasta, abre, roda_tarde))
        espera(lambda: nasceu and nasceu[0].poll() is not None)
        for x in pasta.glob("*ponte"):
            x.unlink()
        t = rede.Tunel(1, pasta, abre_mal, roda)
        espera(lambda: "Sem internet" in t.estado())
        espera(lambda: list(pasta.glob("*ponte")), 10)
        assert not t.erro
        t.fecha()
        del pediu[1:]
        for x in pasta.glob("*ponte"):
            x.unlink()
        c = celular.Celular(None, lambda x: None, 0, 0, lambda: None, pasta)
        celular.Tunel = lambda porta: rede.Tunel(porta, pasta, abre, roda)
        c.internet()
        espera(lambda: c.url_internet())
        assert re.fullmatch(r"https://[a-z-]+\.trycloudflare\.com/#[\w-]{22}", c.url_internet())
        c.tunel.proc.kill()
        espera(lambda: not c.url_internet())
        espera(lambda: c.url_internet())
        assert sum("github" in u for u in pediu) == 2  # o bom foi baixado uma vez só
        a = PaginaFalsa(c.servidores[0].server_address[1], mais="Cf-Ray: 1\r\n")
        c.camera = 1920, 1080, 60
        oi = a.entra(c.chave, "camera", app=1)
        assert oi["camera"] == [1280, 720, 30] and oi["longe"] == 1 and "par" not in oi
        c.internet(False)
        assert c.tunel  # alguém está filmando por ele
        a.s.shutdown(socket.SHUT_RDWR)
        espera(lambda: not c.ligacoes)
        proc = c.tunel.proc
        c.internet(False)
        espera(lambda: proc.poll() is not None)
        assert not c.tunel and not c.url_internet()
        c.fecha()
    finally:
        rede.TUNEL.clear()
        rede.TUNEL.update(guarda)
        celular.Tunel = antes


def t_celular_camera():
    """O aplicativo manda H.264: a imagem chega inteira, na cor e no lado certos, some quando ele cai e volta sozinha. E quem leu o QR uma vez entra de novo sem ele."""
    from fractions import Fraction

    import av
    pasta = Path(tempfile.mkdtemp())
    guarda, mocap.CEL = mocap.CEL, celular.Celular(None, lambda x: None, 0, 0, lambda: None, pasta)
    c, m = mocap.CEL, None

    def codifica():
        e = av.CodecContext.create("h264", "w")
        e.width, e.height, e.pix_fmt, e.framerate, e.time_base, e.gop_size, e.max_b_frames = 640, 360, "yuv420p", 30, Fraction(1, 30), 10, 0
        e.options = {"preset": "ultrafast", "tune": "zerolatency"}
        return e

    def quadro(k):
        q = np.zeros((360, 640, 3), np.uint8)
        q[:, :320] = 40, 60, 220  # metade vermelha à esquerda
        q[:40, 320:] = k % 200
        return q

    def filma(x, e, ks):
        for k in ks:
            for p in e.encode(av.VideoFrame.from_ndarray(quadro(k), format="bgr24")):
                x.manda(b"\2" + bytes(p))
            time.sleep(1 / 60)
    try:
        c.camera = 640, 360, 30
        a = PaginaFalsa(c.servidores[0].server_address[1])
        oi = a.entra(c.chave, "camera", app=1)
        assert oi["ok"] and oi["camera"] == [640, 360, 30] and len(oi["par"]) > 20 and oi["par"] not in (pasta / "celulares.json").read_text()
        assert not c.cameras()
        a.manda(b"\2lixo")
        cam = mocap.Camera("celular/abcdef0123456789", {**CFG})
        e = codifica()
        filma(a, e, range(12))
        espera(lambda: cam.quadro is not None)
        assert cam.quadro.shape == (360, 640, 3) and np.abs(cam.quadro[200, 100].astype(int) - (40, 60, 220)).max() < 25 and cam.quadro[200, 500].max() < 25
        for x in (99, "x", None, .4):  # só vale abertura que existe
            a.manda({"foco": x})
        espera(lambda: c.focos.get("abcdef0123456789") == .4)
        a.manda({"giro": 0, "espelho": 1})
        filma(a, e, range(6))
        espera(lambda: cam.quadro[200, 500, 2] > 180)
        a.manda({"giro": 90})
        filma(a, e, range(6))
        espera(lambda: cam.quadro.shape == (640, 360, 3))
        assert cam.quadro[100, 200, 2] > 180 > 60 > cam.quadro[500, 200, 2]  # um quarto de volta no sentido do relógio: a esquerda vai para cima
        mocap.Celular, antes = lambda **_: c, mocap.Celular
        m = mocap.Procura({**CFG, "celular": True, "largura": 640, "altura_img": 360, "fps": 30}, total=0)
        th = threading.Thread(target=filma, args=(a, e, range(240)), daemon=True)
        th.start()
        espera(lambda: m.achadas)
        assert m.achadas[0]["id"] == "celular/abcdef0123456789" and m.fim and m.achadas[0]["fps"] > 10
        th.join()
        a.s.close()
        espera(lambda: not c.cameras())
        b = PaginaFalsa(c.servidores[0].server_address[1])
        assert b.entra("", "camera", par="errado", app=1) == {"erro": "chave"}
        b = PaginaFalsa(c.servidores[0].server_address[1])
        assert "par" not in b.entra("", "camera", par=oi["par"], app=1)
        filma(b, codifica(), range(8))
        espera(lambda: cam.t > time.perf_counter() - .3 and cam.quadro.shape == (360, 640, 3))
        assert celular.Celular(None, lambda x: None, 0, 0, lambda: None, pasta).pares == c.pares
        c.filmem((640, 360, 30))
        assert c.cameras()  # o mesmo pedido não derruba ninguém
        c.filmem((1280, 720, 30))
        espera(lambda: not c.cameras())
        b = PaginaFalsa(c.servidores[0].server_address[1])
        assert b.entra("", "camera", par=oi["par"], app=1)["camera"] == [1280, 720, 30]  # ligou de novo, já na qualidade nova
        c.esquece()
        b = PaginaFalsa(c.servidores[0].server_address[1])
        assert b.entra("", par=oi["par"], app=1) == {"erro": "chave"}
        cam.fecha()
    finally:
        if m:
            mocap.Celular = antes
            m.fecha()
        if mocap.CEL:
            mocap.CEL.fecha()
        mocap.CEL = guarda


class RastreadorFalso:
    """Uma pessoa parada na frente da câmera, sem câmera e sem IA."""
    P = None

    def __init__(self, nome, cfg, cal):
        self.cam = type("C", (), dict(nome=nome, conectada=True, falhas=0))()
        self.tam, self.erro, self.vista, self.formas, self.K, self.dist, self.fps = (1920, 1080), None, None, None, K, np.zeros(5), 30.
        self.vigia, self.luz = mocap.Vigia(), mocap.Luz()
        self.antigo, self.ini = [], time.perf_counter()

    def historico(self, k=None):
        P = n.boneco(parado=True) if self.P is None else self.P
        return [*self.antigo, (time.perf_counter(), ve(P, camera(0)))]

    def quadro(self):
        return None

    def fecha(self):
        pass


def escuta():
    r = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    r.bind(("127.0.0.1", 0))
    r.settimeout(3)
    return r, r.getsockname()[1]


def t_procura_quest():
    """Acha o VRChat de outro aparelho pelo anúncio na rede e ignora o que roda neste PC."""
    r, guarda = socket.socket(socket.AF_INET, socket.SOCK_DGRAM), saida.meus_ips
    try:
        r.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        r.bind(("", 5353))
        r.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, socket.inet_aton("224.0.0.251") + bytes(4))
        eu = guarda()
    except OSError:
        r.close()
        return "pulado: esta rede não deixa testar"  # o autoteste da instalação não pode falhar por causa do roteador

    def responde():
        try:
            while True:
                b, a = r.recvfrom(2000)
                if b"_oscjson" in b and b[2:4] == bytes(2):
                    r.sendto(bytes(2) + b"\x84\0" + b[4:] + b"\x13VRChat-Client-AB12CD", a)
        except OSError:
            pass
    threading.Thread(target=responde, daemon=True).start()
    try:
        assert saida.procura_quest(.8) not in eu
        saida.meus_ips = lambda: set()
        ip = saida.procura_quest()
        return "" if ip in eu else "pulado: esta rede não devolve a pergunta"
    finally:
        saida.meus_ips = guarda
        r.close()


def t_motor_quest():
    """O caminho inteiro sem SteamVR: câmera -> corpo -> trackers OSC, gesto e parte custom chegando na porta do VRChat, e VMC."""
    guarda = mocap.Rastreador, mocap.CAL, saida.VRCHAT, saida.SaidaQuest.__init__.__defaults__
    (r, porta), (v, porta_v) = escuta(), escuta()
    mocap.Rastreador, mocap.CAL = RastreadorFalso, Path(tempfile.mkdtemp()) / "cal.json"
    saida.VRCHAT, saida.SaidaQuest.__init__.__defaults__ = porta, (porta,)
    m = None
    try:
        m = mocap.Motor({**CFG, "cameras": [0], "contagem_s": 1, "destino": "quest", "quest_ip": "127.0.0.1", "rosto": True, "vmc": True, "vmc_para": f"127.0.0.1:{porta_v}",
                         "sensores": {"x": "custom:Cauda", "y": "coxa_d"}, "trackers": ["quadril", "pes"]})
        espera(lambda: m.situacao()[0] == "calibrar")
        assert m.rosto is None  # o headset tampa o rosto
        m.pede("calibrar")
        espera(lambda: m.situacao()[0] == "ativo")
        R, vistos, fim = n.rot("x", .4), {}, time.perf_counter() + 2.5
        while time.perf_counter() < fim:
            m.sensores.celular("x", "x", R, time.perf_counter())
            m.sensores.celular("y", "y", np.eye(3), time.perf_counter())
            vistos |= dict(abre_pacote(r.recv(3000)))
        assert {"/tracking/trackers/1/position", "/tracking/trackers/3/rotation", "/tracking/trackers/head/position", "/tracking/trackers/head/rotation",
                "/avatar/parameters/MocapGestoE", "/avatar/parameters/MocapGestoD", "/avatar/parameters/Cauda_X", "/avatar/parameters/Cauda_Toque"} <= set(vistos), sorted(vistos)
        assert abs(vistos["/tracking/trackers/head/rotation"][1]) < 1 and "/VMC/Ext/Bone/Pos" in dict(abre_pacote(v.recv(5000)))
        y = vistos["/tracking/trackers/1/position"][1]
        assert abs(y - n.boneco(parado=True)[list(n.QUADRIL)].mean(0)[1]) < .05
    finally:
        if m:
            m.fecha()
            assert m.erro is None, m.erro
        mocap.Rastreador, mocap.CAL, saida.VRCHAT, saida.SaidaQuest.__init__.__defaults__ = guarda
        r.close()
        v.close()


def t_motor_vrbox():
    """Celular na cabeça: a rotação dele vai direto para o VRto3D, a posição vem da câmera e o joystick aperta os botões."""
    guarda = mocap.Rastreador, mocap.CAL, mocap.config_vrto3d, mocap.Celular
    (r, porta), pasta = escuta(), Path(tempfile.mkdtemp())
    mocap.Rastreador, mocap.CAL, mocap.config_vrto3d = RastreadorFalso, pasta / "cal.json", lambda: dict(open_track_port=porta)
    mocap.Celular = lambda **_: guarda[3](None, lambda x: None, 0, 0, lambda: None, pasta)
    m = None
    try:
        m = mocap.Motor({**CFG, "cameras": [0], "contagem_s": 1, "headset": True, "rosto": True})
        espera(lambda: m.situacao()[0] == "calibrar")
        h = PaginaFalsa(m.cel.servidores[0].server_address[1])
        h.entra(m.cel.chave, "headset")

        def segue(R, s=.3):
            fim = time.perf_counter() + s
            while time.perf_counter() < fim:
                h.gira(R)
                time.sleep(.02)
            while True:  # só o mais novo interessa
                b = r.recv(100)
                r.setblocking(False)
                try:
                    while True:
                        b = r.recv(100)
                except BlockingIOError:
                    r.settimeout(3)
                    return struct.unpack("<6d", b)
        segue(n.rot("y", 2.))
        assert abs(segue(n.rot("y", 2.) @ n.rot("x", .3))[4] - np.degrees(.3)) < .1  # antes de calibrar já dá para olhar em volta
        m.pede("calibrar")
        for _ in range(12):
            segue(n.rot("y", 2.))
        assert m.corpo.pronto and m.d
        h.manda({"j": [0, 1], "b": {"gatilho": 1}})
        x = segue(n.rot("y", 2.5))
        assert abs(x[3] + np.degrees(.5)) < 2.5, x  # 0,5 rad depois de recentrar, sem o "giro da visão" do monitor
        assert abs(x[1] + 100 * (n.boneco(parado=True)[n.OLHO_E, 1] - 1)) < 6, x
        assert m.cel.mandos()[1]["gatilho"] == 1
    finally:
        if m:
            m.fecha()
            assert m.erro is None, m.erro
        mocap.servidor_celular({**CFG, "celular": False, "headset": False})
        assert mocap.CEL is None
        mocap.Rastreador, mocap.CAL, mocap.config_vrto3d, mocap.Celular = guarda
        r.close()


def t_sessao_pessoa():
    """A sessão sem tabuleiro grava uma calibração que o motor aceita, e explica quando a pessoa andou pouco."""
    cams = camera(0), camera(60)
    hs, agora = anda(cams, .05), time.perf_counter
    ini = agora() - 21

    class Falso(RastreadorFalso):
        passo = None

        def __init__(self, nome, cfg, cal):
            super().__init__(nome, cfg, cal)
            i = int(nome)
            self.antigo = [(t + ini, x) for t, x in (hs if self.passo is None else self.passo)[i]]

        def historico(self, k=None):
            return [*self.antigo, (agora(), self.antigo[-1][1])]
    guarda = mocap.Rastreador, mocap.CAL, mocap.CalibraPessoa.META
    mocap.Rastreador, mocap.CAL, mocap.CalibraPessoa.META = Falso, Path(tempfile.mkdtemp()) / "cal.json", .3
    P = n.boneco(parado=True)
    cfg = {**CFG, "cameras": [0, 1], "altura": (np.linalg.norm(P[[7, 8]].mean(0) - P[[27, 28]].mean(0)) + .08) / .93}
    try:
        s = mocap.CalibraPessoa(cfg)
        espera(lambda: s.pronto or s.erro or s.nota, 40)
        assert s.pronto, (s.erro, s.nota)
        s.fecha()
        cal = mocap.le(mocap.CAL, {})[0]
        ext, aviso = mocap.ext_de(cal, cfg, s.rs)
        assert ext and not aviso and abs(ext["angulo"] - 60) < 4 and abs(cal["atraso"] - .05) < .03
        assert abs(cal["cameras"]["0"]["K"][0][0] / 1370 - 1) < .06
        Falso.passo = anda(cams, passo=.03)
        s = mocap.CalibraPessoa(cfg)
        espera(lambda: s.nota or s.erro or s.pronto, 40)
        assert "Pouco" in s.nota and s.situacao()[1] == "Ande mais um pouco"
        s.fecha()
    finally:
        mocap.Rastreador, mocap.CAL, mocap.CalibraPessoa.META = guarda


def t_idioma():
    """Todo texto de tela tem inglês, com os mesmos campos, e nada sobra no dicionário."""
    import ast
    import re
    import string

    import dialogos
    import janela
    campos = lambda x: {c[1] for c in string.Formatter().parse(x) if c[1]}
    usados, soltos = set(), set()
    for arq in mocap.AQUI.glob("*.py"):
        if arq.name in ("teste.py", "idioma.py"):
            continue
        for x in ast.walk(ast.parse(arq.read_text("utf8"))):
            if isinstance(x, ast.Call) and getattr(x.func, "id", "") == "T":
                usados |= {a.value for a in x.args if isinstance(a, ast.Constant)}
            elif isinstance(x, ast.Constant) and isinstance(x.value, str):
                soltos.add(x.value)
    usados |= {x for linha in dialogos.LINHAS.values() for x in linha if re.search("[a-z]{2}", x)} | {*dialogos.EIXOS.values(), *dialogos.MAOS.values(), *dialogos.PAPEL.values(), *dialogos.CAMINHOS.values(), "Nenhuma", "Espaço"}
    usados |= {x for p in perfis.PRONTOS.values() for x in (p["nome"], p["nota"], *p["faz"].values()) if x and x not in ("VRChat", "Resonite", "ChilloutVR")}
    usados |= {x[0] for t in (janela.ONDE, gestos.ACOES.values(), sensores.PARTES.values()) for x in t} | {*gestos.NOMES.values(), *dialogos.PAIS.values(), *mocap.FALTA.values(), *mocap.VIRAR.values(), *mocap.ANDAR.values()}
    html, js = (mocap.AQUI / "celular.html").read_text("utf8").split("<main>")[1].split("<script>")
    cel = {x for x in re.findall(r">([^<>]+)<", html) if x.strip()} | set(re.findall(r'\bT\("(.+?)"\)', js))
    cel |= set(re.findall(r'\["(?:gatilho|punho|menu|pulo|virar)", "(.+?)"\]', js))
    assert "en" in idioma.LINGUAS and len(usados) > 200 and len(cel) > 30
    assert len(idioma.LINGUAS) == len(list((mocap.AQUI / "idiomas").glob("*.json"))), "um arquivo de idioma está com defeito"
    for k, d in idioma.LINGUAS.items():
        for pt, tr in {**d["programa"], **d["celular"]}.items():
            assert tr.strip() and campos(pt) == campos(tr), (k, pt, tr)
        if k == "en":  # os outros podem estar pela metade: o que falta sai em inglês
            en = d["programa"]
            assert not usados - set(en), usados - set(en)
            assert not set(en) - usados - soltos, set(en) - usados - soltos
            assert cel == set(d["celular"]), cel ^ set(d["celular"])
    assert b'LINGUAS = {"en"' in celular.pagina()
    try:
        idioma.escolhe("en")
        assert idioma.T("Altura medida: {medida} m. Informada: {altura} m. Confira o tamanho do quadrado do tabuleiro.", medida=idioma.dec(1.5, 2), altura="2").startswith("Measured height: 1.50 m")
        assert idioma.T("SteamVR") == "SteamVR"
        idioma.escolhe("pt")
        assert idioma.T("Pausar") == "Pausar" and idioma.dec(1.5) == "1,5"
    finally:
        idioma.escolhe("pt")


def t_telas_em_ingles():
    """Abre todas as telas em inglês e procura português esquecido."""
    import os
    import re
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QAbstractButton, QApplication, QComboBox, QLabel, QWidget

    import dialogos
    import janela

    class Falsa:
        achadas, fim = [], True
        fecha = lambda s: None
        situacao = lambda s: ("espera", "", "")
        __init__ = lambda s, *a: None
    app, guarda = QApplication.instance() or QApplication([]), (mocap.CFG, mocap.Procura, mocap.verifica)
    mocap.CFG, mocap.Procura, mocap.verifica = Path(tempfile.mkdtemp()) / "c.json", Falsa, lambda *a: {}
    mocap.CFG.write_text(json.dumps(dict(idioma="en")))
    try:
        j = janela.Janela()
        j.nova = dict(versao="9.9", pagina="", tamanho=1, url="x", soma="")
        for tela in (dialogos.Atualizar, dialogos.Dispositivos, dialogos.Gestos, dialogos.Acessibilidade, dialogos.DuasCameras, dialogos.Virar, dialogos.LigarCelular):
            j.abre(tela)
        j.configurar()
        j.controles()
        app.processEvents()
        achados = []
        for x in j.findChildren(QWidget):
            achados += [x.toolTip(), x.accessibleName(), x.windowTitle()]
            achados += [x.text()] if isinstance(x, (QLabel, QAbstractButton)) else [x.itemText(i) for i in range(x.count())] if isinstance(x, QComboBox) else []
        achados += [a.text() for m in j.menuBar().actions() for a in (m, *m.menu().actions())]
        pt = {x for x in achados if x and idioma.LINGUAS["en"]["programa"].get(x, x) != x or re.search("[ãõçáéíóúâêô]", x)} - {"Português"}
        assert len(set(achados)) > 150 and not pt, pt
        c = j.findChild(janela.Configuracoes)
        assert c.novos()["idioma"] == "en"
        c.idioma.setCurrentIndex(0)
        c.accept()
        assert j.de_novo and mocap.le(mocap.CFG, {})[0]["idioma"] == "pt"
    finally:
        mocap.CFG, mocap.Procura, mocap.verifica = guarda
        idioma.escolhe("pt")


def t_janela_cuida():
    """O relatório não leva o nome de quem usa, o erro repetido entra uma vez, o padrão não apaga o que deu trabalho e nada abre em dobro."""
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QMessageBox, QScrollArea

    import dialogos
    import janela

    assert janela.sem_nome(r"C:\Users\Ana\x e C:\\Users\\Ana\\y e c:/users/ana/z", r"C:\Users\Ana") == r"~\x e ~\\y e ~/z"
    assert janela.sem_nome("/a/b", "/") == "/a/b"

    class Falsa:
        achadas, fim = [], True
        fecha = lambda s: None
        situacao = lambda s: ("espera", "", "")
        __init__ = lambda s, *a: None
    app, guarda = QApplication.instance() or QApplication([]), (mocap.CFG, mocap.DADOS, mocap.Procura, mocap.verifica, QMessageBox.exec, QMessageBox.clickedButton)
    pasta = Path(tempfile.mkdtemp())
    mocap.CFG, mocap.DADOS, mocap.Procura, mocap.verifica = pasta / "c.json", pasta, Falsa, lambda *a: {}
    mocap.CFG.write_text(json.dumps(dict(idioma="pt", altura=1.5, tremor=50, espelhos=["x"])))
    try:
        for x in ("erro a", "erro a", "erro b"):
            janela.registra(x)
        log = (pasta / "mocap.log").read_text("utf8").splitlines()
        assert len(log) == 2 and log[0].endswith(" erro a") and log[0][:2] == "20", log
        janela.veste(app)
        j = janela.Janela()
        j.configurar()
        j.configurar()
        assert len(j.findChildren(janela.Configuracoes)) == 1
        QMessageBox.exec, QMessageBox.clickedButton = lambda s: 0, lambda s: s.buttons()[0]
        j.padrao()
        assert j.cfg["tremor"] == mocap.PADRAO["tremor"] and j.cfg["altura"] == 1.5 and j.cfg["espelhos"] == ["x"] and j.cfg["idioma"] == "pt"
        j.cfg.update(quest_ip="192.168.0.77", sensores={"aa:bb": "peito"})
        j.relatorio()
        txt = app.clipboard().text()
        assert "VBT-Motion" in txt and "192.168.0.77" not in txt and "aa:bb" not in txt
        j.cfg.update(quest_ip="", sensores={})
        # abrir a tela do celular e desistir não deixa o servidor ligado
        assert not j.cfg["celular"]
        j.abre(dialogos.LigarCelular)
        tela = j.findChild(dialogos.LigarCelular)
        assert j.cfg["celular"]
        # no cabo, primeiro o passo do tethering; quando a rede dele aparece, o QR com esse endereço
        antes = celular.cabos, rede.cabos
        try:
            for ips in ([], ["192.168.42.7"]):
                celular.cabos = rede.cabos = lambda: ips
                tela.por.botoes["cabo"].click()
                tela.atualiza()
                assert tela.qr.isHidden() == (not ips) and ("192.168.42.7" in (tela.url or "")) == bool(ips) and ("Tethering" in tela.como.text()) == (not ips)
        finally:
            celular.cabos, rede.cabos = antes
        tela.close()
        assert not j.cfg["celular"]
        for q in (dialogos.Gestos, dialogos.Acessibilidade, dialogos.Controles, dialogos.Virar):  # notebook de 1366 com a letra maior: 910 pontos de largura, e nada rola para o lado
            j.abre(q)
            app.processEvents()
            for r in j.findChild(q).findChildren(QScrollArea):
                assert r.widget().minimumSizeHint().width() <= 880, (q, r.widget().minimumSizeHint().width())
        # a versão nova: o aviso não atrapalha, a tela conta o que faz e, no fim, o programa fecha para abrir o novo
        nova = dict(versao="9.9", pagina="", tamanho=10 ** 8, url="x", soma="")
        assert j.b_nova.isHidden()
        j.resposta = nova, False
        j.atualiza()
        assert not j.b_nova.isHidden() and "9.9" in j.b_nova.text() and not j.findChild(dialogos.Atualizar)
        j.abre(dialogos.Atualizar)
        w = j.findChild(dialogos.Atualizar)
        assert mocap.VERSAO in w.diz.text() and not w.b_vai.isHidden()
        w.obra = SimpleNamespace(fase="baixa", feito=.5, erro="", viva=True)
        w.atualiza()
        assert "50 de 100 MB" in w.diz.text() and w.b_vai.isHidden()
        w.obra.fase = "instala"
        w.atualiza()
        assert not w.close()  # no meio da instalação não dá para largar
        w.obra.fase, w.obra.erro = "erro", "Tente de novo."
        w.atualiza()
        assert w.diz.text() == "Tente de novo." and not w.b_vai.isHidden()
        w.obra.fase, w.obra.erro = "pronto", ""
        j.fechando = j.de_novo = False  # voltar tudo ao padrão, lá em cima, também reabre
        w.atualiza()
        assert j.fechando and j.de_novo != mocap.WINDOWS and mocap.le(mocap.CFG, {})[0]["janela"]
    finally:
        mocap.servidor_celular({**CFG, "celular": False, "headset": False})
        mocap.CFG, mocap.DADOS, mocap.Procura, mocap.verifica, QMessageBox.exec, QMessageBox.clickedButton = guarda


def t_vigia():
    """Avisa quando a câmera sai do lugar ou a luz atrapalha; pessoa andando e ruído não contam."""
    fundo = cv2.GaussianBlur(rng.integers(0, 255, (800, 1400), np.uint8), (0, 0), 9)
    fundo = cv2.cvtColor(cv2.normalize(fundo, None, 40, 200, cv2.NORM_MINMAX), cv2.COLOR_GRAY2BGR)

    def cena(x, dx=0, dy=0, ganho=1., corpo=110):
        q = np.clip(fundo[40 + dy:760 + dy, 60 + dx:1340 + dx] * ganho + rng.normal(0, 4, (720, 1280, 3)), 0, 255).astype(np.uint8)
        q[120:700, x:x + 220] = corpo
        uv = np.zeros((n.N, 2))
        uv[:33] = [((x + 110) / 1280, .5)]
        uv[[n.NARIZ, 27, 28]] = [((x + 110) / 1280, .2), (x / 1280, .95), ((x + 220) / 1280, .95)]
        uv[[11, 12, 23, 24]] = [((x + 30) / 1280, .3), ((x + 190) / 1280, .3), ((x + 30) / 1280, .6), ((x + 190) / 1280, .6)]
        return q, uv, np.ones(n.N)
    v = mocap.Vigia()
    for i in range(12):
        v(*cena(300 + 50 * (i % 6), ganho=1 + .02 * i), float(i))
        assert not v.mexeu and v.luz is None, i
    for i in range(4):
        v(*cena(400 + 30 * i, dx=40, dy=12), 20. + i)
    assert v.mexeu
    v.zera()
    v(*cena(400, dx=40, dy=12), 30.)
    assert not v.mexeu
    v(*cena(400, ganho=.15, corpo=10), 31.)
    assert v.luz == "escuro"
    q, *resto = cena(400, corpo=25)
    q[:, :380] = q[:, 640:] = 215  # roupa preta na frente de parede clara
    v(q, *resto, 32.)
    assert v.luz is None
    q[:, :380] = q[:, 640:] = 255  # janela
    v(q, *resto, 33.)
    assert v.luz == "contra"


def t_luz():
    """Clareia só quando falta luz em quem joga, aos poucos, e para na hora em que a pessoa desliga."""
    px, conf = np.tile((640., 360.), (n.N, 1)), np.ones(n.N)
    px[:33] += np.random.default_rng(1).uniform(-60, 60, (33, 2))
    sala, noite = np.full((720, 1280, 3), 120, np.uint8), np.full((720, 1280, 3), 12, np.uint8)
    janela = np.full_like(sala, 255)
    janela[260:460, 540:740] = 15
    x = mocap.Luz()
    assert x(sala, px, conf, 1.) is sala and not x.age
    passos = [x(noite, px, conf, 1 + k / 30).mean() for k in range(1, 90)]
    assert max(np.diff(passos)) < 3 and passos[-1] > 30 and x.age, (max(np.diff(passos)), passos[-1])
    assert x(noite, px, conf, 4., False) is noite and not x.age
    assert mocap.Luz()(noite, None, None, 1.).mean() > 30  # escuro demais para achar alguém: vale a cena
    y = mocap.Luz()
    q = y(janela, px, conf, 1.)
    assert y.age and q[360, 640, 0] > 35 and q[0, 0, 0] == 255
    g = y.g
    y(janela, None, None, 1.5)  # a pessoa sumiu por um instante: a luz não pula
    assert y.g == g
    assert mocap.Luz()(noite, px - 9999, conf, 1.).shape == noite.shape  # todos os pontos fora da imagem


def t_camera_girada():
    pasta = Path(tempfile.mkdtemp())
    arq = str(pasta / "a.avi")
    w = cv2.VideoWriter(arq, cv2.VideoWriter_fourcc(*"MJPG"), 30, (320, 180))
    q = np.zeros((180, 320, 3), np.uint8)
    q[:60, :100] = 255  # canto de cima, à esquerda
    for _ in range(20):
        w.write(q)
    w.release()
    for giro, canto in ((90, (slice(0, 80), slice(-40, None))), (180, (slice(-40, None), slice(-80, None))), (270, (slice(-80, None), slice(0, 40)))):
        c = mocap.Camera(arq, {**CFG, "giros": {arq: giro}})
        try:
            x = c.espera()[0]
            assert x.shape[:2] == ((180, 320) if giro == 180 else (320, 180)) and x[canto].mean() > 230 and x.mean() < 60, giro
        finally:
            c.fecha()
    c = mocap.Camera(arq, {**CFG, "espelhos": [arq]})
    try:
        x = c.espera()[0]
        assert x.shape[:2] == (180, 320) and x[:40, -80:].mean() > 230 and x.mean() < 60
    finally:
        c.fecha()
    vista = {"girar": lambda x: cv2.rotate(x, cv2.ROTATE_90_CLOCKWISE), "espelhar": lambda x: cv2.flip(x, 1), "baixo": lambda x: cv2.rotate(x, cv2.ROTATE_180)}
    crua, lado = np.arange(6, dtype=np.uint8).reshape(2, 3), (0, False)
    ve = crua
    for faz in ("girar", "espelhar", "girar", "baixo", "girar", "espelhar", "girar", "girar"):  # cada botão mexe no que a pessoa está vendo, em qualquer ordem
        ve, lado = vista[faz](ve), celular.arruma(*lado, faz)
        assert (celular.vira(crua, *lado) == ve).all(), (faz, lado)
    cfg = {**CFG, "cameras": [0, 1], "espelhos": ["1"]}
    cal = dict(ext={}, ordem=["0", "1"], viradas=["", ""])
    assert "girada" in mocap.ext_de({**cal, "ext": 1}, cfg, [0, 0])[1]
    em_pe, deitada = mocap.intrinsecos({}, 0, (1080, 1920))[0], mocap.intrinsecos({}, 0, (1920, 1080))[0]
    assert em_pe[0, 0] == deitada[0, 0] and em_pe[0, 2] == 540
    # o celular disse a abertura da lente: vale no lugar do chute, e mais que a calibração feita com a outra lente dele
    f = lambda cal, foco: mocap.intrinsecos(cal, "celular/ab", (1920, 1080), foco)[0][0, 0]
    feita = dict(cameras={"celular/ab": dict(tamanho=[1920, 1080], K=[[1400, 0, 960], [0, 1400, 540], [0, 0, 1]], dist=[0] * 5)})
    assert f({}, .4) == 768 and f(feita, .72) == f(feita, None) == 1400 and f(feita, .4) == 768


def t_bvh():
    """O arquivo, lido de volta por conta própria, põe cada osso onde ele estava."""
    import bvh
    c, g = novo_corpo(), bvh.Gravacao()
    certo = []
    for i in range(45):
        t = i / 20
        c(n.boneco(t) @ CA[0].T + CA[1], np.ones(n.N), t)
        g(c, t)
        certo.append(saida.ossos_vmc(c))
    arq = Path(tempfile.mkdtemp()) / "m.bvh"
    g.salva(arq)
    alto, baixo = arq.read_text().split("MOTION\n")
    pilha, nome, pai, off = [], None, {}, {}
    for x in alto.split("\n"):
        p = x.split()
        if p and p[0] in ("ROOT", "JOINT", "End"):
            nome = p[1] + (pilha[-1] if p[0] == "End" else "")
            pai[nome] = pilha[-1] if pilha else None
        elif p and p[0] == "{":
            pilha.append(nome)
        elif p and p[0] == "}":
            pilha.pop()
        elif p and p[0] == "OFFSET":
            off[nome] = np.array(p[1:], float)
    ossos, linhas = [k for k in pai if not k.startswith("Site")], baixo.strip().split("\n")
    assert not pilha and len(ossos) == len(certo[0]) and linhas[0] == f"Frames: {len(linhas) - 2}" and len(linhas) - 2 == 67
    pior = 0.
    for k in (0, 30, 60):
        v = np.array(linhas[2 + k].split(), float)
        assert len(v) == 3 + 3 * len(ossos)
        P, R = {}, {}
        for j, o in enumerate(ossos):
            z, x, y = np.radians(v[3 + 3 * j:6 + 3 * j])
            local = n.rot("z", z) @ n.rot("x", x) @ n.rot("y", y)
            P[o], R[o] = (v[:3], local) if pai[o] is None else (P[pai[o]] + R[pai[o]] @ off[o], R[pai[o]] @ local)
        real = certo[round(k / 30 * 20)]
        pior = max(pior, *(np.linalg.norm(P[o] / 100 * (-1, 1, -1) - real[o][0]) for o in ("LeftHand", "RightHand", "LeftFoot", "RightFoot", "Head", "RightIndexDistal")))
    assert pior < .05, pior
    return f"pior erro {pior * 100:.1f} cm"


def t_movimento_brusco():
    """Espasmo: a mão do avatar não dispara nem solta o que segurava; sem a opção, nada muda."""
    def corre(**kw):
        c, sai, P = novo_corpo(**kw), [], n.boneco(parado=True)
        for i in range(60):
            Q = P.copy()
            if 30 <= i < 38:  # tranco de 40 cm por 0,3 s; o mais curto o filtro de sempre já descarta
                Q[[n.PULSO[1], *range(n.MAO[1], n.MAO[1] + 21)]] += (.3, .3, 0)
            sai.append(c(Q @ CA[0].T + CA[1], np.ones(n.N), i / 30)["maos"][1])
        p = np.array([m["pos"] for m in sai])
        return np.linalg.norm(p[30:] - p[29], axis=1).max()
    livre, preso = corre(), corre(brusco=.7)
    assert preso < .75 * livre and livre > .2 and abs(corre(brusco=10) - livre) < 1e-9, (livre, preso)
    c = novo_corpo(brusco=.7)
    c.g_ant[1], c.freio[1] = dict(gatilho=0), np.zeros(3)
    assert np.allclose(c._freia(1, np.array([1., 0, 0]), np.zeros(3), dict(gatilho=1), .1), (.07, 0, 0)) and c.g_ant[1] == dict(gatilho=1)
    alcance = {k: [m["pos"] for m in novo_corpo(alcance=2., alcance_lado=k)((n.boneco(.7)) @ CA[0].T + CA[1], np.ones(n.N), 0.)["maos"]] for k in ("", "e", "d")}
    assert np.allclose(alcance["e"][0], alcance[""][0]) and np.allclose(alcance["d"][1], alcance[""][1])
    assert np.linalg.norm(alcance["e"][1] - alcance[""][1]) > .02 and np.linalg.norm(alcance["d"][0] - alcance[""][0]) > .02


def t_perfis():
    """Os prontos são válidos, mexer guarda uma cópia, dá para criar, apagar e voltar, e a configuração antiga vem junto."""
    import entrada
    for k, p in perfis.PRONTOS.items():
        assert perfis.vale(p, gestos.NOMES, gestos.ACOES) and entrada.teclas(p), k
        assert len(set(filter(None, p["teclas"].values()))) == len([x for x in p["teclas"].values() if x]), k  # duas funções na mesma tecla
    assert not {"punho", "aberta", "apontar", "joinha", "paz", "arminha", "rock"} & set(perfis.PRONTOS["vrchat"]["acoes"])  # as poses das expressões do VRChat ficam livres
    assert entrada.do_teclado([0x20], entrada.teclas(perfis.PRONTOS["resonite"]))[1]["aperta"] == 1 and entrada.do_teclado([0x20], entrada.teclas(perfis.PRONTOS["vrchat"]))[1]["pulo"] == 1
    c = mocap.copy.deepcopy(mocap.PADRAO)
    original = json.dumps(perfis.PRONTOS)
    perfis.meu(c)["acoes"]["paz"] = "grip"
    perfis.meu(c)["faz"]["b_d"] = ""
    assert perfis.perfil(c)["acoes"]["paz"] == "grip" and json.dumps(perfis.PRONTOS) == original and mocap.PADRAO["perfis"] == {} and perfis.efeito(perfis.perfil(c), "b_d") == ""
    perfis.cria(c, "Meu jogo")
    assert perfis.nomes(c)[c["perfil"]] == "Meu jogo" and perfis.perfil(c)["acoes"]["paz"] == "grip" and not mocap.problemas(c)
    perfis.apaga(c)
    assert c["perfil"] == "vrchat" and "paz" in perfis.perfil(c)["acoes"]
    perfis.apaga(c)
    assert c["perfis"] == {} and "paz" not in perfis.perfil(c)["acoes"]
    guarda = mocap.CFG
    try:
        mocap.CFG = Path(tempfile.mkdtemp()) / "c.json"
        mocap.CFG.write_text(json.dumps(dict(idioma="pt", acoes=dict(hang_loose="radial", paz="pulo", rock="mudo", boca="clique"), gestos="completos", interruptores=dict(espaco="clique", f9="pausar"))))
        c, aviso = mocap.carrega_cfg()
        p = perfis.perfil(c)
        assert not aviso and p["gestos"] == "completos" and {k: p["acoes"][k] for k in ("paz", "rock", "boca")} == dict(paz="a_d", rock="a_e", boca="gatilho") and c["interruptores"] == dict(espaco="gatilho_d", f9="pausar")
        assert "acoes" not in c and mocap.carrega_cfg()[0] == c
    finally:
        mocap.CFG = guarda
    steam = Path(tempfile.mkdtemp())
    (steam / "steamapps").mkdir()
    (steam / "steamapps/libraryfolders.vdf").write_text('"libraryfolders" { "0" { "path" "%s" } }' % str(steam).replace("\\", "\\\\"))
    (steam / "steamapps/appmanifest_438100.acf").write_text("")
    assert perfis.instalados(steam) == {438100} and perfis.instalados(None) == set() == perfis.instalados(steam / "nada")


def t_interruptores():
    import entrada
    pedidos, apertada = [], set()
    e = entrada.Entrada(dict(CFG, interruptores=dict(espaco="gatilho_d", f9="pausar", enter="a_e")), pedidos.append)
    d = lambda: dict(maos=[dict(n.NADA), dict(n.NADA)])
    roda = lambda: (x := d(), e.interruptores(x, lambda vk: vk in apertada))[0]["maos"]
    assert roda()[1]["gatilho"] == 0
    apertada |= {0x20, 0x78}
    assert roda()[1]["gatilho"] == 1 and roda()[1]["gatilho"] == 1 and pedidos == ["pausar"]  # segurar não pausa e volta sem parar
    apertada.clear()
    roda()
    apertada |= {0x78, 0x0D}
    assert roda()[0]["pulo"] == 1 and pedidos == ["pausar"] * 2
    assert not mocap.problemas({**mocap.PADRAO, "interruptores": dict(f9="pausar")})
    assert "interruptores" in mocap.problemas({**mocap.PADRAO, "interruptores": dict(f9="radial")})



def t_proximo_passo():
    """Quem calibrou, ou não tem câmera, lê o que fazer agora."""
    for modo, diz in (("completo", "Calibrate FBT"), ("tronco", "Gire o tronco")):
        cfg, cal = {**CFG, "modo": modo}, mocap.Calibrador(0, modo)
        cal.am, cal.ini = [(n.boneco(parado=True), 0.)] * 20, cal.ini - 2
        ok, msg = cal.fim(n.Corpo(cfg), cfg)
        assert ok and diz in msg, msg
    p = mocap.Procura({**mocap.PADRAO}, total=0)
    espera(lambda: p.fim)
    p.fecha()
    assert p.situacao()[0] == "camera" and "webcam" in p.situacao()[2]


def t_dedos_somem_por_um_instante():
    """A câmera perde os dedos em um quadro borrado: a mão fica onde estava, em vez de pular para a distância que a pose chuta."""
    P = n.boneco(parado=True)
    for k, p in zip(n.MAO, n.PULSO):  # braços à frente, que é onde a pose mais erra
        P[k:k + 21] += P[n.OMBRO[k > n.MAO[0]]] + [0, -.1, -.45] - P[p]
        P[p] = P[k]
    uv, W, c = ve(P, camera(0))
    W[list(n.PULSO), 2] += .15  # a pose encolhe o braço apontado para a câmera
    sem = uv.copy(), W.copy(), c.copy()
    for k, p in zip(n.MAO, n.PULSO):
        sem[0][k:k + 21], sem[1][k:k + 21], sem[2][k:k + 21] = uv[p], W[p], 0
    agora, relogio, h = [0.], mocap.relogio, []
    mocap.relogio = lambda: agora[0]
    try:
        L, z = mocap.Leitor([SimpleNamespace(historico=lambda k: h[-k:])], None, 0.), []
        for i in range(150):
            agora[0] += 1 / 30
            h.append((agora[0], sem if i % 5 == 4 or i > 90 else (uv, W, c)))
            z.append(L()[1][list(n.PULSO), 2])
    finally:
        mocap.relogio = relogio
    z = np.array(z)
    pulo = np.abs(np.diff(z[30:90], axis=0)).max()
    some = np.abs(np.diff(z[90:], axis=0)).max()
    assert np.abs(z[149] - z[89]).min() > .03  # sumiu de vez: volta para a pose, sem degrau
    assert pulo < .004 and some < .02, (pulo, some)
    return f"pulo de {1000 * pulo:.1f} mm; sem segurar, {1000 * np.abs(z[149] - z[89]).max():.0f} mm"


def t_porta_do_vmt():
    """Trocar de sessão solta a porta do VMT: sem isso a tela mandava fechar um VMT Manager que nem estava aberto."""
    guarda, livre = saida.VMT_RETORNO, socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    livre.bind(("127.0.0.1", 0))
    saida.VMT_RETORNO = livre.getsockname()[1]
    livre.close()
    try:
        velha = saida.Transmissor(saida.Saida(1.), dict(CFG))
        assert velha.saida.r
        velha.para()
        nova = saida.Transmissor(saida.Saida(1.), dict(CFG))
        assert nova.vmt() == "SEM RESPOSTA", nova.vmt()
        nova.para()
    finally:
        saida.VMT_RETORNO = guarda


def t_palma_avessa():
    """A IA lê a palma pelo avesso num quadro e a mão não dá meia-volta. Virar a mão de verdade continua valendo, e logo."""
    c, l, ang = novo_corpo(), 1, lambda A, B: np.degrees(np.linalg.norm(cv2.Rodrigues(A.T @ B)[0]))
    P, f, t = n.boneco(parado=True), slice(n.MAO[1], n.MAO[1] + 21), [0.]

    def passa(graus=0., certeza=.95):
        t[0] += 1 / 30
        Q, conf = P.copy(), np.ones(n.N)
        eixo = n.unit(P[f][9] - P[f][0])
        Q[f] = P[f][0] + (P[f] - P[f][0]) @ cv2.Rodrigues(eixo * np.radians(graus))[0].T
        conf[f.start + 1:f.stop] = certeza
        return c(Q, conf, t[0])["maos"][l]["R"].copy()
    for _ in range(15):
        base = passa()
    for graus, certeza in ((170, .1), (170, .95), (120, .6)):  # jurou que é a outra mão; errou com certeza, um quadro só; na dúvida
        pior = max(ang(base, R) for R in [passa(graus, certeza)] + [passa() for _ in range(5)])
        assert pior < 10, (graus, certeza, pior)
    k = next(k for k in range(1, 30) if ang(base, passa(150)) > 130)
    assert k <= 12, k  # virou mesmo: menos de meio segundo
    c.reinicia_filtro()
    passa()
    assert ang(base, [passa(150, .1) for _ in range(60)][-1]) > 130  # mão que a IA sempre acha que é a outra: não congela
    return f"meia-volta de verdade em {k / 30 * 1000:.0f} ms"


def t_maos_no_steamvr():
    """O SteamVR devolve cada mão: a tela sabe se elas chegaram lá, e diz quando o VMT responde mas as mãos não aparecem."""
    guarda, vmt, s, agora = (saida.VMT, saida.VMT_RETORNO), socket.socket(socket.AF_INET, socket.SOCK_DGRAM), None, [100.]
    relogio, saida.time = saida.time, SimpleNamespace(perf_counter=lambda: agora[0])
    try:
        vmt.bind(("127.0.0.1", 0))
        vmt.settimeout(2)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as x:
            x.bind(("127.0.0.1", 0))
            livre = x.getsockname()[1]
        saida.VMT, saida.VMT_RETORNO = vmt.getsockname()[1], livre
        s, d = saida.Saida(1.), novo_corpo()(n.boneco(parado=True), np.ones(n.N), 0.)

        def passa(dt, *volta):
            agora[0] += dt
            vmt.sendto(saida.osc_txt("/VMT/Out/Alive", "0.15"), ("127.0.0.1", livre))
            for i in volta:
                vmt.sendto(saida.osc_txt("/VMT/Out/SubscribedDevice", f"VMT_{i}", 0., 1., 0., 0., 0., 0., 1.), ("127.0.0.1", livre))
            time.sleep(.02)
            s.envia(d)
            return s.vmt(), s.chega()
        assert passa(0) == ("OK", False)
        pediu = [sensores.le_osc(vmt.recv(8192)) for _ in range(3)]
        assert [m[0][1] for m in pediu[1:]] == [["VMT_1"], ["VMT_2"]], pediu[1:]
        assert passa(1, 1, 2) == ("OK", True)
        for _ in range(4):
            r = passa(3, 1)  # uma mão só não serve
        assert r == ("SEM MÃOS", False), r
        assert passa(1, 1, 2) == ("OK", True)
        # VMT recém-instalado recusa toda posição até ter uma Room Matrix: o programa manda a neutra, só quando ele pede
        def matrizes(codigo):
            vmt.sendto(b"/VMT/Out/Unavailable\0\0\0\0,is\0" + struct.pack(">i", codigo) + b"nada\0\0\0\0", ("127.0.0.1", livre))
            time.sleep(.02)
            s.vmt()
            vmt.settimeout(.05)
            r = []
            try:
                while True:
                    r += [x for end, x in sensores.le_osc(vmt.recv(8192)) if "RoomMatrix" in end]
            except TimeoutError:
                return r
        assert matrizes(0) == []
        assert matrizes(1) == [[1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0]]
    finally:
        saida.VMT, saida.VMT_RETORNO = guarda
        saida.time = relogio
        for x in (vmt, s and s.s, s and s.r):
            x and x.close()


def t_distancia_sem_salto():
    """Sem ver os dedos, a pose chuta a distância da mão e erra 20 cm de um quadro para o outro: a mão não vai junto, mas segue quem estica o braço."""
    P, dt = n.boneco(parado=True), 1 / 30
    p, k = n.PULSO[0], n.MAO[0]
    agora, relogio, h = [0.], mocap.relogio, []
    mocap.relogio = lambda: agora[0]

    def roda(avanco, erro):
        """Distância do pulso até o ombro em cada quadro."""
        L, z = mocap.Leitor([SimpleNamespace(historico=lambda k: h[-k:])], None, 0.), []
        h.clear()
        for i in range(90):
            agora[0] += dt
            uv, W, c = ve(P, camera(0))
            W[p, 2] += avanco(i * dt) + erro(i)
            for l, m in enumerate(n.MAO):
                uv[m:m + 21], W[m:m + 21], c[m:m + 21] = uv[n.PULSO[l]], W[n.PULSO[l]], 0
            h.append((agora[0], (uv, W, c)))
            m = L()[1]
            z.append(m[p, 2] - m[n.OMBRO[0], 2])
        return np.array(z)
    try:
        cru = .2
        salto = np.abs(np.diff(roda(lambda t: 0., lambda i: cru * (i % 7 == 0))[10:])).max()
        braco = roda(lambda t: -.4 * np.clip((t - 1) / .5, 0, 1), lambda i: 0.)  # estica 40 cm em meio segundo
    finally:
        mocap.relogio = relogio
    assert salto < .07, salto
    assert braco[25] - braco[52] > .8 * (braco[25] - braco[-1]) > .2, (braco[25], braco[52], braco[-1])
    return f"erro de {100 * cru:.0f} cm vira {100 * salto:.1f} cm por quadro"


def t_mao_dificil():
    """Mão na sombra: clareia só o recorte dela. Mão perdida: olha outra vez no mesmo quadro, e só enquanto acabou de sumir."""
    d, viu, relogio, agora = object.__new__(mocap.Detector), [], mocap.relogio, [20.]
    ponto = lambda x, y, z=0.: SimpleNamespace(x=x, y=y, z=z, visibility=.9)
    nada = SimpleNamespace(hand_landmarks=[])
    acha = [True]

    class Mao:
        def __init__(self, x):  # onde o pulso cai no recorte, que é puxado para o lado dos dedos
            self.achou = SimpleNamespace(hand_landmarks=[[ponto(x, .5)] * 21], hand_world_landmarks=[[ponto(0, 0)] * 21], handedness=[[SimpleNamespace(category_name="Left" if x < .5 else "Right", score=.9)]])

        def detect_for_video(self, im, ms):
            viu.append((float(im.mean()), ms))
            return self.achou if acha[0] else nada
    corpo = [ponto(.5, .5)] * 33
    for i, x, y in ((n.OMBRO[0], .55, .3), (n.OMBRO[1], .45, .3), (n.QUADRIL[0], .53, .6), (n.QUADRIL[1], .47, .6), (n.COTOVELO[0], .6, .45), (n.COTOVELO[1], .4, .45), (n.PULSO[0], .68, .45), (n.PULSO[1], .32, .45)):
        corpo[i] = ponto(x, y)
    d.pose = SimpleNamespace(detect_for_video=lambda im, ms: SimpleNamespace(pose_landmarks=[corpo], pose_world_landmarks=[corpo]))
    d._img, d._quem, d.maos, d.face = lambda q: q, lambda q, r: r, [Mao(.35), Mao(.65)], None
    d.pool, d.ms, d.ant, d.formas, d.falhou, d.pego, d.vez, d.custo = mocap.ThreadPoolExecutor(3), -1, None, None, [0, 0], [-9., -9.], False, 0.
    mocap.relogio = lambda: agora[0]

    def passa(q, dt=1 / 30):
        agora[0] += dt
        viu.clear()
        return d(q, np.eye(3), np.zeros(5))
    try:
        claro, escuro = (np.full((720, 1280, 3), v, np.uint8) for v in (210, 50))
        passa(claro)
        assert not viu  # primeiro quadro: ainda não sabe onde está o pulso
        r = passa(claro)
        assert len(viu) == 2 and (r[0][2][list(n.MAO)] > .5).all(), (len(viu), r[0][2][list(n.MAO)])
        antes = viu[0][0]
        passa(escuro)
        assert antes > 190 and viu[0][0] > 150, (antes, viu[0][0])
        acha[0] = False
        r = passa(claro)
        assert len(viu) == 4 and len({ms for _, ms in viu}) == 2 and not (r[0][2][list(n.MAO)] > .5).any()  # o MediaPipe recusa tempo repetido
        passa(claro, 1.)
        assert len(viu) == 2  # sumiu faz tempo: não gasta em dobro
    finally:
        mocap.relogio = relogio
        d.pool.shutdown()


def t_driver_desligado():
    """O SteamVR desliga o VMT sozinho depois de travar: o programa reconhece e liga de novo, sem mexer no resto."""
    steam, guarda = Path(tempfile.mkdtemp()), (mocap.pasta_steam, os.environ.get("LOCALAPPDATA"))
    arq, vmt = steam / "config/steamvr.vrsettings", steam / "vmt_driver/vmt"
    (steam / "openvr").mkdir()
    arq.parent.mkdir()
    (steam / "openvr/openvrpaths.vrpath").write_text(json.dumps(dict(external_drivers=[str(vmt)])), "utf8")
    sv = dict(driver_vmt=dict(blocked_by_safe_mode=True, x=1), driver_vrto3d=dict(enable=False), driver_outro=dict(enable=False), steamvr=dict(y=2))
    try:
        mocap.pasta_steam, os.environ["LOCALAPPDATA"] = lambda: steam, str(steam)
        arq.write_text(json.dumps(sv), "utf8")
        maos = lambda: mocap.verifica(mocap.PADRAO)["maos"]
        if mocap.WINDOWS:
            assert "sumiu" in maos()[1]
            vmt.mkdir(parents=True)
            (vmt / "driver.vrdrivermanifest").write_text("{}")
            assert maos()[2] == "liga_drivers"
        assert mocap.parado(sv, "vmt") and mocap.parado(sv, "vrto3d") and not mocap.parado({}, "vmt") and not mocap.parado(dict(driver_vmt=dict(enable=True)), "vmt")
        mocap.liga_drivers({**mocap.PADRAO, "destino": "headset_pc"})
        d = json.loads(arq.read_text("utf8"))
        assert not mocap.parado(d, "vmt") and mocap.parado(d, "vrto3d")  # com headset de verdade, o virtual atrapalha
        mocap.liga_drivers(mocap.PADRAO)
        d = json.loads(arq.read_text("utf8"))
        assert not mocap.parado(d, "vrto3d") and d["driver_outro"] == dict(enable=False) and d["steamvr"] == dict(y=2) and d["driver_vmt"]["x"] == 1
        assert not mocap.WINDOWS or maos()[0]
    finally:
        mocap.pasta_steam = guarda[0]
        os.environ.pop("LOCALAPPDATA")
        if guarda[1] is not None:
            os.environ["LOCALAPPDATA"] = guarda[1]


def t_camera_pelo_nome():
    """A webcam é lembrada por quem ela é: trocar de porta ou instalar uma câmera virtual não abre outra, nem perde giro, espelho e calibração."""
    a, b, falsa = "usb/C920|porta 1", "usb/Lifecam|porta 2", "usb/OBS Virtual Camera|"
    guarda, tem = (mocap.aparelhos, mocap.CFG, mocap.CAL), {a: 0, b: 1}
    mocap.aparelhos = lambda: dict(tem)
    pasta = Path(tempfile.mkdtemp())
    mocap.CFG, mocap.CAL = pasta / "config.json", pasta / "calibracao.json"
    try:
        cfg = {**copy.deepcopy(mocap.PADRAO), "cameras": [1, 0], "giros": {"0": 90}, "espelhos": ["1"]}
        vira = [mocap.virada(cfg, c) for c in cfg["cameras"]]
        mocap.grava(mocap.CAL, dict(cameras={"0": {"x": 1}, "1": {"x": 2}}, ordem=["1", "0"], viradas=vira, ext=1, corpo=dict(chave=["v5", "completo", 1.75, True, "1" + vira[0], "0" + vira[1]])))
        mocap.batiza(cfg)  # quem vem da 5.3 tem só números
        cal = mocap.le(mocap.CAL, {})[0]
        assert cfg["cameras"] == [b, a] == cal["ordem"] and cfg["giros"] == {a: 90} and cfg["espelhos"] == [b] and cal["cameras"] == {a: {"x": 1}, b: {"x": 2}}
        assert cal["corpo"]["chave"][4:] == [f"{c}{mocap.virada(cfg, c)}" for c in cfg["cameras"]] and [mocap.virada(cfg, c) for c in cfg["cameras"]] == vira
        assert not mocap.problemas(cfg) and mocap.le(mocap.CFG, {})[0]["cameras"] == [b, a]
        antes = copy.deepcopy(cfg)
        mocap.batiza(cfg)
        assert cfg == antes
        tem = {falsa: 0, a: 1, b: 2}  # uma câmera virtual entrou na frente
        assert mocap.numero(a, cfg) == 1 and mocap.numero(b, cfg) == 2
        tem = {"usb/C920|porta 7": 0, b: 1}  # mudou de porta
        assert mocap.numero(a, cfg) == 0
        tem = {b: 0}  # desligada: espera por ela em vez de abrir a outra
        assert mocap.numero(a, cfg) is None
        tem = {"usb/C920|porta 7": 0, "usb/C920|porta 8": 1}  # duas iguais, e nenhuma na porta de antes: não chuta
        assert mocap.numero(a, cfg) is None and mocap.numero(a, {**cfg, "cameras": [a, "usb/C920|porta 8"]}) == 0
        assert [mocap.nome_da(x) for x in (a, 2, "celular/ab", "/v/a.avi")] == ["C920", "Câmera 2", "Celular", "a.avi"]
        tem = {}
        assert mocap.numero(a, cfg) is None and mocap.numero(a, {**cfg, "numeros": {a: 3}}) == 3
        cfg = {**copy.deepcopy(mocap.PADRAO), "cameras": [0]}
        mocap.batiza(cfg)
        assert cfg["cameras"] == [0]  # o sistema não diz os nomes: fica o número
    finally:
        mocap.aparelhos, mocap.CFG, mocap.CAL = guarda
    import av
    lista, windows = av.enumerate_input_devices, mocap.WINDOWS
    av.enumerate_input_devices = lambda f: [SimpleNamespace(name=x, description=y, media_types=m) for x, y, m in (
        ("@device_pnp_x", "Cam", []), ("@device_sw_{860BB310-5D01-11D0-BD3B-00A0C911CE86}\\y", "OBS", ["video"]), ("@device_cm_{33D9A762-90C8-11D0-BD43-00A0C911CE86}\\z", "Microfone", ["audio"]))]
    try:
        mocap.WINDOWS = True
        assert list(mocap.aparelhos().values()) == [0, 1] and list(mocap.aparelhos())[0] == "usb/Cam|@device_pnp_x"  # a primeira está ocupada, e a conta não anda
    finally:
        av.enumerate_input_devices, mocap.WINDOWS = lista, windows
    assert isinstance(mocap.aparelhos(), dict)


def t_outra_pessoa():
    """Quem passa na frente não leva o avatar; quem sobra na imagem quando a pessoa sai também não."""
    class R:
        def __init__(self, *ps):
            self.pose_landmarks = [[SimpleNamespace(x=x / 400, y=y / 200) for x, y in p] for p in ps]
    d = object.__new__(mocap.Detector)
    d.ms, d.ant, d.solto, d.roupa, d.porte, d.olhou, d.outro, d.onde, d.saiu, d._img = 0, None, True, None, 0., -9., 0., None, False, lambda q: q
    quem, visto = {}, [None]  # {centro: cor da roupa}; quem a IA está seguindo

    def corpo(x):
        p = np.full((33, 2), (x, 100.))
        p[list(n.OMBRO)], p[list(n.QUADRIL)], p[0], p[-1] = (x, 60), (x, 120), (x - 25, 20), (x + 25, 190)
        return p

    def segue(q, ms):
        vivos = [x for x in quem if q[85, x].any()]
        visto[0] = visto[0] if visto[0] in vivos else next(iter(vivos), None)
        return R() if visto[0] is None else R(corpo(visto[0]))
    d.gente, d.pose = SimpleNamespace(detect=lambda q: R(*map(corpo, quem))), SimpleNamespace(detect_for_video=segue)
    agora, relogio = [0.], mocap.relogio
    mocap.relogio = lambda: agora[0]

    def passa(s):
        for _ in range(round(s / .1)):
            agora[0] += .1
            q = np.full((200, 400, 3), 90, np.uint8)
            for x, cor in quem.items():
                q[40:140, x - 30:x + 30] = cor
            r = d._quem(q, segue(q, 0))
        return r.pose_landmarks and round(r.pose_landmarks[0][0].x * 400 + 25)
    eu, outro = (200, 40, 40), (40, 40, 200)
    try:
        quem[100] = eu
        assert passa(2) == 100
        d.solto = False
        quem[300] = outro
        assert passa(3) == 100
        visto[0] = 300  # passou na frente e a IA foi junto
        assert passa(1) == 100
        del quem[100]  # a pessoa saiu e a outra ficou
        assert not passa(3)
        quem[200] = eu
        assert passa(1) == 200
        quem.clear()
        quem[210] = (90, 200, 200)  # a mesma pessoa no mesmo lugar, com outra roupa ou outra luz: não perde um quadro
        assert passa(.3) == 210 and passa(9) == 210 and not d.outro
    finally:
        mocap.relogio = relogio


def t_atualiza():
    """Procura, baixa, confere e instala a versão nova. O que vier trocado, cortado ou de outro lugar não é aberto."""
    import io
    bom = b"instalador" * 999
    a = dict(name="VBT-Motion.deb", size=len(bom), digest="sha256:" + hashlib.sha256(bom).hexdigest(), browser_download_url=atualiza.CASA + "/releases/download/v5.10/VBT-Motion.deb")
    d, veio = dict(tag_name="v5.10", assets=[a]), [bom]

    def abre(req, timeout):
        b = json.dumps(d).encode() if not isinstance(req, str) else veio[0]
        if b is None:
            raise OSError("sem rede")
        r = io.BytesIO(b)
        r.headers = {"Content-Length": str(len(bom))}
        return r
    acha = lambda minha="5.9", nome="VBT-Motion.deb": atualiza.procura(minha, abre, nome)
    nova = acha()
    assert nova["versao"] == "5.10" and nova["url"] == a["browser_download_url"] and nova["soma"] == a["digest"][7:]
    assert acha("5.10") == acha("6.0") == acha(nome="VBT-Motion-Setup.exe") == {}  # a última parte ainda está sendo montada
    assert acha(nome="")["versao"] == "5.10" and not acha(nome="")["url"]
    for ruim in (dict(digest=None), dict(browser_download_url="https://exemplo.com/VBT-Motion.deb")):
        d["assets"] = [{**a, **ruim}]
        assert not acha()["url"]
    guarda, atualiza.PASTA, abriu = atualiza.PASTA, Path(tempfile.mkdtemp()) / "x", []

    def faz(instala=lambda arq: abriu.append(arq.read_bytes()) or ""):
        o = atualiza.Atualizacao(nova, abre, instala)
        o.th.join(5)
        return o
    try:
        o = faz()
        assert o.fase == "pronto" and o.feito == 1 and abriu == [bom]
        for veio[0], diz in ((bom[:-1], "defeito"), (b"outra coisa", "defeito"), (None, "internet")):
            o = faz()
            assert o.fase == "erro" and diz in o.erro and len(abriu) == 1, o.erro
        assert not list(atualiza.PASTA.glob("*.parte"))
        veio[0] = bom
        assert "senha" in faz(lambda arq: "a senha").erro

        def barra(arq):
            raise PermissionError
        assert "antivírus" in faz(barra).erro
        atualiza.limpa()
        assert not atualiza.PASTA.exists()
    finally:
        atualiza.PASTA = guarda


def t_importa():
    arq = Path(tempfile.mkdtemp()) / "x.json"
    arq.write_text(json.dumps(dict(cameras=[3], altura=1.6, tremor="muito", lixo=1, brusco=.7)))
    assert mocap.importa(arq) == dict(altura=1.6, brusco=.7)
    arq.write_text("[1]")
    assert mocap.importa(arq) == {} == mocap.importa(arq.with_name("nada"))


def t_avisos_no_jogo():
    """Só o que é novidade aparece no jogo, uma vez; e o outro processo mostra, some e obedece ao SteamVR."""
    import io
    import types

    import painel_vr as p
    e, sit = p.Escolhe(), lambda x, d="": (x, x, d)
    assert e(sit("espera"), None, 0.) is None and e(sit("calibrar"), None, 1.) is None and e(sit("calibrar"), None, 3.)[0] == "calibrar"
    assert e(sit("calibrar"), None, 4.) is None
    assert [bool(e(sit("conta"), k, 5 + i / 10)) for i, k in enumerate((3, 3, 2, 2, 1))] == [True, False, True, False, True]
    assert e(sit("ativo", "Pose calibrada."), None, 6.)[1] == "Pose calibrada." and e(sit("ativo"), None, 20.) is None
    assert e(sit("ninguem"), None, 21.) is None and e(sit("ativo"), None, 22.) is None  # piscou: ninguém precisa saber
    assert e(sit("ninguem"), None, 30.) is None and e(sit("ninguem"), None, 32.) and e(sit("ativo"), None, 33.)
    e(sit("ninguem"), None, 34.)
    assert e(sit("ninguem"), None, 40.) is None  # de novo em menos de 30 s
    e(sit("camera"), None, 80.)
    assert e(sit("camera"), None, 82.)[3] is True
    assert e(("ativo", "Gravando", "1 segundos"), None, 90.) and e(("ativo", "Gravando", "2 segundos"), None, 91.) is None

    def vr(sai_em):
        feito, agora = [], [0.]

        class Api:
            def __getattr__(self, nome):
                return lambda *a: feito.append((nome, a)) or 7

        class Sis(Api):
            def pollNextEvent(self, ev):
                agora[0] += .2
                ev.eventType = 700
                return sai_em is not None and agora[0] > sai_em
        v = types.SimpleNamespace(VRApplication_Overlay=2, VREvent_Quit=700, k_unTrackedDeviceIndex_Hmd=0, init=lambda x: feito.append(("init", x)), shutdown=lambda: feito.append(("shutdown", ())),
                                  VROverlay=Api, VRSystem=Sis, VREvent_t=types.SimpleNamespace, HmdMatrix34_t=lambda: types.SimpleNamespace(m=[[0] * 4 for _ in range(3)]))
        return v, feito, lambda: agora[0]
    img = b"\1\2\3\4" * (p.LARGURA * p.ALTURA)

    class Entra(io.BytesIO):  # depois do aviso, o programa segue aberto por um tempo
        def readline(self):
            x = super().readline()
            return x if x else time.sleep(1.5) or b""
    v, feito, rel = vr(None)
    p.roda(v, Entra(f"{p.LARGURA} {p.ALTURA} 1.0\n".encode() + img), rel)
    nomes = [x[0] for x in feito]
    assert nomes.count("showOverlay") == nomes.count("hideOverlay") == 1 and nomes[-1] == "shutdown"
    cru = next(a for k, a in feito if k == "setOverlayRaw")
    assert bytes(cru[1]) == img and cru[2:] == (p.LARGURA, p.ALTURA, 4)
    v, feito, rel = vr(1.)
    p.roda(v, Entra(b""), rel)
    assert [x[0] for x in feito][-2:] == ["acknowledgeQuit_Exiting", "shutdown"]


def t_painel_sem_steamvr():
    """Sem SteamVR o outro processo sai sozinho, e o programa espera antes de tentar de novo."""
    import painel_vr as p
    x = p.Painel()
    assert not x.cuida(False, 100.) and x.cuida(True, 100.)
    x.mostra(bytes(p.LARGURA * p.ALTURA * 4), 1.)
    assert x.proc.wait(20) == 0
    assert not x.cuida(True, 101.)
    x.fecha()


def t_dados_instalado():
    """Instalado, o programa escreve fora da própria pasta, que é trocada a cada atualização."""
    import subprocess
    import sys
    pasta = tempfile.mkdtemp()
    cod = "import sys; sys.frozen = True; import mocap; print(mocap.CFG, mocap.CAL, sep='|')"
    r = subprocess.run([sys.executable, "-c", cod], cwd=Path(__file__).parent, env={**os.environ, "LOCALAPPDATA": pasta}, capture_output=True, text=True).stdout.strip().split("|")
    assert [Path(x) for x in r] == [Path(pasta) / "VBT-Motion" / x for x in ("config.json", "calibracao.json")], r


def t_falta_fazer_nao_e_erro():
    """Antes de rastrear nada fica vermelho: SteamVR fechado e programa a instalar são os próximos passos."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    import janela
    _app = QApplication.instance() or QApplication([])
    guarda = mocap.verifica
    mocap.verifica = lambda *_: dict(steamvr=(False, "Fechado", "abrir_steamvr"), cabeca=(False, "Instale", "site_vrto3d"), maos=(True, "VMT instalado", None))
    try:
        j = janela.Janela()
        j.instal, j.cfg["destino"] = mocap.verifica(), "steamvr"
        j._lista(None)
        x = {k: j.linhas[k]._ant for k in ("steamvr", "cabeca", "maos")}
        assert [a[0] for a in x.values()] == [None, None, True] and x["steamvr"][2] and x["cabeca"][2], x
        j.close()
    finally:
        mocap.verifica = guarda


if __name__ == "__main__":
    for nome, f in list(globals().items()):
        if nome.startswith("t_"):
            rng = np.random.default_rng(0)  # cada teste com o seu sorteio: mexer em um não muda o resultado do outro
            print("OK ", nome[2:], f() or "", flush=True)
