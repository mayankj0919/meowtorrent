param(
    [switch]$OneFile
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $ProjectRoot

$Launcher = Get-Command py, python -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $Launcher) {
    Write-Error "Python is not installed or is not on PATH. Install Python 3.10+ with Tcl/Tk, then run this script again."
}

$PyInstallerCheck = & $Launcher.Source -m PyInstaller --version 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Error "PyInstaller is not installed for this Python. Run: py -m pip install -r requirements-build.txt"
}

$Mode = if ($OneFile) { "--onefile" } else { "--onedir" }
& $Launcher.Source -m PyInstaller `
    --clean `
    --noconfirm `
    $Mode `
    --windowed `
    --name MeowTorrent `
    --add-data "assets\mascot\tmpydlakwwy;assets\mascot\tmpydlakwwy" `
    gui.py

if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

if ($OneFile) {
    Write-Host "Built: $ProjectRoot\dist\MeowTorrent.exe"
} else {
    Write-Host "Built: $ProjectRoot\dist\MeowTorrent\MeowTorrent.exe"
    Write-Host "Share the entire dist\MeowTorrent folder, not just the EXE."
}
