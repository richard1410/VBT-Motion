"""O celular, pelo aplicativo ou pela página web: sensor preso no corpo, headset de VR Box com joystick e, no aplicativo, câmera.
Só atende quem leu o QR, que muda a cada vez que o programa abre, ou um aplicativo que já o leu antes."""
import base64
import hashlib
import hmac
import http.server
import ipaddress
import json
import os
import re
import secrets
import socket
import ssl
import struct
import subprocess
import threading
import time
from collections import deque
from pathlib import Path

import cv2
import numpy as np

from idioma import LINGUAS, T
from nucleo import NADA, euler, rot
from rede import Tunel, cabos, redes, responde
from sensores import EIXOS, matriz

AQUI = Path(__file__).parent
PORTA_USB, PORTA = 8765, 8766
FOV = 96.  # graus por olho, na horizontal e na vertical; o VRto3D é ajustado para o mesmo valor
ATRASO_IMAGEM = .045  # entre a rotação chegar ao jogo e aparecer na tela capturada
MAIOR, QUADRO, CONEXOES = 65536, 8 << 20, 8  # maior mensagem de cada papel: só a câmera manda coisa grande
LONGE = (1280, 720, 30)  # pela internet a imagem é menor: a subida do 4G costuma ser curta
CODEC = {b"\2": "h264", b"\3": "vp8"}  # o aplicativo manda H.264; o navegador que não souber manda VP8
PAPEIS = ("sensor", "headset", "camera")
APP = "io.github.richard1410.vbtmotion"
ARQUIVOS = {"/letra.ttf": ("letra/AtkinsonHyperlegibleNext-Regular.ttf", "font/ttf"), **{f"/fig/{k}.webp": (f"poses/celular_{k}.webp", "image/webp") for k in PAPEIS}}
GIRA = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}


def vira(q, giro, espelho):
    """A imagem girada no sentido do relógio e, depois, espelhada."""
    q = cv2.rotate(q, GIRA[giro]) if giro else q
    return cv2.flip(q, 1) if espelho else q


def arruma(giro, espelho, faz):
    """(giro, espelho) depois de girar um quarto, espelhar ou pôr de cabeça para baixo o que a pessoa está vendo."""
    return (giro + dict(girar=270 if espelho else 90, baixo=180, espelhar=0)[faz]) % 360, espelho != (faz == "espelhar")
BOTOES = ("gatilho", "punho", "menu", "pulo")


def certificado(ips, arq):
    """O navegador só libera a câmera e o giroscópio em página segura: faz um certificado próprio. É o mesmo até vencer, ainda que o PC mude de endereço: é por ele que o aplicativo reconhece o PC."""
    from datetime import datetime, timedelta, timezone

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization as ser
    from cryptography.hazmat.primitives.asymmetric import ec
    agora = datetime.now(timezone.utc)
    arq.touch(0o600)
    arq.chmod(0o600)  # a chave é só de quem usa este programa, e não das outras contas do computador
    if arq.stat().st_size:
        try:
            velho = x509.load_pem_x509_certificate(arq.read_bytes())
            if velho.not_valid_after_utc > agora + timedelta(days=7):
                return arq
        except ValueError:
            pass
    k, nome = ec.generate_private_key(ec.SECP256R1()), x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "VBT-Motion")])
    c = (x509.CertificateBuilder().subject_name(nome).issuer_name(nome).public_key(k.public_key()).serial_number(x509.random_serial_number())
         .not_valid_before(agora - timedelta(days=1)).not_valid_after(agora + timedelta(days=365))
         .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(i)) for i in ips]), False).sign(k, hashes.SHA256()))
    arq.write_bytes(k.private_bytes(ser.Encoding.PEM, ser.PrivateFormat.PKCS8, ser.NoEncryption()) + c.public_bytes(ser.Encoding.PEM))
    return arq


