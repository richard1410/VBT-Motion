"""Perfis de jogo: que pose e que tecla apertam cada botão do controle VR, e o que o botão faz naquele jogo.

O que cada botão faz veio da página de cada jogo sobre o controle Valve Index, que é como o jogo vê as mãos virtuais:
docs.vrchat.com/docs/valve-index, wiki.resonite.com/Basic_controls e vrwiki.info (ChilloutVR)."""
import copy
import re

# botão -> (texto, campo na mão). O lado vai no fim da chave: "a_d" é o A do controle direito. Sem lado, é o da mão que fez a pose.
BOTOES = dict(gatilho=("Gatilho", "gatilho"), grip=("Grip", "punho"), a=("Botão A", "pulo"), b=("Botão B", "menu"), aperta=("Apertar o analógico", "aperta"))
LADOS = dict(e="{botao} esquerdo", d="{botao} direito")
LETRAS = {"espaco": 0x20, **{c: ord(c.upper()) for c in "bcfghijklmnoprtuvxyz1234567890"}}  # tecla -> código do Windows. W A S D Q E já andam e viram
TECLAS = dict(gatilho_e="f", grip_e="g", a_d="espaco", a_e="v", b_d="r", aperta_d="t")
GESTOS = ("simples", "completos", "desligados")

PRONTOS = dict(
    vrchat=dict(nome="VRChat", exe=["vrchat.exe"], steam=438100, gestos="simples", teclas=TECLAS,
                acoes=dict(hang_loose="radial", tres="b", mindinho="a_e"),  # nenhuma destas é gesto do VRChat: as expressões do avatar ficam livres
                faz=dict(gatilho="Clicar e usar", grip="Pegar", a_d="Pular", a_e="Ligar ou desligar o microfone", b="Menu rápido", aperta="Menu redondo", eixo_e="Andar", eixo_d="Virar"),
                nota="As poses de menu e microfone são as que o VRChat não usa, para as expressões do seu avatar continuarem livres."),
    vrchat_sinais=dict(nome="VRChat, conversando em sinais", exe=["vrchat.exe"], steam=438100, gestos="desligados", teclas=TECLAS, acoes={},
                       faz=dict(gatilho="Clicar e usar", grip="Pegar", a_d="Pular", a_e="Ligar ou desligar o microfone", b="Menu rápido", aperta="Menu redondo", eixo_e="Andar", eixo_d="Virar"),
                       nota="Nenhum gesto da mão aperta botão, para você conversar em língua de sinais à vontade. Os botões ficam no teclado, no controle ou no rosto."),
    resonite=dict(nome="Resonite", exe=["resonite.exe", "renderite.host.exe", "renderite.renderer.exe"], steam=2519830, gestos="simples",
                  teclas=dict(TECLAS, a_d="v", a_e="", aperta_d="espaco"), acoes=dict(tres="b", mindinho="a"),
                  faz=dict(gatilho="Usar e ligar o laser", grip="Agarrar", a="Abrir o painel (Dash)", b="Menu de contexto", aperta_d="Pular", eixo_e="Andar", eixo_d="Virar"), nota=""),
    chilloutvr=dict(nome="ChilloutVR", exe=["chilloutvr.exe"], steam=661130, gestos="simples", teclas=dict(TECLAS, b_e="r", b_d="t", aperta_d=""), acoes=dict(tres="b_e"),
                    faz=dict(gatilho="Clicar e usar", grip="Pegar", a_d="Pular", a_e="Ligar ou desligar os gestos", b_e="Menu rápido", b_d="Menu grande", eixo_e="Andar", eixo_d="Virar"), nota=""),
    outro=dict(nome="Outro jogo", exe=[], steam=0, gestos="simples", teclas=TECLAS, acoes={}, faz={},
               nota="O jogo vê um par de controles Valve Index. Procure nas configurações dele o que cada botão faz e escreva aqui."))

VELHAS = dict(clique="gatilho", agarrar="grip", menu="b", pulo="a_d", mudo="a_e")  # nomes de ação até a 5.1


