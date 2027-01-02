"""Prova com o SteamVR e o VMT de verdade, sem headset: as mãos que o programa manda aparecem para um jogo?
Uso (Windows): python steamvr.py <pasta do SteamVR>"""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import winreg
from pathlib import Path
import numpy as np
import openvr
sys.path.insert(0, str(Path(__file__).parent.parent / "app"))
import mocap
import saida

runtime, base = Path(sys.argv[1]), Path(tempfile.mkdtemp())
steam = base / "steam"
ajustes, logs = steam / "config/steamvr.vrsettings", base / "logs"
ajustes.parent.mkdir(parents=True)
logs.mkdir()
caminhos = Path(os.environ["LOCALAPPDATA"]) / "openvr/openvrpaths.vrpath"
caminhos.parent.mkdir(exist_ok=True)
caminhos.write_text(json.dumps(dict(version=1, jsonid="vrpathreg", runtime=[str(runtime)], config=[str(ajustes.parent)], log=[str(logs)], external_drivers=[])))
ajustes.write_text(json.dumps(dict(steamvr=dict(forcedDriver="null", activateMultipleDrivers=True, requireHmd=False, enableHomeApp=False), driver_null=dict(enable=True))))
with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
    winreg.SetValueEx(k, "SteamPath", 0, winreg.REG_SZ, str(steam))
mocap.CAL = base / "calibracao.json"
CFG = {**mocap.PADRAO, "destino": "steamvr", "rosto": False}
voltou, le = {}, saida.le_osc


def anota(b):
    r = le(b)
    for end, args in r:
        k = f"{end} {args[0]}" if "Subscribed" in end else end
        voltou[k] = voltou.get(k, (0,))[0] + 1, args
    return r


saida.le_osc = anota


def conta(titulo):
    print(f"\n== {titulo}", flush=True)


def registros():
    print("o VMT devolveu:", {k: (v[0], str(v[1])[:160]) for k, v in voltou.items()})
    try:
        vr = openvr.VRSystem()
        poses = vr.getDeviceToAbsoluteTrackingPose(openvr.TrackingUniverseRawAndUncalibrated, 0, openvr.k_unMaxTrackedDeviceCount)
        for i, x in enumerate(poses):
            if vr.getTrackedDeviceClass(i):
                print(f"aparelho {i}: {vr.getStringTrackedDeviceProperty(i, openvr.Prop_SerialNumber_String)}, classe {vr.getTrackedDeviceClass(i)}, papel {vr.getControllerRoleForTrackedDeviceIndex(i)}, "
                      f"ligado {x.bDeviceIsConnected}, válido {x.bPoseIsValid}, resultado {x.eTrackingResult}, posição {[round(x.mDeviceToAbsoluteTracking[j][3], 2) for j in range(3)]}")
    except Exception as e:
        print("sem lista de aparelhos:", repr(e))
    vistas = {}
    for linha in (logs / "vrserver.txt").read_text("utf-8", "replace").splitlines():
        if re.search("vmt|null|hmd|error|fail|standby|device", linha, re.I):
            vistas.setdefault(re.sub(r"^.*? - ", "", linha), linha)
    print("\n".join(list(vistas.values())[:120]), flush=True)


def exige(vale, motivo):
    if not vale:
        print("FALHOU:", motivo, flush=True)
        registros()
        os._exit(1)


def espera(faz, seg):
    fim = time.time() + seg
    while time.time() < fim:
        if r := faz():
            return r
        time.sleep(.2)


def abre():
    servidor = subprocess.Popen([runtime / "bin/win64/vrserver.exe", "--keepalive"], cwd=runtime / "bin/win64")

    def liga():
        try:
            return openvr.init(openvr.VRApplication_Background)
        except openvr.error_code.OpenVRError as e:
            liga.erro = repr(e)
    vr = espera(liga, 60)
    exige(vr, f"o SteamVR não abriu: {getattr(liga, 'erro', '')}, saída {servidor.poll()}")
    return servidor, vr


def fecha(servidor):
    openvr.shutdown()
    servidor.kill()
    servidor.wait()
    time.sleep(1)


