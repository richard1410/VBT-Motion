"""Porta de entrada: se algo impedir a janela de abrir, mostra o motivo em vez de sumir calado."""
import sys
import traceback
from pathlib import Path

try:
    import janela
    codigo = janela.main()
except Exception as e:
    falta = isinstance(e, ImportError)
    msg = ("Falta uma parte do programa. Rode instalar.bat de novo." if falta else "O Mocap não conseguiu abrir. Rode instalar.bat de novo.") + f"\n\nDetalhe: {e}"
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
