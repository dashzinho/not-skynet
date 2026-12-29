' The one way to start Not Skynet (the Startup and desktop shortcuts point here). Starts the background app with no
' console window. Pass --open to also show the main window.
Set sh = CreateObject("WScript.Shell")
dir = CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName)
sh.CurrentDirectory = sh.ExpandEnvironmentStrings("%USERPROFILE%")
arg = ""
If WScript.Arguments.Count > 0 Then arg = " " & WScript.Arguments(0)
sh.Run "node """ & dir & "\app\core\engine\run\main.js""" & arg, 0, False
