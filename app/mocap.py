"""Motor do mocap: câmeras, detecção, calibração e verificação da instalação. A janela fica em janela.py."""
import copy
import hashlib
import ipaddress
import json
import os
import shutil
import socket
import subprocess
import threading
import time
import urllib.request
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

import nucleo as n
import perfis
import saida as sai
from celular import FOV, Celular, Fonte, vira
from conforto import ANDAR, VIRAR, Conforto
from entrada import INTERRUPTORES
from gestos import ACOES, NOMES, NUMERO, Acoes
from idioma import AQUI, DADOS, IDIOMAS, T, dec, escolhe
from rede import baixa
from rosto import Rosto
from sensores import PARTES, Sensores, nome_custom

VERSAO = "5.4"
CFG, CAL = DADOS / "config.json", DADOS / "calibracao.json"
PADRAO = dict(cameras=[], largura=1920, altura_img=1080, fps=60, altura=1.75, quadrado_mm=38.0, modo="completo",
              trackers=["quadril", "pes"], modelo="full", giro_cabeca=0.5, virar="corpo", virar_de=25, virar_vel=90, andar="nao", andar_cm=12, inclinacao_mao=0.0, suavizacao_ms=40,
              contagem_s=6, teclado=True, rosto=True, vrto3d_hmd_height=None,
              perfil="vrchat", perfis={}, segurar_s=.5, clique_parado_s=0, mao_unica=False, ausentes=[], alcance=1., alcance_lado="", tremor=0, brusco=0,
              interruptores={}, luz=False, clarear=True, avisos_vr=True, descanso_min=0, tamanho=100, giros={}, espelhos=[],
              pinca=100, arraste_cm=15, expressao=60, folga=20, vibra=True,
              idioma="", sensores={}, pai={}, destino="steamvr", quest_ip="", vmc=False, vmc_para="127.0.0.1:39540", celular=False, headset=False, janela="",
              avisa_versao=True, versao="", numeros={})
relogio = time.perf_counter


# ---------- arquivos ----------

def le(p, padrao):
    """(dados, aviso). Arquivo ilegível vira .ruim e vale a última cópia boa dele; sem ela, o padrão."""
    padrao = copy.deepcopy(padrao)  # as tabelas do padrão não podem mudar junto com as da pessoa
    boa = p.with_suffix(".boa")

    def abre(arq):
        d = json.loads(arq.read_text("utf-8-sig"))
        if not isinstance(d, dict):
            raise ValueError
        return {**padrao, **d}
    if not p.exists():
        return padrao, None
    try:
        d = abre(p)
        try:
            shutil.copyfile(p, boa)
        except OSError:
            pass  # disco cheio: lê assim mesmo
        return d, None
    except (ValueError, OSError):
        try:
            os.replace(p, p.with_suffix(".ruim"))
        except OSError:
            pass
        try:
            d = abre(boa)
            shutil.copyfile(boa, p)
            return d, T("{arquivo} estava ilegível. Voltou a última cópia boa.", arquivo=p.name)
        except (ValueError, OSError):
            return padrao, T("{arquivo} estava ilegível. Há uma cópia dele na pasta, e vale o padrão.", arquivo=p.name)


def grava(p, d):
    """Troca atômica: cair a luz no meio não corrompe a calibração."""
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=2, ensure_ascii=False), "utf8")
    os.replace(tmp, p)


DESTINOS = ("steamvr", "headset_pc", "quest", "vmc")  # sem headset; headset ligado ao PC; VRChat rodando no Quest; só outros programas
WINDOWS = os.name == "nt"


def por_osc(cfg):
    """O corpo vai direto ao VRChat, sem passar pelo SteamVR? No Linux sempre, porque o VMT só existe para Windows."""
    return cfg["destino"] == "quest" or cfg["destino"] == "headset_pc" and not WINDOWS


def parte_vale(p):
    try:
        return p in PARTES or p == "" or p.startswith("custom:") and bool(nome_custom(p[7:]))
    except (ValueError, AttributeError, TypeError):
        return False


def ip_vale(ip):
    try:
        return ipaddress.IPv4Address(ip).is_private  # o corpo da pessoa não sai da rede de casa
    except ValueError:
        return False


def vmc_vale(x):
    """"192.168.0.20:39540" -> (endereço, porta), ou None. A 39539 deste PC é onde o programa ouve: ele receberia a si mesmo."""
    ip, _, porta = x.partition(":") if isinstance(x, str) else ("", "", "")
    if not (ip_vale(ip) and porta.isascii() and porta.isdigit() and 1024 <= int(porta) <= 65535) or ip.startswith("127.") and porta == "39539":
        return None
    return ip, int(porta)


def problemas(c):
    """{chave: o que está errado} da configuração."""
    num = lambda k, a, b: isinstance(c[k], (int, float)) and not isinstance(c[k], bool) and a <= c[k] <= b
    faixas = dict(largura=(160, 7680), altura_img=(120, 4320), fps=(1, 240), altura=(.8, 2.5), quadrado_mm=(5, 300), giro_cabeca=(0, 2), virar_de=(10, 60), virar_vel=(20, 240), andar_cm=(5, 30),
                  inclinacao_mao=(-180, 180), suavizacao_ms=(0, 400), contagem_s=(1, 60), segurar_s=(.1, 5), clique_parado_s=(0, 10), alcance=(.5, 4), tremor=(0, 100), brusco=(0, 10), descanso_min=(0, 240),
                  pinca=(60, 160), arraste_cm=(5, 30), expressao=(20, 90), folga=(5, 50))
    erros = {k: f"precisa ser um número entre {a} e {b}" for k, (a, b) in faixas.items() if not num(k, a, b)}
    if not (isinstance(c["cameras"], list) and len(c["cameras"]) <= 2 and all(isinstance(x, (int, str)) for x in c["cameras"])
            and len(set(map(str, c["cameras"]))) == len(c["cameras"])):
        erros["cameras"] = "precisa ter até 2 câmeras diferentes"
    if not isinstance(c["trackers"], list) or not all(isinstance(t, str) and t in n.GRUPOS for t in c["trackers"]):
        erros["trackers"] = f"só aceita {list(n.GRUPOS)}"
    for k, v in dict(modo=("completo", "tronco"), modelo=("full", "lite"), virar=tuple(VIRAR), andar=tuple(ANDAR), idioma=("", *IDIOMAS), alcance_lado=("", "e", "d"), tamanho=(100, 125, 150),
                     destino=DESTINOS, **dict.fromkeys(("teclado", "rosto", "mao_unica", "vmc", "celular", "headset", "luz", "clarear", "avisos_vr", "avisa_versao", "vibra"), (True, False))).items():
        if c[k] not in v:
            erros[k] = f"precisa ser um de {v}"
    tabela = lambda k, ok: isinstance(c[k], dict) and all(isinstance(a, str) and isinstance(b, str) and ok(a, b) for a, b in c[k].items())
    if not (isinstance(c["perfis"], dict) and all(perfis.vale(p, NOMES, ACOES) for p in c["perfis"].values())):
        erros["perfis"] = "tem uma pose, tecla ou botão que não existe"
    if not isinstance(c["perfil"], str) or c["perfil"] not in perfis.PRONTOS and ("perfis" in erros or c["perfil"] not in c["perfis"]):
        erros["perfil"] = "não existe"
    if not tabela("interruptores", lambda a, b: a in INTERRUPTORES and b in ACOES and b not in ("radial", "mexe")):
        erros["interruptores"] = "tem uma tecla ou ação que não existe"
    if not (isinstance(c["giros"], dict) and all(g in (90, 180, 270) for g in c["giros"].values())):
        erros["giros"] = "só aceita 90, 180 e 270 graus"
    if not isinstance(c["espelhos"], list) or not all(isinstance(x, str) for x in c["espelhos"]):
        erros["espelhos"] = "precisa ser uma lista de câmeras"
    if not tabela("sensores", lambda a, b: parte_vale(b)):
        erros["sensores"] = "tem uma parte do corpo que não existe"
    if not tabela("pai", lambda a, b: b in ("cabeca", "peito", "quadril")):
        erros["pai"] = "só aceita cabeca, peito e quadril"
    if not isinstance(c["janela"], str) or not c["janela"].isascii():
        erros["janela"] = "precisa ser um texto"
    if not (isinstance(c["numeros"], dict) and all(type(i) is int and 0 <= i < 99 for i in c["numeros"].values())):
        erros["numeros"] = "só aceita números de câmera"
    if not isinstance(c["versao"], str):
        erros["versao"] = "precisa ser um texto"
    if not isinstance(c["ausentes"], list) or not all(x in ("braco_e", "braco_d") for x in c["ausentes"]) or len(set(c["ausentes"])) > 1:
        erros["ausentes"] = "só aceita um dos braços"
    if c["quest_ip"] != "" and not (isinstance(c["quest_ip"], str) and ip_vale(c["quest_ip"])):
        erros["quest_ip"] = "precisa ser um endereço da rede de casa, como 192.168.0.12"
    if not vmc_vale(c["vmc_para"]):
        erros["vmc_para"] = "precisa ser um endereço da rede de casa com a porta, como 127.0.0.1:39540"
    if c["vrto3d_hmd_height"] is not None and not num("vrto3d_hmd_height", -5, 5):
        erros["vrto3d_hmd_height"] = "precisa ser null ou um número"
    return erros


JEITOS = (dict(destino="steamvr"), dict(destino="steamvr", headset=True), dict(destino="headset_pc"), dict(destino="quest"), dict(destino="vmc"))


def jeito_do_instalador():
    """O que a pessoa respondeu ao instalar, para o programa já abrir do jeito dela."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\VBT-Motion") as k:
            return JEITOS[winreg.QueryValueEx(k, "Jeito")[0]]
    except (ImportError, OSError, IndexError, TypeError):  # Linux, ou veio pelo código
        return {}


def carrega_cfg():
    """(configuração utilizável, aviso): só o valor inválido volta ao padrão, o resto é mantido."""
    nova = not CFG.exists()
    c, aviso = le(CFG, PADRAO)
    perfis.migra(c)
    if nova:
        c.update(jeito_do_instalador())
        tem = perfis.instalados(pasta_steam())
        c["perfil"] = next((k for k, p in perfis.PRONTOS.items() if p["steam"] in tem), "vrchat")
    ruins = problemas(c)
    escolhe("" if "idioma" in ruins else c["idioma"])
    if ruins:
        aviso = T("Valores inválidos voltaram ao padrão: {lista}", lista=", ".join(ruins))
    c |= {k: copy.deepcopy(PADRAO[k]) for k in ruins}
    if not WINDOWS and c["destino"] == "steamvr":  # sem o VMT não há mãos virtuais: no Linux é preciso um headset
        c.update(destino="headset_pc", headset=False)
    return c, aviso


def importa(arq):
    """Configurações válidas de um arquivo guardado, sem as câmeras. {} se não servir."""
    try:
        d = perfis.migra(json.loads(Path(arq).read_text("utf-8-sig")))
        c = {k: v for k, v in d.items() if k in PADRAO and k not in ("cameras", "giros", "espelhos", "janela", "versao", "numeros")}
    except (OSError, ValueError, AttributeError, TypeError):
        return {}
    ruins = problemas({**PADRAO, **c})
    return {k: v for k, v in c.items() if k not in ruins}


def pasta_steam():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            return Path(winreg.QueryValueEx(k, "SteamPath")[0])
    except (ImportError, OSError):
        return None


def baixado(o_que):
    """O instalador do VRto3D ou do VMT, se o do VBT-Motion o baixou."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\VBT-Motion") as k:
            arq = Path(winreg.QueryValueEx(k, "Baixados")[0]) / dict(site_vrto3d="VRto3D-Installer.exe", site_vmt="VMT-Setup.exe")[o_que]
        return arq if arq.exists() else None
    except (ImportError, OSError):
        return None


