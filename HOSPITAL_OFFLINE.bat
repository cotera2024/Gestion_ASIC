@echo off
setlocal

title SISTEMA ASIC
chcp 65001 >nul
rem Sin esto, los mensajes con acentos y emojis detienen Python en consolas de Windows.
set "PYTHONUTF8=1"

set "BASE_DIR=%~dp0"
if "%BASE_DIR:~-1%"=="\" set "BASE_DIR=%BASE_DIR:~0,-1%"
set "DJANGO_DIR=%BASE_DIR%\django_app"
set "HELPER=%DJANGO_DIR%\core_config\scripts\leer_config.py"

rem Python incluido en la carpeta; en un equipo de desarrollo, el entorno que ya exista.
set "PY="
set "PYW="
if exist "%BASE_DIR%\runtime\python\python.exe" set "PY=%BASE_DIR%\runtime\python\python.exe"
if exist "%BASE_DIR%\runtime\python\pythonw.exe" set "PYW=%BASE_DIR%\runtime\python\pythonw.exe"
if not defined PY if exist "%BASE_DIR%\.venv\Scripts\python.exe" set "PY=%BASE_DIR%\.venv\Scripts\python.exe"
if not defined PYW if exist "%BASE_DIR%\.venv\Scripts\pythonw.exe" set "PYW=%BASE_DIR%\.venv\Scripts\pythonw.exe"
if not defined PY if exist "%BASE_DIR%\venv\Scripts\python.exe" set "PY=%BASE_DIR%\venv\Scripts\python.exe"
if not defined PYW if exist "%BASE_DIR%\venv\Scripts\pythonw.exe" set "PYW=%BASE_DIR%\venv\Scripts\pythonw.exe"
if defined PY goto :PythonListo
where python >nul 2>&1
if errorlevel 1 goto :SinPython
set "PY=python"
:PythonListo
if not defined PYW set "PYW=%PY%"

call "%PY%" "%HELPER%" dependencias
if errorlevel 1 goto :SinLibrerias

call "%PY%" "%DJANGO_DIR%\core_config\scripts\diagnostics.py" >nul 2>&1

call "%PY%" "%HELPER%" listo
if not errorlevel 1 goto :AbrirPanel
call "%PY%" "%DJANGO_DIR%\core_config\scripts\config_gui.py"
if errorlevel 1 goto :InstalacionFallida
call "%PY%" "%HELPER%" listo
if errorlevel 1 goto :AsistenteCerrado

:AbrirPanel
start "" "%PYW%" "%DJANGO_DIR%\core_config\scripts\panel.py"
endlocal
exit /b 0

:SinPython
echo ERROR: No se encontro Python. Falta la carpeta runtime\python en esta copia del sistema.
pause
exit /b 1

:SinLibrerias
echo ERROR: Python no tiene las librerias del sistema. Use el paquete completo de ASIC.
pause
exit /b 1

:InstalacionFallida
echo ==========================================
echo La instalacion no termino. Corrija el problema mostrado y abra
echo el sistema de nuevo: el asistente volvera a aparecer.
echo ==========================================
pause
exit /b 1

:AsistenteCerrado
echo El asistente se cerro sin completar la instalacion. Abra el sistema de nuevo para continuar.
pause
exit /b 0
