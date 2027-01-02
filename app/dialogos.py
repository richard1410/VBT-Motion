"""Telas de Dispositivos, Gestos, Virar e andar, Acessibilidade e o começo da calibração com duas câmeras."""
import re
import shutil
import threading
import webbrowser
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QGuiApplication, QFontMetricsF, QImage, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QAbstractButton, QButtonGroup, QCheckBox, QComboBox, QDialog, QGridLayout, QHBoxLayout, QFileDialog, QFrame, QInputDialog, QLabel, QLineEdit, QMessageBox, QProgressBar, QPushButton, QScrollArea, QVBoxLayout,
                               QWidget)

import mocap
import rede
from atualiza import Atualizacao
from cena import CorpoSensores, Exemplo, SalaCameras, SalaVirar
from conforto import ANDAR, VIRAR
from entrada import INTERRUPTORES
from gestos import ACOES, NOMES, POSES
from idioma import T, dec
from perfis import BOTOES, LADOS, LETRAS, PRONTOS, apaga, cria, efeito, instalados, meu, nomes, perfil
from sensores import PARTES, nome_custom
from visual import ACESO, CAMPO, DIR, ESQ, PALCO, TEXTO, Barra, Opcoes, botao, cabe, campo, figura, fonte, rotulo, secao

PAIS = dict(quadril="Preso ao quadril", peito="Preso ao peito", cabeca="Preso à cabeça")


def combo(itens, atual, muda, nome=""):
    """Lista de escolha a partir de {valor: texto}; muda(valor) só quando a pessoa troca."""
    c = QComboBox()
    for v, t in itens.items():
        c.addItem(T(t), v)
    c.setCurrentIndex(max(0, c.findData(atual)))
    c.setAccessibleName(nome)
    c.setFocusPolicy(Qt.StrongFocus)
    c.wheelEvent = lambda e: e.ignore()  # rolar a lista não pode trocar a escolha
    c.activated.connect(lambda i: muda(c.itemData(i)))
    return c


class Teclas(QWidget):
    """Texto com teclas e botões desenhados no meio."""

    def __init__(self, txt, redondo=False):
        super().__init__()
        self.partes, self.redondo = [x for x in re.split(r"(\[[^\]]+\])", txt) if x.strip()], redondo
        self.setAccessibleName(re.sub(r"[\[\]]", "", txt))
        self.setFixedHeight(30)
        self.setMinimumWidth(int(self._poe(None)))

    def _poe(self, p):
        x = 0.
        for t in self.partes:
            tecla = t[0] == "["
            t = t.strip("[]") if tecla else t.strip()
            f = fonte(13 if tecla else 14, QFont.Bold if tecla else QFont.Normal)
            larg = QFontMetricsF(f).horizontalAdvance(t)
            if tecla:
                w = max(26., larg + 16)
                if p:
                    r, raio = QRectF(x + .5, 2.5, w - 1, 25), 13 if self.redondo else 5
                    p.setPen(QPen(QColor("#191919"), 1))
                    p.setBrush(QColor("#242424"))
                    p.drawRoundedRect(r, raio, raio)
                    p.setBrush(QColor("#6A6A6A"))
                    p.drawRoundedRect(r.adjusted(0, 0, 0, -3), raio, raio)
            else:
                w = larg + 4
            if p:
                p.setPen(QColor(TEXTO))
                p.setFont(f)
                p.drawText(QRectF(x, 1 if tecla else 2, w, 25 if tecla else 27), Qt.AlignCenter, t)
            x += w + 5
        return x

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        self._poe(p)


class Tela(QDialog):
    """Desenho à esquerda, ajustes à direita e os botões embaixo. Tudo vale na hora e é salvo ao fechar."""

    def __init__(self, dona, titulo, cena=None, larg=360):
        super().__init__(dona)
        self.setWindowTitle(titulo)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.dona, self.cfg, tudo, meio = dona, dona.cfg, QVBoxLayout(self), QHBoxLayout()
        self.pe, self.v, self.coluna = QHBoxLayout(), QVBoxLayout(), QWidget()
        coluna = self.coluna
        tudo.setContentsMargins(16, 16, 16, 14)
        tudo.setSpacing(14)
        meio.setSpacing(20)
        self.cena = cena
        if cena:
            meio.addWidget(cena, 1)
        coluna.setLayout(self.v)
        self.v.setContentsMargins(0, 0, 0, 0)
        self.v.setSpacing(11)
        if cena:
            coluna.setFixedWidth(larg)
        meio.addWidget(coluna, 0 if cena else 1)
        tudo.addLayout(meio, 1)
        tudo.addLayout(self.pe)

    def muda(self, k, x):
        self.cfg[k] = x

    def fim(self, *extras):
        for b in extras:
            self.pe.addWidget(b)
        self.pe.addStretch()
        self.pe.addWidget(botao(T("Fechar"), self.close, "principal"))

    def showEvent(self, e):
        super().showEvent(e)
        if not e.spontaneous():
            cabe(self)
            QTimer.singleShot(0, self, self._foca)  # o que passou a rolar só aparece depois

    def _foca(self):
        """O foco começa no primeiro ajuste, e não num botão do rodapé."""
        w, atual = self.coluna, self.focusWidget()
        while not (atual and self.coluna.isAncestorOf(atual)) and (w := w.nextInFocusChain()) is not self.coluna:
            if self.coluna.isAncestorOf(w) and w.focusPolicy() & Qt.TabFocus and w.isVisible() and w.isEnabled():
                return w.setFocus()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter) and not isinstance(self.focusWidget(), QPushButton):
            return  # Enter num campo de texto apertaria o primeiro botão da tela
        super().keyPressEvent(e)

    def closeEvent(self, e):
        self.dona.salva()
        super().closeEvent(e)

    reject = QDialog.close  # Esc também salva


class LinhaSensor(QWidget):
    def __init__(self, tela, a):
        super().__init__()
        self.tela, self.a, self.cfg = tela, a, tela.cfg
        self.estado = rotulo(px=13, nome="apagado")
        self.nome = rotulo(a.nome, 15, peso=QFont.DemiBold)
        self.parte, self.pai = QComboBox(), combo(PAIS, self.cfg["pai"].get(a.id, "quadril"), self._pai, T("Onde está preso"))
        self.parte.setAccessibleName(T("Parte do corpo de {nome}", nome=a.nome))
        self.parte.wheelEvent = lambda e: e.ignore()
        self.parte.activated.connect(self._escolhe)
        self.enche()
        v, h = QVBoxLayout(self), QHBoxLayout()
        v.setContentsMargins(0, 6, 0, 8)
        v.setSpacing(4)
        v.addWidget(self.nome)
        v.addWidget(self.estado)
        h.addWidget(self.parte, 1)
        h.addWidget(self.pai, 1)
        v.addLayout(h)

    def enche(self):
        atual = self.cfg["sensores"].get(self.a.id, self.a.sugerida)
        self.parte.clear()
        for v, t in {"": T("Não usar"), **{k: x[0] for k, x in PARTES.items()}, "novo": T("Outra parte do avatar")}.items():
            if v == "novo" and atual.startswith("custom:"):
                self.parte.addItem(f"Avatar: {atual[7:]}", atual)
            self.parte.addItem(T(t), v)
        self.parte.setCurrentIndex(max(0, self.parte.findData(atual)))
        self.pai.setVisible(atual.startswith("custom:"))

    def _escolhe(self, i):
        v = self.parte.itemData(i)
        if v == "novo":
            txt, ok = QInputDialog.getText(self, T("Outra parte do avatar"), T("Nome do parâmetro no avatar. Exemplo: Cauda"))
            try:
                v = "custom:" + nome_custom(txt.strip()) if ok else None
            except ValueError as e:
                self.tela.dona.avisa(T("Esse nome não serve"), str(e))
                v = None
        if v is not None:
            for x in self.tela.linhas.values():  # um aparelho por parte: escolher aqui libera o outro
                if x is not self and v and self.cfg["sensores"].get(x.a.id, x.a.sugerida) == v:
                    self.cfg["sensores"][x.a.id] = ""
                    x.enche()
            self.cfg["sensores"][self.a.id] = v
            self.a.solta()
        self.enche()

    def _pai(self, v):
        self.cfg["pai"][self.a.id] = v
        self.a.solta()

    def atualiza(self):
        a, parte = self.a, self.cfg["sensores"].get(self.a.id, self.a.sugerida)
        if mocap.relogio() - a.t > .5:
            t = T("Sem sinal")
        elif not parte:
            t = T("Mexendo") if a.mexe > .4 else T("Parado. Mexa um deles para saber qual é")
        elif parte in PARTES and PARTES[parte][1] and not a.casado:
            t = T("Dobre e estique esse membro na frente da câmera")
        else:
            t = T("Funcionando")
        if a.bateria is not None:
            t += T(", bateria em {b:.0%}", b=a.bateria)
        if t != self.estado.text():
            self.estado.setText(t)


