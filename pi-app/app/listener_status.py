"""
listener_status.py - Local listener-status relay client for the native Pi app.
"""

import asyncio
import json
import logging
import os
import threading

import websockets

log = logging.getLogger("listener_status")


class ListenerStatusClient:
    def __init__(self, bridge, url=None):
        self._bridge = bridge
        self._url = url or os.environ.get("CLIVE_LOCAL_STATUS_URL", "ws://127.0.0.1:3000/listener-status?role=native-app")
        self._running = True
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._run, daemon=True, name="listener-status")

    def start(self):
        self._thread.start()

    def stop(self):
        self._running = False
        self._loop.call_soon_threadsafe(self._loop.stop)

    def _run(self):
        asyncio.set_event_loop(self._loop)
        self._loop.run_until_complete(self._connect_loop())

    async def _connect_loop(self):
        while self._running:
            try:
                async with websockets.connect(self._url, ping_interval=20, ping_timeout=10) as ws:
                    async for raw in ws:
                        try:
                            msg = json.loads(raw)
                        except Exception:
                            continue
                        msg_type = msg.get("type")
                        if msg_type == "wake_word":
                            self._bridge.on_listener_wake_word()
                        elif msg_type == "level":
                            self._bridge.on_listener_level(float(msg.get("rms", 0.0)), msg.get("state"))
            except Exception as exc:
                log.debug("listener-status reconnecting: %s", exc)
                await asyncio.sleep(3)
