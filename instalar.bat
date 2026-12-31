@echo off
cd /d "%~dp0"
py -3.12 --version >nul 2>&1 || (
  echo Python 3.12 nao encontrado. Instale com:  winget install Python.Python.3.12
  echo Depois rode este arquivo de novo.
  pause & exit /b 1
)
if not exist .venv py -3.12 -m venv .venv || (pause & exit /b 1)
.venv\Scripts\python -m pip install -r requisitos.txt || (echo Falha ao instalar. & pause & exit /b 1)
.venv\Scripts\python teste.py || (echo O autoteste falhou. Me mande o texto acima. & pause & exit /b 1)
powershell -NoProfile -Command "$w=New-Object -ComObject WScript.Shell; $a=$w.CreateShortcut([IO.Path]::Combine([Environment]::GetFolderPath('Desktop'),'Mocap VRChat.lnk')); $a.TargetPath=(Join-Path $pwd '.venv\Scripts\pythonw.exe'); $a.Arguments='abrir.py'; $a.WorkingDirectory=$pwd.Path; $a.IconLocation=(Join-Path $pwd 'mocap.ico'); $a.Save()" || echo Nao consegui criar o atalho. Use o arquivo "Mocap VRChat.bat".
echo.
echo Tudo certo. Abra pelo atalho "Mocap VRChat" na area de trabalho.
pause
