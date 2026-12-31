#!/bin/sh
# Instala no Linux. Uso: sh instalar.sh
cd "$(dirname "$0")" || exit 1
for p in python3.12 python3.13 python3; do
  "$p" -c 'import sys; sys.exit(not (3, 12) <= sys.version_info[:2] <= (3, 13))' 2>/dev/null && PY=$p && break
done
[ -n "$PY" ] || { echo "Falta o Python 3.12 ou 3.13. Instale pelo gerenciador de pacotes e rode de novo."; echo "Python 3.12 or 3.13 is missing. Install it with your package manager and run this again."; exit 1; }
.venv/bin/python -m pip --version >/dev/null 2>&1 || "$PY" -m venv --clear .venv || { echo "Falta o modulo venv / The venv module is missing. Ubuntu, Debian: sudo apt install python3-venv"; exit 1; }
.venv/bin/python -m pip install -r app/requisitos.txt || { echo "Falha ao instalar. / Installation failed."; exit 1; }
.venv/bin/python app/teste.py || { echo "O autoteste falhou. Abra uma issue no GitHub com o texto acima."; echo "Self-test failed. Open a GitHub issue with the text above."; exit 1; }
ATALHOS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$ATALHOS" && cat > "$ATALHOS/mocap-vrchat.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=VBT-Motion
Exec="$PWD/.venv/bin/python" "$PWD/app/abrir.py"
Icon=$PWD/app/mocap.png
Categories=Utility;
EOF
echo
echo "Tudo certo. Abra pelo atalho VBT-Motion no menu, ou com: .venv/bin/python app/abrir.py"
echo "All set. Open it from the VBT-Motion entry in your menu, or with: .venv/bin/python app/abrir.py"