def maos(vr):
    """{lado: (serial, posição)} do jeito que um jogo procura: pelo papel, não pelo nome."""
    poses, r = vr.getDeviceToAbsoluteTrackingPose(openvr.TrackingUniverseRawAndUncalibrated, 0, openvr.k_unMaxTrackedDeviceCount), {}
    for lado, papel in (("esquerda", openvr.TrackedControllerRole_LeftHand), ("direita", openvr.TrackedControllerRole_RightHand)):
        i = vr.getTrackedDeviceIndexForControllerRole(papel)
        if i < openvr.k_unMaxTrackedDeviceCount and poses[i].bPoseIsValid:
            m = poses[i].mDeviceToAbsoluteTracking
            r[lado] = vr.getStringTrackedDeviceProperty(i, openvr.Prop_SerialNumber_String), np.array([m[j][3] for j in range(3)])
    return r


conta("instalar o VMT pelo botão")
print("antes:", mocap.verifica(CFG)["maos"])
mocap.instala_vmt(base)
exige(any(Path(x) == mocap.PASTA_VMT for x in mocap.le_vrpath()["external_drivers"]), f"o SteamVR não conhece o VMT: {mocap.le_vrpath()}")
exige(mocap.verifica(CFG)["maos"][0], f"a tela ainda reclama: {mocap.verifica(CFG)['maos']}")

conta("VMT ligado")
servidor, vr = abre()
motor = mocap.Motor(CFG, boneco=True)
exige(espera(lambda: motor.vmt == "OK" and motor.maos_chegam(), 30), f"o programa não confirmou as mãos: {motor.vmt}, {motor.erro}")
exige(espera(lambda: len(maos(vr)) == 2, 10), f"o jogo não acha as duas mãos: {maos(vr)}")
vistas = [maos(vr) for _ in range(60) if time.sleep(.05) is None]
for lado, serial in (("esquerda", "VMT_1"), ("direita", "VMT_2")):
    exige(all(lado in v and v[lado][0] == serial for v in vistas), f"{lado} não é {serial} o tempo todo")
    anda = np.ptp([v[lado][1] for v in vistas], 0).max()
    print(f"mão {lado}: {serial}, andou {100 * anda:.0f} cm em 3 s")
    exige(anda > .03, f"a mão {lado} está parada")
print("instalação:", mocap.verifica(CFG)["maos"])
entrada = motor.entrada
vr.triggerHapticPulse(vr.getTrackedDeviceIndexForControllerRole(openvr.TrackedControllerRole_RightHand), 0, 3000)
exige(espera(lambda: entrada.motor[1][0], 3), f"a vibração do jogo não chegou ao controle: {voltou.get('/VMT/Out/Haptic')}")
print("vibração do jogo chegou:", entrada.motor[1])
motor.fecha()
fecha(servidor)

conta("VMT desligado, como depois de um travamento")
sv = json.loads(ajustes.read_text("utf-8-sig"))
sv["driver_vmt"] = dict(enable=True, blocked_by_safe_mode=True)
ajustes.write_text(json.dumps(sv))
servidor, vr = abre()
motor = mocap.Motor(CFG, boneco=True)
time.sleep(8)
print("com ele desligado:", motor.vmt, maos(vr), mocap.verifica(CFG)["maos"])
exige(motor.vmt == "SEM RESPOSTA" and not maos(vr), "o SteamVR não respeitou o bloqueio: esta prova não prova nada")
motor.fecha()
fecha(servidor)
exige(mocap.verifica(CFG)["maos"][2] == "liga_drivers", f"a tela não oferece Ligar: {mocap.verifica(CFG)['maos']}")
mocap.liga_drivers(CFG)
servidor, vr = abre()
motor = mocap.Motor(CFG, boneco=True)
exige(espera(lambda: motor.maos_chegam() and len(maos(vr)) == 2, 30), f"Ligar não trouxe as mãos de volta: {motor.vmt}")
print("depois de Ligar:", motor.vmt, {k: v[0] for k, v in maos(vr).items()})
motor.fecha()
fecha(servidor)
print("\nTudo certo.", flush=True)
os._exit(0)