VMT = ("https://github.com/gpsnmeajp/VirtualMotionTracker/releases/download/v0.15/VirtualMotionTrackerSetup_0.15.exe",
       "3ea40d664c86ce9da45b9b855c98361efbdb30e327a44ebea18439b3dca09d13")  # os mesmos do instalador
PASTA_VMT = Path(r"C:\vmt_driver\vmt")  # fixa no instalador dele


def instala_vmt(pasta=DADOS):
    """Baixa, confere, instala e liga o VMT ao SteamVR, sem passar pelo VMT Manager. Vale quando o SteamVR abrir de novo."""
    caminhos = le_vrpath()
    if not caminhos.get("runtime"):
        raise RuntimeError("SteamVR nunca abriu")
    if not (PASTA_VMT / "driver.vrdrivermanifest").exists():
        arq = baixado("site_vmt")
        if not arq or hashlib.sha256(arq.read_bytes()).hexdigest() != VMT[1]:
            arq = Path(pasta) / "VMT-Setup.exe"
            baixa(urllib.request.urlopen, VMT[0], arq, VMT[1], lambda x: None, lambda: True)
        subprocess.run([str(arq), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], check=True, timeout=180)
    if not any(Path(str(x)) == PASTA_VMT for x in caminhos.get("external_drivers") or []):
        subprocess.run([str(Path(caminhos["runtime"][0]) / "bin/win64/vrpathreg.exe"), "adddriver", str(PASTA_VMT)], check=True, timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def le_vrpath():
    """Onde o SteamVR está e que add-ons ele carrega, ou {}."""
    try:
        return json.loads((Path(os.environ["LOCALAPPDATA"]) / "openvr/openvrpaths.vrpath").read_text("utf-8-sig"))
    except (OSError, ValueError, KeyError):
        return {}


def config_vrto3d():
    """Config do VRto3D, ou {} se não achar."""
    try:
        return json.loads((pasta_steam() / "config/vrto3d/default_config.json").read_text("utf-8-sig"))
    except (TypeError, OSError, ValueError):
        return {}


def ip_vrchat(cfg):
    return cfg["quest_ip"] if cfg["destino"] == "quest" and cfg["quest_ip"] else "127.0.0.1"


def cria_saida(cfg, pede=lambda x: None):
    if por_osc(cfg):
        return sai.Transmissor(sai.SaidaQuest(ip_vrchat(cfg)), cfg, pede)
    if cfg["destino"] == "vmc":
        return sai.Transmissor(sai.SaidaNenhuma(), cfg, pede)
    if cfg["destino"] == "headset_pc":
        return sai.Transmissor(sai.SaidaHeadset(), cfg, pede)
    v = config_vrto3d()
    alt = cfg["vrto3d_hmd_height"]
    return sai.Transmissor(sai.Saida(v.get("hmd_height", 1.) if alt is None else alt, v.get("open_track_port", 4242)), cfg, pede)


ultimo_som = ["", -9.]


def som(nome):
    """O usuário está a 2,5 m do teclado: o som diz o que a tela não alcança. Arquivos em sons/, trocáveis pela pessoa."""
    arq = DADOS / "sons" / f"{nome}.wav"  # os da pessoa valem mais
    arq = str(arq if arq.exists() else AQUI / "sons" / f"{nome}.wav")
    ultimo_som[:] = nome, relogio()  # a tela pisca junto, para quem não ouve
    try:
        if os.name == "nt":
            import winsound
            winsound.PlaySound(arq, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        else:
            toca = next(filter(shutil.which, ("pw-play", "paplay", "aplay")), None)
            if toca:
                subprocess.Popen([toca, arq], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, RuntimeError):
        pass  # sem placa de som o programa segue


# ---------- captura ----------



CEL, TRAVA_CEL = None, threading.Lock()


def servidor_celular(cfg):
    """O servidor dos celulares, ou None. É um só enquanto o programa está aberto: trocar de tela ou de câmera não derruba o celular."""
    global CEL
    with TRAVA_CEL:
        usa = cfg["celular"] or cfg["headset"] or any(str(c).startswith("celular/") for c in cfg["cameras"])
        if CEL and (not usa or CEL.aviso):  # a porta estava ocupada: começa de novo
            CEL.fecha()
            CEL = None
        if usa:
            CEL = CEL or Celular(pasta=DADOS, versao=VERSAO)
            CEL.filmem((cfg["largura"], cfg["altura_img"], cfg["fps"]))
        return CEL


def aparelhos():
    """{identidade: número no OpenCV} das webcams ligadas. O número muda quando se troca a porta USB ou se instala uma câmera virtual; a identidade, não. Vazio se o sistema não disser."""
    try:
        if WINDOWS:
            import av
            # a mesma lista, na mesma ordem, em que o OpenCV conta; os microfones vêm junto, e o tipo de mídia falta quando outro programa está com a câmera
            lista = [(i, a.description, a.name) for i, a in enumerate(a for a in av.enumerate_input_devices("dshow") if "{33D9A762-90C8-11D0-BD43-00A0C911CE86}" not in a.name.upper())]
        else:
            nos = [x for x in Path("/sys/class/video4linux").glob("video*") if (x / "index").read_text().strip() == "0"]  # os outros são metadados da mesma câmera
            lista = [(int(x.name[5:]), (x / "name").read_text().strip(), str((x / "device").resolve()) if (x / "device").exists() else "") for x in sorted(nos, key=lambda x: int(x.name[5:]))]
    except Exception:  # sem nomes, valem os números, como sempre foi
        return {}
    ids = [f"usb/{nome}|{onde}" for _, nome, onde in lista]
    return {x: i for x, (i, *_) in zip(ids, lista) if ids.count(x) == 1}


def numero(fonte, cfg):
    """Onde está agora esta webcam, ou None. Mudou de porta: vale a única ligada com o mesmo nome. O sistema não disse nada (acontece em PC sem microfone): vale o último número."""
    tem = aparelhos()
    if not tem:
        return cfg["numeros"].get(fonte)
    if fonte in tem:
        return tem[fonte]
    iguais = [i for x, i in tem.items() if x.split("|")[0] == fonte.split("|")[0] and x not in cfg["cameras"]]
    return iguais[0] if len(iguais) == 1 else None


def nome_da(fonte):
    """Como chamar a câmera na tela."""
    f = str(fonte)
    return f[4:].split("|")[0] if f.startswith("usb/") else T("Celular") if f.startswith("celular/") else T("Câmera {i}", i=fonte) if isinstance(fonte, int) else Path(f).name


def batiza(cfg):
    """Troca o número das câmeras guardadas pela identidade, levando junto giro, espelho e calibração. Só muda quem ainda está pelo número."""
    numeros = {str(c) for c in cfg["cameras"] if isinstance(c, int)}
    novos = {str(i): x for x, i in aparelhos().items() if str(i) in numeros} if numeros else {}
    if not novos:
        return
    troca = lambda k: novos.get(str(k), k)
    cal = le(CAL, {})[0]
    if cal:
        cal["cameras"] = {troca(k): v for k, v in cal.get("cameras", {}).items()}
        cal["ordem"] = [troca(k) for k in cal.get("ordem", [])]
        chave = cal.get("corpo", {}).get("chave")
        if chave:  # a pose continua valendo: é a mesma câmera no mesmo lugar
            cal["corpo"]["chave"] = [*chave[:4], *(troca(a) + b + c for a, b, c in (k.partition(" ") for k in chave[4:]))]
        grava(CAL, cal)
    cfg.update(cameras=[troca(c) for c in cfg["cameras"]], giros={troca(k): v for k, v in cfg["giros"].items()}, espelhos=[troca(k) for k in cfg["espelhos"]])
    grava(CFG, cfg)


class Camera:
    """Thread que guarda só o quadro mais novo, com o instante da captura; reconecta sozinha."""

    def __init__(self, fonte, cfg):
        self.nome, self.cfg = fonte, cfg
        self.arquivo = isinstance(fonte, str) and Path(fonte).exists()
        self.quadro, self.t, self.viva, self.conectada, self.falhas = None, 0., True, False, 0
        self.th = threading.Thread(target=self._loop, daemon=True)
        self.th.start()

    def _abre(self):
        if str(self.nome).startswith("celular/"):
            return CEL and Fonte(CEL, self.nome[8:])
        qual = self.nome
        if str(qual).startswith("usb/"):
            qual = numero(qual, self.cfg)
            if qual is None:
                return None
        if not isinstance(qual, int):
            return cv2.VideoCapture(qual)
        for api in (cv2.CAP_DSHOW, cv2.CAP_MSMF) if os.name == "nt" else (cv2.CAP_ANY,):
            cap = cv2.VideoCapture(qual, api)
            if cap.isOpened():
                for p, v in ((cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG")), (cv2.CAP_PROP_FRAME_WIDTH, self.cfg["largura"]),
                             (cv2.CAP_PROP_FRAME_HEIGHT, self.cfg["altura_img"]), (cv2.CAP_PROP_FPS, self.cfg["fps"]),
                             (cv2.CAP_PROP_BUFFERSIZE, 1)):
                    cap.set(p, v)
                if cap.read()[0]:
                    if qual != self.nome:
                        self.cfg["numeros"][self.nome] = qual
                    return cap
            cap.release()
        return None

    def _loop(self):
        while self.viva:
            cap = self._abre()
            passo = 1 / (cap.get(cv2.CAP_PROP_FPS) or 30) if cap and self.arquivo else 0
            periodo, falhas = 0., 0
            while self.viva and cap and falhas < 30:
                ok, q = cap.read()
                agora = relogio()
                if not ok:
                    falhas += 1
                    time.sleep(.02)
                    continue
                # O instante de chegada oscila com o USB; a média do período dá uma velocidade bem mais limpa.
                dt, falhas, self.conectada = agora - self.t, 0, True
                q = vira(q, self.cfg["giros"].get(str(self.nome), 0), str(self.nome) in self.cfg["espelhos"])
                periodo = dt if not periodo or dt > 3 * periodo else periodo + .05 * (dt - periodo)
                self.quadro, self.t = q, max(agora if dt > 3 * periodo else min(self.t + periodo + .1 * (dt - periodo), agora), self.t + 1e-4)
                if passo:
                    time.sleep(passo)
            self.conectada = False
            self.falhas += 1
            if cap:
                cap.release()
            if self.viva:
                time.sleep(1)

    @property
    def foco(self):
        """Distância focal que o celular informou, em larguras da imagem, ou None."""
        return CEL.focos.get(self.nome[8:]) if CEL and str(self.nome).startswith("celular/") else None

    def espera(self, depois=0., limite=8.):
        fim = relogio() + limite
        while self.t <= depois and relogio() < fim and self.viva:
            time.sleep(.001)
        return (self.quadro, self.t) if self.t > depois else (None, depois)

    def fecha(self):
        self.viva = False
        self.th.join(2)  # soltar a câmera antes de o processo sair: DirectShow pode deixá-la presa


class Detector:
    """Imagem -> (uv normalizado[75,2], pontos métricos[75,3], confiança[75])."""

    def __init__(self, modelo="full", rosto=False):
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions, vision as v
        self.mp = mp

        def op(f):  # bytes em vez de caminho: evita falha do MediaPipe com acentos no caminho do Windows
            arq = AQUI / "modelos" / f
            if not arq.exists():
                raise RuntimeError(f"Falta o arquivo modelos/{f}. Instale o programa de novo.")
            return BaseOptions(model_asset_buffer=arq.read_bytes())
        self.pose = v.PoseLandmarker.create_from_options(v.PoseLandmarkerOptions(
            base_options=op(f"pose_landmarker_{modelo}.task"), running_mode=v.RunningMode.VIDEO))
        self.maos = [v.HandLandmarker.create_from_options(v.HandLandmarkerOptions(
            base_options=op("hand_landmarker.task"), num_hands=1, min_hand_detection_confidence=.2, min_hand_presence_confidence=.25,  # mão apontada para a câmera tem nota baixa mesmo certa
            running_mode=v.RunningMode.VIDEO)) for _ in (0, 1)]
        self.face = rosto and v.FaceLandmarker.create_from_options(v.FaceLandmarkerOptions(
            base_options=op("face_landmarker.task"), output_face_blendshapes=True, num_faces=1, running_mode=v.RunningMode.VIDEO))
        self.vez, self.custo = False, 0.
        self.pool, self.ms, self.ant, self.formas, self.falhou, self.pego = ThreadPoolExecutor(3), -1, None, None, [0, 0], [-9., -9.]
        self.todos = lambda: v.PoseLandmarker.create_from_options(v.PoseLandmarkerOptions(base_options=op(f"pose_landmarker_{modelo}.task"), num_poses=4))
        self.gente, self.solto, self.roupa, self.porte, self.olhou, self.outro, self.onde, self.saiu = None, True, None, 0., relogio(), 0., None, False

    def fecha(self):
        self.pool.shutdown()
        for m in filter(None, (self.pose, *self.maos, self.face, self.gente)):
            m.close()

    def _img(self, q):
        return self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=cv2.cvtColor(q, cv2.COLOR_BGR2RGB))

    @staticmethod
    def _recorte(q, x, y, lado, tam=320):
        h, w = q.shape[:2]
        if x + lado <= 0 or y + lado <= 0 or x >= w or y >= h or lado > 2 * max(h, w):
            return None
        rec = np.zeros((lado, lado, 3), np.uint8)
        xa, ya, xb, yb = max(x, 0), max(y, 0), min(x + lado, w), min(y + lado, h)
        rec[ya - y:yb - y, xa - x:xb - x] = q[ya:yb, xa:xb]
        return cv2.resize(rec, (tam, tam), interpolation=cv2.INTER_AREA if lado > tam else cv2.INTER_LINEAR)

    @staticmethod
    def _veste(q, px):
        """(cor da roupa no peito, altura do tronco) de uma pessoa, ou (None, tronco) se o peito está fora da imagem."""
        om, qu = px[list(n.OMBRO)].mean(0), px[list(n.QUADRIL)].mean(0)
        alto = float(np.linalg.norm(om - qu))
        (x, y), r = om + .45 * (qu - om), max(2, .17 * alto)
        rec = q[max(0, int(y - 1.5 * r)):max(0, int(y + 1.5 * r)), max(0, int(x - r)):max(0, int(x + r))]
        if rec.size < 48:
            return None, alto
        return cv2.cvtColor(np.uint8([[np.median(rec.reshape(-1, 3), 0)]]), cv2.COLOR_BGR2LAB)[0, 0] * np.array([.5, 1, 1]), alto  # luz muda mais que cor

    def _quem(self, q, r):
        """A IA segue um corpo, não uma pessoa: quem passa na frente leva o avatar embora. Aqui se confere a roupa e, se trocou, volta para quem joga.
        Enquanto a pose não foi calibrada (solto), quem joga é quem está mais perto da câmera."""
        t, tam = relogio(), q.shape[1::-1]
        pontos = lambda a: np.array([(p.x, p.y) for p in a]) * tam
        px = pontos(r.pose_landmarks[0]) if r.pose_landmarks else None
        cor, porte = self._veste(q, px) if px is not None else (None, 0.)
        longe = lambda c: 99. if c is None or self.roupa is None else float(np.linalg.norm(c - self.roupa))
        if cor is not None and (self.roupa is None or self.solto or longe(cor) < 12 or self.outro and t - self.outro > 8):  # 8 s e ninguém melhor: trocou de roupa ou de luz
            k = 1. if self.roupa is None or longe(cor) >= 12 else .05
            self.roupa, self.porte = cor if k == 1 else self.roupa + k * (cor - self.roupa), porte
            self.outro, self.saiu = 0., False
        elif cor is not None:
            self.outro = self.outro or t
            self.saiu = self.saiu or np.linalg.norm(px[list(n.QUADRIL)].mean(0) - self.onde) > .6 * self.porte  # outra roupa e longe de onde a pessoa estava: é outro
        if px is not None and not self.saiu:
            self.onde = px[list(n.QUADRIL)].mean(0)
        if self.saiu:
            r.pose_landmarks = []
        if t - self.olhou < (1.5 if self.solto else .4) or not (self.solto or self.outro):
            return r
        self.olhou, self.gente = t, self.gente or self.todos()
        bom, nota = None, 0.
        for a in self.gente.detect(self._img(q)).pose_landmarks:
            p = pontos(a)
            c, alto = self._veste(q, p)
            if px is not None and np.linalg.norm(p[list(n.QUADRIL)].mean(0) - px[list(n.QUADRIL)].mean(0)) < .5 * porte:
                continue  # é quem já está sendo seguido
            x = alto / max(porte, 1e-6) - 1.2 if self.solto else (min(.5 * longe(cor), 12) - longe(c)) * (.5 < alto / max(self.porte, 1e-6) < 2)
            if x > nota:
                bom, nota = p, x
        if bom is None:
            return r
        a, b = np.clip(bom.min(0) - .15 * np.ptp(bom, 0), 0, tam).astype(int), np.clip(bom.max(0) + .15 * np.ptp(bom, 0), 0, tam).astype(int)
        so = np.zeros_like(q)
        so[a[1]:b[1], a[0]:b[0]] = q[a[1]:b[1], a[0]:b[0]]  # com o resto apagado, a IA larga um e pega o outro
        for _ in range(3):
            self.ms += 1
            novo = self.pose.detect_for_video(self._img(so), self.ms)
            if novo.pose_landmarks and np.linalg.norm(pontos(novo.pose_landmarks[0])[list(n.QUADRIL)].mean(0) - bom[list(n.QUADRIL)].mean(0)) < np.ptp(bom, 0).max() * .2:
                self.ant, self.outro, self.saiu, self.onde = None, 0., False, bom[list(n.QUADRIL)].mean(0)
                if self.solto:
                    self.roupa = None
                return novo
        return r

    def _rosto(self, q, px):
        """{forma ARKit: 0..1} ou None"""
        lado = int(max(.9 * np.linalg.norm(px[n.OMBRO[0]] - px[n.OMBRO[1]]), 3.5 * np.linalg.norm(px[n.ORELHA_E] - px[n.ORELHA_D]) * .6, 48))
        rec = self._recorte(q, *(px[n.ROSTO].mean(0) - lado / 2).astype(int), lado, 256)
        if rec is None:
            return None
        r = self.face.detect_for_video(self._img(rec), self.ms)
        return {c.category_name: c.score for c in r.face_blendshapes[0]} if r.face_blendshapes else None

    def _mao(self, l, q, px):
        pulso, cotov = px[n.PULSO[l]], px[n.COTOVELO[l]]
        tronco = np.linalg.norm(px[list(n.OMBRO)].mean(0) - px[list(n.QUADRIL)].mean(0))
        lado = int(max(.8 * tronco, 1.2 * np.linalg.norm(pulso - cotov), 64) * (1, 1.4, .7)[self.falhou[l] % 3])  # não achou: tenta outro enquadramento
        x, y = (pulso + .35 * (pulso - cotov) - lado / 2).astype(int)
        rec = self._recorte(q, x, y, lado)
        if rec is None:
            return None
        alto = np.percentile(rec[::8, ::8], 97)
        if alto < 200:  # mão na sombra: clareia só o recorte, a imagem inteira já passou pela Luz
            rec = cv2.convertScaleAbs(rec, alpha=min(220 / max(alto, 1), 4))
        r = self.maos[l].detect_for_video(self._img(rec), self.ms)
        if not r.hand_landmarks:
            self.falhou[l] += 1
            return None
        h = r.handedness[0][0]  # jurou que é a outra mão: leu a palma pelo avesso
        lado_certo = h.score if h.category_name == ("Left", "Right")[l] else 1 - h.score
        p = np.array([(a.x, a.y) for a in r.hand_landmarks[0]]) * lado + (x, y)
        return p, np.array([(a.x, a.y, a.z) for a in r.hand_world_landmarks[0]]), .35 * lado, lado_certo

    def __call__(self, q, K, dist):
        self.ms = max(self.ms + 1, int(relogio() * 1000))
        h, w = q.shape[:2]
        # Mãos em paralelo com a pose: o recorte usa o pulso previsto a partir dos dois quadros anteriores.
        maos, face = [None, None], None
        if self.ant:
            a, b = self.ant
            prev = b if a is None else b + np.clip(b - a, -.04 * w, .04 * w)
            maos = [self.pool.submit(self._mao, l, q, prev) for l in (0, 1)]
            self.vez = not self.vez
            face = self.face and (self.vez or self.custo < .05) and self.pool.submit(self._rosto, q, prev)  # PC apertado: o corpo passa na frente do rosto
        k = 960 / max(w, h)
        menor = cv2.resize(q, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else q  # o modelo usa 256 px
        r = self.pose.detect_for_video(self._img(menor), self.ms)
        maos, self.formas = [m and m.result() for m in maos], face and face.result()
        r = self._quem(menor, r)
        if not r.pose_landmarks:
            self.ant = None
            return None
        px, W, c = np.zeros((n.N, 2)), np.zeros((n.N, 3)), np.zeros(n.N)
        px[:33] = [(a.x * w, a.y * h) for a in r.pose_landmarks[0]]
        W[:33] = [(a.x, a.y, a.z) for a in r.pose_world_landmarks[0]]
        c[:33] = [a.visibility for a in r.pose_landmarks[0]]
        # Fora do quadro a IA chuta a posição: não deixar passar por medida.
        fora = (px[:33] < 0).any(1) | (px[:33] > (w, h)).any(1)
        c[:33][fora] *= .3
        self.ant = (self.ant and self.ant[1], px[:33].copy())
        serve = lambda l, x: x and c[n.PULSO[l]] > .1 and np.linalg.norm(x[0][0] - px[n.PULSO[l]]) < x[2]  # senão pegou a outra mão
        agora = relogio()
        de_novo = [l for l in (0, 1) if not serve(l, maos[l]) and c[n.PULSO[l]] > .1 and agora - self.pego[l] < .5]  # perdeu agora: olha outra vez, onde o pulso está neste quadro
        if de_novo:
            self.ms += 1
            for l, x in zip(de_novo, self.pool.map(lambda l: self._mao(l, q, px[:33]), de_novo)):
                maos[l] = x
        for l, res in enumerate(maos):
            f = slice(n.MAO[l], n.MAO[l] + 21)
            px[f], W[f] = px[n.PULSO[l]], W[n.PULSO[l]]
            if serve(l, res):
                px[f], c[f], self.pego[l] = res[0], .9, agora
                if (res[0] < 2).any() or (res[0] > np.array(q.shape[1::-1]) - 2).any():
                    c[f] = .6  # cortada na borda: dedos valem, tamanho não
                c[n.MAO[l] + 1:f.stop] *= res[3]  # os dedos levam a dúvida sobre o lado; o pulso diz só se a mão foi vista
                if c[n.PULSO[l]] < .5:  # a mão foi vista: o pulso está ali, mesmo que a pose duvide
                    px[n.PULSO[l]], c[n.PULSO[l]] = res[0][0], .6
                W[f] = W[n.PULSO[l]] + res[1] - res[1][0]
        return (n.normaliza(px, K, dist), W, c), px


def intrinsecos(cal, fonte, tam, foco=None):
    """K e distorção calibrados desta câmera; senão, o que o celular informou da lente dele; senão, um chute de ~70° de abertura."""
    w, h = tam
    c = cal.get("cameras", {}).get(str(fonte))
    if c and c["tamanho"] == [w, h] and (not foco or .85 < c["K"][0][0] / (foco * max(w, h)) < 1.18):  # fora disso, foi calibrada com a outra lente do celular
        return np.array(c["K"]), np.array(c["dist"])
    f = (foco or .714) * max(w, h)  # em pé, a câmera é a mesma, só virada
    return np.array([[f, 0, w / 2], [0, f, h / 2], [0, 0, 1]]), np.zeros(5)


def tampado(cfg):
    """Tem um headset na frente do rosto?"""
    return n.tampada(cfg)


class Luz:
    """Falta luz em quem joga? Tira o ruído e clareia antes da IA, sem mexer na câmera. Só clarear piora: o ruído cresce junto e as mãos somem."""
    ALVO, MENOR = 45, .57  # acima do ALVO a IA já enxerga bem; no MENOR, mais escuro não tem conserto, e o aviso de luz aparece

    def __init__(self):
        self.g, self.t, self.visto, self.age = None, 0., -9., False

    def __call__(self, q, px, conf, t, liga=True):
        """px, conf: a pessoa no quadro anterior, ou None. A luz é a do rosto e das mãos: com uma janela atrás a cena é clara e a pessoa não."""
        if not liga:
            self.g, self.age = None, False
            return q
        h, w = q.shape[:2]
        p = px[:23][conf[:23] > .3].astype(int) if px is not None else np.zeros((0, 2), int)
        p = p[((p >= 0) & (p < (w, h))).all(1)]
        if len(p) > 4 or t - self.visto > 2:  # sumiu agora há pouco: fica como estava
            m = np.median(q[p[:, 1], p[:, 0]].mean(1)) if len(p) > 4 else q[::16, ::16].mean()
            quer = float(np.clip(np.log(self.ALVO / 255) / np.log(np.clip(m, 2, 250) / 255), self.MENOR, 1))
            self.g = quer if self.g is None else self.g + min((t - self.t) / .7, 1) * (quer - self.g)  # devagar: a imagem não pisca
            self.visto = t if len(p) > 4 else self.visto
        self.t, self.age = t, self.g < (.95 if self.age else .85)  # o que a tela conta: com folga, para o texto não ficar trocando
        if self.g > .97:
            return q
        lado = 2 * round(min(h, w) / 160 * min((1 - self.g) / .2, 1)) + 1
        return cv2.LUT(cv2.GaussianBlur(q, (lado, lado), 0), (255 * (np.arange(256) / 255) ** self.g).astype(np.uint8))


class Vigia:
    """De vez em quando olha o fundo da imagem: a câmera saiu do lugar? A luz atrapalha?"""

    def __init__(self):
        self.t, self.ref, self.vezes, self.mexeu, self.luz = 0., None, 0, False, None

    def zera(self):
        self.ref, self.vezes, self.mexeu = None, 0, False

    def __call__(self, q, uv, conf, t):
        self.t = t
        g = cv2.cvtColor(cv2.resize(q, (320, round(320 * q.shape[0] / q.shape[1])), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        h = g.shape[0]
        p = (uv[:33][conf[:33] > .3] if (conf[:33] > .3).any() else uv[:33]) * (320, h)
        gente = np.zeros((h, 320), bool)
        (xa, ya), (xb, yb) = np.clip(p.min(0) - 24, 0, (320, h)).astype(int), np.clip(p.max(0) + 24, 0, (320, h)).astype(int)
        gente[ya:yb, xa:xb] = True
        (ta, tb), (tc, td) = np.clip(uv[[11, 12, 23, 24]].min(0) * (320, h), 0, (319, h - 1)).astype(int), np.clip(uv[[11, 12, 23, 24]].max(0) * (320, h), 1, (320, h)).astype(int)
        corpo, fundo = float(g[tb:max(td, tb + 1), ta:max(tc, ta + 1)].mean()), g[~gente]
        self.luz = "escuro" if g.mean() < 40 else "contra" if corpo < 60 and fundo.size > 2000 and np.mean(fundo > 247) > .25 else None  # janela estourada; roupa preta em parede clara não é problema
        if self.ref is None or self.ref[0].shape != g.shape:
            self.ref = g, gente
            return
        self.vezes = self.vezes + 1 if self._andou(g, gente) else 0
        self.mexeu = self.vezes >= 3

    def _andou(self, g, gente, lado=64):
        """Pedaços do fundo sem ninguém, nas duas imagens: se quase todos andaram o mesmo tanto, foi a câmera. shortcut: só pega giro e tranco; câmera que só rolou no próprio eixo passa."""
        antes, gente0 = self.ref
        jan, d = cv2.createHanningWindow((lado, lado), cv2.CV_32F), []
        for y in range(0, g.shape[0] - lado + 1, 29):
            for x in range(0, 320 - lado + 1, 64):
                c = slice(y, y + lado), slice(x, x + lado)
                if gente[c].any() or gente0[c].any() or min(antes[c].std(), g[c].std()) < 8:
                    continue
                v, certeza = cv2.phaseCorrelate(antes[c].astype(np.float32), g[c].astype(np.float32), jan)
                if certeza > .15:
                    d.append(v)
        if len(d) < 4:
            return False
        meio = np.median(d, 0)
        return bool(np.linalg.norm(meio) > 4 and np.mean(np.linalg.norm(np.array(d) - meio, axis=1) < 2.5) > .7)


class Rastreador:
    """Câmera + detector em thread própria, com histórico curto para sincronizar no tempo."""

    def __init__(self, fonte, cfg, cal):
        self.cam, self.modelo, self.rosto, self.cal, self.formas = Camera(fonte, cfg), cfg["modelo"], cfg["rosto"] and not tampado(cfg), cal, None
        self.hist, self.trava, self.vista, self.fps, self.erro, self.ia = deque(maxlen=600), threading.Lock(), None, 0., None, 0.
        self.tam, self.det, self.vigia, self.cfg, self.luz, self.foco, self.solto = None, None, Vigia(), cfg, Luz(), None, True
        self.th = threading.Thread(target=self._loop, daemon=True)
        self.th.start()

    def _loop(self):
        t, falhas = 0., 0
        while self.cam.viva:
            q, novo = self.cam.espera(t, .5)
            if q is None:
                continue
            try:
                if self.det is None:
                    self.det = Detector(self.modelo, self.rosto)
                if (q.shape[1::-1], self.cam.foco) != (self.tam, self.foco):  # primeira imagem, ou trocou de resolução ou de lente no meio
                    with self.trava:
                        self.hist.clear()
                    self.K, self.dist = intrinsecos(self.cal, self.cam.nome, q.shape[1::-1], self.cam.foco)
                    self.det.ant, self.tam, self.foco = None, q.shape[1::-1], self.cam.foco
                ini = relogio()
                r = self.vista and self.vista[1]
                q = self.luz(q, r and r[1], r and r[0][2], novo, self.cfg["clarear"])
                self.det.solto = self.solto
                r = self.det(q, self.K, self.dist)
                falhas = 0
            except Exception as e:  # a IA pode falhar num quadro: recria antes de desistir
                falhas, t = falhas + 1, novo
                self._solta_det()
                if falhas >= 3:
                    self.erro = f"{type(e).__name__}: {e}"
                    break
                continue
            self.ia += .1 * (relogio() - ini - self.ia)
            self.det.custo = self.ia
            if r and novo - self.vigia.t > 2:
                self.vigia(q, r[1] / q.shape[1::-1], r[0][2], novo)
            if t:
                self.fps += .1 * (1 / max(novo - t, 1e-3) - self.fps)
            t = novo
            if r:
                with self.trava:
                    self.hist.append((t, r[0]))
            self.vista, self.formas = (q, r), self.det.formas and (novo, self.det.formas)
        self._solta_det()

    def _solta_det(self):
        det, self.det = self.det, None
        try:
            if det:
                det.fecha()
        except Exception:
            pass

    def quadro(self):
        """(imagem, pontos de 0 a 1, confiança) do último quadro analisado."""
        if self.vista is None:
            return None
        q, r = self.vista
        return (q, r[1] / q.shape[1::-1], r[0][2]) if r else (q, None, None)

    def historico(self, k=None):
        with self.trava:
            return [self.hist[i] for i in range(max(0, len(self.hist) - k) if k else 0, len(self.hist))]

    def fecha(self):
        self.cam.fecha()
        self.th.join(3)


class Leitor:
    """Junta as câmeras: triangula quando as duas veem e segue com qualquer uma delas quando a outra perde."""

    def __init__(self, rs, ext, atraso, tronco=False):
        self.anc = list(n.OMBRO if tronco else n.QUADRIL)  # sentado, o quadril é chute
        self.rs, self.ext, self.atraso, self.t = rs, ext, atraso, 0.
        self.ajuste = [(1., np.zeros(3)), (1., np.zeros(3))]
        self.zfiltro = n.OneEuro(.5, .4)
        self.elos = None  # comprimento dos ossos da pessoa, depois de calibrar
        self.k_mao, self.zmao, self.razao = [1., 1.], [n.OneEuro(1., .8), n.OneEuro(1., .8)], [None, None]
        self.puxa, self.longe = {}, {}  # (câmera, mão): a última correção, a última distância até o ombro, e quando foi

    def _maos(self, i, r, m):
        """Corrige a distância das mãos: a pose sozinha encolhe o braço apontado para a câmera."""
        uv, _, c = r
        for l, k in enumerate(n.MAO):
            p, f = n.PULSO[l], slice(k, k + 21)
            self.razao[l] = None
            if c[k] < .7:  # os dedos sumiram: a correção sai aos poucos, senão a mão vai e volta a cada quadro borrado
                d, quando = self.puxa.get((i, l), (0., -9.))
                d = d * np.clip(1.5 - (self.t - quando), 0, 1)
                m[f] += d
                m[p] = m[p] + d
                continue
            zp, zm, zo = m[p, 2], n.z_mao(uv[f], m[f]), m[n.OMBRO[l], 2]
            if not .15 < zm < 12:
                continue
            if not i:
                self.razao[l] = zp / zm  # na calibração, com os braços relaxados, isto dá a escala da mão da pessoa
            zm *= self.k_mao[l]
            pm, pp = 1 / (.025 * zm) ** 2, 1 / .12 ** 2  # confiança: a mão erra em proporção à distância; a pose, ~12 cm
            pm *= zm < zp  # o erro conhecido da pose é encolher o alcance para a frente; para trás, vale só ela
            o, u = m[n.OMBRO[l]], np.array([*uv[k], 1.])
            L = 1.66 * np.linalg.norm(m[n.OMBRO[0]] - m[n.OMBRO[1]])  # braço inteiro, pela largura dos ombros
            meio, folga = (o @ u) / (u @ u), L * L - np.sum(np.cross(o, u) ** 2) / (u @ u)
            zm = max(zm, min(zp, meio - np.sqrt(max(folga, 0) / (u @ u))))  # mais perto que isto o braço não alcança
            z = zo + self.zmao[l](np.array([[(pm * zm + pp * zp) / (pm + pp) - zo, 0, 0]]), self.t)[0, 0]
            novo = np.array([*uv[k] * z, z])  # sobre o raio da câmera: na imagem a mão continua onde foi vista
            m[f] += novo - m[k]
            self.puxa[i, l] = novo - m[p], self.t
            m[p] = novo
        for l, k in enumerate(n.MAO):  # a distância é o que a câmera menos vê: salto que braço nenhum dá é erro de leitura
            p, zo, vista = n.PULSO[l], m[n.OMBRO[l], 2], c[k] >= .7
            z = m[p, 2] - zo
            if (i, l) in self.longe:
                u, quando = self.longe[i, l]
                dt = self.t - quando
                z = u + np.clip((z - u) * (1 if vista else 1 - np.exp(-9.4 * dt)), *np.array([-1, 1]) * (3. if vista else 2.) * dt)
            self.longe[i, l] = z, self.t
            d = m[p] * ((zo + z) / m[p, 2] - 1)
            m[k:k + 21] += d
            m[p] = m[p] + d
        return m

    def _so_uma(self, i, r):
        m = n.mono(*r)
        if self.elos is not None:
            m = n.alonga(r[0], m, r[2], self.elos / (self.ajuste[i][0] if self.ext else 1.))
        m = self._maos(i, r, m)
        quad = m[self.anc].mean(0)
        if self.ext is None:  # distância até a câmera é o eixo mais ruidoso com uma vista só: filtro extra só nela
            z = quad[2]
            zf = self.zfiltro(np.array([[z, 0, 0]]), self.t)[0, 0]
            return m + quad * (zf / z - 1)
        if i:
            m = (m - np.ravel(self.ext["t"])) @ np.asarray(self.ext["R"])
        quad = m[self.anc].mean(0)
        k, d = self.ajuste[i]  # aprendido enquanto as duas viam: a troca não faz o avatar pular
        return (m - quad) * k + quad + d

    def _aprende(self, a, b, P):
        a_, b_ = ([n.OMBRO[0]], [n.OMBRO[1]]) if self.anc == list(n.OMBRO) else (list(n.OMBRO), list(n.QUADRIL))
        tam = lambda x: np.linalg.norm(x[a_].mean(0) - x[b_].mean(0))
        for i, r in enumerate((a, b)):
            m = n.mono(*r)
            if i:
                m = (m - np.ravel(self.ext["t"])) @ np.asarray(self.ext["R"])
            k, d = self.ajuste[i]
            self.ajuste[i] = (k + .1 * (np.clip(tam(P) / tam(m), .5, 2) - k),
                              d + .1 * (P[self.anc].mean(0) - m[self.anc].mean(0) - d))

    def __call__(self):
        """Leitura nova: (t, pontos na câmera A, conf, fração medida) ou None."""
        agora = relogio()
        hs = [r.historico(12) for r in self.rs]
        vivas = [bool(h) and agora - h[-1][0] < .4 for h in hs]
        if self.ext and all(vivas):
            t = min(hs[0][-1][0], hs[1][-1][0] - self.atraso)
            if t <= self.t:  # nada novo: não refazer a conta
                return None
            a, b = n.interpola(hs[0], t), n.interpola(hs[1], t + self.atraso)
            if a and b:
                P, conf, med = n.funde(a, b, self.ext)
                if med > .5:
                    self._aprende(a, b, P)
                self.t = t
                return t, P, conf, med
        for i, (h, viva) in enumerate(zip(hs, vivas)):
            if viva and (i == 0 or self.ext):
                t = h[-1][0] - (self.atraso if i else 0.)
                if t <= self.t:
                    return None
                self.t = t
                return t, self._so_uma(i, h[-1][1]), h[-1][1][2].copy(), 0.
        return None


def explica(erro):
    """Erro técnico -> o que fazer."""
    e = erro.lower()
    for chaves, msg in (
            (("falta o arquivo",), T("Falta um arquivo do programa. Instale de novo.")),
            (("memoryerror", "insufficient memory", "outofmemory"), T("Sem memória. Feche outros programas ou use o modelo leve em Configurações.")),
            (("no space", "errno 28"), T("Disco cheio. Libere espaço e tente de novo.")),
            (("permission", "errno 13", "acesso negado"), T("Sem permissão para gravar na pasta do programa. Instale em outra pasta.")),
            (("winerror 100", "errno 10", "socket"), T("O envio local foi bloqueado. Libere o VBT-Motion no firewall ou no antivírus."))):
        if any(c in e for c in chaves):
            return T(msg)
    return T("Erro inesperado. Se repetir, use Ajuda, Copiar relatório de erro, e abra uma issue no GitHub.")


# ---------- uso normal ----------

def virada(cfg, c):
    """Como a pessoa pôs a imagem desta câmera: mudou, a calibração não vale mais."""
    g = cfg["giros"].get(str(c))
    return (f" girada {g}" if g else "") + (" espelhada" if str(c) in cfg["espelhos"] else "")


def ext_de(cal, cfg, rs):
    """(extrínsecas, aviso): só valem com estas câmeras, nesta ordem e resolução."""
    if len(rs) < 2:
        return None, None
    if not cal.get("ext"):
        return None, T("Falta calibrar as duas câmeras. Só a primeira em uso.")
    if cal.get("ordem") != [str(f) for f in cfg["cameras"]]:
        return None, T("A calibração é de outras câmeras. Só a primeira em uso.")
    if cal.get("viradas", v := [virada(cfg, c) for c in cfg["cameras"]]) != v:
        return None, T("Uma imagem foi girada depois da calibração. Calibre de novo. Só a primeira em uso.")
    if any(cal["cameras"][str(f)]["tamanho"] != list(r.tam) for f, r in zip(cfg["cameras"], rs)):
        return None, T("A resolução mudou desde a calibração. Só a primeira em uso.")
    return cal["ext"], None


FALTA = {**dict.fromkeys(n.OMBRO, "os ombros"), **dict.fromkeys(n.TORNOZELO, "os pés"), **dict.fromkeys(n.QUADRIL, "o quadril"), n.ORELHA_E: "a cabeça", n.ORELHA_D: "a cabeça"}


class Calibrador:
    """Contagem regressiva e coleta da pose neutra."""

    def __init__(self, espera, modo):
        self.ini, self.am, self.ruins, self.bip, self.maos = relogio() + espera, [], [], None, [[], []]
        self.pts = [i for i in FALTA if modo == "completo" or FALTA[i] not in ("os pés", "o quadril")]
        self.firmes = list(n.OMBRO + (n.QUADRIL if modo == "completo" else ()))

    def falta(self):
        return self.ini - relogio()

    def bipa(self):
        s = int(np.ceil(self.falta()))
        if s != self.bip and s > 0:
            self.bip = s
            som("conta")

    def poe(self, P, conf, med):
        if self.falta() < 0:
            ruins = {FALTA[i] for i in self.pts if conf[i] < .5}
            if ruins:
                self.ruins.append(ruins)
            else:
                self.am.append((P, med))

    def fim(self, corpo, cfg):
        """None enquanto coleta; depois (deu certo, mensagem)."""
        if self.falta() > -1.5:
            return None
        if len(self.am) < 8:
            quem = ", ".join(T(x) for x in sorted(set().union(*self.ruins))) if self.ruins else T("ninguém")
            return False, T("Faltou na imagem: {quem}. Ajuste a posição e tente de novo.", quem=quem)
        Ps, medido = np.array([a[0] for a in self.am]), np.mean([a[1] for a in self.am]) > .3
        if np.std(Ps[:, self.firmes], 0).max() > (.03 if medido else .06):
            return False, T("Houve movimento na medida. Fique parado e tente de novo.")
        alt = corpo.calibra(np.median(Ps, 0), medido)
        if medido and abs(alt / cfg["altura"] - 1) > .1:
            return True, T("Altura medida: {medida} m. Informada: {altura} m. Confira o tamanho do quadrado do tabuleiro.", medida=dec(alt, 2), altura=dec(cfg["altura"], 2))
        if cfg["destino"] == "vmc":
            return True, T("Pose calibrada. No outro programa, receba VMC na porta {porta}.", porta=vmc_vale(cfg["vmc_para"])[1])
        fim = T("Pose calibrada. Agora calibre o corpo no jogo (no VRChat, Calibrate FBT).") if cfg["modo"] == "completo" else T("Pose calibrada.")
        return True, fim + (" " + T("Gire o tronco e continue olhando a tela.") if cfg["virar"] == "corpo" and not tampado(cfg) else "")


class Motor:
    """Sessão de uso: lê as câmeras (ou um boneco de teste) e transmite. Roda em thread própria; a janela só observa e pede."""

    def __init__(self, cfg, boneco=False):
        if not boneco:
            batiza(cfg)
        self.cfg, self.boneco, self.pedidos, self.viva = cfg, boneco, deque(), True
        self.cal, self.aviso = le(CAL, {})
        self.entrada, self.rosto, self.neutros, self.t_rosto = None, None, [], 0.
        self.rs, self.corpo, self.d, self.erro, self.calib, self.sincr = [], n.Corpo(cfg), None, None, None, None
        self.sensores = self.cel = self.saida = None
        self.conforto = Conforto(cfg)
        self.acoes, self.osc, self.gesto_ant, self.t_corpo = Acoes(cfg, self.pede, lambda: som("gesto")), None, {}, 0.
        self.grava, self.descanso = None, relogio()
        self.pausa, self.medida, self.conf, self.vmt, self.ultimo, self.P, self.ext = False, 0., None, "SEM RESPOSTA", 0., None, None
        self.nasceu = relogio()
        self.th = threading.Thread(target=self._protege, daemon=True)
        self.th.start()

    def pede(self, o_que):
        self.pedidos.append(o_que)

    def fecha(self):
        self.viva = False
        self.th.join(8)

    def _protege(self):
        saida, cfg = None, self.cfg
        try:
            saida = cria_saida(cfg, self.pede)
            self.saida = saida.saida
            self.entrada, self.osc = saida.entrada, socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            if not self.boneco:
                self.sensores = self.corpo.sensores = Sensores(cfg, self.pede)
                servidor_celular(cfg)
                self._pega_celular(saida)
                if cfg["rosto"] and not tampado(cfg):
                    self.rosto = Rosto()
                    self.rosto.neutro = self.cal.get("rosto", {})
                self.rs = [Rastreador(f, self.cfg, self.cal) for f in self.cfg["cameras"]]
            self._loop(saida)
        except Exception as e:
            self.erro = f"{type(e).__name__}: {e}"
        finally:
            if saida:
                saida.para()
            for r in self.rs:
                r.fecha()
            if self.cel:
                self.cel.sensores, self.cel.pede = None, lambda x: None
            for x in filter(None, (self.rosto, self.sensores)):
                x.fecha()
            if self.osc:
                self.osc.close()

    def _pega_celular(self, saida):
        """O servidor dos celulares pode nascer ou ser trocado com a câmera já aberta, pela tela Ligar o celular."""
        self.cel, self.corpo.cabeca_fora = CEL, None
        saida.mandos = saida.cabeca = lambda: None
        if CEL:
            CEL.sensores, CEL.pede = self.sensores, self.pede
            saida.mandos = CEL.mandos
            if self.cfg["headset"] and self.cfg["destino"] == "steamvr":
                saida.cabeca = self.corpo.cabeca_fora = CEL.cabeca

    def _parametro(self, nome, valor):
        """Parâmetro do avatar, para onde o VRChat estiver rodando."""
        try:
            self.osc.sendto(sai.parametro(nome, valor), (ip_vrchat(self.cfg), sai.VRCHAT))
        except OSError:
            pass

    def t_hmd(self):
        """Há quantos segundos o SteamVR informou a posição do headset."""
        return relogio() - getattr(self.saida, "t_hmd", -1e9)

    def maos_chegam(self):
        """O SteamVR devolveu a posição das duas mãos agora há pouco?"""
        return hasattr(self.saida, "eco") and self.saida.chega()

    def _recentra(self, saida):
        """A pessoa está olhando para onde o tronco aponta: cabeça, headset e trackers passam a concordar com isso."""
        yaw = self.corpo.giros.get("peito", 0.)
        if self.corpo.cabeca_fora:
            self.cel.recentra(yaw)
        elif not tampado(self.cfg):
            self.corpo.recentra()
        saida.recentra(yaw)
        self.conforto.zera(self.corpo)

    def _corpo(self, saida, P, conf, t, agora):
        """Uma leitura nova: corpo, gestos e tudo o que sai a partir deles."""
        corpo = self.corpo
        d = corpo(P, conf, t)
        self.acoes(d, corpo, self.rosto.v if self.rosto and agora - self.rosto.visto < .4 else None, t)  # mesmo em pausa: um gesto pode ser o de voltar
        if self.cel and corpo.cabeca_fora and conf[[n.ORELHA_E, n.ORELHA_D]].min() > .6:
            self.cel.corrige(corpo.yaw, min(t - self.t_corpo, .2))
        self.t_corpo = t
        if self.pausa:
            return
        self.conforto(d, corpo, t)
        self.d = d
        saida.novo(t, d)
        g = self.grava
        if g:
            g(corpo, t)
        if self.sensores:
            self.sensores.custom(corpo, agora, self._parametro)
        if self.cfg["vmc"] or self.cfg["destino"] == "vmc":
            for b in sai.pacotes_vmc(corpo, t, self.rosto.v if self.rosto else {}):
                try:
                    self.osc.sendto(b, vmc_vale(self.cfg["vmc_para"]))
                except OSError:  # o outro PC saiu da rede: o jogo daqui continua
                    break
        for lado, p in zip("ED", self.acoes.poses):
            v, (ant, quando) = NUMERO.get(p, 0), self.gesto_ant.get(lado, (None, 0.))
            if v != ant or agora - quando > 1:
                self.gesto_ant[lado] = v, agora
                self._parametro("MocapGesto" + lado, v)

    def _face(self, agora):
        """Manda o rosto da câmera que o viu por último; na calibração, aprende o rosto parado."""
        f = max((r.formas for r in self.rs if r.formas), key=lambda f: f[0], default=None)
        if f and f[0] > self.t_rosto:
            self.t_rosto = f[0]
            if self.calib and self.calib.falta() < 0:
                self.neutros.append(f[1])
            if not self.pausa:
                self.rosto.envia(f[1])
        elif agora - self.rosto.visto > .5:
            self.rosto.solta()

    def _guarda(self):
        try:
            grava(CAL, self.cal)
        except OSError as e:
            self.aviso = T("A calibração não foi salva: {motivo}", motivo=e.strerror)

    def _loop(self, saida):
        corpo, cfg, cal, leitor, tams, checou, maos_alto = self.corpo, self.cfg, self.cal, None, None, 0., None
        t0 = relogio()
        if self.boneco:
            corpo.carrega(dict(R=np.eye(3), t=np.zeros(3), P=n.boneco(parado=True)))
        while self.viva:
            agora = relogio()
            erro = saida.erro or next((f"câmera {nome_da(r.cam.nome)}: {r.erro}" for r in self.rs if r.erro), None)
            if erro:
                raise RuntimeError(erro)
            if agora - checou > .5:
                self.vmt, checou = saida.vmt(), agora
                if CEL is not self.cel and not self.boneco:
                    self._pega_celular(saida)
            if self.boneco:
                self.P, self.conf, self.ultimo = n.boneco(agora - t0), np.ones(n.N), agora
                self._corpo(saida, self.P, self.conf, agora, agora)
                self._atende(saida, agora, None, corpo)
                time.sleep(1 / 40)
                continue
            for r in self.rs:
                r.solto = not corpo.pronto or bool(self.calib)
            novos = [r.tam for r in self.rs]
            if novos != tams and novos and novos[0]:  # a segunda câmera pode chegar depois, ou nunca
                tams = novos
                self.ext, aviso = ext_de(cal, cfg, self.rs) if all(novos) else (None, None)
                self.aviso = aviso or self.aviso
                leitor = Leitor(self.rs, self.ext, cal.get("atraso", 0.), corpo.tronco)
                leitor.k_mao = cal.get("k_mao", [1., 1.])
                self.chave = ["v5", cfg["modo"], cfg["altura"], bool(self.ext), *(f"{c}{virada(cfg, c)}" for c in cfg["cameras"])]
                if cal.get("corpo", {}).get("chave") == self.chave:
                    corpo.carrega(cal["corpo"])
                    leitor.elos = np.array(corpo.estado["elos"])
                    self.aviso = self.aviso or T("Pose da última vez. Se a câmera mudou de lugar, calibre de novo.")
                else:
                    corpo.pronto = False
            if self.rosto:
                self._face(agora)
            lt = leitor and leitor()
            if lt:
                t, P, conf, self.medida = lt
                self.conf, self.ultimo = conf, agora
                if self.calib:
                    self.calib.poe(P, conf, self.medida)
                    for lista, x in zip(self.calib.maos, leitor.razao):
                        if x and self.calib.falta() < 0:
                            lista.append(x)
                elif not corpo.pronto:  # longe do teclado: levantar as duas mãos também começa a calibração
                    tem = [n.PULSO[l] for l, s in enumerate("ed") if "braco_" + s not in cfg["ausentes"]]
                    alto = conf[tem].min() > .5 and P[tem, 1].max() < P[[n.OLHO_E, n.OLHO_D], 1].min() - .1
                    maos_alto = (maos_alto or agora) if alto else None
                    if maos_alto and agora - maos_alto > 1.2:
                        maos_alto = None
                        self.pede("calibrar")
                if corpo.pronto:
                    self._corpo(saida, P, conf, t, agora)
            elif agora - self.ultimo > .4:  # ninguém na imagem: não deixar botão preso
                saida.solta()
            self._atende(saida, agora, leitor, corpo)
            if cfg["descanso_min"] and agora - self.descanso > 60 * cfg["descanso_min"]:
                self.descanso, self.aviso = agora, T("{m:.0f} minutos de jogo. Hora de água e de esticar o corpo", m=cfg["descanso_min"])
                som("centro")
            time.sleep(.002)

    def _atende(self, saida, agora, leitor, corpo):
        """Pedidos da janela, calibração de pose e sincronia."""
        if self.calib:
            self.calib.bipa()
            fim = self.calib.fim(corpo, self.cfg)
            if fim:
                ok, self.aviso = fim
                if ok:
                    leitor.elos = np.array(corpo.estado["elos"])
                    corpo.giros = {}  # acabou de calibrar olhando para a frente
                    self._recentra(saida)
                    ks = [float(np.clip(np.median(x), .85, 1.15)) if len(x) > 5 else None for x in self.calib.maos]
                    leitor.k_mao = self.cal["k_mao"] = [k or ks[1 - l] or 1. for l, k in enumerate(ks)]  # sem ver uma, vale a outra
                self.calib = None
                som("certo" if ok else "errado")
                for r in self.rs if ok else ():
                    r.vigia.zera()
                if ok and self.rosto and len(self.neutros) > 5:
                    self.rosto.neutro = self.cal["rosto"] = {k: float(np.median([f[k] for f in self.neutros])) for k in self.neutros[0]}
                if ok:
                    self.cal["corpo"] = {**corpo.estado, "chave": self.chave}
                    self._guarda()
        if self.sincr and agora > self.sincr[0]:
            if self.sincr[1] is None:  # leva ~1,5 s: em outra thread para o avatar não congelar
                self.sincr = (self.sincr[0], ThreadPoolExecutor(1).submit(
                    n.estima_atraso, self.rs[0].historico(), self.rs[1].historico(), self.ext))
            elif self.sincr[1].done():
                v = self.sincr[1].result()
                self.aviso = T("Não sincronizou. Mexa os braços à vista das duas câmeras e tente de novo.")
                if v is not None:
                    leitor.atraso = self.cal["atraso"] = v
                    self._guarda()
                    self.aviso = T("Câmeras sincronizadas ({ms} ms).", ms=f"{v * 1000:+.0f}")
                som("certo" if v is not None else "errado")
                self.sincr = None
        while self.pedidos:
            p = self.pedidos.popleft()
            if p == "calibrar" and leitor:
                self.calib, self.aviso, self.neutros = Calibrador(self.cfg["contagem_s"], self.cfg["modo"]), None, []
            elif p == "recentrar" and corpo.pronto:
                self._recentra(saida)
                som("centro")
            elif p == "cancelar":
                self.calib = self.sincr = None
            elif p == "sincronizar" and self.ext:
                self.sincr, self.aviso = (agora + 6, None), None
            elif p == "pausar":
                self.pausa = saida.pausado = not self.pausa
                if self.pausa:
                    saida.solta()

    def tempos(self):
        """Para o relatório: onde vai o tempo de cada câmera."""
        return [f"VMT: {self.vmt}, mãos no SteamVR: {self.maos_chegam()}"] + [f"câmera {r.cam.nome}: {r.tam}, {r.fps:.0f} fps, IA {r.ia * 1000:.0f} ms, da imagem ao envio {1000 * (r.ia + 1 / max(r.fps, 1) / 2):.0f} ms em média" for r in self.rs]

    # --- o que a janela mostra
    def contagem(self):
        return int(np.ceil(self.calib.falta())) if self.calib and self.calib.falta() > 0 else None

    def quadros(self):
        if self.boneco:
            if self.P is None:
                return []
            p = self.P
            return [(None, np.stack([.5 + p[:, 0] / 3.4, .97 - p[:, 1] / 1.9], 1), self.conf)]
        return [r.quadro() for r in self.rs]

    def _gravando(self):
        return T("Gravando"), T("{s:.0f} segundos. Para parar: Mocap, Parar e salvar a gravação.", s=self.grava.segundos())

    def situacao(self):
        """(estado, título curto para ler de longe, detalhe para ler de perto)"""
        agora = relogio()
        if self.erro:
            return "erro", T("O rastreamento parou"), explica(self.erro)
        if self.boneco:
            if self.pausa:
                return "pausa", T("Pausado"), T("O boneco parou.")
            if self.grava:
                return "teste", *self._gravando()
            if self.cfg["destino"] == "vmc":
                return "teste", T("Teste sem câmera"), T("O avatar deve acenar e mexer os dedos no outro programa.")
            if por_osc(self.cfg):
                return "teste", T("Teste sem câmera"), T("No VRChat, com o OSC ligado e o corpo calibrado, quadril e pés devem se mexer.")
            if self.vmt != "OK":
                return "teste", T("Teste sem câmera"), T("Falta algo no SteamVR. Veja ao lado.")
            return "teste", T("Teste sem câmera"), T("No SteamVR, os trackers do corpo devem se mexer.") if self.cfg["destino"] == "headset_pc" else T("No SteamVR, a visão, as mãos e os dedos devem se mexer.")
        if not self.rs or not self.rs[0].tam or not any(r.cam.conectada for r in self.rs):
            caiu = self.rs and self.rs[0].tam
            if caiu or (self.rs and self.rs[0].cam.falhas):
                sem = [r.cam for r in self.rs if not r.cam.conectada] or [self.rs[0].cam]
                return "camera", T("Câmera sem imagem"), (T("No celular, abra o VBT-Motion e toque em Câmera.") if str(sem[0].nome).startswith("celular/")
                                                         else T("{nome}: confira o cabo. Com o Iriun, abra-o no celular e no PC.", nome=nome_da(sem[0].nome)))
            return "espera", T("Abrindo a câmera"), T("Leva alguns segundos.")
        if self.calib:
            if self.calib.falta() > 0:
                return "conta", (T("Em pé, reto") if self.cfg["modo"] == "completo" else T("Reto")) + (T(", de frente para a câmera") if tampado(self.cfg) else T(", olhando o monitor")), T("Braços relaxados, corpo inteiro na imagem.") if self.cfg["modo"] == "completo" else T("Cabeça e ombros na imagem.")
            return "conta", T("Parado"), T("Não se mexa.")
        if self.sincr:
            return "conta", T("Suba e desça os braços"), T("Até ouvir o som.")
        if not self.ultimo:
            return "ninguem", T("Entre na imagem"), T("Fique de frente para a câmera.")
        if self.pausa:
            return "pausa", T("Pausado"), T("Avatar parado, botões soltos.")
        if agora - self.ultimo > .6:
            return "ninguem", T("Você saiu da imagem"), T("Botões soltos. Volte para a frente da câmera.")
        if not self.corpo.pronto:
            return "calibrar", T("Falta calibrar a pose"), self.aviso or T("No seu lugar, levante as duas mãos acima da cabeça, ou clique em Calibrar pose.")
        if any(r.vigia.mexeu for r in self.rs):
            return "mexeu", T("A câmera saiu do lugar"), (T("Calibre de novo em Câmeras, Calibrar as duas câmeras.") if self.ext else T("Ponha a câmera de volta ou calibre a pose."))
        if self.grava:
            return "ativo", *self._gravando()
        if {"pe_e", "joelho_e"} & set(self.corpo.nomes) and self.conf[list(n.TORNOZELO)].min() < .3:
            return "aviso", T("Pés fora da imagem"), T("Afaste-se, incline a câmera para baixo ou use Jogar sentado.")
        return "ativo", T("Rastreando"), self.aviso or ""


class Procura:
    """Sessão que abre cada câmera para o usuário escolher pela imagem."""

    def __init__(self, cfg, total=6):
        batiza(cfg)
        self.achadas, self.fim, self.viva, self.atual, self.total = [], False, True, 0, total
        self.th = threading.Thread(target=self._loop, args=(cfg,), daemon=True)
        self.th.start()

    def _loop(self, cfg):
        servidor_celular(cfg)
        fontes = (list(aparelhos()) or list(range(self.total)))[:self.total]
        self.total = len(fontes)
        for i, f in enumerate(fontes):
            if self.viva:
                self.atual = i
                self._prova(f, cfg)
        self.fim = True
        while self.viva:  # o celular pode chegar a qualquer momento
            for x in CEL.cameras() if CEL else ():
                if f"celular/{x.id}" not in [a["id"] for a in self.achadas]:
                    self._prova(f"celular/{x.id}", cfg)
            time.sleep(.2)

    def _prova(self, i, cfg):
        c, lim = Camera(i, cfg), relogio() + 6
        while c.t == 0 and not c.falhas and relogio() < lim and self.viva:
            time.sleep(.02)
        if c.t:
            ini, k, ult = relogio(), 0, c.t
            while relogio() - ini < 1.2 and self.viva:
                novo = c.espera(ult, .3)[1]
                k, ult = k + (novo > ult), novo
            img = Luz()(c.quadro, None, None, relogio(), cfg["clarear"])
            self.achadas.append(dict(id=i, img=img, fps=k / 1.2, escura=img.mean() < 60))
        c.fecha()

    def fecha(self):
        self.viva = False
        self.th.join(5)

    def quadros(self):
        return []

    def situacao(self):
        if not self.fim:
            return "espera", T("Procurando câmeras"), T("Entrada {i} de {total}", i=self.atual + 1, total=self.total)
        if not self.achadas:
            return "camera", T("Nenhuma câmera encontrada"), T("Ligue uma webcam ou o celular. Feche outros programas que usem a câmera.")
        return "escolher", T("Escolha a câmera"), T("Com duas, marque primeiro a da frente.")


# ---------- calibração das câmeras ----------

def tabuleiro(quadrado=1.):
    return cv2.aruco.CharucoBoard((7, 5), quadrado, quadrado * .75, cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50))


def salva_tabuleiro(destino):
    from PIL import Image
    Image.fromarray(tabuleiro().generateImage((3508, 2480), marginSize=120, borderBits=1)).save(destino, resolution=300)


def acha(det, q):
    """{id do canto: pixel}"""
    c, ids = det.detectBoard(cv2.cvtColor(q, cv2.COLOR_BGR2GRAY))[:2]
    return {} if ids is None else {int(i): p for i, p in zip(np.ravel(ids), np.reshape(c, (-1, 2)))}


LENTE = cv2.CALIB_FIX_K3 | cv2.CALIB_FIX_ASPECT_RATIO | cv2.CALIB_ZERO_TANGENT_DIST  # pixel quadrado e lente centrada: menos para o ruído inventar


def resolve(vistas, tams, quadrado_m, fontes=("0", "1")):
    """vistas: [{cam: {id: px}}]. Devolve o dict de calibração (e as extrínsecas, se houver 2 câmeras)."""
    cantos = np.asarray(tabuleiro(quadrado_m).getChessboardCorners(), np.float32)
    fontes = [str(f) for f in fontes[:len(tams)]]
    cal = dict(cameras={}, ordem=fontes)
    for i, tam in enumerate(tams):
        v = [x[i] for x in vistas if len(x.get(i, {})) >= 8]
        for rodada in (0, 1):
            if len(v) < 8:
                raise ValueError(f"Câmera {i}: só {len(v)} vistas boas (precisa de 8)")
            obj, img = [cantos[list(x)] for x in v], [np.float32(list(x.values())) for x in v]
            K0 = np.array([[.72 * tam[0], 0, tam[0] / 2], [0, .72 * tam[0], tam[1] / 2], [0, 0, 1]])
            rms, K, dist, rv, tv = cv2.calibrateCamera(obj, img, tuple(tam), K0, None, flags=LENTE | cv2.CALIB_USE_INTRINSIC_GUESS)[:5]
            e = [np.sqrt(np.mean(np.sum((cv2.projectPoints(o, a, b, K, dist)[0].reshape(-1, 2) - p) ** 2, 1))) for o, p, a, b in zip(obj, img, rv, tv)]
            boas = [x for x, k in zip(v, e) if k <= max(2.5 * np.median(e), .5)]
            if rodada or len(boas) == len(v) or len(boas) < 8:
                break
            v = boas  # uma vista tremida estraga todas: refaz sem ela
        cal["cameras"][fontes[i]] = dict(K=K.tolist(), dist=dist.ravel().tolist(), tamanho=list(tam), erro_px=float(rms))
    if len(tams) == 2:
        com = [(x, [k for k in x.get(0, {}) if k in x.get(1, {})]) for x in vistas]
        com = [(x, k) for x, k in com if len(k) >= 6]
        if len(com) < 6:
            raise ValueError(f"Só {len(com)} vistas simultâneas nas duas câmeras (precisa de 6)")
        ks = [(np.array(cal["cameras"][i]["K"]), np.array(cal["cameras"][i]["dist"])) for i in fontes]
        pts = [[np.float32([x[i][k] for k in ids]) for x, ids in com] for i in (0, 1)]
        r = cv2.stereoCalibrate([cantos[ids] for _, ids in com], *pts, *ks[0], *ks[1], tuple(tams[0]), None, None,
                                flags=LENTE | cv2.CALIB_USE_INTRINSIC_GUESS)  # as lentes se acertam junto com a posição: erro ~10x menor que uma depois da outra
        for i, k, d in ((0, r[1], r[2]), (1, r[3], r[4])):
            cal["cameras"][fontes[i]] |= dict(K=np.asarray(k).tolist(), dist=np.ravel(d).tolist())
        R = np.asarray(r[5])
        cal["ext"] = dict(R=R.tolist(), t=np.ravel(r[6]).tolist(), erro_px=float(r[0]),
                          angulo=float(np.degrees(np.arccos(np.clip(R[2, 2], -1, 1)))))
    return cal


def salva_cal(cal, cfg):
    """Troca a calibração das câmeras guardando a anterior em .bak."""
    velho, cal["viradas"] = le(CAL, {})[0], [virada(cfg, c) for c in cfg["cameras"]]
    if velho:
        grava(CAL.with_suffix(".bak"), velho)
    if velho.get("ordem") == cal["ordem"]:
        cal.setdefault("atraso", velho.get("atraso", 0.))
    grava(CAL, cal)


class CalibraPessoa:
    """Sessão que descobre a posição das duas câmeras só com a pessoa andando na frente delas. Sem tabuleiro e sem medir nada."""
    META = 20.  # segundos vistos pelas duas

    def __init__(self, cfg):
        self.cfg, self.viva, self.erro, self.nota, self.pronto, self.resultado, self.conta = cfg, True, None, "", False, None, None
        self.cal, self.visto, self.meta = le(CAL, {})[0], 0., self.META
        self.rs = [Rastreador(f, {**cfg, "rosto": False}, self.cal) for f in cfg["cameras"]]
        self.th = threading.Thread(target=self._protege, daemon=True)
        self.th.start()

    def fecha(self):
        self.viva = False
        self.th.join(8)
        for r in self.rs:
            r.fecha()

    def _protege(self):
        try:
            self._loop()
        except Exception as e:
            self.erro = f"{type(e).__name__}: {e}"

    def _loop(self):
        hs, ant = [[], []], relogio()
        while self.viva:
            time.sleep(.1)
            quebrou = next((r.erro for r in self.rs if r.erro), None)
            if quebrou:
                raise RuntimeError(quebrou)
            for h, r in zip(hs, self.rs):
                h += [x for x in r.historico(30) if not h or x[0] > h[-1][0]]
                del h[:-3000]
            agora = relogio()
            juntas = all(h and agora - h[-1][0] < .4 and (h[-1][1][2][list(n.OMBRO + n.QUADRIL + n.TORNOZELO)] > .5).all() for h in hs)
            antes, self.visto = self.visto, self.visto + (agora - ant if juntas else 0.)
            ant = agora
            if int(antes / 5) != int(self.visto / 5):
                som("passo")  # de longe, dá para saber que está andando
            if self.visto < self.meta:
                continue
            self.conta = True
            try:
                r = n.calibra_pessoa(*hs, self.cfg["altura"])
            except ValueError as e:
                self.nota, self.meta, self.conta = str(e), self.visto + 10, None
                som("errado")
                continue
            self._salva(r)
            return

    def _salva(self, r):
        nomes, cams = [str(f) for f in self.cfg["cameras"]], {}
        for nome, x, f in zip(nomes, self.rs, r["focos"]):
            K = np.array(x.K, float)
            K[[0, 1], [0, 1]] *= f
            cams[nome] = dict(K=K.tolist(), dist=np.ravel(x.dist).tolist(), tamanho=list(x.tam), erro_px=float(r["erro"] * K[0, 0]))
        salva_cal(dict(cameras=cams, ordem=nomes, atraso=r["atraso"], ext=dict(R=r["R"], t=r["t"], angulo=r["angulo"], erro_px=float(r["erro"] * cams[nomes[0]]["K"][0][0]))), self.cfg)
        som("certo")
        self.resultado = T("As câmeras estão a {ang:.0f}° e {dist} m uma da outra.", ang=r["angulo"], dist=dec(np.linalg.norm(r["t"])))
        if not 40 <= r["angulo"] <= 100:
            self.resultado += " " + (T("Afaste a segunda uns {ang:.0f}° da primeira e calibre de novo. O melhor é perto de 60°.", ang=60 - r["angulo"]) if r["angulo"] < 60 else
                                     T("Aproxime a segunda uns {ang:.0f}° da primeira e calibre de novo. O melhor é perto de 60°.", ang=r["angulo"] - 60))
        self.pronto = True

    def quadros(self):
        return [r.quadro() for r in self.rs]

    def situacao(self):
        if self.erro:
            return "erro", T("A calibração parou"), explica(self.erro)
        if self.pronto:
            return "feito", T("Câmeras calibradas"), self.resultado
        if any(not r.cam.conectada or not r.tam for r in self.rs):
            return "espera", T("Abrindo as câmeras"), T("Leva alguns segundos.")
        if self.conta:
            return "conta", T("Pode parar"), T("Calculando. Leva alguns segundos.")
        falta = T("Faltam {s:.0f} segundos.", s=max(0, self.meta - self.visto))
        if self.nota:
            return "conta", T("Ande mais um pouco"), f"{self.nota} {falta}"
        return "conta", T("Ande devagar pela sala"), f"{T("Corpo inteiro nas duas imagens, para a frente, para trás e para os lados.")} {falta}"


class CalibraCameras:
    """Sessão que junta vistas do tabuleiro e calcula a posição das câmeras."""
    VISTAS, JUNTAS = 15, 12

    def __init__(self, cfg):
        self.cfg, self.vistas, self.achados, self.viva = cfg, [], {}, True
        self.erro, self.nota, self.pronto, self.resultado = None, "", False, None
        self.cams = [Camera(f, cfg) for f in cfg["cameras"]]
        self.th = threading.Thread(target=self._protege, daemon=True)
        self.th.start()

    def fecha(self):
        self.viva = False
        for c in self.cams:
            c.fecha()
        self.th.join(5)

    def _protege(self):
        try:
            self._loop()
        except Exception as e:
            self.erro = f"{type(e).__name__}: {e}"

    def nums(self):
        return [sum(i in v for v in self.vistas) for i in range(len(self.cams))], sum(len(v) == 2 for v in self.vistas)

    def _loop(self):
        det, ant, desde = cv2.aruco.CharucoDetector(tabuleiro()), None, 0.
        desl = lambda a, b: max((np.linalg.norm(a[i][k] - b[i][k]) for i in a if i in b for k in a[i] if k in b[i]), default=1e9)
        while self.viva:
            qs = [c.quadro for c in self.cams]
            if any(q is None for q in qs):
                time.sleep(.05)
                continue
            achados = {i: a for i, q in enumerate(qs) if len(a := acha(det, q)) >= 8}
            self.achados = achados
            # Só aceita tabuleiro parado: as câmeras não são sincronizadas por hardware.
            agora = relogio()
            if not achados or ant is None or set(achados) != set(ant) or desl(achados, ant) > 3:
                ant, desde = achados or None, agora
            elif agora - desde > .7 and all(desl(achados, v) > 40 for v in self.vistas):
                self.vistas.append(achados)
                self.nota = ""
                som("passo")
            nums, juntas = self.nums()
            if min(nums) >= self.VISTAS and (len(qs) == 1 or juntas >= self.JUNTAS):
                try:
                    cal = resolve(self.vistas, [q.shape[1::-1] for q in qs], self.cfg["quadrado_mm"] / 1000, self.cfg["cameras"])
                except (ValueError, cv2.error):
                    self.nota, self.vistas = T("Vistas insuficientes. Varie mais a inclinação e a distância."), self.vistas[5:]
                    som("errado")
                    continue
                self._salva(cal)
                return
            time.sleep(.01)

    def _salva(self, cal):
        salva_cal(cal, self.cfg)
        som("certo")
        erro = max([c["erro_px"] for c in cal["cameras"].values()] + ([cal["ext"]["erro_px"]] if "ext" in cal else []))
        self.resultado = T("Erro de {erro} px.", erro=dec(erro)) if erro <= 1.5 else T("Erro alto ({erro} px). Refaça com o tabuleiro plano e parado.", erro=dec(erro))
        if "ext" in cal:
            self.resultado += " " + T("Distância entre as câmeras: {dist} m. Confira com uma trena.", dist=dec(np.linalg.norm(cal["ext"]["t"]), 2))
            if not 30 <= cal["ext"]["angulo"] <= 130:
                self.resultado += " " + T("Ângulo entre elas: {ang:.0f}°. O melhor é entre 60° e 100°.", ang=cal["ext"]["angulo"])
        self.pronto = True

    def quadros(self):
        saida = []
        for i, c in enumerate(self.cams):
            if c.quadro is None:
                saida.append(None)
                continue
            tam = c.quadro.shape[1::-1]
            norm = lambda v: np.array(list(v[i].values())) / tam
            saida.append((c.quadro, norm(self.achados) if i in self.achados else None, [norm(v).mean(0) for v in list(self.vistas) if i in v]))
        return saida

    def situacao(self):
        if self.erro:
            return "erro", T("A calibração parou"), explica(self.erro)
        if self.pronto:
            return "feito", T("Câmeras calibradas"), self.resultado
        if any(c.quadro is None for c in self.cams):
            return "espera", T("Abrindo as câmeras"), T("Leva alguns segundos.")
        nums, juntas = self.nums()
        prog = ", ".join(T("câmera {i}: {k} de {total}", i=i + 1, k=min(k, self.VISTAS), total=self.VISTAS) for i, k in enumerate(nums))
        if len(nums) == 2:
            prog += T(", nas duas ao mesmo tempo: {k} de {total}", k=min(juntas, self.JUNTAS), total=self.JUNTAS)
        return "conta", T("Mostre o tabuleiro, parado, até ouvir o som"), self.nota or prog[0].upper() + prog[1:] + "."


# ---------- instalação ----------

VRTO3D_CERTO = dict(use_open_track=True, output_mode="Mono", hmd_x=0.0, hmd_y=0.0, hmd_yaw=0.0, pitch_enable=False, yaw_enable=False)
# Celular na cabeça: um olho em cada metade, imagem quadrada, e os dois olhando reto (convergência longe), porque não é uma TV 3D.
VRTO3D_CELULAR = {**VRTO3D_CERTO, "output_mode": "SbS", "render_width": 1440, "render_height": 1440, "aspect_ratio": 1.0, "fov": FOV, "depth": .063, "convergence": 100.0}
VRTO3D_MONITOR = dict(render_width=1920, render_height=1080, aspect_ratio=1.77778, fov=90.0, depth=.1, convergence=1.0)


def vrto3d_certo(cfg):
    return VRTO3D_CELULAR if cfg["headset"] else VRTO3D_CERTO


def conserta_vrto3d(cfg=PADRAO):
    """Ajusta a configuração do VRto3D para este modo de jogo, guardando a original em .bak."""
    p = pasta_steam() / "config/vrto3d/default_config.json"
    v = json.loads(p.read_text("utf-8-sig"))
    if not p.with_suffix(".bak").exists():
        grava(p.with_suffix(".bak"), v)
    if not cfg["headset"] and v.get("aspect_ratio") == 1.0 and v.get("convergence") == 100.0:  # voltando do celular: desfaz só o que ele mudou
        antes = le(p.with_suffix(".bak"), {})[0]
        v |= {k: antes.get(k, x) for k, x in VRTO3D_MONITOR.items()}
    grava(p, {**v, **vrto3d_certo(cfg)})


def drivers_de(cfg):
    """Os add-ons do SteamVR sem os quais este modo não anda. Com headset de verdade o VRto3D tem de ficar desligado."""
    return ("vmt", "vrto3d") if cfg["destino"] == "steamvr" else ("vmt",)


def parado(sv, nome):
    """O SteamVR desligou este add-on? Ele faz isso sozinho depois de travar (modo seguro)."""
    d = sv.get("driver_" + nome) or {}
    return bool(d.get("blocked_by_safe_mode")) or d.get("enable") is False


def liga_drivers(cfg=PADRAO):
    """Liga de novo os add-ons, guardando a configuração anterior em .bak. Só com o SteamVR fechado: aberto, ele grava por cima."""
    p = pasta_steam() / "config/steamvr.vrsettings"
    sv = json.loads(p.read_text("utf-8-sig"))
    grava(p.with_suffix(".bak"), sv)
    for nome in drivers_de(cfg):
        if parado(sv, nome):
            sv["driver_" + nome] |= dict(enable=True, blocked_by_safe_mode=False)
    grava(p, sv)


def verifica(cfg=PADRAO):
    """{linha: (ok, texto, ação)} da instalação. ok None = não dá para saber aqui."""
    if os.name != "nt":
        return {k: (None, T("só dá para verificar no Windows"), None) for k in ("steamvr", "cabeca", "maos")}
    steam, r = pasta_steam(), {}
    if not steam:
        return dict(steamvr=(False, T("Instale a Steam e o SteamVR"), None), cabeca=(None, T("depende do SteamVR"), None), maos=(None, T("depende do SteamVR"), None))
    try:  # sem CREATE_NO_WINDOW um terminal pisca na tela
        procs = subprocess.run(["tasklist"], capture_output=True, text=True, errors="ignore", timeout=10,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.lower()
    except (OSError, subprocess.SubprocessError):
        procs = ""
    aberto = "vrserver.exe" in procs
    r["steamvr"] = (aberto, T("Aberto") if aberto else T("Fechado"), None if aberto else "abrir_steamvr")
    v = config_vrto3d()
    if not v:
        r["cabeca"] = (False, T("Instale o VRto3D e abra o SteamVR uma vez"), "site_vrto3d")
    else:
        fora = [k for k, x in vrto3d_certo(cfg).items() if v.get(k, x if k in ("hmd_x", "hmd_y", "hmd_yaw", "pitch_enable", "yaw_enable") else None) != x]
        r["cabeca"] = (not fora, T("VRto3D pronto") if not fora else T("VRto3D com ajustes errados"), "conserta_vrto3d" if fora else None)
    drv = le_vrpath().get("external_drivers") or []
    try:
        sv = json.loads((steam / "config/steamvr.vrsettings").read_text("utf-8-sig"))
    except (OSError, ValueError):
        sv = {}
    desligado = (False, T("Desligado no SteamVR. Feche o SteamVR para ligar"), None) if aberto else (False, T("Desligado no SteamVR"), "liga_drivers")
    if v and parado(sv, "vrto3d"):
        r["cabeca"] = desligado
    vmt = [Path(str(x)) for x in drv if "vmt" in str(x).lower()]
    if not vmt:
        r["maos"] = (False, T("Falta o VMT"), "site_vmt")
    elif not any((x / "driver.vrdrivermanifest").exists() for x in vmt):
        r["maos"] = (False, T("A pasta do VMT sumiu. Instale de novo"), "site_vmt")
    elif parado(sv, "vmt"):
        r["maos"] = desligado
    elif "vmt_manager.exe" in procs:
        r["maos"] = (False, T("Feche o VMT Manager"), None)
    elif sv.get("TrackingOverrides"):
        r["maos"] = (False, T("Remova TrackingOverrides do steamvr.vrsettings"), None)
    else:
        r["maos"] = (True, T("VMT instalado"), None)
    return r


def acorda_windows():
    """Impede o Windows de frear o programa atrás do jogo e de apagar a tela sem uso de mouse."""
    if os.name != "nt":
        return
    import ctypes
    try:
        k = ctypes.windll.kernel32
        est = (ctypes.c_ulong * 3)(1, 1 | 4, 0)  # PROCESS_POWER_THROTTLING_STATE: velocidade e resolução do relógio, ambas sem freio
        k.SetProcessInformation(ctypes.c_void_p(-1), 4, ctypes.byref(est), ctypes.sizeof(est))
        k.SetThreadExecutionState(0x80000003)  # contínuo, manter sistema e tela
    except (OSError, AttributeError):
        pass
