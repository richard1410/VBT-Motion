@echo off
cd /d "%~dp0"
py -3.12 --version >nul 2>&1 || (
  echo Python 3.12 nao encontrado. Instale com o comando abaixo e rode este arquivo de novo.
  echo Python 3.12 not found. Install it with the command below and run this file again.
  echo   winget install Python.Python.3.12
  pause & exit /b 1
)
if not exist .venv py -3.12 -m venv .venv || (pause & exit /b 1)
.venv\Scripts\python -m pip install -r app\requisitos.txt || (echo Falha ao instalar. / Installation failed. & pause & exit /b 1)
.venv\Scripts\python app\teste.py || (echo O autoteste falhou. Abra uma issue no GitHub com o texto acima. / Self-test failed. Open a GitHub issue with the text above. & pause & exit /b 1)
powershell -NoProfile -Command "$w=New-Object -ComObject WScript.Shell; $a=$w.CreateShortcut([IO.Path]::Combine([Environment]::GetFolderPath('Desktop'),'Mocap VRChat.lnk')); $a.TargetPath=(Join-Path $pwd '.venv\Scripts\pythonw.exe'); $a.Arguments='app\abrir.py'; $a.WorkingDirectory=$pwd.Path; $a.IconLocation=(Join-Path $pwd 'app\mocap.ico'); $a.Save()" || echo Sem atalho. Use o arquivo "Mocap VRChat.bat". / No shortcut. Use the "Mocap VRChat.bat" file.
echo.
echo Tudo certo. Abra pelo atalho "Mocap VRChat" na area de trabalho.
echo All set. Open it with the "Mocap VRChat" shortcut on your desktop.
pause