def pagina(versao=""):
    """A página do celular com as traduções e a versão deste programa dentro; quem escolhe o idioma é o navegador."""
    textos = json.dumps({k: d["celular"] for k, d in LINGUAS.items()}, ensure_ascii=False).replace("<", "\\u003c")
    return (AQUI / "celular.html").read_text("utf8").replace("LINGUAS = {}", "LINGUAS = " + textos, 1).replace('PC = ""', f'PC = "{versao}"', 1).encode()


def tela_vrto3d():
    """Imagem RGB da janela do VRto3D (os dois olhos lado a lado), ou None se ela não existe."""
    import ctypes
    from PIL import ImageGrab
    u, r = ctypes.windll.user32, (ctypes.c_long * 4)()
    u.FindWindowW.restype = ctypes.c_void_p
    h = u.FindWindowW("VRto3D_PresentWindow", None)
    if not h or not u.GetWindowRect(ctypes.c_void_p(h), ctypes.byref(r)) or r[2] - r[0] < 64:
        return None
    return np.asarray(ImageGrab.grab(tuple(r), all_screens=True))


class Ligacao:
    """Uma página aberta num celular."""

    def __init__(self, sock, leitor):
        self.sock, self.leitor, self.trava = sock, leitor, threading.Lock()
        self.id, self.nome, self.papel, self.visto, self.ping = None, "", "", 0., None
        self.q, self.mandos, self.yaw0, self.voo = deque(maxlen=60), None, None, 0
        self.qualidade, self.enviado = 60, deque(maxlen=4)
        self.video, self.quadro, self.n, self.giro, self.espelho, self.chegou = None, None, 0, 0, False, threading.Condition()
        self.longe = False  # veio pela internet

    def manda(self, dados, tipo=None):
        """Quadro WebSocket do servidor: texto (dict) ou binário (bytes)."""
        b = dados if isinstance(dados, bytes) else json.dumps(dados).encode()
        tipo = tipo or (2 if isinstance(dados, bytes) else 1)
        k = len(b)
        cab = struct.pack(">BB", 128 | tipo, k) if k < 126 else struct.pack(">BBH", 128 | tipo, 126, k) if k < 65536 else struct.pack(">BBQ", 128 | tipo, 127, k)
        with self.trava:
            self.sock.sendall(cab + b)

    def le(self):
        """Próxima mensagem inteira: (tipo, bytes). ConnectionError quando acaba ou vem algo fora da regra."""
        junta, tipo = b"", None
        while True:
            a, b = self._pega(2)
            op, k = a & 15, b & 127
            if not b & 128:
                raise ConnectionError("sem máscara")
            k = struct.unpack(">H", self._pega(2))[0] if k == 126 else struct.unpack(">Q", self._pega(8))[0] if k == 127 else k
            if k + len(junta) > (QUADRO if self.papel == "camera" else MAIOR):
                raise ConnectionError("mensagem grande demais")
            m, d = self._pega(4), self._pega(k)
            d = (np.frombuffer(d, np.uint8) ^ np.resize(np.frombuffer(m, np.uint8), k)).tobytes() if k else b""
            if op == 8:
                raise ConnectionError("fechou")
            if op == 9:
                self.manda(d, 10)
            elif op in (0, 1, 2):
                junta, tipo = junta + d, op or tipo
                if a & 128:
                    return tipo, junta

    def _pega(self, k):
        b = self.leitor.read(k)
        if len(b) < k:
            raise ConnectionError("caiu")
        return b

    @property
    def viva(self):
        return time.perf_counter() - self.visto < (2.5 if self.longe else .5)


class Fonte:
    """A câmera de um celular com a cara de um cv2.VideoCapture."""

    def __init__(self, cel, id):
        self.cel, self.id, self.n = cel, id, 0

    def read(self):
        x = next((x for x in self.cel.cameras() if x.id == self.id), None)
        if not x:
            time.sleep(.08)
            return False, None
        with x.chegou:
            if not x.chegou.wait_for(lambda: x.n != self.n and x.quadro is not None, .1):
                return False, None
            q, self.n, giro, espelho = x.quadro, x.n, x.giro, x.espelho
        q = q.to_ndarray(format="bgr24")  # só aqui, e só o quadro mais novo: converter é o que mais custa
        return True, vira(q, giro, espelho)

    def release(self):
        pass


