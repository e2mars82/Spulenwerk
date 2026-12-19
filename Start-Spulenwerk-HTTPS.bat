@echo off
setlocal
call "%~dp0Start-Spulenwerk.bat" --https
exit /b %errorlevel%
