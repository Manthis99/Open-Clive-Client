"""
host_ws.py — Async WebSocket client connecting to the host server.

Runs an asyncio event loop in a background thread.
Translates host messages into bridge callbacks.
Sends audio chunks and control messages to the host.
"""

import asyncio
import json
import logging
import threading
import time

import websockets

log = logging.getLogger("host_ws")


class HostWebSocket:
    def __init__(self, url: str, bridge):
        self._url = url
        self._bridge = bridge
        self._loop = asyncio.new_event_loop()
        self._ws = None
        self._send_queue = asyncio.Queue()
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True, name="host-ws")

    def start(self):
        self._thread.start()

    def stop(self):
        self._running = False
        self._loop.call_soon_threadsafe(self._loop.stop)

    def send_message(self, msg_type: str, payload: dict):
        """Thread-safe: queue a JSON control message."""
        msg = json.dumps({"type": msg_type, "payload": payload, "timestamp": int(time.time() * 1000)})
        self._loop.call_soon_threadsafe(self._send_queue.put_nowait, msg)

    def send_audio(self, pcm_bytes: bytes):
        """Thread-safe: queue a raw PCM audio chunk."""
        self._loop.call_soon_threadsafe(self._send_queue.put_nowait, pcm_bytes)

    # ---- Internal ----

    def _run(self):
        asyncio.set_event_loop(self._loop)
        self._loop.run_until_complete(self._connect_loop())

    async def _connect_loop(self):
        while self._running:
            try:
                log.info("Connecting to host: %s", self._url)
                async with websockets.connect(
                    self._url,
                    ping_interval=20,
                    ping_timeout=10,
                    close_timeout=5,
                ) as ws:
                    self._ws = ws
                    self._bridge.on_host_connected(True)
                    log.info("Connected to host")
                    await asyncio.gather(
                        self._recv_loop(ws),
                        self._send_loop(ws),
                    )
            except Exception as e:
                log.warning("Host WS disconnected: %s", e)
            finally:
                self._ws = None
                self._bridge.on_host_connected(False)
            if self._running:
                log.info("Reconnecting in 3s…")
                await asyncio.sleep(3)

    async def _recv_loop(self, ws):
        async for raw in ws:
            try:
                if isinstance(raw, bytes):
                    # Binary = audio from host → pass to audio player
                    if self._bridge.audio:
                        self._bridge.audio.play_chunk(raw)
                    continue
                msg = json.loads(raw)
                await self._dispatch(msg)
            except Exception as e:
                log.debug("recv error: %s", e)

    async def _send_loop(self, ws):
        while True:
            item = await self._send_queue.get()
            try:
                await ws.send(item)
            except Exception as e:
                log.debug("send error: %s", e)
                break

    async def _dispatch(self, msg: dict):
        t = msg.get("type")
        p = msg.get("payload", {})

        if t == "state_change":
            self._bridge.on_host_state(p.get("state", "idle"))
        elif t == "transcript":
            text = p.get("text", "")
            self._bridge.on_host_transcript(text)
            if text:
                self._bridge.push_user_transcript(text)
        elif t == "response_text":
            self._bridge.on_host_response(p.get("text", ""), p.get("streaming", False))
        elif t == "response_audio_chunk":
            pass  # binary chunks handled in recv_loop
        elif t == "response_audio_end":
            self._bridge.on_host_audio_end()
        elif t == "confirmation_request":
            self._bridge.on_host_confirmation(p.get("message", "Confirm?"))
        elif t == "error":
            self._bridge.on_host_error(p.get("message", "Unknown error"))
        elif t == "task_status":
            pass  # could update status label
