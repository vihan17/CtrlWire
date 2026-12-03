"""PocketPad server: serves the phone touch UI and bridges input to a gamepad."""

from __future__ import annotations

import asyncio
import io
import json
import os
import socket
from pathlib import Path

from aiohttp import WSMsgType, web

try:
    from .pad import GamepadSink
except ImportError:  # running `python server/app.py` directly
    from pad import GamepadSink

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
PORT = int(os.environ.get("POCKETPAD_PORT", os.environ.get("PORT", "8090")))

sink = GamepadSink(force_dry=os.environ.get("POCKETPAD_FORCE_DRY") == "1")
clients = set()

try:
    import qrcode
    import qrcode.image.svg
except Exception:  # qrcode is optional
    qrcode = None


def local_ips():
    primary = None
    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        probe.connect(("8.8.8.8", 80))
        primary = probe.getsockname()[0]
        probe.close()
    except OSError:
        pass

    ips = []
    if primary:
        ips.append(primary)
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith("127.") and ip not in ips:
                ips.append(ip)
    except OSError:
        pass
    return ips


def qr_svg(text):
    if not qrcode:
        return None
    try:
        buffer = io.BytesIO()
        image = qrcode.make(
            text,
            image_factory=qrcode.image.svg.SvgPathImage,
            box_size=14,
            border=2,
        )
        image.save(buffer)
        return buffer.getvalue().decode("utf-8")
    except Exception:
        return None


async def index(request):
    return web.FileResponse(WEB / "pairing.html")


async def pad_page(request):
    return web.FileResponse(WEB / "pad.html")


async def api_info(request):
    urls = [f"http://{ip}:{PORT}/pad" for ip in local_ips()]
    data = {
        "urls": urls,
        "mode": sink.mode,
        "detail": sink.detail,
        "clients": len(clients),
        "state": sink.last_state,
    }
    if urls:
        svg = qr_svg(urls[0])
        if svg:
            data["qr"] = svg
    return web.json_response(data)


async def ws_handler(request):
    ws = web.WebSocketResponse(heartbeat=15, max_msg_size=16 * 1024)
    await ws.prepare(request)
    clients.add(ws)
    await ws.send_json({"t": "hello", "mode": sink.mode, "detail": sink.detail})
    try:
        async for msg in ws:
            if msg.type != WSMsgType.TEXT:
                continue
            try:
                payload = json.loads(msg.data)
            except (TypeError, ValueError):
                continue
            kind = payload.get("t")
            if kind == "state":
                try:
                    sink.apply(payload)
                except Exception as exc:
                    print(f"input error: {exc}", flush=True)
                    sink.release_all()
            elif kind == "ping":
                await ws.send_json({"t": "pong", "ts": payload.get("ts")})
    finally:
        clients.discard(ws)
        if not clients:
            sink.release_all()
    return ws


async def main():
    app = web.Application()
    app.router.add_get("/", index)
    app.router.add_get("/pad", pad_page)
    app.router.add_get("/api/info", api_info)
    app.router.add_get("/ws", ws_handler)
    app.router.add_static("/assets", WEB)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()

    urls = [f"http://{ip}:{PORT}/pad" for ip in local_ips()]
    print()
    print("  POCKETPAD")
    print(f"  mode: {sink.mode} ({sink.detail})")
    print(f"  PC:    http://127.0.0.1:{PORT}/")
    for url in urls:
        print(f"  phone: {url}")
    if sink.mode != "live":
        print()
        print("  Driver not active - inputs are received but not sent to games.")
        print("  Install ViGEmBus, then restart this server.")
    print()
    print("  Ctrl+C to stop.")
    print(flush=True)

    try:
        await asyncio.Event().wait()
    finally:
        await runner.cleanup()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
