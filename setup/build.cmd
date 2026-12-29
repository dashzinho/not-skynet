@echo off
rem Builds NotSkynetSetup.exe from Setup.cs with the C# compiler every Windows has. The result is put in setup\out
rem (or the folder given as the first argument). CI runs this for every release.
setlocal
set "OUT=%~1"
if "%OUT%"=="" set "OUT=%~dp0out"
if not exist "%OUT%" mkdir "%OUT%"
set "CSC=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if not exist "%CSC%" set "CSC=%WINDIR%\Microsoft.NET\Framework\v4.0.30319\csc.exe"
if not exist "%CSC%" ( echo The C# compiler was not found on this PC. & exit /b 1 )
set "ICON="
if exist "%~dp0..\app\features\screen\shortcut.ico" set "ICON=/win32icon:%~dp0..\app\features\screen\shortcut.ico"
"%CSC%" /nologo /target:winexe /optimize+ /platform:anycpu %ICON% /r:System.Windows.Forms.dll /r:System.Drawing.dll /out:"%OUT%\NotSkynetSetup.exe" "%~dp0Setup.cs"
exit /b %ERRORLEVEL%
