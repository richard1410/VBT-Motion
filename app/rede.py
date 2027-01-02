"""Como o celular chega a este PC: o endereço certo na rede de casa e, se a pessoa pedir, um endereço na internet."""
import hashlib
import ipaddress
import json
import os
import platform
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

from PySide6.QtNetwork import QAbstractSocket, QNetworkInterface as Placa

from idioma import DADOS, T

VPN = re.compile(r"^(tun|tap|utun|wg|ppp|ipv6leak)|proton|nord|mullvad|wireguard|openvpn|expressvpn|surfshark|windscribe|warp|vpn", re.I)
DE_MENTIRA = re.compile(r"^(docker|veth|virbr|br-|vmnet|vboxnet|lxc|podman)|virtualbox|vmware|vethernet|hyper-v|wsl|loopback|bluetooth|tailscale|zerotier|^zt|hamachi|radmin", re.I)
CABO = {"rndis_host", "cdc_ncm", "cdc_ether", "cdc_eem", "ipheth"}  # Linux: quem cuida da rede que o celular abre pelo cabo
CABO_WINDOWS = re.compile(r"remote ndis|usb ?ncm|apple mobile device ethernet", re.I)
_visto = [0., ([], False), []]


def _rota():
    """O endereço que o sistema usaria para sair. Conectar um UDP não envia nada."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def separa(placas, rota):
    """placas: [(nome, é ponto a ponto, tem cabo ou Wi-Fi, [endereços])] -> (endereços da rede de casa, o melhor primeiro; há VPN ligada?)"""
    bons, vpn = [], False
    for nome, ponto, fisica, ips in placas:
        ips = [x for x in map(ipaddress.ip_address, ips) if x.version == 4 and not x.is_loopback]
        if DE_MENTIRA.search(nome) or not ips:
            continue
        if ponto or VPN.search(nome):
            vpn = True
            continue
        bons += [(x.is_link_local, str(x) != rota, not fisica, str(x)) for x in ips]
    return [x[-1] for x in sorted(bons)][:4], vpn


def _descricoes():
    """Windows: {nome da rede: que aparelho é}. O nome é só "Ethernet 3"; quem diz que é um celular no cabo é a descrição."""
    import ctypes as c

    class Adaptador(c.Structure):
        pass
    Adaptador._fields_ = [("tam", c.c_uint64), ("prox", c.POINTER(Adaptador)), ("id", c.c_char_p), *((k, c.c_void_p) for k in "abcd"), ("sufixo", c.c_wchar_p), ("descricao", c.c_wchar_p), ("nome", c.c_wchar_p)]
    tam, r = c.c_ulong(1 << 15), {}
    for _ in range(3):
        b = c.create_string_buffer(tam.value)
        e = c.windll.iphlpapi.GetAdaptersAddresses(2, 0, None, b, c.byref(tam))  # 2 = IPv4
        if e != 111:  # cresceu entre uma pergunta e outra
            break
    p = None if e else c.cast(b, c.POINTER(Adaptador))
    while p:
        r[p.contents.nome] = p.contents.descricao or ""
        p = p.contents.prox
    return r


def no_cabo(placa, windows=None, pasta=Path("/sys/class/net")):
    """Esta rede é a de um celular ligado por USB? placa: (nome no sistema, nome que a pessoa vê)"""
    if windows is not None:
        return bool(CABO_WINDOWS.search(windows.get(placa[1], "")))
    try:
        return os.path.basename(os.readlink(pasta / placa[0] / "device/driver")) in CABO
    except OSError:
        return False


def cabos():
    """Endereços deste PC na rede que o celular abre pelo cabo (ancoragem USB)."""
    redes()
    return _visto[2]


def redes():
    """(endereços deste PC na rede de casa, há VPN ligada?), lido de novo a cada 2 s."""
    if time.monotonic() - _visto[0] > 2 or not _visto[0]:
        sim = Placa.InterfaceFlag
        ps = [(f"{p.name()} {p.humanReadableName()}", bool(p.flags() & sim.IsPointToPoint), p.type() in (Placa.InterfaceType.Ethernet, Placa.InterfaceType.Wifi),
               [e.ip().toString() for e in p.addressEntries() if e.ip().protocol() == QAbstractSocket.NetworkLayerProtocol.IPv4Protocol])
              for p in Placa.allInterfaces() if p.flags() & sim.IsUp and not p.flags() & sim.IsLoopBack]
        try:
            win = _descricoes() if os.name == "nt" else None
        except (OSError, AttributeError):
            win = {}
        fio = [e.ip().toString() for p in Placa.allInterfaces() if p.flags() & sim.IsUp and no_cabo((p.name(), p.humanReadableName()), win)
               for e in p.addressEntries() if e.ip().protocol() == QAbstractSocket.NetworkLayerProtocol.IPv4Protocol and not e.ip().isLinkLocal()]
        ips, vpn = separa(ps, _rota())
        _visto[:] = time.monotonic(), (sorted(ips, key=lambda x: x in fio), vpn), fio  # o do cabo só serve a um celular: fica por último
    return _visto[1]


def ip_local():
    """Endereço deste PC na rede de casa, e não o da VPN."""
    return (redes()[0] or [_rota()])[0]


def muro(porta, conf=Path("/etc/ufw/ufw.conf")):
    """O comando que libera a porta, se o firewall do Ubuntu e do Mint estiver ligado; senão, ""."""
    try:
        return f"sudo ufw allow {porta}" if re.search(r"^ENABLED=yes", conf.read_text("utf8"), re.M | re.I) else ""
    except OSError:
        return ""


def responde(digital, porta, viva, sock):
    """O PC mudou de endereço: o aplicativo pergunta à rede toda, e só responde o PC cujo certificado ele já conhece."""
    sock.settimeout(.5)
    while viva():
        try:
            m, de = sock.recvfrom(128)
            if m == b"VBT " + digital.encode():
                sock.sendto(b"VBT %d" % porta, de)
        except socket.timeout:
            pass
        except OSError:  # o Windows devolve aqui o erro de quem já foi embora
            time.sleep(.05)
    sock.close()


# --- pela internet
VERSAO_TUNEL = "2026.12.2"
TUNEL = {("win32", "AMD64"): ("cloudflared-windows-amd64.exe", "6957105acaf646bd45a85f651057bde93738a7124dc41d6324f8abfe530a7264"),
         ("linux", "x86_64"): ("cloudflared-linux-amd64", "758796d8fdea3c095a6899865e50a7a80b99d12d63a6e0e881ac14dcb1da51c2"),
         ("linux", "aarch64"): ("cloudflared-linux-arm64", "4dcab96c353485a9b7f3919c2762f2875560553469460c821a696b6f16e2d947")}


def baixa(abre, url, arq, soma, conta, viva):
    """Baixa para arq e confere a soma: o que foi trocado ou cortado no caminho não fica. conta(0..1); viva() falso desiste."""
    h, parte, n = hashlib.sha256(), arq.with_suffix(".parte"), 0
    with abre(url, timeout=20) as r, open(parte, "wb") as f:
        tudo = int(r.headers.get("Content-Length") or 0)
        conta(0.)
        while viva() and (b := r.read(1 << 18)):
            f.write(b)
            h.update(b)
            n += len(b)
            conta(n / tudo if tudo else 0.)
    if h.hexdigest() != soma:
        parte.unlink(missing_ok=True)
        raise ValueError
    parte.chmod(0o755)
    parte.replace(arq)


class Tunel:
    """Um endereço https temporário que traz o celular até aqui, de qualquer rede. Quem faz a ponte é o cloudflared, sem conta nem abrir porta no roteador."""

    def __init__(self, porta, pasta=DADOS, abre=urllib.request.urlopen, roda=subprocess.Popen):
        self.porta, self.pasta, self._abre, self._roda = porta, Path(pasta), abre, roda
        self.url, self.baixou, self.erro, self.proc, self.viva = "", None, "", None, True
        self.th = threading.Thread(target=self._vive, daemon=True)
        self.th.start()

    def programa(self):
        """Baixa uma vez e confere a soma: arquivo trocado no caminho não roda."""
        nome, soma = TUNEL[sys.platform, platform.machine()]
        arq = self.pasta / f"{VERSAO_TUNEL}-{nome}"
        if arq.exists() and hashlib.sha256(arq.read_bytes()).hexdigest() == soma:
            return arq
        try:
            baixa(self._abre, f"https://github.com/cloudflare/cloudflared/releases/download/{VERSAO_TUNEL}/{nome}", arq, soma, self._conta, lambda: self.viva)
        finally:
            self.baixou = None
        for velho in self.pasta.glob("*-cloudflared-*"):
            if velho != arq:
                velho.unlink(missing_ok=True)
        return arq

    def _conta(self, x):
        self.baixou, self.erro = x, ""  # a internet voltou: a tela mostra quanto falta

    def _no_ar(self, url):
        """O endereço já existe para o resto da internet? Pergunta direto à Cloudflare: perguntar cedo ao roteador o faria decorar que não."""
        try:
            with self._abre(urllib.request.Request(f"https://cloudflare-dns.com/dns-query?type=A&name={url.split('//')[1]}", headers={"Accept": "application/dns-json"}), timeout=5) as r:
                return bool(json.load(r).get("Answer"))
        except (OSError, ValueError):
            return False

    def _vive(self):
        espera = 2
        while self.viva:
            try:
                arq = self.programa()
            except KeyError:
                self.erro = T("Este computador não tem suporte ao modo internet. Use a mesma rede ou o cabo.")
                return
            except ValueError:
                self.erro = T("O arquivo do modo internet veio com defeito. Tente de novo mais tarde.") if self.viva else ""
                return
            except OSError:
                self.erro = T("Sem internet para preparar a conexão. Tentando de novo.")
                self._dorme(5)
                continue
            vazio = self.pasta / "tunel.yml"  # sem isto ele leria a configuração de quem já usa o cloudflared
            try:
                vazio.write_text("", "utf8")
                self.proc = self._roda([str(arq), "tunnel", "--config", str(vazio), "--no-autoupdate", "--url", f"http://127.0.0.1:{self.porta}"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                       stderr=subprocess.PIPE, text=True, encoding="utf8", errors="replace", env={k: v for k, v in os.environ.items() if not k.startswith("TUNNEL_")},
                                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            except OSError:
                self.erro = T("O modo internet foi bloqueado neste computador. Veja o antivírus, ou use a mesma rede.")
                return
            if not self.viva:  # desligaram enquanto ele abria: não fica uma ponte aberta sem dono
                self.proc.terminate()
            url = ""
            for linha in self.proc.stderr:  # acaba quando o processo acaba
                if m := re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", linha):
                    url = m[0]
                elif "Registered tunnel connection" in linha and url and not self.url:
                    for _ in range(20):
                        if self._no_ar(url) or not self.viva:
                            break
                        time.sleep(1)
                    self.url, self.erro, espera = url, "", 2
            self.url = ""
            if self.viva:
                self.erro = T("A conexão pela internet caiu. Tentando de novo.")
                self._dorme(espera)
                espera = min(60, espera * 2)

    def _dorme(self, s):
        fim = time.monotonic() + s
        while self.viva and time.monotonic() < fim:
            time.sleep(.1)

    def estado(self):
        """O que dizer enquanto o endereço não sai."""
        return self.erro or (T("Baixando o que falta: {x:.0%}", x=self.baixou) if self.baixou is not None else T("Abrindo a conexão"))

    def fecha(self):
        self.viva, self.url = False, ""
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(3)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.th.join(3)
