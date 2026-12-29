@echo off
rem Double-click to remove Not Skynet from this PC (the same as uninstall.ps1; see the README).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0uninstall.ps1" %*
