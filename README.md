# CtrlWire

Phone → PC gamepad over Wi-Fi. No Bluetooth, no phone app, no cable.

**Website / download:** [vihan17.github.io/CtrlWire](https://vihan17.github.io/CtrlWire/)

Your phone opens a local web page with dual sticks, D-pad, face buttons and
shoulder triggers. The PC turns those touches into a virtual Xbox 360
controller that any PC game can use — exactly like plugging in a gamepad, but
the gamepad is your phone. Bluetooth stays free for music.

## Windows app (recommended)

The easiest way to run CtrlWire is the one-click Windows installer.

### One-click installer

1. Run `CtrlWire-Setup.exe` from the Releases page, or use
   `release\CtrlWire-Setup.exe` after building locally.
2. Follow the wizard. It installs to `D:\CtrlWireApp` when a `D:` drive is
   available, otherwise to `C:\Program Files\CtrlWire`; it adds Start Menu and
   desktop shortcuts, opens the phone port in Windows Firewall, and can install
   the bundled ViGEmBus driver.
3. Launch CtrlWire from the Start Menu or desktop shortcut.

The installer is not code-signed yet, so Windows SmartScreen may show
"Windows protected your PC". Choose **More info** > **Run anyway** only if
you downloaded it from this project's release page.

### Portable zip

The portable build is still available if you prefer not to install:

1. Download `CtrlWire-win64.zip` from the Releases page, or use
   `release\CtrlWire-win64.zip` after building locally.
2. Extract the `CtrlWire` folder somewhere on your PC.
3. Double-click `CtrlWire.exe`.
4. The launcher shows a QR code, the phone URL, and a **live/demo** status.
   - If it says **Demo mode**, click **Install ViGEmBus**, finish the driver
     setup, then click **Restart server**. A reboot may be required once.
   - If the phone cannot open the page, click **Allow phone (firewall)** and
     approve the Windows admin prompt. Use a trusted home/hotspot network.
5. Connect the phone to the same Wi-Fi as the PC and scan the QR code.
6. Tap the pad. Use **Edit layout** to move or resize controls.

The app is self-contained: Python, the web UI, the QR generator, and the
ViGEmBus installer are bundled. Keep the launcher window open while playing;
closing it stops the controller server.

### Launcher buttons

| Button | What it does |
| --- | --- |
| Open pairing page | Opens the PC page with the QR code and live status |
| Test controller | Opens Windows **Game Controllers** (`joy.cpl`) |
| Allow phone (firewall) | Adds a private-network firewall rule for the phone port |
| Install ViGEmBus | Runs the bundled virtual-controller driver installer |
| Restart server | Re-detects the driver and refreshes the phone URL |
| Open log | Opens `CtrlWire.log` next to the app |
| Copy | Copies the phone URL to the clipboard |

CtrlWire is intended for a trusted home or office LAN. Do not expose the
server port to the public internet.

## Development setup

The commands below use `<project>` as a placeholder for this checkout.

```powershell
cd <project>
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

To build the Windows app, also install the build dependencies:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
powershell -ExecutionPolicy Bypass -File tools\build_app.ps1
```

The build writes:

- `dist\CtrlWire\CtrlWire.exe` — runnable onedir build
- `release\CtrlWire-win64.zip` — portable release archive

To build the one-click installer, install Inno Setup and run:

```powershell
powershell -ExecutionPolicy Bypass -File tools\build_installer.ps1
```

The installer build reuses `dist\CtrlWire`, so build the app first. By
default the compiler is expected at `D:\tools\InnoSetup\ISCC.exe`; pass
`-ISCC <path>` to use another location. The result is
`release\CtrlWire-Setup.exe`.

### Run from source

```powershell
cd <project>
.\run.ps1
```

Or start the launcher directly:

```powershell
.\.venv\Scripts\python.exe launcher.py
```

For the server only:

```powershell
.\.venv\Scripts\python.exe server\app.py
```

The console prints the phone URL and the PC page:

- PC: `http://127.0.0.1:8090/` (QR code + status)
- Phone: `http://<your-lan-ip>:8090/pad`

The launcher starts the server on port `8090` by default. Set
`CTRLWIRE_PORT` to use another port.

### Driver setup for development

The packaged app can install ViGEmBus for you. For a source checkout, install
the signed open-source driver from
<https://github.com/nefarius/ViGEmBus/releases>. Without it CtrlWire still
runs, but only in dry-run mode (inputs received, nothing sent to games).

## Project layout

```
launcher.py         Windows control window + child server launcher
server/app.py       local web server + pairing page + WebSocket bridge
server/pad.py       maps input state to the virtual Xbox 360 pad
web/pad.html        phone touch UI
web/pad.css         phone UI styling
web/pad.js          touch handling, 60 Hz input sender, reconnect logic
web/pairing.html    PC landing page with QR code and status
tools/build_app.ps1 PyInstaller build + portable zip
tools/build_installer.ps1 Inno Setup installer build
tools/CtrlWire.iss Inno Setup installer definition
tools/make_icon.py  generates assets/ctrlwire.ico
tools/simulate.py   test client that sends input without a phone
tools/ui_check.py   Playwright layout-editor test
run.ps1             starts the source server with the project venv
```

## Controls

| Touch | Controller |
| --- | --- |
| Left stick (touch anywhere in lower-left) | Left analog stick |
| Right stick (touch anywhere in lower-right) | Right analog stick |
| A / B / X / Y | Face buttons |
| D-pad | D-pad |
| LB / RB | Bumpers |
| LT / RT | Triggers (digital for now) |
| ⧉ / ☰ | Back / Start |
| ⛶ | Fullscreen |
| ⚙ | Edit layout |

Sticks are floating: the ring appears under your thumb wherever you touch in
that half of the screen, BGMI-style. Release to snap back to center.

## Customize the layout

Tap **⚙** on the pad. Every button, cluster, and stick gets a dashed outline:

- **Drag any button** — X/Y/A/B, each D-pad direction, each shoulder, back/start
  — to move that button on its own. Drag the gap between buttons to move the
  whole cluster.
- **Drag a stick ring** to set where it rests. Sticks still float to your thumb
  when you touch their half of the screen, then return to that resting spot on
  release.
- **Drag the small cyan corner handle** on a stick to resize just that stick.
- **− / +** resize all controls (80–130%).
- **reset** restores the default layout; **done** saves.

The layout lives in the phone's browser storage (`localStorage`), survives
reloads, and is per device. Entering edit mode releases any held buttons and
pauses input so you don't feed the game while rearranging.

## Troubleshooting

- **Phone can't open the page.** Same Wi-Fi? Router may isolate clients
  (AP isolation) — disable it, or use PC hotspot. In the launcher, click
  **Allow phone (firewall)** and approve the admin prompt.
- **Status says "Demo mode".** ViGEmBus isn't installed. Click
  **Install ViGEmBus**, finish setup, then **Restart server**.
  `Get-Service ViGEmBus` should show `Running`.
- **Game ignores the pad.** Most modern games auto-detect Xbox controllers.
  Some need "controller enabled" in settings; a few competitive games block
  third-party/virtual input — use at your own risk there.
- **Screen turns off.** Browser wake-lock needs a secure context; over plain
  LAN HTTP it may be unavailable. Raise the screen timeout while playing.
- **Lag.** Prefer 5 GHz Wi-Fi, keep the phone close to the router. USB/ADB
  mode is on the roadmap for near-zero latency.
- **Need details.** Click **Open log** in the launcher; the log sits next to
  `CtrlWire.exe`.

## Roadmap

- Game-genre detection (action/adventure/racing) with automatic presets
- Racing preset with tilt-to-steer (requires HTTPS/secure context)
- Multiple saved layouts / per-game profiles
- Analog triggers, rumble passthrough
- USB (adb reverse) low-latency mode
- Deadzone / sensitivity curves per stick
- Server-side profiles, auto-connect by device name

## Dev checks

`tools/ui_check.py` drives the layout editor with Playwright against a dry-run
server on a separate port, so it never touches the real pad:

```powershell
$env:PLAYWRIGHT_BROWSERS_PATH='<project>\.ms-playwright'
$env:CTRLWIRE_PORT='8091'
$env:CTRLWIRE_FORCE_DRY='1'
.\.venv\Scripts\python.exe server\app.py   # separate terminal
.\.venv\Scripts\python.exe tools\ui_check.py
```

Screenshots land in `.tmp`.

## How it works

```
phone browser ──WebSocket (Wi-Fi)──► aiohttp server ──► vgamepad ──► ViGEmBus
                                                                    └─ virtual Xbox 360 pad ──► game
```

The phone sends a compact state packet at ~60 Hz (sticks, triggers, pressed
buttons). The server diffs buttons, applies the state to the virtual pad and
calls `update()`. On disconnect the pad is reset to neutral.

## License

MIT
