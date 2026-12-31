@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\pythonw.exe (
  echo O programa ainda nao foi instalado. Rode instalar.bat primeiro.
  echo Not installed yet. Run instalar.bat first.
  pause & exit /b 1
)
start "" .venv\Scripts\pythonw.exe app\abrir.py
