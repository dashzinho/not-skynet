# Which folder is the person's, and where the parts of it are: the rule of engine\settings\paths.js, for the scripts that ask
# it without Node or Python. Run with a dot in front (. home.ps1), it gives $inst (the folder), $one (his part of it is self and
# state), $state and $config. (29 Dec 2026: this was written out in five scripts.)
$homes = 'not-skynet-brain', 'Brain', '.notskynet', '.aissistant' | ForEach-Object { Join-Path $env:USERPROFILE $_ }
function HomeHas($dir, $what) { Test-Path -LiteralPath (Join-Path $dir $what) }
function HomePath($path) { try { [IO.Path]::GetFullPath($path).TrimEnd('\') } catch { "$path" } }
$lives = $homes[0..1] | Where-Object { HomeHas $_ 'self\settings\instance.json' } | Select-Object -First 1
# (a program started before the move still says the old one, and what is in it)
$stale = @(if ($lives) { $homes[1..2] | Where-Object { $_ -ne $lives } })
$inst = if ($env:NOTSKYNET_HOME -and $stale -notcontains (HomePath $env:NOTSKYNET_HOME)) { $env:NOTSKYNET_HOME }
    elseif ($lives) { $lives }
    elseif (HomeHas $homes[2] 'config') { $homes[2] }
    elseif (HomeHas $homes[3] 'config') { $homes[3] }
    elseif ((HomeHas $homes[0] 'wiki\me') -or (HomeHas $homes[0] 'pages\me')) { $homes[0] }
    elseif (HomeHas $homes[1] 'me') { $homes[2] }
    elseif (HomeHas $homes[1] 'pages\me') { $homes[1] }
    else { $homes[0] }
$one = ($homes[0..1] -contains (HomePath $inst)) -or (HomeHas $inst 'self')
function HomePart($said, $else) { if ($said -and -not ($stale | Where-Object { (HomePath $said).StartsWith("$_\", 'OrdinalIgnoreCase') })) { $said } else { Join-Path $inst $else } }
$state = HomePart $env:NOTSKYNET_STATE 'state'      # where each part lives: the app says
$config = HomePart $env:NOTSKYNET_CONFIG $(if ($one) { 'self\settings' } else { 'config' })
