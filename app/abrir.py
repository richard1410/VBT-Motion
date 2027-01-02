"""Porta de entrada: se algo impedir a janela de abrir, mostra o motivo em vez de sumir calado."""
import os
import sys
import traceback
from pathlib import Path

if getattr(sys, "frozen", False) and sys.platform == "linux":  # as bibliotecas daqui são só deste programa: o navegador e o apt usam as do sistema
    velho = os.environ.pop("LD_LIBRARY_PATH_ORIG", None)
    os.environ.pop("LD_LIBRARY_PATH", None)
    if velho:
        os.environ["LD_LIBRARY_PATH"] = velho

if "--painel-vr" in sys.argv:
    import painel_vr
    painel_vr.main()

if "--instala-vmt" in sys.argv:  # o instalador chama; se não der, a janela tem um botão que diz o motivo
    try:
        import mocap
        mocap.instala_vmt()
    except Exception:
        sys.exit(1)
    sys.exit(0)

try:
    import janela
    codigo = janela.confere() if "--confere" in sys.argv else janela.main()
except Exception as e:
    falta = isinstance(e, ImportError)
    msg = ("Falta uma parte do programa. Rode o instalador de novo.\nPart of the program is missing. Run the installer again." if falta else
           "O VBT-Motion não conseguiu abrir. Rode o instalador de novo.\nVBT-Motion could not open. Run the installer again.") + f"\n\n{e}"
    try:
        with open((Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local/share") / "VBT-Motion" if getattr(sys, "frozen", False) else Path(__file__).parent) / "mocap.log", "a", encoding="utf8") as f:
            f.write(traceback.format_exc())
    except OSError:
        pass
    if sys.platform == "win32" and "--confere" not in sys.argv:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, msg, "VBT-Motion", 0x10)
    else:
        print(msg)
    codigo = 1
sys.exit(codigo)
