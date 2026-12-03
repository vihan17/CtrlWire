"""Send a quick input sequence to a running PocketPad server."""

import asyncio
import math

import aiohttp

URL = "ws://127.0.0.1:8090/ws"


async def main():
    async with aiohttp.ClientSession() as session:
        async with session.ws_connect(URL) as ws:
            hello = await ws.receive(timeout=5)
            print("server:", hello.data)

            await ws.send_json({"t": "state", "buttons": ["a"]})
            await asyncio.sleep(0.3)
            await ws.send_json({"t": "state", "buttons": []})

            for step in range(24):
                angle = step / 24 * math.tau
                await ws.send_json(
                    {
                        "t": "state",
                        "lx": math.cos(angle),
                        "ly": math.sin(angle),
                    }
                )
                await asyncio.sleep(0.03)

            await ws.send_json({"t": "state"})
            print("sent: A press, left-stick circle, release")


if __name__ == "__main__":
    asyncio.run(main())
