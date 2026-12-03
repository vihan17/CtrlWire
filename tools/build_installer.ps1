param(
    [string]$ISCC = "D:\tools\InnoSetup\ISCC.exe"
)

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$iss = Join-Path $PSScriptRoot "PocketPad.iss"
$app = Join-Path $root "dist\PocketPad\PocketPad.exe"
$release = Join-Path $root "release"
$setup = Join-Path $release "PocketPad-Setup.exe"

if (-not (Test-Path $ISCC)) {
    $fallbacks = @(
        "C:\Program Files (x86)\Inno Setup 7\ISCC.exe",
        "C:\Program Files\Inno Setup 7\ISCC.exe",
        "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
        "C:\Program Files\Inno Setup 6\ISCC.exe"
    )
    $found = $fallbacks | Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $found) {
        throw "Inno Setup compiler not found. Install Inno Setup, or pass -ISCC <path>."
    }
    $ISCC = $found
}

if (-not (Test-Path $app)) {
    throw "Packaged app not found at $app. Run tools\build_app.ps1 first."
}

if (-not (Test-Path $iss)) {
    throw "Installer script not found at $iss."
}

New-Item -ItemType Directory -Force -Path $release | Out-Null

Write-Host "Building PocketPad installer from the packaged app..."
Write-Host "  Compiler: $ISCC"
Write-Host "  App:      $app"

& $ISCC $iss
if ($LASTEXITCODE -ne 0) {
    throw "Inno Setup failed with exit code $LASTEXITCODE."
}

if (-not (Test-Path $setup)) {
    throw "Setup file was not produced at $setup."
}

$item = Get-Item $setup
Write-Host ""
Write-Host "Built: $($item.FullName)"
Write-Host ("Size:  {0:N1} MB" -f ($item.Length / 1MB))
Write-Host "The live PocketPad app was not stopped or rebuilt."
