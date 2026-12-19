@echo off
setlocal
title Spulenwerk - lokaler Windows-Server
pushd "%~dp0" || exit /b 1
set "PYTHONHOME="
set "PYTHONPATH="
set "SCALES=1"
set "DATA_DIR=%CD%\data"
set "PY=.venv\Scripts\python.exe"
if exist "%PY%" goto check
echo Richte Spulenwerk ein. Python 3.13 mit TLS-PSK wird gesucht ...
set "BASE="
for %%P in ("%LocalAppData%\Programs\Python\Python313\python.exe" "%ProgramFiles%\Python313\python.exe" "%USERPROFILE%\AppData\Roaming\uv\python\cpython-3.13-windows-x86_64-none\python.exe") do if exist "%%~P" set "BASE=%%~P"
for /d %%P in ("%USERPROFILE%\AppData\Roaming\uv\python\cpython-3.13.*-windows-*") do if exist "%%~P\python.exe" set "BASE=%%~P\python.exe"
if defined BASE goto create
for /f "delims=" %%P in ('py -3.13 -c "import sys;print(sys.executable)" 2^>nul') do set "BASE=%%P"
if defined BASE goto create
for /f "delims=" %%P in ('python -c "import ssl,sys;assert ssl.HAS_PSK;print(sys.executable)" 2^>nul') do set "BASE=%%P"
if not defined BASE goto missing
:create
"%BASE%" -m venv .venv || goto failed
:check
"%PY%" -c "import ssl;assert ssl.HAS_PSK" || goto missing
fc /b requirements.txt .venv\installed.txt >nul 2>&1
if not errorlevel 1 goto run
echo Installiere Programmpakete ...
"%PY%" -m pip install --disable-pip-version-check -r requirements.txt || goto failed
copy /y requirements.txt .venv\installed.txt >nul
:run
"%PY%" windows_start.py %1
if errorlevel 1 goto failed
popd
exit /b 0
:missing
echo Python 3.13 mit TLS-PSK fehlt. Bitte Python 3.13 installieren.
:failed
echo Start fehlgeschlagen. Bitte die Meldung oben pruefen.
popd
if /i not "%~1"=="--test" pause
exit /b 1