class Celular:
    def __init__(self, sensores=None, pede=lambda x: None, porta=PORTA, porta_usb=PORTA_USB, tela=tela_vrto3d, pasta=AQUI, versao=""):
        self.sensores, self.pede, self.tela, self.chave, self.viva = sensores, pede, tela, secrets.token_urlsafe(16), True
        self.ligacoes, self.trava, self.aviso, self.imagem = [], threading.Lock(), None, None
        self.html, self.servidores, self.tunel, self.bateu, self.focos = pagina(versao), [], None, 0., {}
        self.camera, self.digital, self.arq = (1920, 1080, 60), "", pasta / "celulares.json"
        try:
            self.pares = {str(k): str(v) for k, v in json.loads(self.arq.read_text("utf8")).items()}  # aparelho -> sha256 da senha que demos a ele
        except (OSError, ValueError, AttributeError):
            self.pares = {}
        for onde, p, seguro in (("127.0.0.1", porta_usb, False), ("0.0.0.0", porta, True)):
            try:
                s = http.server.ThreadingHTTPServer((onde, p), type("P", (_Pagina,), dict(cel=self)))
                s.daemon_threads = True
                if seguro:
                    c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                    arq = certificado(redes()[0] or ["127.0.0.1"], pasta / "celular.pem")
                    c.load_cert_chain(arq)
                    self.digital = base64.urlsafe_b64encode(hashlib.sha256(ssl.PEM_cert_to_DER_cert(re.search("-----BEGIN CERT.+", arq.read_text(), re.S)[0])).digest()).decode().rstrip("=")
                    s.socket = c.wrap_socket(s.socket, server_side=True, do_handshake_on_connect=False)  # na thread da conexão: ninguém trava os outros
            except ImportError:
                self.aviso = T("Falta um componente do celular. Instale o programa de novo.")
                s.server_close()
                continue
            except OSError:
                self.aviso = T("Outra cópia do programa usa a porta do celular. Feche-a e abra de novo.")
                continue
            self.servidores.append(s)
            threading.Thread(target=s.serve_forever, kwargs=dict(poll_interval=.2), daemon=True).start()
        if len(self.servidores) == 2:
            self._ouve(self.servidores[1].server_address[1])
        self.th = threading.Thread(target=self._video, daemon=True)
        self.th.start()

    def _ouve(self, porta):
        u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            u.bind(("0.0.0.0", porta))
        except OSError:  # só serve para achar o PC quando o endereço dele muda
            return u.close()
        threading.Thread(target=responde, args=(self.digital, porta, lambda: self.viva, u), daemon=True).start()

    def url(self, cabo=False):
        """Depois do ponto vai a digital do certificado: com ela o aplicativo sabe que fala com este PC, sem aviso nem pergunta. Em "o", os outros endereços do PC, para ele tentar."""
        ips = redes()[0] or ["127.0.0.1"]
        if cabo:
            ips = cabos() + [x for x in ips if x not in cabos()]
        outros = "?o=" + ",".join(ips[1:]) if ips[1:] else ""
        return f"https://{ips[0]}:{self.servidores[-1].server_address[1]}/{outros}#{self.chave}.{self.digital}" if len(self.servidores) == 2 else ""

    def internet(self, sim=True):
        """Liga ou desliga o caminho pela internet. Não corta quem está filmando por ele."""
        if sim and not self.tunel and self.servidores:
            self.tunel = Tunel(self.servidores[0].server_address[1])
        elif not sim and self.tunel and not any(x.longe for x in list(self.ligacoes)):
            velho, self.tunel = self.tunel, None
            threading.Thread(target=velho.fecha, daemon=True).start()

    def url_internet(self):
        return f"{self.tunel.url}/#{self.chave}" if self.tunel and self.tunel.url else ""

    def cameras(self):
        """Os celulares que estão mandando imagem agora."""
        return [x for x in list(self.ligacoes) if x.papel == "camera" and x.viva and x.quadro is not None]

    def filmem(self, camera):
        """Largura, altura e quadros por segundo que os celulares devem filmar. Mudou: eles ligam de novo, sozinhos, e já vêm no novo."""
        if camera == self.camera:
            return
        self.camera = camera
        with self.trava:
            velhas = [x for x in self.ligacoes if x.papel == "camera"]
        for x in velhas:
            try:
                x.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def esquece(self):
        """Nenhum aplicativo entra mais sem ler o QR."""
        self.pares = {}
        self.arq.unlink(missing_ok=True)

    def cabo(self, roda=subprocess.run):
        """Para quem já tem o adb: abre o aplicativo, ou a página, no Android ligado por USB, sem ancoragem. -> "" ou o que a pessoa precisa fazer."""
        porta = self.servidores[0].server_address[1]

        def adb(*x):
            r = roda(["adb", *x], capture_output=True, text=True, timeout=15, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return not r.returncode and "Error" not in f"{r.stdout}{r.stderr}"  # o am devolve 0 mesmo quando não acha quem abra
        abre = "shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", f"'http://localhost:{porta}/#{self.chave}'"
        try:
            if not adb("reverse", f"tcp:{porta}", f"tcp:{porta}") or not (adb(*abre, "-p", APP) or adb(*abre)):
                return T("O celular não apareceu. Ligue a depuração USB nas opções do desenvolvedor, aceite o aviso na tela dele e tente de novo.")
        except (OSError, subprocess.SubprocessError):
            return T("O celular não respondeu. Tire e ponha o cabo.")
        return ""

    def fecha(self):
        self.viva = False
        if self.tunel:
            self.tunel.fecha()
        for s in self.servidores:
            s.shutdown()
            s.server_close()
        for x in list(self.ligacoes):
            try:
                x.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        self.th.join(2)

    # --- conversa com a página
    def atende(self, x):
        """Uma página conectada, até ela sair."""
        tipo, b = x.le()
        oi = json.loads(b)
        x.id, resumo = str(oi.get("id", "")), lambda v: hashlib.sha256(str(v).encode()).hexdigest()
        leu = hmac.compare_digest(str(oi.get("chave", "")).encode(), self.chave.encode())
        if not leu and not hmac.compare_digest(resumo(oi.get("par", "")), self.pares.get(x.id, "")):
            x.manda({"erro": "chave"})
            return
        if not re.fullmatch(r"[a-z0-9]{8,32}", x.id):
            return
        x.papel = oi["papel"] if oi.get("papel") in PAPEIS else "sensor"
        if x.papel == "camera":
            try:
                import av
            except ImportError:
                x.manda({"erro": "camera"})
                return
            x.video = {}
        pede = LONGE if x.longe and np.prod(self.camera) > np.prod(LONGE) else self.camera
        oi_dele = {"ok": 1, "fov": FOV, "camera": pede, "longe": int(x.longe)}
        if leu and oi.get("app") and not x.longe:  # da próxima vez, este aplicativo entra sem ler o QR
            oi_dele["par"] = secrets.token_urlsafe(24)
            self.pares = {**dict(list(self.pares.items())[-19:]), x.id: resumo(oi_dele["par"])}
            self.arq.write_text(json.dumps(self.pares), "utf8")
        x.nome, x.visto = T("Celular {id}", id=x.id[:4].upper()), time.perf_counter()
        with self.trava:
            velhas = [y for y in self.ligacoes if y.id == x.id or x.papel == y.papel == "headset"]  # reabriu a página: vale a nova
            if len(self.ligacoes) - len(velhas) >= CONEXOES:
                return
            self.ligacoes = [y for y in self.ligacoes if y not in velhas] + [x]
        for y in velhas:
            try:
                y.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        x.manda(oi_dele)
        while self.viva:
            tipo, b = x.le()
            self.recebe(x, tipo, b, time.perf_counter())

    def recebe(self, x, tipo, b, t):
        x.visto = t
        if tipo == 2:
            if x.video is not None and b[:1] in CODEC:
                import av
                x.manda({"v": 1})  # o celular mede o atraso por aqui, e baixa a qualidade antes de ele crescer
                if b[:1] not in x.video:
                    x.video = {b[:1]: av.CodecContext.create(CODEC[b[:1]], "r")}
                    x.video[b[:1]].thread_count = 1  # com mais, ele segura quadros para dividir o trabalho
                try:
                    qs = x.video[b[:1]].decode(av.Packet(b[1:]))
                except av.FFmpegError:  # começou no meio ou veio um pedaço ruim: o próximo quadro inteiro conserta
                    return
                if qs:
                    with x.chegou:
                        x.quadro, x.n = qs[-1], x.n + 1
                        x.chegou.notify_all()
            elif len(b) == 17 and b[0] == 1:
                q = struct.unpack("<4f", b[1:])
                R = EIXOS @ matriz(*q)
                x.q.append((t, q, R))
                if x.yaw0 is None:
                    x.yaw0 = euler(R)[0]
                if x.papel == "sensor" and self.sensores:
                    self.sensores.celular("celular/" + x.id, x.nome, R, t)
            return
        m = json.loads(b)
        if not isinstance(m, dict):
            raise ValueError
        if "j" in m:
            ex, ey = (float(np.clip(float(v), -1, 1)) for v in m["j"][:2])
            if not np.isfinite(ex + ey):
                raise ValueError
            bs = m.get("b") or {}
            x.mandos = (ex, ey), {k: int(bool(bs.get(k))) for k in BOTOES}, bool(bs.get("virar"))
        if "ack" in m:
            x.voo = max(0, x.voo - 1)
            if x.enviado:  # rede lenta: imagem pior chega antes, e atraso enjoa mais que imagem feia
                x.qualidade = int(np.clip(x.qualidade + (2 if t - x.enviado.popleft() < (.25 if x.longe else .045) else -6), 25, 80))
        if isinstance(m.get("foco"), (int, float)):  # a abertura da lente, em larguras da imagem
            self.focos[x.id] = float(m["foco"]) if .2 < m["foco"] < 3 else None
        if m.get("giro") in (0, *GIRA):
            x.giro, x.espelho = m["giro"], bool(m.get("espelho"))
        if "p" in m:
            x.manda({"p": m["p"]})
        if "ms" in m:
            x.ping = float(np.clip(float(m["ms"]), 0, 9999))
        if m.get("recentrar"):
            if x.papel == "headset":
                self.recentra()
            else:
                self.pede("recentrar")

    # --- headset
    def headset(self):
        return next((x for x in list(self.ligacoes) if x.papel == "headset" and x.viva and x.q), None)

    def cabeca(self):
        """Rotação da cabeça agora, ou None sem headset."""
        x = self.headset()
        return rot("y", -x.yaw0) @ x.q[-1][2] if x else None

    def recentra(self, yaw=0.):
        """O lado para onde a pessoa olha agora passa a ser `yaw` no mundo da câmera."""
        x = self.headset()
        if x:
            x.yaw0 = euler(x.q[-1][2])[0] - yaw

    def corrige(self, yaw_visto, dt):
        """O giroscópio escorrega; a cabeça vista pela câmera não. Puxa tão devagar que não se percebe."""
        x = self.headset()
        if x:
            e = (euler(x.q[-1][2])[0] - x.yaw0 - yaw_visto + np.pi) % (2 * np.pi) - np.pi
            if abs(e) < .6:
                x.yaw0 += e * min(dt / 30, .05)

    def mandos(self):
        """Joystick como [mão esquerda, mão direita], ou None. Sem notícia da página por 0,3 s, solta tudo."""
        x = next((x for x in list(self.ligacoes) if x.mandos and time.perf_counter() - x.visto < .3), None)
        if not x:
            return None
        eixo, b, virar = x.mandos
        parado = (0., 0.)
        return [{**NADA, "eixo": parado if virar else eixo}, {**NADA, **b, "eixo": eixo if virar else parado}]

    # --- imagem
    def _video(self):
        while self.viva:
            x = self.headset()
            if not x or x.voo >= 2:
                if x and x.enviado and time.perf_counter() - x.enviado[0] > 1:  # confirmação perdida
                    x.voo = 0
                    x.enviado.clear()
                time.sleep(.003 if x else .1)
                continue
            ini = time.perf_counter()
            try:
                img = self.tela()
                self.imagem = img is not None
                if img is None:
                    x.manda({"sem_imagem": 1})
                    time.sleep(1)
                    continue
                k = min(1., (1920 if x.qualidade > 40 else 1280) / img.shape[1])
                img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR) if k == 1 else cv2.cvtColor(cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2BGR)
                jpg = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, x.qualidade])[1].tobytes()
                q = next((q for t, q, _ in reversed(list(x.q)) if t <= ini - ATRASO_IMAGEM), x.q[0][1])  # a rotação com que o jogo desenhou isto
                x.voo += 1
                x.enviado.append(time.perf_counter())
                x.manda(b"\1" + struct.pack("<4f", *q) + jpg)
            except (OSError, AttributeError, cv2.error):  # fora do Windows, tela bloqueada ou celular que saiu no meio
                self.imagem = False
                time.sleep(.5)
            time.sleep(max(0., 1 / 60 - (time.perf_counter() - ini)))


