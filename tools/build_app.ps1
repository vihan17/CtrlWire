$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Virtualenv not found at $python. Run: python -m venv .venv"
}

$env:PIP_CACHE_DIR = Join-Path $root ".pip-cache"
Write-Host "Installing build dependencies..."
& $python -m pip install --disable-pip-version-check --quiet -r (Join-Path $root "requirements-dev.txt")
if ($LASTEXITCODE -ne 0) { throw "Dependency install failed" }

Write-Host "Generating icon..."
& $python (Join-Path $root "tools\make_icon.py")
if ($LASTEXITCODE -ne 0) { throw "Icon generation failed" }

$sitePackages = Join-Path $root ".venv\Lib\site-packages"
$vigem = Join-Path $sitePackages "vgamepad\win\vigem"
$clientX64 = Join-Path $vigem "client\x64\ViGEmClient.dll"
$clientX86 = Join-Path $vigem "client\x86\ViGEmClient.dll"
$driverMsi = Join-Path $vigem "install\x64\ViGEmBusSetup_x64.msi"
foreach ($required in @($clientX64, $clientX86, $driverMsi)) {
    if (-not (Test-Path $required)) { throw "Missing vgamepad asset: $required" }
}

Write-Host "Building PocketPad.exe..."
foreach ($dir in @("build", "dist")) {
    $path = Join-Path $root $dir
    if (Test-Path $path) { Remove-Item $path -Recurse -Force }
}

& $python -m PyInstaller `
    --noconfirm `
    --clean `
    --windowed `
    --name PocketPad `
    --icon (Join-Path $root "assets\pocketpad.ico") `
    --add-data "$root\web;web" `
    --add-data "$root\assets;assets" `
    --add-binary "$clientX64;vgamepad\win\vigem\client\x64" `
    --add-binary "$clientX86;vgamepad\win\vigem\client\x86" `
    --add-data "$driverMsi;vgamepad\win\vigem\install\x64" `
    --paths $root `
    --collect-submodules qrcode `
    --collect-submodules vgamepad `
    --hidden-import PIL._tkinter_finder `
    --hidden-import server.app `
    --hidden-import server.pad `
    (Join-Path $root "launcher.py")
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

$release = Join-Path $root "release"
New-Item -ItemType Directory -Force -Path $release | Out-Null

$quickStart = @"
PocketPad - quick start
=======================

1. Extract the PocketPad folder somewhere on this PC.
2. Double-click PocketPad.exe.
3. If the window says "Demo mode", click "Install ViGEmBus", install the
   driver, then click "Restart server". A reboot may be required once.
4. Connect your phone to the same Wi-Fi as this PC.
5. Scan the QR code in the PocketPad window with your phone camera.
6. Tap the pad, then use "Edit layout" to move or resize controls.

Troubleshooting
---------------
- Phone cannot open the page: click "Allow phone (firewall)" and approve
  the Windows admin prompt. Use a trusted home/hotspot network.
- Controller shows in demo mode: install ViGEmBus, then restart PocketPad.
- Test the virtual pad with the "Test controller" button (joy.cpl).
- Logs are written to PocketPad.log next to PocketPad.exe.

PocketPad is intended for a trusted home/office LAN. Do not expose the
server port to the public internet.
"@
Set-Content -Path (Join-Path $root "dist\PocketPad\QUICKSTART.txt") -Value $quickStart -Encoding UTF8

$zip = Join-Path $release "PocketPad-win64.zip"
if (Test-Path $zip) { Remove-Item $zip -Force }
Compress-Archive -Path (Join-Path $root "dist\PocketPad") -DestinationPath $zip
Write-Host ""
Write-Host "Built: $zip"
Write-Host "Run:   $(Join-Path $root 'dist\PocketPad\PocketPad.exe')"
