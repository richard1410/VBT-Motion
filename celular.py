"""O celular pela página web, sem aplicativo: sensor preso no corpo, headset de VR Box e o joystick que vem com ele.
Só atende quem tem a chave do QR, que muda a cada vez que o programa abre."""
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
from saida import ip_local
from sensores import EIXOS, matriz

AQUI = Path(__file__).parent
PORTA_USB, PORTA = 8765, 8766
FOV = 96.  # graus por olho, na horizontal e na vertical; o VRto3D é ajustado para o mesmo valor
ATRASO_IMAGEM = .045  # entre a rotação chegar ao jogo e aparecer na tela capturada
MAIOR, CONEXOES = 65536, 8
BOTOES = ("gatilho", "punho", "menu", "pulo")


def certificado(ip, arq):
    """O navegador só libera o giroscópio em página segura: faz um certificado próprio, guardado para o celular não reclamar toda vez."""
    from datetime import datetime, timedelta, timezone

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization as ser
    from cryptography.hazmat.primitives.asymmetric import ec
    agora = datetime.now(timezone.utc)
    if arq.exists():
        try:
            velho = x509.load_pem_x509_certificate(arq.read_bytes())
            nomes = velho.extensions.get_extension_for_class(x509.SubjectAlternativeName).value.get_values_for_type(x509.IPAddress)
            if ipaddress.ip_address(ip) in nomes and velho.not_valid_after_utc > agora + timedelta(days=7):
                return arq
        except ValueError:
            pass
    k, nome = ec.generate_private_key(ec.SECP256R1()), x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "Mocap VRChat")])
    c = (x509.CertificateBuilder().subject_name(nome).issuer_name(nome).public_key(k.public_key()).serial_number(x509.random_serial_number())
         .not_valid_before(agora - timedelta(days=1)).not_valid_after(agora + timedelta(days=365))
         .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(ip))]), False).sign(k, hashes.SHA256()))
    arq.write_bytes(k.private_bytes(ser.Encoding.PEM, ser.PrivateFormat.PKCS8, ser.NoEncryption()) + c.public_bytes(ser.Encoding.PEM))
    return arq


def pagina():
    """A página do celular com as traduções dentro; quem escolhe o idioma é o navegador."""
    textos = json.dumps({k: d["celular"] for k, d in LINGUAS.items()}, ensure_ascii=False).replace("<", "\\u003c")
    return (AQUI / "celular.html").read_text("utf8").replace("LINGUAS = {}", "LINGUAS = " + textos, 1).encode()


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
            if k + len(junta) > MAIOR:
                raise ConnectionError("mensagem grande demais")
            m, d = self._pega(4), self._pega(k)
            d = bytes(x ^ m[i & 3] for i, x in enumerate(d))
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
        return time.perf_counter() - self.visto < .5


class Celular:
    def __init__(self, sensores=None, pede=lambda x: None, porta=PORTA, porta_usb=PORTA_USB, tela=tela_vrto3d, pasta=AQUI):
        self.sensores, self.pede, self.tela, self.chave, self.viva = sensores, pede, tela, secrets.token_urlsafe(16), True
        self.ligacoes, self.trava, self.aviso, self.imagem = [], threading.Lock(), None, None
        self.html, self.ip, self.servidores = pagina(), ip_local(), []
        for onde, p, seguro in (("127.0.0.1", porta_usb, False), ("0.0.0.0", porta, True)):
            try:
                s = http.server.ThreadingHTTPServer((onde, p), type("P", (_Pagina,), dict(cel=self)))
                s.daemon_threads = True
                if seguro:
                    c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                    c.load_cert_chain(certificado(self.ip, pasta / "celular.pem"))
                    s.socket = c.wrap_socket(s.socket, server_side=True, do_handshake_on_connect=False)  # na thread da conexão: ninguém trava os outros
            except ImportError:
                self.aviso = T("Falta um componente para o celular. Rode o instalador de novo.")
                s.server_close()
                continue
            except OSError:
                self.aviso = T("Outra cópia do programa já usa a porta do celular. Feche-a e abra de novo.")
                continue
            self.servidores.append(s)
            threading.Thread(target=s.serve_forever, kwargs=dict(poll_interval=.2), daemon=True).start()
        self.th = threading.Thread(target=self._video, daemon=True)
        self.th.start()

    def url(self):
        return f"https://{self.ip}:{self.servidores[-1].server_address[1]}/#{self.chave}" if self.servidores else ""

    def cabo(self, roda=subprocess.run):
        """Abre a página no Android ligado por USB, sem Wi-Fi nem aviso de certificado. -> "" ou o que a pessoa precisa fazer."""
        porta = self.servidores[0].server_address[1]
        try:
            for x in (("reverse", f"tcp:{porta}", f"tcp:{porta}"), ("shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", f"'http://localhost:{porta}/#{self.chave}'")):
                r = roda(["adb", *x], capture_output=True, text=True, timeout=15, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                if r.returncode:
                    return T("O PC não conseguiu falar com o celular. Ligue a depuração USB nas opções do desenvolvedor, aceite o aviso que aparece na tela dele e tente de novo.")
        except FileNotFoundError:
            return T("Falta o programa adb, do Google. No terminal, rode:  {comando}\nDepois reabra este programa.", comando="winget install Google.PlatformTools" if os.name == "nt" else "sudo apt install adb")
        except (OSError, subprocess.SubprocessError):
            return T("O celular não respondeu pelo cabo. Tire e ponha o cabo de novo.")
        return ""

    def qr(self):
        """QR da página, em cinza, um pixel por quadradinho."""
        return cv2.QRCodeEncoder.create().encode(self.url())

    def fecha(self):
        self.viva = False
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
        if not hmac.compare_digest(str(oi.get("chave", "")).encode(), self.chave.encode()):
            x.manda({"erro": "chave"})
            return
        x.id, x.papel = str(oi.get("id", "")), "headset" if oi.get("papel") == "headset" else "sensor"
        if not re.fullmatch(r"[a-z0-9]{8,32}", x.id):
            return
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
        x.manda({"ok": 1, "fov": FOV})
        while self.viva:
            tipo, b = x.le()
            self.recebe(x, tipo, b, time.perf_counter())

    def recebe(self, x, tipo, b, t):
        x.visto = t
        if tipo == 2:
            if len(b) == 17 and b[0] == 1:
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
                x.qualidade = int(np.clip(x.qualidade + (2 if t - x.enviado.popleft() < .045 else -6), 25, 80))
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
        if self.path.split("?")[0] == "/":
            return self._responde(200, self.cel.html, "text/html")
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
        try:
            self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self.cel.atende(x)
        except (OSError, ValueError, TypeError, KeyError, struct.error, AttributeError):
            pass
        finally:
            with self.cel.trava:
                self.cel.ligacoes = [y for y in self.cel.ligacoes if y is not x]
