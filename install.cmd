@echo off
rem Double-click to install Not Skynet (the same as install.ps1; see the README).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" %*
echo.
pause
