@echo off
setlocal
call "%~dp0Start-Spulenwerk.bat" --phone
exit /b %errorlevel%
