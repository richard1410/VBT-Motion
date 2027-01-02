"""Versão nova: pergunta ao GitHub, baixa, confere e instala por cima. Só baixa quando a pessoa pede, e a pergunta não leva nada dela."""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path

from idioma import DADOS, T
from rede import baixa

CASA = "https://github.com/richard1410/VBT-Motion"
ULTIMA = "https://api.github.com/repos/richard1410/VBT-Motion/releases/latest"
PASTA = DADOS / "atualizacao"


def numero(v):
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


def arquivo():
    """O instalador que serve para esta cópia do programa, ou "" para quem usa pelo código."""
    if not getattr(sys, "frozen", False):
        return ""
    return "VBT-Motion-Setup.exe" if os.name == "nt" else "VBT-Motion.deb" if sys.executable.startswith("/opt/vbt-motion/") else ""


def procura(minha, abre=urllib.request.urlopen, nome=None):
    """dict(versao, pagina, url, soma, tamanho) da versão mais nova, {} se esta já é a última. Sem url: dá para avisar, mas não para instalar daqui."""
    with abre(urllib.request.Request(ULTIMA, headers={"Accept": "application/vnd.github+json", "User-Agent": "VBT-Motion"}), timeout=15) as r:
        d = json.load(r)
    v = str(d["tag_name"]).lstrip("v")
    if numero(v) <= numero(minha):
        return {}
    nome = arquivo() if nome is None else nome
    a = next((a for a in d.get("assets", ()) if nome and a["name"] == nome), None)
    if nome and not a:
        return {}  # acabou de sair, e o instalador ainda está sendo montado
    certo = a and re.fullmatch(r"sha256:[0-9a-f]{64}", a.get("digest") or "") and a["browser_download_url"].startswith(CASA + "/releases/download/")
    return dict(versao=v, pagina=f"{CASA}/releases/tag/{d['tag_name']}", tamanho=a["size"] if certo else 0,
                url=a["browser_download_url"] if certo else "", soma=a["digest"][7:] if certo else "")


def limpa():
    """Depois de instalado, o arquivo baixado não serve para mais nada."""
    shutil.rmtree(PASTA, ignore_errors=True)


def instala(arq):
    """Instala por cima. No Windows o instalador abre o programa de novo no fim, então quem chamou deve fechar; no Linux espera acabar. Devolve o que deu errado, ou ""."""
    if os.name == "nt":
        # sem a variável, o programa novo acharia que é filho deste
        subprocess.Popen([str(arq), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/REABRE=1"], env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"})
        return ""
    if not shutil.which("pkexec"):
        return T("Este Linux não tem como pedir a senha daqui. Abra o arquivo com dois cliques: {arquivo}", arquivo=arq)
    r = subprocess.run(["pkexec", "apt-get", "install", "-y", str(arq)], capture_output=True, text=True, errors="replace")
    if r.returncode in (126, 127):
        return T("A senha não foi aceita. Clique em Atualizar para tentar de novo.")
    return "" if r.returncode == 0 else T("O sistema não conseguiu instalar. Abra o arquivo com dois cliques: {arquivo}", arquivo=arq) + "\n\n" + r.stderr.strip()[-300:]


class Atualizacao:
    """Baixa e instala fora da tela. fase: "baixa", "instala", "pronto" ou "erro"."""

    def __init__(self, nova, abre=urllib.request.urlopen, instala=instala):
        self.nova, self._abre, self._instala, self.fase, self.feito, self.erro, self.viva = nova, abre, instala, "baixa", 0., "", True
        self.th = threading.Thread(target=self._vai, daemon=True)
        self.th.start()

    def _vai(self):
        try:
            arq = PASTA / self.nova["url"].rsplit("/", 1)[1]
            PASTA.mkdir(parents=True, exist_ok=True)
            if shutil.disk_usage(PASTA).free < 6 * self.nova["tamanho"]:  # o arquivo e o programa aberto, com folga
                raise MemoryError
            baixa(self._abre, self.nova["url"], arq, self.nova["soma"], self._conta, lambda: self.viva)
            self.fase = "instala"
            self.erro = self._instala(arq)
        except MemoryError:
            self.erro = T("Falta espaço no disco. Libere {gb:.0f} GB e tente de novo.", gb=max(1, 6 * self.nova["tamanho"] / 1e9))
        except ValueError:
            self.erro = T("O arquivo chegou com defeito e foi apagado. Tente de novo.") if self.viva else ""
        except OSError as e:
            bloqueou = self.fase == "instala"
            self.erro = (T("O instalador foi bloqueado. Veja o antivírus, ou baixe pela página da versão.") if bloqueou else T("A internet caiu no meio. Tente de novo.")) + f"\n\n{e}"
        self.fase = "erro" if self.erro or not self.viva else "pronto"

    def _conta(self, x):
        self.feito = x
