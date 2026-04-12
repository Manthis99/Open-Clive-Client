#!/usr/bin/env python3
"""
Clive Listener — Always-on wake word + voice capture sidecar.
"""

import argparse
import asyncio
import json
import os
import signal
import sys
import time
from pathlib import Path

import numpy as np

LOCAL_STATUS_URL = os.environ.get("CLIVE_LOCAL_STATUS_URL", "ws://localhost:3000/listener-status?role=listener")

sys.path.insert(0, os.path.dirname(__file__))

from mic import MicStream, MODEL_RATE
from vad import create_vad
from wake_word import WakeWordDetector

try:
    import websockets
except ImportError:
    print("Missing dependency: pip install -r requirements.txt")
    sys.exit(1)


def _project_dir() -> Path:
    env_dir = os.environ.get("CLIVE_PROJECT_DIR", "").strip()
    if env_dir:
        return Path(env_dir)
    return Path(__file__).resolve().parents[1]


def _load_runtime_settings() -> dict:
    try:
        return json.loads((_project_dir() / "runtime" / "client-settings.json").read_text())
    except Exception:
        return {}


class ListenerState:
    STANDBY = "standby"
    LISTENING = "listening"
    WAITING = "waiting"
    SPEAKING = "speaking"


class CliveListener:
    CHUNK_FRAMES = 4000
    PRE_ROLL_CHUNKS = 4

    def __init__(self, host_url="ws://localhost:3100",
                 wake_word="hey clive", sensitivity=7,
                 vad_method="rms", debug=False):
        self.host_url = host_url
        self.debug = debug
        runtime_settings = _load_runtime_settings()
        self.mic = MicStream()
        self.detector = WakeWordDetector(
            wake_word=wake_word,
            sensitivity=sensitivity,
            debug=debug,
        )
        self.vad = create_vad(method=vad_method)
        self.state = ListenerState.STANDBY
        self.running = False
        self.ws = None
        self._pre_roll = []
        self._status_q = asyncio.Queue(maxsize=20)
        self._last_level_emit = 0.0
        self._standby_cooldown_until = 0.0  # don't detect wake word until this time
        self._post_speech_cooldown_s = float(runtime_settings.get("post_speech_cooldown_s") or os.environ.get("CLIVE_POST_SPEECH_COOLDOWN_S", "3.5"))
        self._post_speech_quiet_rms = float(os.environ.get("CLIVE_POST_SPEECH_QUIET_RMS", "0.012"))
        self._post_speech_quiet_chunks_required = int(os.environ.get("CLIVE_POST_SPEECH_QUIET_CHUNKS", "6"))
        self._post_speech_quiet_chunks = 0
        self._awaiting_quiet_rearm = False

    async def start(self):
        self.running = True

        if not self.detector.load():
            print("\n[Listener] No wake word model available.")
            print("[Listener] Run with --record-templates to create one.")
            print("[Listener] Or place hey_clive.onnx in clive-listener/models/")
            return

        self.mic.start()
        print(f"[Listener] Microphone started (rate={MODEL_RATE}Hz)")

        # Status relay and ambient mic monitor run independently of host connection.
        status_task = asyncio.create_task(self._status_loop())
        ambient_task = asyncio.create_task(self._ambient_rms_loop())

        try:
            while self.running:
                try:
                    print(f"[Listener] Connecting to {self.host_url}...")
                    async with websockets.connect(self.host_url) as ws:
                        self.ws = ws
                        await self._send_json(ws, {
                            "type": "client_hello",
                            "payload": {
                                "role": "listener",
                                "canReceiveAudio": False,
                            },
                            "timestamp": int(time.time() * 1000),
                        })
                        print("[Listener] Connected to Clive host")
                        self._set_state(ListenerState.STANDBY)

                        await asyncio.gather(
                            self._receive_loop(ws),
                            self._audio_loop(ws),
                        )
                except websockets.ConnectionClosed:
                    print("[Listener] Server disconnected, reconnecting in 3s...")
                    self.ws = None
                    await asyncio.sleep(3)
                except ConnectionRefusedError:
                    print("[Listener] Server not available, retrying in 5s...")
                    self.ws = None
                    await asyncio.sleep(5)
                except Exception as exc:
                    print(f"[Listener] Error: {exc}, retrying in 5s...")
                    self.ws = None
                    await asyncio.sleep(5)
        finally:
            status_task.cancel()
            ambient_task.cancel()

        self.mic.stop()

    async def _receive_loop(self, ws):
        try:
            async for message in ws:
                if isinstance(message, bytes):
                    continue
                try:
                    await self._handle_server_message(json.loads(message))
                except json.JSONDecodeError:
                    pass
        except websockets.ConnectionClosed:
            raise

    async def _handle_server_message(self, msg):
        msg_type = msg.get("type", "")

        if msg_type == "state_change":
            server_state = msg.get("payload", {}).get("state", "")
            if server_state == "speaking":
                self._set_state(ListenerState.SPEAKING)
            elif server_state in ("thinking", "working"):
                self._set_state(ListenerState.WAITING)
            elif server_state == "idle" and self.state in (ListenerState.WAITING, ListenerState.SPEAKING):
                self.mic.flush()
                self._set_state(ListenerState.STANDBY)
        elif msg_type == "response_text":
            text = msg.get("payload", {}).get("text", "")
            if text and self.debug:
                print(f"\n[Clive] {text[:80]}{'...' if len(text) > 80 else ''}")
        elif msg_type == "transcript":
            text = msg.get("payload", {}).get("text", "")
            if text:
                print(f"[You] {text}")
        elif msg_type == "response_audio_end":
            self.mic.flush()
            if self.state in (ListenerState.WAITING, ListenerState.SPEAKING):
                self._set_state(ListenerState.STANDBY)

    async def _audio_loop(self, ws):
        while self.running:
            try:
                if self.state == ListenerState.STANDBY:
                    await self._do_standby(ws)
                elif self.state == ListenerState.LISTENING:
                    await self._do_listening(ws)
                else:
                    # SPEAKING or WAITING — drain mic continuously so the buffer
                    # doesn't accumulate TTS audio that would trigger wake word on playback.
                    await asyncio.get_event_loop().run_in_executor(
                        None, self.mic.read, self.CHUNK_FRAMES
                    )
            except websockets.ConnectionClosed:
                raise
            except Exception as exc:
                print(f"[Listener] Audio loop error: {exc}")
                self._set_state(ListenerState.STANDBY)
                await asyncio.sleep(0.5)

    async def _do_standby(self, ws):
        chunk = await asyncio.get_event_loop().run_in_executor(
            None, self.mic.read, self.CHUNK_FRAMES
        )

        now = time.time()
        rms = float(np.sqrt(np.mean(chunk ** 2)))

        # Post-speaking guard: require both a minimum cooldown and a short quiet window
        # before wake detection arms again. This helps prevent Clive from hearing his
        # own reply leaking back through the room speaker.
        if self._awaiting_quiet_rearm:
            if rms <= self._post_speech_quiet_rms:
                self._post_speech_quiet_chunks += 1
            else:
                self._post_speech_quiet_chunks = 0

            if now < self._standby_cooldown_until or self._post_speech_quiet_chunks < self._post_speech_quiet_chunks_required:
                if now - self._last_level_emit >= 0.1:
                    self._emit_status({"type": "level", "rms": rms, "state": self.state})
                    self._last_level_emit = now
                return

            self._awaiting_quiet_rearm = False
            if self.debug:
                print("[Listener] Standby re-armed after quiet window")

        self.detector.feed(chunk)
        detected, score = self.detector.check()

        self._pre_roll.append(chunk)
        if len(self._pre_roll) > self.PRE_ROLL_CHUNKS:
            self._pre_roll.pop(0)

        if now - self._last_level_emit >= 0.1:
            self._emit_status({"type": "level", "rms": rms, "state": self.state})
            self._last_level_emit = now

        if detected:
            print(f"\n[Listener] Wake word detected! (score={score:.3f})")
            self._emit_status({"type": "wake_word", "score": float(score)})
            await self._send_json(ws, {
                "type": "wake_word_detected",
                "payload": {},
                "timestamp": int(time.time() * 1000),
            })
            self._set_state(ListenerState.LISTENING)

    async def _do_listening(self, ws):
        print("[Listener] Recording... (speak now)")

        await self._send_json(ws, {
            "type": "press_to_talk_start",
            "payload": {},
            "timestamp": int(time.time() * 1000),
        })

        self.vad.reset()

        for pre_chunk in self._pre_roll:
            await self._send_audio(ws, pre_chunk)
        self._pre_roll.clear()

        recording = True
        while recording and self.running and self.state == ListenerState.LISTENING:
            chunk = await asyncio.get_event_loop().run_in_executor(
                None, self.mic.read, self.CHUNK_FRAMES
            )
            await self._send_audio(ws, chunk)

            now = time.time()
            if now - self._last_level_emit >= 0.1:
                rms = float(np.sqrt(np.mean(chunk ** 2)))
                self._emit_status({"type": "level", "rms": rms, "state": self.state})
                self._last_level_emit = now

            status = self.vad.process(chunk)

            if status == "silence":
                print("[Listener] End of speech detected")
                recording = False
            elif status == "timeout":
                print("[Listener] No speech detected, returning to standby")
                await self._send_json(ws, {
                    "type": "cancel",
                    "payload": {},
                    "timestamp": int(time.time() * 1000),
                })

                self._set_state(ListenerState.STANDBY)
                return
            elif status == "max_time":
                print("[Listener] Max recording time reached")
                recording = False

        await self._send_json(ws, {
            "type": "press_to_talk_end",
            "payload": {},
            "timestamp": int(time.time() * 1000),
        })
        self._awaiting_wake_chime = False
        self._set_state(ListenerState.WAITING)

    async def _send_audio(self, ws, audio_chunk):
        int16 = np.clip(audio_chunk * 32768, -32768, 32767).astype(np.int16)
        await ws.send(int16.tobytes())

    async def _send_json(self, ws, msg):
        await ws.send(json.dumps(msg))

    async def _ambient_rms_loop(self):
        """Read mic and emit RMS when the host is disconnected (no _audio_loop running)."""
        while self.running:
            if self.ws is None:
                # Host not connected — read audio just for level display
                try:
                    chunk = await asyncio.get_event_loop().run_in_executor(
                        None, self.mic.read, self.CHUNK_FRAMES
                    )
                    now = time.time()
                    if now - self._last_level_emit >= 0.1:
                        rms = float(np.sqrt(np.mean(chunk ** 2)))
                        self._emit_status({"type": "level", "rms": rms, "state": self.state})
                        self._last_level_emit = now
                except Exception:
                    await asyncio.sleep(0.5)
            else:
                # Host connected — _audio_loop owns the mic; yield
                await asyncio.sleep(0.1)

    async def _status_loop(self):
        """Send live status events to the local Pi UI server (non-fatal)."""
        while self.running:
            try:
                async with websockets.connect(LOCAL_STATUS_URL) as status_ws:
                    if self.debug:
                        print(f"[Status] Connected to local UI at {LOCAL_STATUS_URL}")
                    while self.running:
                        try:
                            msg = await asyncio.wait_for(self._status_q.get(), timeout=1.0)
                            await status_ws.send(json.dumps(msg))
                        except asyncio.TimeoutError:
                            pass
            except Exception:
                # Local UI not available — retry silently
                await asyncio.sleep(3)

    def _emit_status(self, msg):
        """Put a status message on the queue (non-blocking, drops if full)."""
        try:
            self._status_q.put_nowait(msg)
        except asyncio.QueueFull:
            pass

    def _set_state(self, new_state):
        if new_state != self.state:
            old = self.state
            self.state = new_state
            if new_state == ListenerState.STANDBY and old in (ListenerState.SPEAKING, ListenerState.WAITING):
                # Give audio hardware time to flush TTS playback before re-enabling detection.
                self._standby_cooldown_until = time.time() + self._post_speech_cooldown_s
                self._post_speech_quiet_chunks = 0
                self._awaiting_quiet_rearm = True
                self._pre_roll.clear()
                self.mic.flush(n_reads=8)
            if self.debug:
                print(f"[State] {old} -> {new_state}")
            self._emit_status({"type": "state", "state": new_state})

    def stop(self):
        self.running = False
        self.mic.stop()