def perfil(cfg):
    return cfg["perfis"].get(cfg["perfil"]) or PRONTOS.get(cfg["perfil"]) or PRONTOS["vrchat"]


def nomes(cfg):
    """{chave: nome} de todos, os prontos primeiro."""
    return {k: p["nome"] for k, p in {**PRONTOS, **cfg["perfis"]}.items()}


def meu(cfg):
    """O perfil em uso, para mudar: mexer num pronto guarda uma cópia sua, e o original continua lá para voltar."""
    k = cfg["perfil"]
    if k not in cfg["perfis"]:
        cfg["perfis"][k] = copy.deepcopy(perfil(cfg))
    return cfg["perfis"][k]


def cria(cfg, nome):
    """Perfil novo a partir do que está em uso, já escolhido. Dois podem ter o mesmo nome."""
    k = next(k for k in (f"meu{i}" for i in range(1, 1000)) if k not in cfg["perfis"])
    cfg["perfis"][k] = dict(copy.deepcopy(perfil(cfg)), nome=nome, nota="", steam=0)
    cfg["perfil"] = k


def apaga(cfg):
    """O pronto volta ao original; o seu some."""
    cfg["perfis"].pop(cfg["perfil"], None)
    if cfg["perfil"] not in PRONTOS:
        cfg["perfil"] = "vrchat"


def efeito(p, acao):
    """O que o botão faz neste jogo, ou vazio."""
    return p["faz"].get(acao, p["faz"].get(acao.split("_")[0], ""))


def vale(p, poses, acoes):
    """Um perfil de arquivo só entra se todas as peças forem conhecidas."""
    lisa = lambda k, ok: isinstance(p[k], dict) and all(isinstance(a, str) and isinstance(b, str) and ok(a, b) for a, b in p[k].items())
    lados = {f"{b}_{l}" for b in BOTOES for l in LADOS}
    try:
        return (isinstance(p["nome"], str) and 0 < len(p["nome"]) <= 60 and isinstance(p["nota"], str) and p["gestos"] in GESTOS and isinstance(p["steam"], int)
                and isinstance(p["exe"], list) and all(isinstance(x, str) for x in p["exe"])
                and lisa("acoes", lambda a, b: a in poses and b in acoes) and lisa("teclas", lambda a, b: a in lados and (b in LETRAS or b == ""))
                and lisa("faz", lambda a, b: a in lados | set(BOTOES) | {"eixo_e", "eixo_d"} and len(b) <= 80))
    except (KeyError, TypeError):
        return False


def migra(c):
    """Configuração até a 5.1: as ações tinham nome de função do VRChat e valiam para tudo."""
    acoes, gestos, inter = c.pop("acoes", None), c.pop("gestos", None), c.get("interruptores")
    if isinstance(acoes, dict) and (acoes != dict(hang_loose="radial") or gestos in ("completos", "desligados")):
        p = copy.deepcopy(PRONTOS["vrchat"])
        p["acoes"] = {**p["acoes"], **{k: VELHAS.get(v, v) for k, v in acoes.items() if isinstance(v, str)}}
        p["gestos"] = gestos if gestos in GESTOS else "simples"
        c.setdefault("perfis", {}).setdefault("vrchat", p)
    if isinstance(inter, dict):
        c["interruptores"] = {k: {**VELHAS, "clique": "gatilho_d", "agarrar": "grip_d", "menu": "b_d"}.get(v, v) if isinstance(v, str) else v for k, v in inter.items()}
    return c


def instalados(steam):
    """Números dos jogos instalados em todas as pastas da Steam. Vazio se não der para saber."""
    try:
        pastas = re.findall(r'"path"\s+"([^"]+)"', (steam / "steamapps/libraryfolders.vdf").read_text("utf8", "replace"))
        return {int(a.stem[12:]) for p in pastas for a in type(steam)(p.replace("\\\\", "\\")).glob("steamapps/appmanifest_*.acf") if a.stem[12:].isdigit()}
    except (TypeError, OSError):
        return set()