class _Pagina(http.server.BaseHTTPRequestHandler):
    cel, timeout, protocol_version, server_version, sys_version = None, 10, "HTTP/1.1", "Mocap", ""

    def log_message(self, *a):
        pass

    def handle(self):
        try:
            super().handle()
        except (OSError, ssl.SSLError):  # o celular desistiu, ou não aceitou o certificado
            pass

    def _responde(self, codigo, b=b"", tipo="text/plain"):
        self.send_response(codigo)
        for k, v in {"Content-Type": tipo + "; charset=utf-8", "Content-Length": len(b), "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
                     "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY"}.items():
            self.send_header(k, str(v))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        self.cel.bateu = time.perf_counter()
        if self.path.split("?")[0] == "/":
            return self._responde(200, self.cel.html, "text/html")
        if self.path in ARQUIVOS:
            arq, tipo = ARQUIVOS[self.path]
            return self._responde(200, (AQUI / arq).read_bytes(), tipo)
        ch = self.headers.get("Sec-WebSocket-Key")
        if self.path != "/ws" or not ch:
            return self._responde(404)
        if self.headers.get("Origin", "").split("://")[-1] != self.headers.get("Host"):  # outro site tentando usar o navegador da pessoa
            return self._responde(403)
        self.send_response(101)
        self.send_header("Upgrade", "websocket")
        self.send_header("Connection", "Upgrade")
        self.send_header("Sec-WebSocket-Accept", base64.b64encode(hashlib.sha1((ch + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode())
        self.end_headers()
        self.close_connection = True
        x = Ligacao(self.connection, self.rfile)
        x.longe = "Cf-Ray" in self.headers  # quem põe é o túnel
        try:
            self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self.cel.atende(x)
        except (OSError, ValueError, TypeError, KeyError, struct.error, AttributeError):
            pass
        finally:
            with self.cel.trava:
                self.cel.ligacoes = [y for y in self.cel.ligacoes if y is not x]
