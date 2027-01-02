"""Prova o aplicativo num emulador ou celular ligado pelo adb, falando com o servidor de verdade: python celular/prova.py aplicativo.apk
Com o APK de teste (assembleDebug) prova tudo; com o final, só o caminho do cabo, porque o resto escreve direto nos dados dele."""
import atexit
import hashlib
import re
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).parent.parent
sys.path.insert(0, str(RAIZ / "app"))
import celular  # noqa: E402
import sensores  # noqa: E402

APP, FOTOS = celular.APP, Path(sys.argv[2] if len(sys.argv) > 2 else "fotos")
FOTOS.mkdir(exist_ok=True)


def adb(*x, certo=True):
    r = subprocess.run(["adb", *x], capture_output=True, timeout=120)
    if certo and r.returncode:
        raise RuntimeError(f"adb {x}: {r.stderr.decode()}")
    return r.stdout


def espera(f, limite=90, nome=""):
    fim = time.time() + limite
    while time.time() < fim:
        if (x := f()):
            return x
        time.sleep(.3)
    foto("falhou")
    print(adb("logcat", "-d", "-t", "400").decode("utf8", "replace"))
    raise AssertionError(nome or "não aconteceu a tempo")


def foto(nome):
    (FOTOS / f"{nome}.png").write_bytes(adb("exec-out", "screencap", "-p"))


def acha(txt):
    adb("shell", "uiautomator", "dump", "/sdcard/t.xml", certo=False)
    x = adb("shell", "cat", "/sdcard/t.xml", certo=False).decode("utf8", "replace")
    m = re.search(rf'text="[^"]*{re.escape(txt)}[^"]*"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', x)
    return m and tuple(map(int, m.groups()))