BAIXA = "https://github.com/richard1410/VBT-Motion/releases/latest/download/VBT-Motion.apk"
PAPEL = dict(sensor="sensor", headset="headset", camera="câmera")


def desenha_qr(txt, lado):
    """QR nítido: cada quadradinho ocupa um número inteiro de pixels."""
    q = np.pad(cv2.QRCodeEncoder.create().encode(txt), 2, constant_values=255).astype(np.uint8)
    k = max(1, lado // len(q))
    img = QImage(q.tobytes(), len(q), len(q), len(q), QImage.Format_Grayscale8)
    return QPixmap.fromImage(img).scaled(k * len(q), k * len(q), Qt.KeepAspectRatio, Qt.FastTransformation)


CAMINHOS = dict(rede="Mesma rede", internet="Pela internet", cabo="Cabo USB")


class Atualizar(Tela):
    """A versão nova: a pessoa decide, e daí em diante não precisa fazer mais nada."""

    def __init__(self, dona):
        nova = dona.nova
        super().__init__(dona, T("Versão {v}", v=nova["versao"]))
        self.nova, self.obra = nova, None
        self.v.addWidget(rotulo(T("A versão {v} saiu", v=nova["versao"]), 20, peso=QFont.Bold))
        self.diz = rotulo(px=15)
        self.v.addWidget(self.diz)
        self.barra = QProgressBar(maximum=1000, textVisible=False)
        self.barra.setFixedHeight(8)
        self.barra.setAccessibleName(T("Baixando"))
        guarda = self.barra.sizePolicy()
        guarda.setRetainSizeWhenHidden(True)
        self.barra.setSizePolicy(guarda)
        self.barra.hide()
        self.v.addWidget(self.barra)
        self.v.addStretch()
        self.b_vai = botao(T("Atualizar agora") if nova["url"] else T("Abrir a página"), self._vai if nova["url"] else self._pagina, "principal")
        self.b_fecha = botao(T("Depois"), self.close)
        if nova["url"]:
            self.pe.addWidget(botao(T("Ver o que mudou"), self._pagina))
        self.pe.addStretch()
        self.pe.addWidget(self.b_fecha)
        self.pe.addWidget(self.b_vai)
        self.resize(500, 230)
        self.passo = QTimer(self, interval=150)
        self.passo.timeout.connect(self.atualiza)
        self.atualiza()

    def _foca(self):
        self.b_vai.setFocus()

    def _pagina(self):
        webbrowser.open(self.nova["pagina"])

    def _vai(self):
        self.dona._nao_perde()
        self.obra = Atualizacao(self.nova)
        self.passo.start()
        self.atualiza()

    def atualiza(self):
        o = self.obra
        fase = o.fase if o else ""
        andando = fase in ("baixa", "instala", "pronto")
        self.barra.setVisible(andando)
        self.b_vai.setVisible(not andando)
        self.b_fecha.setVisible(fase != "instala")
        self.b_fecha.setText(T("Cancelar") if andando else T("Depois"))
        if fase == "baixa":
            self.barra.setValue(round(o.feito * 1000))
            mb = self.nova["tamanho"] / 1e6
            t = T("Baixando: {a:.0f} de {b:.0f} MB", a=o.feito * mb, b=mb)
        elif andando:
            self.barra.setMaximum(0)
            t = T("Instalando. O programa fecha e abre de novo sozinho.") if mocap.WINDOWS else T("Instalando. O sistema pede a sua senha, e depois o programa abre de novo sozinho.")
        elif fase == "erro":
            t = o.erro
        elif self.nova["url"]:
            t = T("Você está na {v}. Câmeras, calibração e configurações continuam como estão.", v=mocap.VERSAO)
        else:
            t = T("Você está na {v}. Esta cópia roda pelo código: baixe o novo por cima e rode o instalar outra vez.", v=mocap.VERSAO)
        if t != self.diz.text():
            self.diz.setText(t)
        if fase == "erro":
            self.passo.stop()
        elif fase == "pronto":
            self.passo.stop()
            self.dona.close() if mocap.WINDOWS else self.dona.reabre()  # no Windows quem abre de novo é o instalador

    def closeEvent(self, e):
        if self.obra and self.obra.fase == "instala":
            return e.ignore()
        if self.obra:
            self.obra.viva = False
        super().closeEvent(e)


class LigarCelular(Tela):
    """Um QR só. A pessoa diz por onde o celular vem, e a tela conta o que está acontecendo até ele chegar."""

    def __init__(self, dona):
        super().__init__(dona, T("Ligar o celular"))
        self.era, self.cfg["celular"], self.copiou = self.cfg["celular"], True, -9.
        self.dona.salva()
        self.cel, self.url, self.desde = mocap.servidor_celular(self.cfg), None, mocap.relogio()
        self.por = Opcoes(T("Por onde o celular vem"), {k: T(t) for k, t in CAMINHOS.items()}, "internet" if self.cel.tunel else "cabo" if rede.cabos() else "rede", self._por)
        self.v.addWidget(self.por)
        meio, lado, self.qr, self.como, self.estado = QHBoxLayout(), QVBoxLayout(), QLabel(alignment=Qt.AlignCenter), rotulo(px=15), rotulo(px=15, peso=QFont.DemiBold)
        self.qr.setFixedSize(264, 264)
        self.qr.setStyleSheet(f"background: {PALCO}; border-radius: 4px;")
        self.qr.setWordWrap(True)
        self.qr.setAccessibleName(T("QR que liga o celular a este PC"))
        meio.setSpacing(22)
        meio.addWidget(self.qr, 0, Qt.AlignTop)
        lado.setSpacing(14)
        lado.addWidget(self.como)
        self.b_cabo, self.adb = botao(T("Ligar pelo adb"), self._cabo), bool(shutil.which("adb"))  # só para quem já tem
        self.b_copia = botao(T("Copiar o endereço"), self._copia)
        self.b_usa = botao(T("Escolher esta câmera"), lambda: (self.dona.procurar(), self.close()), "principal")
        for b in (self.b_cabo, self.b_copia, self.b_usa):
            lado.addWidget(b, 0, Qt.AlignLeft)
        lado.addStretch()
        meio.addLayout(lado, 1)
        self.v.addSpacing(4)
        self.v.addLayout(meio)
        self.v.addSpacing(4)
        self.v.addWidget(self.estado)
        self.v.addStretch()
        self.fim(botao(T("Aplicativo para Android"), lambda: Aplicativo(self).exec()))
        self.resize(660, 470)
        self.passo = QTimer(self, interval=250)
        self.passo.timeout.connect(self.atualiza)
        self.passo.start()
        self._por(self.por.valor())

    def _por(self, v):
        self.cel.internet(v == "internet")
        self.desde = mocap.relogio()
        self.atualiza()

    def _como(self, por):
        """O que fazer agora. No cabo, primeiro o celular precisa abrir a rede dele."""
        if por == "cabo" and not rede.cabos():
            return T("1. Ligue o celular ao PC pelo cabo.\n2. Nas configurações do celular, procure por tethering e ligue o Tethering USB (em alguns, Ancoragem USB).\n3. O QR aparece aqui.\n\n"
                     "É o caminho com menos atraso, e não precisa do modo desenvolvedor. Deixe o Wi-Fi do celular ligado, para o PC não gastar os seus dados móveis.")
        return dict(
            cabo=T("1. Aponte a câmera do celular para o QR e abra o endereço.\n2. O navegador avisa que a conexão não é particular: o endereço é deste PC, não de um site. Toque em Avançado e em Continuar.\n3. Escolha Câmera.\n\n"
                   "Deixe o cabo ligado e o Wi-Fi do celular também, para o PC não gastar os seus dados móveis."),
            rede=T("1. Aponte a câmera do celular para o QR e abra o endereço.\n2. O navegador avisa que a conexão não é particular: o endereço é deste PC, não de um site. Toque em Avançado e em Continuar.\n3. Escolha Câmera.\n\n"
                   "O PC pode estar no cabo e o celular no Wi-Fi, desde que seja o mesmo roteador."),
            internet=T("1. Aponte a câmera do celular para o QR e abra o endereço.\n2. Escolha Câmera.\n\nServe de qualquer rede, até do 4G. A imagem passa pelos servidores da Cloudflare, chega com mais atraso e gasta perto de 1 GB por hora."),
)[por]

    def atualiza(self):
        self.cel = mocap.CEL or self.cel
        por, c = self.por.valor(), self.cel
        url = dict(rede=c.url() if rede.redes()[0] else "", internet=c.url_internet(), cabo=c.url(cabo=True) if rede.cabos() else "")[por]
        if (como := self._como(por)) != self.como.text():
            self.como.setText(como)
        self.b_cabo.setVisible(por == "cabo" and self.adb and not url)
        espera = por == "internet" and not url and c.tunel
        if espera:
            self.qr.setText(c.tunel.estado())
        if url != self.url:
            self.url = url
            if url:
                self.qr.setPixmap(desenha_qr(url, 256))
        self.como.setVisible(por != "rede" or bool(url))
        self.qr.setVisible(bool(url or espera))  # sem endereço não há QR: o motivo está escrito embaixo
        x = next(iter(c.cameras()), None) or next((x for x in list(c.ligacoes) if x.viva), None)
        self.muro = rede.muro(c.servidores[-1].server_address[1]) if por != "internet" and url and c.servidores and not x else ""
        self.b_copia.setVisible(bool(url or self.muro))
        self.b_copia.setText(T("Copiado") if mocap.relogio() - self.copiou < 2 else T("Copiar o comando") if self.muro else T("Copiar o endereço"))
        camera = x and x.papel == "camera" and x.quadro is not None
        self.b_usa.setVisible(bool(camera and isinstance(self.dona.sessao, mocap.Motor) and f"celular/{x.id}" not in self.cfg["cameras"]))
        self.estado.setText(c.aviso or (chegou(x) if x else "" if espera else self._falta(por)))

    def _copia(self):
        QGuiApplication.clipboard().setText(self.muro or self.url)
        self.copiou = mocap.relogio()
        self.atualiza()

    def _cabo(self):
        """O adb pode levar segundos para responder: fora da tela, para ela não travar."""
        res, cel = [], self.cel
        th = threading.Thread(target=lambda: res.append(cel.cabo()), daemon=True)
        th.start()
        self.b_cabo.setEnabled(False)
        self.b_cabo.setText(T("Procurando"))

        def ve():
            if th.is_alive():
                return
            passo.stop()
            self.b_cabo.setEnabled(True)
            self.b_cabo.setText(T("Ligar pelo adb"))
            if res and res[0]:
                self.dona.avisa(T("Nada no cabo"), res[0])
        passo = QTimer(self, interval=100)
        passo.timeout.connect(ve)
        passo.start()

    def closeEvent(self, e):
        c = self.cel
        if not c.ligacoes and mocap.relogio() - c.bateu > 60:  # ninguém veio: nada fica aberto
            c.internet(False)
            self.cfg["celular"] = self.era
        super().closeEvent(e)

    def _falta(self, por):
        """O que impede, do mais certo para o mais provável."""
        if mocap.relogio() - self.cel.bateu < 60:
            return T("O celular abriu a página. Agora escolha Câmera nele.")
        muro = self.muro
        if por == "rede" and rede.redes()[1]:
            return T("Há uma VPN ligada neste PC, e ela costuma barrar o celular. Desligue a VPN ou use Pela internet.")
        if por == "rede" and not rede.redes()[0]:
            return T("Este PC está sem rede. Ligue o Wi-Fi ou o cabo de rede, ou use Cabo USB.")
        if por == "cabo" and not rede.cabos():
            return T("Esperando o Tethering USB")
        if muro:
            return T("O firewall deste PC está ligado. Para o celular entrar, rode no terminal:  {comando}", comando=muro)
        if por == "rede" and mocap.relogio() - self.desde > 20:
            return T("Ainda nada. Se a página não abre no celular, a rede ou o firewall está barrando: use Pela internet.")
        if por == "cabo" and mocap.WINDOWS and mocap.relogio() - self.desde > 20:
            return T("Ainda nada. O Windows trata essa rede como pública e barra o celular: em Configurações, Rede e Internet, Ethernet, escolha Rede privada.")
        return T("Esperando o celular")


def chegou(x):
    if x.papel == "camera" and x.quadro is not None:
        return T("{nome} filmando em {w} x {h}. Pode fechar esta tela.", nome=x.nome, w=x.quadro.width, h=x.quadro.height)
    return f"{x.nome}: {T(PAPEL[x.papel])}" + (T(", resposta em {ms:.0f} ms", ms=x.ping) if x.ping else "")


class Aplicativo(QDialog):
    """O QR que baixa o aplicativo."""

    def __init__(self, dona):
        super().__init__(dona)
        self.setWindowTitle(T("Aplicativo para Android"))
        v, qr = QVBoxLayout(self), QLabel(alignment=Qt.AlignCenter)
        v.setContentsMargins(20, 20, 20, 16)
        v.setSpacing(14)
        qr.setPixmap(desenha_qr(BAIXA, 230))
        qr.setAccessibleName(T("QR para baixar o aplicativo: {link}", link=BAIXA))
        v.addWidget(rotulo(T("Filma em 60 fps, continua com a tela apagada e reconhece este PC da próxima vez. Android 7 ou mais novo.")))
        v.addWidget(qr)
        v.addWidget(rotulo(T("Depois de instalar, abra e toque em Ler o QR do PC."), 13, "apagado"))
        v.addWidget(botao(T("Fechar"), self.close), 0, Qt.AlignRight)
        self.setFixedWidth(360)


class Dispositivos(Tela):
    def __init__(self, dona):
        super().__init__(dona, T("Dispositivos"), CorpoSensores(dona), 400)
        self.vazio, self.linhas = rotulo(), {}
        self.lista = QVBoxLayout()
        self.lista.setSpacing(2)
        secao(self.v, T("Sensores de movimento"))
        self.v.addWidget(self.vazio)
        dentro, rola = QWidget(), QScrollArea()  # quem tem dez trackers rola a lista
        dentro.setLayout(self.lista)
        self.lista.setContentsMargins(0, 0, 8, 0)
        self.lista.setAlignment(Qt.AlignTop)
        rola.setWidget(dentro)
        rola.setWidgetResizable(True)
        rola.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        rola.viewport().setAutoFillBackground(False)
        dentro.setAutoFillBackground(False)
        self.rola = rola
        self.v.addWidget(rola, 1)
        secao(self.v, T("Celular"))
        self.usa = QCheckBox(T("Aceitar celulares"))
        self.usa.setChecked(self.cfg["celular"] or self.cfg["headset"])
        self.usa.setEnabled(not self.cfg["headset"])
        self.usa.toggled.connect(self._celular)
        self.v.addWidget(self.usa)
        self.ligados = rotulo(px=13, nome="apagado")
        self.v.addWidget(self.ligados)
        self.v.addWidget(botao(T("Ligar o celular"), self._liga), 0, Qt.AlignLeft)
        self.v.addStretch()
        self.fim()
        self.resize(960, 640)
        self.passo = QTimer(self, interval=250)
        self.passo.timeout.connect(self.atualiza)
        self.passo.start()
        self.atualiza()

    def _celular(self, sim):
        if not sim and mocap.CEL and mocap.CEL.pares and not self.dona.certeza(T("Aceitar celulares"), T("Os celulares que já entraram vão precisar ler o QR de novo."), T("Desligar")):
            return self._marca(True)
        self.muda("celular", sim)
        if not sim and mocap.CEL:
            mocap.CEL.esquece()
        self.dona.salva()
        self.dona.voltar()

    def _marca(self, sim):
        self.usa.blockSignals(True)
        self.usa.setChecked(sim)
        self.usa.blockSignals(False)

    def _liga(self):
        self.dona.abre(LigarCelular)

    def atualiza(self):
        self._marca(self.cfg["celular"] or self.cfg["headset"])  # a tela Ligar o celular também liga e desliga
        s = self.dona.sessao
        m = s if isinstance(s, mocap.Motor) and s.sensores else None
        ap = {a.id: a for a in m.sensores.lista()} if m else {}
        for k in [k for k, x in self.linhas.items() if ap.get(k) is not x.a]:
            self.linhas.pop(k).deleteLater()
        for k, a in ap.items():
            if k not in self.linhas:
                self.linhas[k] = LinhaSensor(self, a)
                self.lista.addWidget(self.linhas[k])
            self.linhas[k].atualiza()
        self.vazio.setVisible(not ap)
        self.rola.setVisible(bool(ap))
        partes = {k: self.cfg["sensores"].get(k, a.sugerida) for k, a in ap.items()}
        self.cena.usados = {(self.cfg["pai"].get(k, "quadril") if partes[k].startswith("custom:") else partes[k]): (a.nome, mocap.relogio() - a.t < .5, a.mexe > .4) for k, a in ap.items() if partes[k]}
        if not m:
            self.vazio.setText(T("Abra a câmera para ver os sensores."))
        elif not m.sensores.aberta["slime"]:
            self.vazio.setText(T("Outro programa usa a porta dos trackers, quase sempre o SlimeVR Server. Feche-o e reabra este, ou ligue nele a saída VMC para a porta 39539."))
        else:
            self.vazio.setText(T("Nenhum. Ligue o tracker SlimeVR na rede deste PC. No owoTrack, use {ip}, porta 6969.", ip=rede.ip_local()))
        lig = [chegou(x) for x in list(mocap.CEL.ligacoes)] if mocap.CEL else []
        self.ligados.setVisible(bool(lig))
        self.ligados.setText("\n".join(lig))


class Pose(QAbstractButton):
    """Um quadradinho da lista de poses: a figura, o nome e, se houver, o que ela faz."""

    def __init__(self, tela, k):
        super().__init__()
        self.tela, self.k, self.vendo = tela, k, None
        self.setCheckable(True)
        self.setFixedSize(116, 128)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.diz()

    def acao(self):
        return perfil(self.tela.cfg)["acoes"].get(self.k, "nada")

    def diz(self):
        self.setAccessibleName(f"{T(NOMES[self.k])}: {T(ACOES[self.acao()][0])}")
        self.update()

    def sizeHint(self):
        return QSize(116, 128)

    def paintEvent(self, _):
        p, r, c = QPainter(self), QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5), QPainterPath()
        p.setRenderHint(QPainter.Antialiasing)
        c.addRoundedRect(r, 5, 5)
        cheio, sim = self.acao() != "nada", self.isChecked()
        p.fillPath(c, QColor(ACESO if sim else "#4A4A4A" if self.underMouse() else PALCO if cheio else CAMPO))
        if self.vendo:  # é esta que a câmera está vendo agora: azul na mão esquerda, laranja na direita, metade de cada nas duas
            for i, cor in enumerate(self.vendo):
                p.setClipRect(QRectF(i * self.width() / len(self.vendo), 0, self.width() / len(self.vendo), self.height()))
                p.setPen(QPen(QColor(cor), 3))
                p.drawPath(c)
            p.setClipping(False)
        elif self.hasFocus():
            p.setPen(QPen(QColor("#1B1B1B" if sim else "#FFFFFF"), 1.5))
            p.drawPath(c)
        m = figura(self.k, 74)
        p.drawPixmap(int((self.width() - 74) / 2), 8, m)
        cor, alt = QColor("#1B1B1B" if sim else TEXTO), 18 if cheio else 36
        p.setPen(cor)
        p.setFont(fonte(13))
        nome = T(NOMES[self.k])
        p.drawText(QRectF(4, 85, self.width() - 8, alt), Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap, p.fontMetrics().elidedText(nome, Qt.ElideRight, self.width() - 10) if cheio else nome)
        if cheio:
            p.setFont(fonte(12, QFont.Bold))
            p.drawText(QRectF(4, 103, self.width() - 8, 18), Qt.AlignCenter, p.fontMetrics().elidedText(T(ACOES[self.acao()][0]).split(":")[0], Qt.ElideRight, self.width() - 10))


