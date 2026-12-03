"""PocketPad desktop launcher.

Double-click PocketPad.exe to start the local controller server and show a
pairing window. The actual server runs in a child process so the window stays
responsive and closing the window stops the controller cleanly.
"""

from __future__ import annotations

import ctypes
import json
import os
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

APP_NAME = "PocketPad"
FROZEN = getattr(sys, "frozen", False)
ROOT = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent
RESOURCE = Path(getattr(sys, "_MEIPASS", ROOT))
ASSETS = RESOURCE / "assets"
PORT = int(os.environ.get("POCKETPAD_PORT", "8090"))
BASE_URL = f"http://127.0.0.1:{PORT}"
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
RULE_NAME = f"PocketPad_{PORT}"


def _log_path() -> Path:
    candidate = ROOT / "PocketPad.log"
    try:
        candidate.parent.mkdir(parents=True, exist_ok=True)
        with candidate.open("a", encoding="utf-8"):
            pass
        return candidate
    except OSError:
        fallback = Path(os.environ.get("LOCALAPPDATA", str(ROOT))) / "PocketPad"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback / "PocketPad.log"


def run_server() -> None:
    """Child-process entrypoint: run only the aiohttp server."""
    os.environ.setdefault("POCKETPAD_PORT", str(PORT))
    import asyncio

    from server.app import main

    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass


# Keep the child process headless and free of Tk/Pillow imports.
if "--server" in sys.argv:
    run_server()
    sys.exit(0)


def enable_dpi_awareness() -> None:
    if os.name != "nt":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


import tkinter as tk
from tkinter import messagebox

import qrcode
from PIL import Image, ImageTk

BG = "#05060a"
PANEL = "#0b1018"
LINE = "#1c2a38"
INK = "#e8f4ff"
MUTED = "#7f93a8"
CYAN = "#22d3ee"
GREEN = "#34d399"
AMBER = "#fbbf24"
RED = "#f87171"


class PocketPadApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.proc: subprocess.Popen | None = None
        self.log_handle = None
        self.log_path = _log_path()
        self.phone_url = ""
        self.qr_photo = None
        self.mode = "starting"
        self.detail = ""
        self.clients = 0
        self.firewall_ok = self._check_firewall()
        self._build_ui()
        self.start_server()
        self.root.after(900, self.refresh)

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        self.root.title("PocketPad — phone gamepad")
        self.root.configure(bg=BG)
        self.root.geometry("560x680")
        self.root.resizable(False, False)
        try:
            icon = ASSETS / "pocketpad.ico"
            if icon.exists():
                self.root.iconbitmap(str(icon))
        except Exception:
            pass
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        header = tk.Frame(self.root, bg=BG)
        header.pack(fill="x", padx=24, pady=(16, 6))
        tk.Label(
            header,
            text="POCKETPAD",
            bg=BG,
            fg=INK,
            font=("Segoe UI", 24, "bold"),
        ).pack(anchor="w")
        tk.Label(
            header,
            text="Your phone, as a customizable PC gamepad.",
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(1, 0))

        status = tk.Frame(self.root, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
        status.pack(fill="x", padx=20, pady=(10, 8))
        self.dot = tk.Label(status, text="●", bg=PANEL, fg=MUTED, font=("Segoe UI", 13))
        self.dot.pack(side="left", padx=(12, 6), pady=8)
        self.status_label = tk.Label(
            status, text="Starting…", bg=PANEL, fg=INK, font=("Segoe UI", 10, "bold")
        )
        self.status_label.pack(side="left", pady=8)
        self.detail_label = tk.Label(
            status, text="", bg=PANEL, fg=MUTED, font=("Segoe UI", 8)
        )
        self.detail_label.pack(side="right", padx=(8, 12), pady=8)

        qr_card = tk.Frame(self.root, bg="#ffffff", width=220, height=220)
        qr_card.pack(pady=(4, 6))
        qr_card.pack_propagate(False)
        self.qr_label = tk.Label(
            qr_card,
            text="Starting…",
            bg="#ffffff",
            fg="#05060a",
            font=("Segoe UI", 10),
        )
        self.qr_label.pack(expand=True, fill="both")

        tk.Label(
            self.root,
            text="Scan with your phone camera",
            bg=BG,
            fg=INK,
            font=("Segoe UI", 10, "bold"),
        ).pack()
        tk.Label(
            self.root,
            text="Phone and PC must be on the same Wi-Fi.",
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 8),
        ).pack(pady=(1, 5))

        url_row = tk.Frame(self.root, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
        url_row.pack(fill="x", padx=20, pady=(2, 8))
        self.url_label = tk.Label(
            url_row,
            text="Waiting for network…",
            bg=PANEL,
            fg=CYAN,
            font=("Consolas", 9),
            anchor="w",
        )
        self.url_label.pack(side="left", fill="x", expand=True, padx=10, pady=8)
        self.copy_btn = tk.Button(
            url_row,
            text="Copy",
            command=self.copy_url,
            bg="#12202c",
            fg=INK,
            activebackground="#1b3344",
            activeforeground=INK,
            relief="flat",
            font=("Segoe UI", 8, "bold"),
            cursor="hand2",
        )
        self.copy_btn.pack(side="right", padx=6, pady=5)

        actions = tk.Frame(self.root, bg=BG)
        actions.pack(fill="x", padx=20, pady=(0, 5))
        self._button(actions, "Open pairing page", self.open_pairing).pack(
            side="left", fill="x", expand=True, padx=(0, 3)
        )
        self._button(actions, "Test controller", self.test_controller).pack(
            side="left", fill="x", expand=True, padx=(3, 0)
        )

        actions2 = tk.Frame(self.root, bg=BG)
        actions2.pack(fill="x", padx=20, pady=(0, 5))
        self.firewall_btn = self._button(
            actions2, "Allow phone (firewall)", self.add_firewall
        )
        self.firewall_btn.pack(side="left", fill="x", expand=True, padx=(0, 3))
        self.driver_btn = self._button(actions2, "Install ViGEmBus", self.open_driver)
        self.driver_btn.pack(side="left", fill="x", expand=True, padx=(3, 0))

        actions3 = tk.Frame(self.root, bg=BG)
        actions3.pack(fill="x", padx=20, pady=(0, 8))
        self._button(actions3, "Restart server", self.restart_server).pack(
            side="left", fill="x", expand=True, padx=(0, 3)
        )
        self._button(actions3, "Open log", self.open_log).pack(
            side="left", fill="x", expand=True, padx=(3, 0)
        )

        tk.Label(
            self.root,
            text="LAN only — don't expose this server to the internet.",
            bg=BG,
            fg="#52657a",
            font=("Segoe UI", 7),
        ).pack(pady=(0, 10))

        self._refresh_firewall_button()
        self._refresh_driver_button()

    def _button(self, parent, text: str, command) -> tk.Button:
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg="#0e1722",
            fg=INK,
            activebackground="#162838",
            activeforeground=INK,
            relief="flat",
            font=("Segoe UI", 8, "bold"),
            cursor="hand2",
            padx=6,
            pady=6,
        )

    # -------------------------------------------------------------- server
    def start_server(self) -> None:
        if self.proc and self.proc.poll() is None:
            return
        self.log_handle = self.log_path.open("a", encoding="utf-8", buffering=1)
        self.log_handle.write(f"\n--- {time.strftime('%Y-%m-%d %H:%M:%S')} starting ---\n")
        self.log_handle.flush()
        env = os.environ.copy()
        env["POCKETPAD_PORT"] = str(PORT)
        if FROZEN:
            cmd = [sys.executable, "--server"]
        else:
            cmd = [sys.executable, str(Path(__file__).resolve()), "--server"]
        try:
            self.proc = subprocess.Popen(
                cmd,
                cwd=str(ROOT),
                stdout=self.log_handle,
                stderr=subprocess.STDOUT,
                creationflags=CREATE_NO_WINDOW,
                env=env,
            )
        except Exception as exc:
            self._set_status("error", f"Could not start: {exc}")
            return
        self._set_status("starting", "Starting server…")

    def stop_server(self) -> None:
        proc = self.proc
        self.proc = None
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()
        if self.log_handle:
            try:
                self.log_handle.close()
            except Exception:
                pass
            self.log_handle = None

    def restart_server(self) -> None:
        self.stop_server()
        self.mode = "starting"
        self.phone_url = ""
        self.clients = 0
        self._set_status("starting", "Restarting…")
        self.root.after(400, self.start_server)

    # ------------------------------------------------------------- polling
    def refresh(self) -> None:
        try:
            with urllib.request.urlopen(BASE_URL + "/api/info", timeout=1) as resp:
                data = json.load(resp)
            self.mode = data.get("mode", "unknown")
            self.detail = data.get("detail", "")
            self.clients = int(data.get("clients", 0))
            url = self._pick_url(data.get("urls") or [])
            if url and url != self.phone_url:
                self.phone_url = url
                self._update_qr(url)
            self._update_url()
            self._update_status()
        except Exception:
            if self.proc and self.proc.poll() is not None:
                self._set_status("error", "Server stopped — open the log.")
            elif self.mode == "starting":
                self._set_status("starting", "Starting server…")
        self.root.after(1200, self.refresh)

    @staticmethod
    def _pick_url(urls: list[str]) -> str:
        for url in urls:
            if "192.168.56." not in url:
                return url
        return urls[0] if urls else ""

    def _update_qr(self, url: str) -> None:
        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=8,
            border=2,
        )
        qr.add_data(url)
        qr.make(fit=True)
        image = qr.make_image(fill_color="#05060a", back_color="white")
        image = image.get_image().convert("RGB").resize(
            (200, 200), Image.Resampling.NEAREST
        )
        self.qr_photo = ImageTk.PhotoImage(image)
        self.qr_label.configure(image=self.qr_photo, text="")

    def _update_url(self) -> None:
        if self.phone_url:
            self.url_label.configure(text=self.phone_url)
        else:
            self.url_label.configure(text="Connect the PC to Wi-Fi or Ethernet.")
            self.qr_label.configure(image="", text="No network found")
            self.qr_photo = None

    def _set_status(self, color: str, text: str) -> None:
        colors = {"live": GREEN, "dry": AMBER, "error": RED, "starting": MUTED}
        self.dot.configure(fg=colors.get(color, MUTED))
        self.status_label.configure(text=text)

    def _update_status(self) -> None:
        if self.mode == "live":
            self._set_status("live", "Controller active")
            if self.clients == 1:
                text = "1 phone connected"
            elif self.clients:
                text = f"{self.clients} phones connected"
            else:
                text = "Waiting for phone"
            self.detail_label.configure(text=text)
        elif self.mode == "dry-run":
            self._set_status("dry", "Demo mode — controller not active")
            self.detail_label.configure(text=self.detail[:52])
        else:
            self._set_status("starting", "Starting…")
            self.detail_label.configure(text="")
        self._refresh_driver_button()

    def _refresh_driver_button(self) -> None:
        if self.mode == "live":
            self.driver_btn.pack_forget()
        elif not self.driver_btn.winfo_ismapped():
            self.driver_btn.pack(side="left", fill="x", expand=True, padx=(4, 0))

    # ------------------------------------------------------------- actions
    def copy_url(self) -> None:
        if not self.phone_url:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(self.phone_url)
        self.copy_btn.configure(text="Copied")
        self.root.after(1200, lambda: self.copy_btn.configure(text="Copy"))

    def open_pairing(self) -> None:
        webbrowser.open(BASE_URL + "/")

    def test_controller(self) -> None:
        try:
            subprocess.Popen(
                ["control.exe", "joy.cpl"], creationflags=CREATE_NO_WINDOW
            )
        except Exception:
            messagebox.showinfo(APP_NAME, "Open Control Panel → Game Controllers to test.")

    def open_driver(self) -> None:
        msi = (
            RESOURCE
            / "vgamepad"
            / "win"
            / "vigem"
            / "install"
            / "x64"
            / "ViGEmBusSetup_x64.msi"
        )
        if FROZEN and msi.exists():
            if not messagebox.askyesno(
                APP_NAME,
                "Install the ViGEmBus virtual-controller driver?\n\n"
                "Windows will ask for administrator permission. A reboot may be "
                "required the first time.",
            ):
                return
            try:
                result = ctypes.windll.shell32.ShellExecuteW(
                    None, "runas", "msiexec", f'/i "{msi}" /qb', None, 1
                )
                if result <= 32:
                    raise OSError("admin prompt was cancelled")
            except Exception as exc:
                messagebox.showwarning(
                    APP_NAME, f"Could not start the driver installer:\n{exc}"
                )
                return
            messagebox.showinfo(
                APP_NAME,
                "Finish the ViGEmBus setup, then click Restart server.\n\n"
                "PocketPad will switch from demo mode to live mode.",
            )
            return

        webbrowser.open("https://github.com/nefarius/ViGEmBus/releases/latest")
        messagebox.showinfo(
            APP_NAME,
            "Install ViGEmBus, then click Restart server.\n\n"
            "PocketPad will switch from demo mode to live mode.",
        )

    def open_log(self) -> None:
        try:
            os.startfile(str(self.log_path))
        except Exception:
            messagebox.showinfo(APP_NAME, str(self.log_path))

    # ----------------------------------------------------------- firewall
    def _check_firewall(self) -> bool:
        exe = str(Path(sys.executable).resolve()).lower()
        try:
            for name in (RULE_NAME, "pocketpad", "PocketPad"):
                result = subprocess.run(
                    [
                        "netsh",
                        "advfirewall",
                        "firewall",
                        "show",
                        "rule",
                        f"name={name}",
                    ],
                    capture_output=True,
                    text=True,
                    creationflags=CREATE_NO_WINDOW,
                )
                if result.returncode != 0:
                    continue
                if name == RULE_NAME:
                    if str(PORT) in result.stdout:
                        return True
                elif exe in result.stdout.lower():
                    return True
            return False
        except Exception:
            return False

    def _refresh_firewall_button(self) -> None:
        if self.firewall_ok:
            self.firewall_btn.configure(text="Firewall ready", state="disabled")
        else:
            self.firewall_btn.configure(text="Allow phone (firewall)", state="normal")

    def add_firewall(self) -> None:
        args = (
            "advfirewall firewall add rule "
            f'name="{RULE_NAME}" dir=in action=allow protocol=TCP '
            f"localport={PORT} profile=any"
        )
        try:
            result = ctypes.windll.shell32.ShellExecuteW(
                None, "runas", "netsh", args, None, 1
            )
            if result <= 32:
                raise OSError("admin prompt was cancelled")
        except Exception as exc:
            messagebox.showwarning(APP_NAME, f"Could not add the firewall rule:\n{exc}")
            return
        self.root.after(1500, self._after_firewall)

    def _after_firewall(self) -> None:
        self.firewall_ok = self._check_firewall()
        self._refresh_firewall_button()
        if not self.firewall_ok:
            messagebox.showinfo(
                APP_NAME,
                "The firewall rule wasn't added. You can still allow PocketPad "
                "when Windows asks, or set the Wi-Fi network to Private.",
            )

    # --------------------------------------------------------------- close
    def on_close(self) -> None:
        if self.clients:
            if not messagebox.askyesno(APP_NAME, "A phone is connected. Stop PocketPad?"):
                return
        self.stop_server()
        self.root.destroy()


def main() -> None:
    enable_dpi_awareness()
    root = tk.Tk()
    PocketPadApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
