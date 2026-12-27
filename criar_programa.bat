@echo off
cd /d "%~dp0"
python -m pip install --upgrade pyinstaller psutil pywebview pystray pillow || goto erro
python -m PyInstaller --noconfirm --clean --noconsole --icon icone.ico --name PainelMinecraft --hidden-import psutil --hidden-import pystray._win32 --add-data "icone.ico;." --add-data "painel/interface;painel/interface" painel_web.py || goto erro
echo.
echo Programa criado em dist\PainelMinecraft
echo Agora abra instalador.iss no Inno Setup e clique em Compile.
pause
exit /b
:erro
echo Algo deu errado. Copie o texto acima.
pause