class Vestindo(QWidget):
    """Enquanto as figuras das poses carregam, o personagem veste a fantasia de gente. Uma vez por uso; clique ou tecla pula."""
    CENAS = .9, 1.1, .9, 1.  # segundos de cada uma
    visto = False

    def __init__(self, tela):
        super().__init__(tela)
        self.tela, self.k, self.t0, self.falta = tela, 0, mocap.relogio(), [(k, px) for k in NOMES for px in (74, 190)]
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName(T("Preparando cena"))
        self.figs = [figura(f"veste_{i}", 400) for i in range(1, 5)]
        self.passo = QTimer(self, interval=16)
        self.passo.timeout.connect(self._anda)
        self.passo.start()
        self.resize(tela.size())
        self.show()
        self.raise_()
        self.setFocus()

    def _anda(self):
        if self.size() != self.tela.size():
            self.resize(self.tela.size())
        if self.falta:
            figura(*self.falta.pop())
        if mocap.relogio() - self.t0 > self.CENAS[self.k]:
            self.k, self.t0 = self.k + 1, mocap.relogio()
            if self.k == len(self.CENAS):
                return self.sai()
            self.update()

    def sai(self):
        Vestindo.visto, self.tela.vestindo = True, None
        self.passo.stop()
        self.hide()
        self.deleteLater()
        self.tela.poses[self.tela.k].setFocus()

    def mousePressEvent(self, _):
        self.sai()

    def keyPressEvent(self, _):
        self.sai()

    def paintEvent(self, _):
        p, k = QPainter(self), min(self.k, 3)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.fillRect(self.rect(), QColor(PALCO))
        m, meio = self.figs[k], self.width() / 2
        lado = min(400, self.height() - 110)
        p.drawPixmap(QRectF(meio - lado / 2, 20, lado, lado), m, QRectF(m.rect()))
        p.setPen(QColor(TEXTO))
        p.setFont(fonte(20, QFont.Bold))
        p.drawText(QRectF(0, self.height() - 80, self.width(), 30), Qt.AlignCenter, T("Preparando cena"))
        p.setPen(Qt.NoPen)  # as quatro cenas, em pontinhos
        for i in range(4):
            p.setBrush(QColor("#FFFFFF" if i <= k else "#5A5A5A"))
            p.drawEllipse(QRectF(meio - 33 + i * 18, self.height() - 38, 8, 8))


