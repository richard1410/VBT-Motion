"""Porta de entrada: se algo impedir a janela de abrir, mostra o motivo em vez de sumir calado."""
import sys
import traceback
from pathlib import Path

try:
    import janela
    codigo = janela.main()
except Exception as e:
    falta = isinstance(e, ImportError)
    msg = ("Falta uma parte do programa. Rode o instalador de novo.\nPart of the program is missing. Run the installer again." if falta else
           "O Mocap não conseguiu abrir. Rode o instalador de novo.\nMocap could not open. Run the installer again.") + f"\n\n{e}"
    try:
        with open(Path(__file__).parent / "mocap.log", "a", encoding="utf8") as f:
            f.write(traceback.format_exc())
    except OSError:
        pass
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, msg, "Mocap VRChat", 0x10)
    else:
        print(msg)
    codigo = 1
sys.exit(codigo)
