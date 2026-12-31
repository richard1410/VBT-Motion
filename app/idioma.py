"""Os idiomas das telas. O texto em português é a chave: T("Pausar") procura "Pausar" em idiomas/<idioma>.json.
Para traduzir, copie idiomas/en.json com a sigla do seu idioma (es.json, fr.json), mude "nome" e os textos da direita, e abra o programa."""
import json
import os
import sys
from pathlib import Path

from PySide6.QtCore import QLocale

AQUI = Path(__file__).parent
DADOS = AQUI  # onde o programa escreve; instalado, a pasta dele é trocada a cada atualização
if getattr(sys, "frozen", False):
    DADOS = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local/share") / "VBT-Motion"
    DADOS.mkdir(parents=True, exist_ok=True)


def _le(arq):
    try:
        d = json.loads(arq.read_text("utf-8-sig"))
        return {"nome": str(d["nome"]), "programa": dict(d["programa"]), "celular": dict(d.get("celular", {}))}
    except (OSError, ValueError, KeyError, TypeError):
        return None  # tradução com defeito não pode impedir o programa de abrir


LINGUAS = {a.stem: d for p in (AQUI, DADOS) for a in sorted((p / "idiomas").glob("*.json")) if (d := _le(a))}
IDIOMAS = {"pt": "Português", **{k: d["nome"] for k, d in LINGUAS.items()}}
_lingua, _textos = ["pt"], {}


def do_sistema():
    k = QLocale.system().name()[:2]
    return k if k in IDIOMAS else "en"


def escolhe(lingua):
    """Vazio = o idioma do computador, ou inglês se ele não tiver tradução."""
    _lingua[0] = lingua or do_sistema()
    _textos.clear()
    for k in ("en", _lingua[0]) if _lingua[0] != "pt" else ():  # tradução pela metade: o que falta sai em inglês
        _textos.update(LINGUAS.get(k, {}).get("programa", {}))


def atual():
    return _lingua[0]


def T(txt, **v):
    """O texto no idioma escolhido; `v` preenche as chaves."""
    try:
        novo = _textos.get(txt, txt)
        return novo.format(**v) if v else novo
    except (KeyError, IndexError, ValueError):  # quem traduziu errou uma chave
        return txt.format(**v)


def dec(x, casas=1):
    """Número com a vírgula ou o ponto de cada idioma."""
    return f"{x:.{casas}f}".replace(".", QLocale(_lingua[0]).decimalPoint())
