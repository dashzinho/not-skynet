# One line installs Not Skynet on a Windows PC that has nothing yet:
#
#   irm https://raw.githubusercontent.com/dashzinho/not-skynet/stable/get.ps1 | iex
#
# It fetches git if this PC has none (with winget), puts the code in your home folder as not-skynet (or brings an
# install that is already there up to date), and runs install.ps1 there, which does the rest and asks its two
# questions first. To put it somewhere else, set $env:NOTSKYNET_DIR before running the line. Read it before you run
# it: it is these few lines.
#
# What it fetches is the `stable` branch: the newest code that passed every check (the self-test and a fresh install
# on a clean machine: .github/workflows/test.yml moves `stable` only then), not whatever was pushed last. A copy of
# the project of your own (a fork) is installed by setting $env:NOTSKYNET_REPO to its address first; a repository
# without a `stable` branch is fetched as it is. $env:NOTSKYNET_GET_ONLY = '1' fetches the code and stops there.
$ErrorActionPreference = 'Stop'
$repo = if ($env:NOTSKYNET_REPO) { $env:NOTSKYNET_REPO } else { 'https://github.com/dashzinho/not-skynet.git' }
$dir = if ($env:NOTSKYNET_DIR) { $env:NOTSKYNET_DIR } else { Join-Path $env:USERPROFILE 'not-skynet' }
# (20 Dec 2026: the product had another name, and its folder with it: a PC that has that one is brought up to date there)
$old = Join-Path $env:USERPROFILE 'AIssistant'
if (-not $env:NOTSKYNET_DIR -and -not (Test-Path -LiteralPath $dir) -and (Test-Path -LiteralPath (Join-Path $old '.git')) -and ((Test-Path -LiteralPath (Join-Path $old 'app\core\product.json')) -or (Test-Path -LiteralPath (Join-Path $old 'app\core\engine\settings\product.json')))) { $dir = $old }
function Has($c) { return [bool](Get-Command $c -ErrorAction SilentlyContinue) }
# git, when this PC has none. 20 Dec 2026: the first PC it was tried on that had no git ended here with "install it
# yourself": winget was the only way tried, its output was thrown away, and a git that had been installed but was not
# on this window's path yet counted as missing. Now: winget from its own source (a broken Store source no longer
# stops it), for this user when for everyone is refused; then git's own installer, fetched from its project; a git
# found where those put it is used; and what was tried is said when nothing worked.
function FindGit {
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
    if (Has git) { return $true }
    foreach ($d in @("$env:ProgramFiles\Git\cmd", "${env:ProgramFiles(x86)}\Git\cmd", "$env:LOCALAPPDATA\Programs\Git\cmd")) {
        if ($d -and (Test-Path -LiteralPath (Join-Path $d 'git.exe'))) { $env:Path = "$d;$env:Path"; return $true }
    }
    return $false
}
if (-not (FindGit)) {
    Write-Host 'Installing git (Windows may ask you to allow it) ...'
    $tried = @()
    if (Has winget) {
        foreach ($forUser in $false, $true) {
            $scope = if ($forUser) { @('--scope', 'user') } else { @() }
            $out = & winget install --id Git.Git -e --source winget --no-upgrade --silent --accept-source-agreements --accept-package-agreements --disable-interactivity @scope 2>&1
            if (FindGit) { break }
            $tried += "winget$(if ($forUser) { ' (for this user)' }): exit code $LASTEXITCODE, $((@($out | Where-Object { "$_".Trim() }) | Select-Object -Last 1))"
        }
    } else { $tried += 'winget: not on this PC' }
    if (-not (FindGit)) {
        try {
            [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
            $rel = Invoke-RestMethod -UseBasicParsing -Headers @{ 'User-Agent' = 'installer' } 'https://api.github.com/repos/git-for-windows/git/releases/latest'
            $asset = $rel.assets | Where-Object { $_.name -match '^Git-[\d.]+-64-bit\.exe$' } | Select-Object -First 1
            if (-not $asset) { throw 'no installer in its latest release' }
            $exe = Join-Path $env:TEMP $asset.name
            Write-Host "  fetching git's own installer ($([math]::Round($asset.size / 1MB)) MB) ..."
            Invoke-WebRequest -UseBasicParsing $asset.browser_download_url -OutFile $exe
            $p = Start-Process -FilePath $exe -ArgumentList '/VERYSILENT', '/NORESTART', '/SP-', '/SUPPRESSMSGBOXES', '/NOCANCEL' -Wait -PassThru
            if (-not (FindGit)) { $tried += "git's own installer: exit code $($p.ExitCode)" }
            Remove-Item -LiteralPath $exe -Force -ErrorAction SilentlyContinue
        } catch { $tried += "git's own installer: $($_.Exception.Message)" }
    }
    if (-not (FindGit)) {
        Write-Host 'git could not be installed:' -ForegroundColor Red
        $tried | ForEach-Object { Write-Host "  $_" -ForegroundColor Red }
        Write-Host 'Install it from https://git-scm.com/download/win (the defaults are fine), then run this line again.' -ForegroundColor Red; $global:LASTEXITCODE = 1; return
    }
}
if (Test-Path -LiteralPath (Join-Path $dir '.git')) {
    Write-Host "Not Skynet is already in ${dir}: bringing it up to date ..."
    & git -C $dir pull --ff-only --quiet
} elseif (Test-Path -LiteralPath $dir) {
    Write-Host "$dir is there already and does not hold Not Skynet. Move it away, or set `$env:NOTSKYNET_DIR to another folder, and run this line again." -ForegroundColor Red; $global:LASTEXITCODE = 1; return
} else {
    Write-Host "Fetching Not Skynet into $dir ..."
    # (asked first, not tried: Windows PowerShell ends the script on what a failed git writes)
    if (& git ls-remote --heads $repo stable) { & git clone --depth 1 --quiet --branch stable $repo $dir }
    else { & git clone --depth 1 --quiet $repo $dir }                            # (no tested release there yet: as it is)
    if ($LASTEXITCODE -ne 0) { Write-Host 'The code could not be fetched (see the line above).' -ForegroundColor Red; return }   # (what went wrong is left in $LASTEXITCODE: the setup program reads it)
}
if ($env:NOTSKYNET_GET_ONLY -eq '1') { Write-Host "The code is in $dir. To install it: powershell -ExecutionPolicy Bypass -File `"$(Join-Path $dir 'install.ps1')`""; return }
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $dir 'install.ps1')