def record_templates(wake_word, models_dir=None):
    mic = MicStream()
    mic.start()
    detector = WakeWordDetector(wake_word=wake_word, models_dir=models_dir)
    success = detector.record_templates(mic)
    mic.stop()
    if success:
        print(f"\nTemplates saved! Start the listener with:")
        print(f"  python listener.py --wake-word \"{wake_word}\"")
    else:
        print("\nTemplate recording failed. Please try again.")


def main():
    parser = argparse.ArgumentParser(description="Clive Listener — wake word + voice capture")
    parser.add_argument("--host", default=os.environ.get("CLIVE_LISTENER_HOST", "ws://localhost:3100"),
                        help="Clive host WebSocket URL")
    parser.add_argument("--wake-word", default=os.environ.get("CLIVE_WAKE_WORD", "hey clive"),
                        help="Wake word phrase")
    parser.add_argument("--sensitivity", type=int, default=int(os.environ.get("CLIVE_WAKE_SENSITIVITY", "7")),
                        help="Wake word sensitivity 1-10")
    parser.add_argument("--vad", choices=["rms", "sherpa"], default=os.environ.get("CLIVE_LISTENER_VAD", "rms"),
                        help="VAD method")
    parser.add_argument("--debug", action="store_true", help="Show detection scores and state changes")
    parser.add_argument("--record-templates", action="store_true", help="Record wake word templates interactively")
    parser.add_argument("--models-dir", default=os.environ.get("CLIVE_LISTENER_MODELS_DIR"),
                        help="Directory for wake word models")
    args = parser.parse_args()

    print("=" * 50)
    print("  Clive Listener")
    print(f"  Wake word: \"{args.wake_word}\"")
    print(f"  Host: {args.host}")
    print(f"  VAD: {args.vad}")
    print(f"  Sensitivity: {args.sensitivity}/10")
    print("=" * 50)

    if args.record_templates:
        record_templates(args.wake_word, args.models_dir)
        return

    listener = CliveListener(
        host_url=args.host,
        wake_word=args.wake_word,
        sensitivity=args.sensitivity,
        vad_method=args.vad,
        debug=args.debug,
    )

    def signal_handler(sig, frame):
        print("\n[Listener] Shutting down...")
        listener.stop()

    signal.signal(signal.SIGINT, signal_handler)

    try:
        asyncio.run(listener.start())
    except KeyboardInterrupt:
        listener.stop()


if __name__ == "__main__":
    main()
