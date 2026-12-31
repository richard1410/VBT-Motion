#!/bin/sh
# Instala no Linux. Uso: sh instalar.sh
cd "$(dirname "$0")" || exit 1
for p in python3.12 python3.13 python3; do
  "$p" -c 'import sys; sys.exit(not (3, 12) <= sys.version_info[:2] <= (3, 13))' 2>/dev/null && PY=$p && break
done
[ -n "$PY" ] || { echo "Falta o Python 3.12 ou 3.13. Instale pelo gerenciador de pacotes e rode de novo."; exit 1; }
[ -d .venv ] || "$PY" -m venv .venv || { echo "Falta o modulo venv. No Ubuntu e Debian: sudo apt install python3-venv"; exit 1; }
.venv/bin/python -m pip install -r requisitos.txt || { echo "Falha ao instalar."; exit 1; }
.venv/bin/python teste.py || { echo "O autoteste falhou. Mande o texto acima."; exit 1; }
ATALHOS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$ATALHOS" && cat > "$ATALHOS/mocap-vrchat.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Mocap VRChat
Exec="$PWD/.venv/bin/python" "$PWD/abrir.py"
Icon=$PWD/mocap.png
Categories=Utility;
EOF
echo
echo "Tudo certo. Abra pelo atalho Mocap VRChat no menu, ou com: .venv/bin/python abrir.py"