class Gestos(Tela):
    def __init__(self, dona):
        super().__init__(dona, T("Gestos"))
        self.cfg_antes, self.poses, self.grupo = None, {}, QButtonGroup(self)
        self.v.setSpacing(6)
        tudo, esq, dir_ = QHBoxLayout(), QVBoxLayout(), QVBoxLayout()
        tudo.setSpacing(24)
        esq.setSpacing(8)
        poses = {k: Pose(self, k) for k in NOMES}
        colunas = max(3, min(7, (self.screen().availableGeometry().width() - 400) // (max(b.sizeHint().width() for b in poses.values()) + 6)))  # 400: a coluna da direita, as margens e a rolagem
        for titulo, quais in ((T("Com a mão"), list(POSES)), (T("Com o rosto"), [k for k in NOMES if k not in POSES])):
            secao(esq, titulo)
            g = QGridLayout()
            g.setSpacing(6)
            for i, k in enumerate(quais):
                b = self.poses[k] = poses[k]
                self.grupo.addButton(b)
                b.clicked.connect(lambda _, k=k: self.escolhe(k))
                g.addWidget(b, i // colunas, i % colunas)
            g.setColumnStretch(colunas, 1)
            esq.addLayout(g)
        esq.addStretch()
        tudo.addLayout(esq)
        lado = QWidget()
        lado.setFixedWidth(300)
        lado.setLayout(dir_)
        dir_.setContentsMargins(0, 0, 0, 0)
        dir_.setSpacing(8)
        self.grande, self.nome = QLabel(), rotulo(px=22, peso=QFont.Bold)
        self.grande.setAlignment(Qt.AlignCenter)
        self.nome.setAlignment(Qt.AlignCenter)
        dir_.addWidget(self.grande)
        dir_.addWidget(self.nome)
        self.agora = rotulo(px=14, nome="apagado")
        self.agora.setAlignment(Qt.AlignCenter)
        dir_.addWidget(self.agora)
        dir_.addSpacing(8)
        self.faz = combo({k: x[0] for k, x in ACOES.items()}, "nada", self._muda, T("O que esta pose aperta"))
        campo(dir_, T("O que esta pose aperta em {nome}", nome=T(perfil(self.cfg)["nome"])), self.faz)
        self.efeito = rotulo(px=14, peso=QFont.Bold)
        dir_.addWidget(self.efeito)
        dir_.addWidget(rotulo(T("Sem lado escrito, vale a mão que fez a pose. Durante a pose, essa mão não aperta mais nada.")
                              + (" " + T("Com headset, valem os botões dos seus controles. Aqui, só pausar, recentrar e calibrar.") if self.cfg["destino"] in ("headset_pc", "quest") else ""), 13, "apagado"))
        dir_.addSpacing(8)
        dir_.addWidget(Barra(T("Segurar a pose por"), (1, 30), round(self.cfg["segurar_s"] * 10), lambda x: f"{dec(x / 10)} s", lambda x: self.muda("segurar_s", x / 10)))
        self.forca = Barra(T("Força da expressão"), (20, 90), round(self.cfg["expressao"]), lambda x: f"{x}%", lambda x: self.muda("expressao", x))
        self.forca.setToolTip(T("Diminua se o rosto não consegue fazer a expressão inteira. Aumente se ela vale sem querer."))
        dir_.addWidget(self.forca)
        dir_.addStretch()
        dir_.addWidget(rotulo(T("Parâmetros do avatar: MocapGestoE e MocapGestoD, de 1 a 14, na ordem da lista. Expressão usada como botão também aparece no rosto."), 12, "apagado"))
        tudo.addWidget(lado)
        self.v.addLayout(tudo)
        self.fim(botao(T("Botões e perfis de jogo"), dona.controles))
        self.escolhe(next((k for k in NOMES if perfil(self.cfg)["acoes"].get(k, "nada") != "nada"), "punho"))
        self.poses[self.k].setFocus()
        self.vestindo = None if Vestindo.visto else Vestindo(self)
        self.passo = QTimer(self, interval=100)
        self.passo.timeout.connect(self.atualiza)
        self.passo.start()
        self.atualiza()

    def escolhe(self, k):
        self.k = k
        self.poses[k].setChecked(True)
        self.forca.setVisible(k not in POSES)
        self.grande.setPixmap(figura(k, 190))
        self.nome.setText(T(NOMES[k]))
        self.faz.setCurrentIndex(self.faz.findData(perfil(self.cfg)["acoes"].get(k, "nada")))
        self._diz()

    def _diz(self):
        p = perfil(self.cfg)
        t = no_jogo(p, p["acoes"].get(self.k, "nada"))
        self.efeito.setText(T("No jogo: {efeito}", efeito=t) if t else "")

    def _muda(self, v):
        meu(self.cfg)["acoes"][self.k] = v
        self.poses[self.k].diz()
        self._diz()

    def atualiza(self):
        s = self.dona.sessao
        a = s.acoes if isinstance(s, mocap.Motor) else None
        ps = a.poses if a else [None, None]
        cores = {k: tuple(c for p, c in zip(ps, (ESQ, DIR)) if p == k) for k in ps if k}
        for k, b in self.poses.items():
            if b.vendo != cores.get(k):
                b.vendo = cores.get(k)
                b.update()
        t = ", ".join(T(m, pose=T(NOMES[p])) for p, m in zip(ps, (T("{pose} na esquerda"), T("{pose} na direita"))) if p)
        self.agora.setText(T("Agora: {pose}", pose=t) if t else T("Faça uma pose: a figura dela acende") if a else T("Abra a câmera para testar as poses"))


# botão -> como apertar em qualquer jogo: controle de Xbox, teclado e mouse. Entre colchetes vai uma tecla ou botão, desenhado como tal
LINHAS = dict(gatilho=("[RT] [LT]", "Clique esquerdo"), grip=("[RB] [LB]", "Clique direito"), a_d=("[A]", ""), a_e=("[X]", ""), b_d=("[B]", ""), b_e=("[Y] [Menu]", ""),
              aperta_d=("[RS]", ""), aperta_e=("[View] [LS]", ""), eixo_d=("Analógico", "[←] [→] [Q] [E]"), eixo_e=("Analógico", "[W] [A] [S] [D]"))
EIXOS = dict(eixo_d="Analógico direito", eixo_e="Analógico esquerdo")
PINCAS = dict(simples=dict(gatilho=("pinca", "usar"), grip=("punho",)),
              completos=dict(gatilho=("pinca", "usar"), grip=("punho",), a_d=("pinca_minimo",), b_d=("pinca_anelar",), b_e=("pinca_anelar",), eixo_d=("pinca_medio",), eixo_e=("pinca_medio",)), desligados={})
MAOS = dict(pinca="Pinça", usar="Dobrar o indicador", punho="Punho", pinca_minimo="Pinça do mindinho", pinca_anelar="Pinça do anelar", pinca_medio="Pinça do médio e arrastar")


def no_jogo(p, acao):
    """O que a ação faz no jogo do perfil, no idioma da pessoa."""
    if acao == "radial":
        return no_jogo(p, "aperta")
    if acao == "mexe":
        return no_jogo(p, "eixo")
    lados = [T(efeito(p, f"{acao}_{l}")) for l in LADOS if efeito(p, f"{acao}_{l}")] if acao in (*BOTOES, "eixo") else []
    return T("{a} na esquerda, {b} na direita", a=lados[0], b=lados[1]) if len(set(lados)) == 2 else lados[0] if lados else T(efeito(p, acao))


def solto(r):
    """Rótulo de uma linha só: quem cede espaço é o campo ao lado."""
    r.setWordWrap(False)
    return r


class Controles(Tela):
    """Um perfil por jogo: cada botão do controle VR, o que ele faz ali e como apertar com as mãos, com o Xbox ou com o teclado."""

    def __init__(self, dona):
        super().__init__(dona, T("Controles"))
        self.tem, self.quadro = instalados(mocap.pasta_steam()), None
        self.resize(1120, 700)
        self.fim(botao(T("Escolher gestos"), dona.gestos))
        self.monta()
        self.passo = QTimer(self, interval=60)
        self.passo.timeout.connect(self.acende)
        self.passo.start()

    def monta(self):
        """Tudo de novo: o perfil mudou."""
        c, p, antes = self.cfg, perfil(self.cfg), self.quadro
        self.quadro, v, topo, g = QWidget(), QVBoxLayout(), QHBoxLayout(), QGridLayout()
        self.quadro.setLayout(v)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        lista = {k: T(t) + (f" ({T('instalado')})" if k in PRONTOS and PRONTOS[k]["steam"] in self.tem else "") for k, t in nomes(c).items()}
        self.jogo = combo(lista, c["perfil"], lambda k: (self.muda("perfil", k), self.monta()), T("Jogo"))
        topo.addWidget(rotulo(T("Jogo"), 17, peso=QFont.Bold))
        topo.addWidget(self.jogo, 1)
        topo.addWidget(botao(T("Criar perfil"), self.novo))
        self.volta = botao(T("Voltar ao original") if c["perfil"] in PRONTOS else T("Apagar perfil"), self.tira)
        self.volta.setEnabled(c["perfil"] in c["perfis"])
        topo.addWidget(self.volta)
        v.addLayout(topo)
        if p["nota"]:
            v.addWidget(rotulo(T(p["nota"]), 13, "apagado"))
        if mocap.tampado(c):
            v.addWidget(rotulo(T("Com headset, valem os botões dos seus controles. Aqui, só pausar, recentrar e calibrar."), 13, "apagado"))
        h = QHBoxLayout()
        h.addWidget(rotulo(T("Gestos da mão")))
        h.addWidget(Opcoes(T("Gestos da mão"), dict(simples=T("Gatilho e grip"), completos=T("Todos os botões"), desligados=T("Desligados")), p["gestos"], self._gestos), 1)
        v.addLayout(h)
        if p["gestos"] != "desligados":
            h = QHBoxLayout()
            h.setSpacing(8)
            pinca = Barra(T("Sensibilidade da pinça"), (60, 160), round(c["pinca"]), lambda x: f"{x}%", lambda x: self.muda("pinca", x))
            pinca.setToolTip(T("Aumente se a pinça não pega. Diminua se ela clica sozinha."))
            curso = Barra(T("Arrastar até o máximo do analógico"), (5, 30), round(c["arraste_cm"]), lambda x: f"{x} cm", lambda x: self.muda("arraste_cm", x))
            curso.setToolTip(T("Diminua para andar e usar o menu redondo mexendo pouco a mão."))
            h.addWidget(pinca, 1)
            h.addWidget(curso, 1)
            v.addLayout(h)
        g.setVerticalSpacing(3)
        for k, t in enumerate((T("Botão no controle VR"), T("O que faz no jogo"), T("Com as mãos"), T("Controle de Xbox"), T("Teclado e mouse"))):
            g.addWidget(solto(rotulo(t, 13, "apagado")), 0, k)
        self.estreita = estreita = self.screen().availableGeometry().width() < 1100  # letra grande em notebook: as figuras das mãos ficam sem o nome do lado, que aparece ao parar o mouse
        self.luzes, self.teclas = {}, {}
        for i, (k, (xbox, fixo)) in enumerate(LINHAS.items(), 1):
            luz = self.luzes[k] = QFrame()
            luz.setFixedSize(5, 34)
            luz.setAutoFillBackground(True)
            nome = T(EIXOS[k] if k in EIXOS else ACOES[k][0])
            faz = QLineEdit(T(efeito(p, k)), placeholderText=T("Escreva aqui"), maxLength=80)
            faz.setAccessibleName(T("O que {botao} faz no jogo", botao=nome))
            faz.setCursorPosition(0)  # o começo da frase é o que importa ver
            faz.textEdited.connect(lambda t, k=k: self._guarda("faz", k, t.strip()))
            h = QHBoxLayout()
            h.setSpacing(8)
            h.addWidget(luz)
            h.addWidget(solto(rotulo(nome, peso=QFont.Bold)), 1)
            g.addLayout(h, i, 0)
            g.addWidget(faz, i, 1)
            g.addLayout(self._maos(p, k), i, 2)
            g.addWidget(Teclas(T(xbox), True), i, 3)
            h, tecla = QHBoxLayout(), dict(gatilho="gatilho_e", grip="grip_e").get(k, k)
            h.setSpacing(4 if estreita else 6)
            if fixo:
                h.addWidget(Teclas(T(fixo)), 1)
            if k not in EIXOS:
                if fixo:
                    h.addWidget(solto(rotulo(T("na esquerda"), 13, "apagado")))
                w = self.teclas[tecla] = combo({"": "Nenhuma", **{x: "Espaço" if x == "espaco" else x.upper() for x in LETRAS}}, p["teclas"].get(tecla, ""), lambda x, a=tecla: self._tecla(a, x),
                                               T("Tecla de {botao}", botao=T(ACOES[tecla][0])))
                w.setFixedWidth(115 if estreita else 122)
                h.addWidget(w)
            if not fixo:
                h.addStretch()
            g.addLayout(h, i, 4)
        g.setHorizontalSpacing(4 if estreita else 18)
        g.setColumnMinimumWidth(1, 90 if estreita else 150)
        g.setColumnStretch(1, 3)
        g.setColumnStretch(2, 2)
        v.addLayout(g)
        h = QHBoxLayout()
        exe = ", ".join(p["exe"])
        h.addWidget(rotulo(T("O teclado vale com a janela do jogo na frente ({exe}). Arrastar com o botão do meio do mouse mexe o analógico direito.", exe=exe) if exe else
                           T("Escolha o programa do jogo. Até lá, o teclado só vale com o SteamVR na frente."), 13, "apagado"), 1)
        h.addWidget(botao(T("Escolher o programa do jogo"), self.programa))
        v.addLayout(h)
        if "vrchat.exe" in p["exe"]:
            v.addWidget(Teclas(T("Menu redondo no Xbox: [View] abre, o direcional ou o analógico aponta, [A] escolhe, [B] volta.")))
        h = QHBoxLayout()
        h.setSpacing(18)
        folga = Barra(T("Folga do analógico do Xbox"), (5, 50), round(c["folga"]), lambda x: f"{x}%", lambda x: self.muda("folga", x))
        folga.setToolTip(T("Aumente se o avatar anda ou vira sozinho."))
        vibra = QCheckBox(T("Vibrar quando o jogo pedir"))
        vibra.setChecked(c["vibra"])
        vibra.toggled.connect(lambda x: self.muda("vibra", x))
        h.addWidget(folga, 1)
        h.addWidget(vibra, 1)
        v.addLayout(h)
        v.addWidget(rotulo(T("Controle de Xbox ligado desliga os gestos. Para o de PlayStation, abra antes o DS4Windows."), 13, "apagado"))
        v.addStretch()
        self.v.addWidget(self.quadro)
        if antes:
            self.v.removeWidget(antes)
            antes.hide()
            antes.deleteLater()

    def _maos(self, p, k):
        """As figuras do que as mãos fazem para apertar este botão."""
        h, base = QHBoxLayout(), k.split("_")[0]
        quais = [(x, T(MAOS[x])) for x in PINCAS[p["gestos"]].get(k, ())]
        quais += [(x, T(NOMES[x])) for x, a in p["acoes"].items() if a in (k, base) or a == "radial" and base == "aperta" or a == "mexe" and base == "eixo" or base == k and a.split("_")[0] == k]
        h.setSpacing(4)
        for x, t in quais:
            fig = QLabel()
            fig.setPixmap(figura(x, 36))
            fig.setToolTip(t)
            fig.setAccessibleName(t)
            h.addWidget(fig)
            if len(quais) < 2 and not self.estreita:
                h.addWidget(rotulo(t, 13), 1)
        if len(quais) > 1 and not self.estreita:
            h.addWidget(rotulo(", ".join(t for _, t in quais), 13), 1)
        return h

    def _mudou(self):
        self.volta.setEnabled(True)

    def _guarda(self, onde, k, x):
        meu(self.cfg)[onde][k] = x
        self._mudou()

    def _gestos(self, x):
        meu(self.cfg)["gestos"] = x
        self.monta()

    def _tecla(self, a, x):
        t = meu(self.cfg)["teclas"]
        for b in [b for b, y in t.items() if x and y == x and b != a]:  # uma tecla por botão: escolher aqui libera o outro
            t[b] = ""
            self.teclas[b].setCurrentIndex(0)
        self._guarda("teclas", a, x)

    def novo(self):
        nome, ok = QInputDialog.getText(self, T("Criar perfil"), T("Nome do jogo. O perfil começa igual a este:"))
        if ok and nome.strip():
            cria(self.cfg, nome.strip()[:60])
            self.dona.salva()
            self.monta()

    def tira(self):
        q = QMessageBox(QMessageBox.NoIcon, self.volta.text(), T("As mudanças em {nome} serão apagadas.", nome=T(perfil(self.cfg)["nome"])), parent=self)
        sim = q.addButton(self.volta.text(), QMessageBox.AcceptRole)
        q.addButton(T("Cancelar"), QMessageBox.RejectRole)
        q.exec()
        if q.clickedButton() is sim:
            apaga(self.cfg)
            self.dona.salva()
            self.monta()

    def programa(self):
        arq = QFileDialog.getOpenFileName(self, T("Escolher o programa do jogo"), str(mocap.pasta_steam() or ""), T("Programas") + " (*.exe)")[0]
        if arq:
            meu(self.cfg)["exe"] = [Path(arq).name.lower()]
            self.monta()

    def acende(self):
        """A linha acende enquanto o botão está apertado: dá para testar gesto, controle e tecla olhando esta tela."""
        d = self.dona.maos.d
        for k, luz in self.luzes.items():
            base, _, l = k.partition("_")
            campo_ = "eixo" if base == "eixo" else BOTOES[base][1]
            cor = next((c for i, c in enumerate((ESQ, DIR)) if d and l in ("", "ed"[i]) and np.any(np.asarray(d["maos"][i][campo_]) > .5 if campo_ != "eixo" else np.abs(d["maos"][i]["eixo"]) > .1)), None)
            pal = luz.palette()
            pal.setColor(luz.backgroundRole(), QColor(cor) if cor else self.palette().window().color())
            luz.setPalette(pal)


class Virar(Tela):
    def __init__(self, dona):
        super().__init__(dona, T("Virar e andar"), SalaVirar(dona), 350)
        c, v = self.cfg, self.v
        secao(v, T("Virar"))
        v.addWidget(combo(VIRAR, c["virar"], lambda x: (self.muda("virar", x), arruma()), T("Virar")))
        self.de = Barra(T("Começa a virar em"), (10, 60), round(c["virar_de"]), lambda x: f"{x}°", lambda x: self.muda("virar_de", x))
        self.vel = Barra(T("Velocidade"), (20, 240), round(c["virar_vel"]), lambda x: T("{x}° por s", x=x), lambda x: self.muda("virar_vel", x))
        v.addWidget(self.de)
        v.addWidget(self.vel)
        secao(v, T("Olhar em volta"))
        v.addWidget(Barra(T("Giro da visão"), (20, 200), round(c["giro_cabeca"] * 100), lambda x: f"{x}%", lambda x: self.muda("giro_cabeca", x / 100)))
        v.addWidget(rotulo(T("Quanto a visão segue a sua cabeça."), 13, "apagado"))
        secao(v, T("Andar"))
        andar = {k: t for k, t in ANDAR.items() if k != "marchar" or c["modo"] == "completo"}  # sentado não há pés para marchar
        v.addWidget(combo(andar, c["andar"], lambda x: (self.muda("andar", x), arruma()), T("Andar")))
        self.cm = Barra(T("Começa a andar em"), (5, 30), round(c["andar_cm"]), lambda x: f"{x} cm", lambda x: self.muda("andar_cm", x))
        v.addWidget(self.cm)
        v.addStretch()
        v.addWidget(rotulo(T("Desenho torto? Olhe para o monitor e aperte Recentrar."), 13, "apagado"))

        def arruma():
            for x in (self.de, self.vel):
                x.setVisible(c["virar"] != "nao")
            self.cm.setVisible(c["andar"] == "inclinar")
        arruma()
        self.fim(botao(T("Recentrar"), lambda: dona.pede("recentrar")))
        self.resize(940, 600)


class Acessibilidade(Tela):
    """Mexeu ou parou o mouse num ajuste, o corpo ao lado mostra o que ele faz."""

    def __init__(self, dona):
        super().__init__(dona, T("Acessibilidade"), Exemplo(dona), 640)
        c, lados, e, d = self.cfg, QHBoxLayout(), QVBoxLayout(), QVBoxLayout()
        self.donos = {}
        self.antes = {k: c[k] if k != "ausentes" else list(c[k]) for k in ("ausentes", "modo", "tremor", "tamanho")}

        def poe(v, w, mostra, nome=None):
            q = campo(v, nome, w) if nome else w
            if not nome:
                v.addWidget(w)
            for x in (q, *q.findChildren(QWidget)):
                self.donos[x] = mostra
                x.installEventFilter(self)
        for v in (e, d):
            v.setSpacing(10)
        lados.setSpacing(24)
        lados.addLayout(e, 1)
        lados.addLayout(d, 1)
        secao(e, T("Seu corpo"))
        maos = "e" if c["ausentes"] == ["braco_d"] else "d" if c["ausentes"] else "uma" if c["mao_unica"] else "duas"
        poe(e, combo(dict(duas=T("As duas"), d=T("Só a direita"), e=T("Só a esquerda"), uma=T("As duas, com os botões na direita")), maos, self._maos, T("Mãos")), "maos", T("Mãos"))
        poe(e, Opcoes(T("Como você joga"), dict(completo=T("Em pé"), tronco=T("Sentado ou na cadeira")), c["modo"], lambda v: self.muda("modo", v)), "modo", T("Como você joga"))
        poe(e, Barra(T("Alcance do braço"), (10, 40), round(c["alcance"] * 10), lambda x: T("Normal") if x == 10 else T("{x} vezes", x=dec(x / 10)), lambda x: self.muda("alcance", x / 10)), "alcance")
        poe(e, Opcoes(T("Aumentar o alcance"), {"": T("Nos dois"), "e": T("Esquerdo"), "d": T("Direito")}, c["alcance_lado"], lambda v: self.muda("alcance_lado", v)), "alcance", T("Aumentar o alcance"))
        secao(e, T("Mão firme"))
        poe(e, Barra(T("Firmar mão que treme"), (0, 100), round(c["tremor"]), lambda x: f"{x}%" if x else T("Não"), lambda x: self.muda("tremor", x)), "tremor")
        poe(e, Opcoes(T("Frear movimento brusco"), {0: T("Não"), 1.5: T("Um pouco"), .7: T("Bastante")}, c["brusco"], lambda v: self.muda("brusco", v)), "brusco", T("Frear movimento brusco"))
        poe(e, Opcoes(T("Clicar parando a mão"), {0: T("Não"), **{s: f"{dec(s) if s % 1 else s} s" for s in (.6, 1, 1.5, 2.5)}}, c["clique_parado_s"], lambda v: self.muda("clique_parado_s", v)), "parado", T("Clicar parando a mão"))
        secao(d, T("Interruptores adaptados"))
        teclas = {"": "Nenhum", **{k: x[0] for k, x in INTERRUPTORES.items()}}
        acoes = {k: x[0] for k, x in ACOES.items() if k not in ("nada", "radial", "mexe", *BOTOES)}
        self.inter = (list(c["interruptores"].items()) + [("", "gatilho_d")] * 2)[:2]
        for i in (0, 1):  # muita gente joga com dois
            h, nome = QHBoxLayout(), T("Interruptor {i}", i=i + 1)
            h.setSpacing(6)
            h.addWidget(combo(teclas, self.inter[i][0], lambda v, i=i: self._inter(i, 0, v), nome), 4)
            h.addWidget(combo(acoes, self.inter[i][1], lambda v, i=i: self._inter(i, 1, v), T("Ação do interruptor {i}", i=i + 1)), 5)
            poe(d, h, "interruptor", nome)
        d.addWidget(rotulo(T("A tecla que o seu acionador manda. Só no Windows, com o jogo na frente."), 13, "apagado"))
        secao(d, T("Tempo e avisos"))
        poe(d, Barra(T("Tempo para se posicionar"), (3, 20), round(c["contagem_s"]), lambda x: f"{x} s", lambda x: self.muda("contagem_s", x)), "tempo")
        poe(d, Opcoes(T("Lembrete de descanso"), {0: T("Não"), 30: "30 min", 60: "1 h"}, c["descanso_min"], lambda v: self.muda("descanso_min", v)), "descanso", T("Lembrete de descanso"))
        poe(d, Opcoes(T("Tamanho das letras"), {100: T("Normal"), 125: T("Grande"), 150: T("Maior")}, c["tamanho"], lambda v: self.muda("tamanho", v)), "letras", T("Tamanho das letras"))
        luz = QCheckBox(T("Piscar a tela com cada som"))
        luz.setChecked(c["luz"])
        luz.toggled.connect(lambda x: self.muda("luz", x))
        poe(d, luz, "luz")
        for v in (e, d):
            v.addStretch()
        self.v.addLayout(lados)
        self.v.addWidget(rotulo(T("Para não usar as mãos, escolha em Gestos a boca, as sobrancelhas ou o sorriso."), 13, "apagado"))
        self.fim(botao(T("Abrir Gestos"), dona.gestos))
        self.resize(1120, 640)

    def eventFilter(self, w, e):
        if e.type() in (e.Type.Enter, e.Type.FocusIn, e.Type.MouseButtonPress) and w in self.donos:
            self.cena.mostra(self.donos[w])
        return False

    def _inter(self, i, qual, v):
        x = list(self.inter[i])
        x[qual] = v
        self.inter[i] = tuple(x)
        self.muda("interruptores", {k: a for k, a in self.inter if k})

    def _maos(self, v):
        self.cfg.update(ausentes=dict(d=["braco_e"], e=["braco_d"]).get(v, []), mao_unica=v != "duas")

    def closeEvent(self, e):
        super().closeEvent(e)
        if self.cfg["tamanho"] != self.antes["tamanho"]:
            self.dona.reabre()
        elif any(self.cfg[k] != v for k, v in self.antes.items()):
            self.antes = {k: self.cfg[k] for k in self.antes}
            self.dona.voltar()


class DuasCameras(Tela):
    def __init__(self, dona):
        super().__init__(dona, T("Calibrar as duas câmeras"), SalaCameras(dona), 330)
        secao(self.v, T("Posição das câmeras"))
        self.v.addWidget(rotulo(T("As duas na altura do peito, a uns 2,5 m, com o corpo inteiro na imagem. Fixe bem: se uma sair do lugar, calibre de novo.")))
        secao(self.v, T("Ande um pouco"))
        self.v.addWidget(rotulo(T("Ande devagar por 20 segundos, sozinho na imagem. Altura usada: {cm:.0f} cm. Para mudar, abra Configurações.",
                                  cm=self.cfg["altura"] * 100)))
        self.v.addStretch()
        self.pe.addWidget(botao(T("Usar tabuleiro impresso"), lambda: self._vai(mocap.CalibraCameras)))
        self.pe.addStretch()
        self.pe.addWidget(botao(T("Começar"), lambda: self._vai(mocap.CalibraPessoa), "principal"))
        self.resize(900, 560)

    def _vai(self, sessao):
        self.dona.troca(lambda: sessao(self.dona.cfg))
        self.close()