def toca(*txts):
    """O texto em português ou em inglês, conforme a língua do aparelho."""
    a, b, c, d = espera(lambda: next(filter(None, map(acha, txts)), None), nome=f"não achei {txts} na tela")
    adb("shell", "input", "tap", str((a + c) // 2), str((b + d) // 2))


def abre(*x):
    adb("shell", "am", "force-stop", APP)
    adb("shell", "am", "start", "-W", *(x or ("-n", f"{APP}/.Tela")))


pasta = Path(tempfile.mkdtemp())
celular.redes = lambda: (["10.0.2.2"], False)  # é assim que o emulador chama este PC
s = sensores.Sensores(dict(sensores={}, pai={}), porta=0, porta_vmc=0)
c = celular.Celular(s, tela=lambda: None, pasta=pasta, versao="99.0")
assert not c.aviso, c.aviso
par, id = "senha-de-prova", "a1b2c3d4e5f60718"
c.pares = {id: hashlib.sha256(par.encode()).hexdigest()}
c.camera = 1280, 720, 30
papel = lambda p: next((x for x in c.ligacoes if x.papel == p), None)

# o navegador antigo deste emulador (Chromium 113) prende o Play Services, e o Android fecha o aplicativo quando ele se atualiza; no 120 já está consertado
adb("shell", "pm", "disable-user", "--user", "0", "com.google.android.gms", certo=False)
adb("shell", "settings", "put", "secure", "immersive_mode_confirmations", "confirmed")  # o aviso de tela cheia que o Android mostra uma vez só
adb("shell", "settings", "put", "global", "heads_up_notifications_enabled", "0")
adb("install", "-r", "-g", sys.argv[1])
adb("logcat", "-G", "16M", certo=False)
atexit.register(lambda: (FOTOS / "sistema.txt").write_bytes(adb("logcat", "-b", "main,system,events,crash,kernel", "-d", certo=False)))
adb("shell", "wm", "size", "1080x2400")  # do tamanho de um celular de hoje
adb("shell", "wm", "density", "420")

# pelo cabo: o PC abre o aplicativo, a pessoa toca e vira câmera
assert c.cabo() == ""
toca("cabo", "cable")
# com o emulador engasgado o toque se perde: se o botão continua lá, toca de novo
espera(lambda: acha("VR Box") or ((acha("cabo") or acha("cable")) and toca("cabo", "cable")), nome="a página do PC não abriu pelo cabo")
espera(lambda: acha("versão nova") or acha("new version"), nome="o aplicativo velho não avisou que há um novo")
foto("escolha")
toca("Câmera", "Camera")
x = espera(lambda: papel("camera") and papel("camera").n > 30 and papel("camera"), nome="a imagem não chegou")
print("abertura da lente, em larguras da imagem:", espera(lambda: c.focos.get(x.id), nome="a abertura da lente não chegou"))
x.sock.shutdown(socket.SHUT_RDWR)  # a rede caiu: volta a filmar, e a tela volta a dizer que filma
x = espera(lambda: papel("camera") and papel("camera") is not x and papel("camera").n > 30 and papel("camera"), nome="a imagem não voltou")
espera(lambda: acha("Filmando") or acha("Filming"), nome="voltou a filmar e a tela não disse")
n, t = x.n, time.time()
time.sleep(3)
print(f"câmera: {x.quadro.width} x {x.quadro.height}, {(x.n - n) / (time.time() - t):.0f} fps, giro {x.giro}")
assert (x.quadro.width, x.quadro.height) == (1280, 720) and x.n - n > 20
foto("camera")
for a in (("Luz", "Light"), ("Grande-angular", "Wide lens")):  # só aparecem no aparelho que tem; a imagem não pode parar ao trocar
    if any(map(acha, a)):
        toca(*a)
        n = x.n
        espera(lambda: x.n > n + 20, nome=f"a imagem parou ao tocar em {a[0]}")
        toca(*a)
antes = x.giro
toca("Espelhar", "Mirror")
espera(lambda: x.espelho and x.giro == antes, nome="Espelhar não chegou ao PC")
foto("espelhada")
toca("Girar", "Rotate")
espera(lambda: x.giro == (antes + 270) % 360, nome="Girar não chegou ao PC")  # espelhada, o quarto de volta conta ao contrário
foto("girada")
toca("Espelhar", "Mirror")
toca("De cabeça para baixo", "Upside down")
espera(lambda: not x.espelho and x.giro == (antes + 90) % 360, nome="De cabeça para baixo não chegou ao PC")
# rede ruim: 80 KB/s por alguns segundos. O atraso não pode acumular, e a imagem boa volta sozinha
pega = type(x)._pega


def devagar(self, k):
    b = pega(self, k)
    if self is x and k > 1000:
        time.sleep(k / 80e3)
    return b


def ritmo(seg):
    n, t = x.n, time.time()
    time.sleep(seg)
    return (x.n - n) / (time.time() - t)


bom = ritmo(3)
type(x)._pega = devagar
ruim = ritmo(10)
type(x)._pega = pega
n = x.n
time.sleep(.3)
preso = x.n - n  # o que estava na fila chega de uma vez
print(f"rede boa {bom:.1f} fps, rede ruim {ruim:.1f} fps, {preso} quadros presos na fila", flush=True)
espera(lambda: ritmo(2) > bom * .6, nome="a imagem não voltou depois da rede ruim")
assert preso < max(6, bom * .8), "acumulou atraso na rede ruim"
foto("no_celular")
adb("shell", "settings", "put", "system", "accelerometer_rotation", "0")
adb("shell", "settings", "put", "system", "user_rotation", "1")
time.sleep(4)
foto("deitado")
adb("shell", "settings", "put", "system", "user_rotation", "0")
time.sleep(3)
import cv2  # noqa: E402
cv2.imwrite(str(FOTOS / "no_pc.png"), celular.Fonte(c, x.id).read()[1])
adb("shell", "input", "keyevent", "KEYCODE_BACK")
espera(lambda: not papel("camera"), nome="Voltar não parou a câmera")

if "debug" not in sys.argv[1]:
    c.fecha()
    sys.exit(print("o APK final funciona"))

# pelo Wi-Fi: certificado conferido pela digital, sem ler o QR de novo
adb("shell", "am", "force-stop", APP)
xml = f"<map><string name='pc'>{c.url().split('#')[0]}</string><string name='digital'>{c.digital}</string><string name='par'>{par}</string><string name='id'>{id}</string></map>"
subprocess.run(["adb", "shell", f"run-as {APP} sh -c 'mkdir -p shared_prefs && cat > shared_prefs/pc.xml'"], input=xml.encode(), check=True, timeout=60)
abre()
espera(lambda: acha("mesmo PC") or acha("same PC"))
foto("casa")
toca("mesmo PC", "same PC")
toca("Preso no corpo", "Attached to")
x = espera(lambda: papel("sensor") and papel("sensor").q and papel("sensor"), nome="a rotação não chegou")
assert x.id == id
foto("sensor")
adb("shell", "input", "keyevent", "KEYCODE_SLEEP")
time.sleep(4)
if papel("sensor") is not x:
    print("a conexão caiu ao apagar a tela")
x = espera(lambda: papel("sensor") and papel("sensor").q and papel("sensor"), 15, "com a tela apagada o sensor sumiu")
antes = x.q[-1][0]
time.sleep(2.5)
if x.q[-1][0] < antes + 1.5:  # quem dormiu: o sensor, a rede ou o aplicativo?
    print("ligado:", x in c.ligacoes, "outro:", papel("sensor"), f"última há {time.perf_counter() - x.q[-1][0]:.1f} s, contato há {time.perf_counter() - x.visto:.1f} s")
    for cmd in ("dumpsys sensorservice | grep -i -A3 vbtmotion | head -40", "dumpsys power | grep -i -E 'vbt|mWakefulness=|Doze|idle' | head -20", f"dumpsys activity services {APP} | head -40",
                "dumpsys wifi | grep -i -E 'lock|suspend' | head -20", "ip addr show wlan0; ip route", f"logcat -d --pid=$(pidof {APP}) | tail -60"):
        print("$", cmd, adb("shell", cmd, certo=False).decode("utf8", "replace"), sep="\n")
espera(lambda: x.q[-1][0] > antes + 2, 10, "com a tela apagada o sensor parou")
print(f"sensor com a tela apagada: {1 / max((x.q[-1][0] - x.q[0][0]) / (len(x.q) - 1), 1e-6):.0f} leituras por segundo")
x.sock.shutdown(socket.SHUT_RDWR)  # a rede caiu
espera(lambda: papel("sensor") and papel("sensor") is not x and papel("sensor").q, nome="não reconectou sozinho")
adb("shell", "input", "keyevent", "KEYCODE_WAKEUP")
adb("shell", "wm", "dismiss-keyguard", certo=False)

# o PC mudou de endereço: o guardado não responde, outro do mesmo PC sim
adb("shell", "am", "force-stop", APP)
velho = xml.replace("10.0.2.2", "10.0.2.77").replace("</map>", "<string name='outros'>10.0.2.99,10.0.2.2</string></map>")
subprocess.run(["adb", "shell", f"run-as {APP} sh -c 'cat > shared_prefs/pc.xml'"], input=velho.encode(), check=True, timeout=60)
abre()
toca("mesmo PC", "same PC")
espera(lambda: acha("Preso no corpo") or acha("Attached to"), 30, "não achou o PC no endereço novo")
foto("mudou_de_endereco")

# headset: tela cheia, deitado, com a rotação chegando pela página
abre()
toca("mesmo PC", "same PC")
toca("Dentro do VR Box", "Inside a VR Box")
toca("Entrar no jogo", "Enter the game")
espera(lambda: papel("headset") and papel("headset").q, nome="o headset não conectou")
time.sleep(5)
foto("headset")
if b"ResumedActivity: ActivityRecord" not in (t := adb("shell", "dumpsys activity activities | grep -E 'ResumedActivity.*" + APP + "'", certo=False)) or not papel("headset"):
    print(t.decode(), adb("logcat", "-b", "crash", "-d", certo=False).decode("utf8", "replace")[-6000:])
    print(adb("shell", f"logcat -d -t 3000 | grep -i -E '{APP}|chromium|crash|FATAL|WebView|Tela|AndroidRuntime' | tail -80", certo=False).decode("utf8", "replace"))
    raise AssertionError("o aplicativo saiu da tela no meio do jogo")
adb("shell", "input", "keyevent", "KEYCODE_BACK")
espera(lambda: not papel("headset"), nome="Voltar não saiu do headset")

# certificado de outro PC: não entra
c.fecha()
(pasta / "celular.pem").unlink()
c = celular.Celular(s, tela=lambda: None, pasta=pasta)
abre()
toca("mesmo PC", "same PC")
espera(lambda: acha("Não achei o PC") or acha("PC not found"), nome="aceitou um certificado que não é o do QR")
foto("outro_pc")
c.fecha()
print("tudo certo")
