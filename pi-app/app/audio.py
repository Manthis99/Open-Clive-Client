"""
audio.py — Microphone capture and audio playback via PipeWire/PulseAudio.

The native Pi app talks to the Pulse/PipeWire device exposed by sounddevice.
If `CLIVE_INPUT_SOURCE` or `CLIVE_OUTPUT_SINK` are set, we try to route
PipeWire to those names first. Otherwise we simply use the desktop session's
current defaults, which makes the app much more portable across Pis.
"""

import io
import json
import logging
import os
import subprocess
import threading
from pathlib import Path

import av
import numpy as np
import sounddevice as sd

log = logging.getLogger("audio")

SAMPLE_RATE = 16000
CHANNELS = 1
CHUNK_FRAMES = 4096
DTYPE = "int16"


def _project_dir() -> Path:
    env_dir = os.environ.get("CLIVE_PROJECT_DIR", "").strip()
    if env_dir:
        return Path(env_dir)
    return Path(__file__).resolve().parents[2]


def _load_runtime_settings() -> dict:
    try:
        return json.loads((_project_dir() / "runtime" / "client-settings.json").read_text())
    except Exception:
        return {}


def _find_pulse_device():
    """Return the sounddevice index for the PulseAudio/PipeWire device."""
    for i, device in enumerate(sd.query_devices()):
        if device["name"].lower() == "pulse":
            return i
    return None


def _set_pipewire_default(kind: str, target: str | None):
    """Set a Pulse/PipeWire default source or sink when an explicit target is provided."""
    if not target:
        return
    try:
        result = subprocess.run(
            ["pactl", f"set-default-{kind}", target],
            capture_output=True,
            timeout=3,
        )
        if result.returncode == 0:
            log.info("PipeWire %s set to: %s", kind, target)
        else:
            stderr = result.stderr.decode().strip()
            log.warning("pactl set-default-%s failed: %s", kind, stderr or "unknown error")
    except Exception as exc:
        log.warning("Could not set PipeWire %s: %s", kind, exc)


class AudioManager:
    def __init__(self, bridge, input_source: str = None, output_sink: str = None):
        self._bridge = bridge
        runtime_settings = _load_runtime_settings()
        self._input_source = input_source if input_source is not None else os.environ.get("CLIVE_INPUT_SOURCE", "").strip()
        self._output_sink = output_sink if output_sink is not None else str(runtime_settings.get("output_sink") or os.environ.get("CLIVE_OUTPUT_SINK", "")).strip()

        self._pulse_device = None
        self._capturing = False
        self._input_stream = None
        self._output_stream = None

        self._playback_buf = b""
        self._play_lock = threading.Lock()

    def start(self):
        _set_pipewire_default("source", self._input_source or None)
        _set_pipewire_default("sink", self._output_sink or None)

        self._pulse_device = _find_pulse_device()
        log.info("Using sounddevice pulse index: %s", self._pulse_device)
        self._open_output()

    def stop(self):
        self.stop_capture()
        self._stop_output()

    def start_capture(self):
        if self._capturing:
            return
        self._capturing = True
        try:
            self._input_stream = sd.InputStream(
                device=self._pulse_device,
                samplerate=SAMPLE_RATE,
                channels=CHANNELS,
                dtype=DTYPE,
                blocksize=CHUNK_FRAMES,
                callback=self._capture_callback,
            )
            self._input_stream.start()
            source_label = self._input_source or "default source"
            log.info("Capture started (pulse -> %s)", source_label)
        except Exception as exc:
            log.error("Failed to open input stream: %s", exc)
            self._capturing = False

    def stop_capture(self):
        if not self._capturing:
            return
        self._capturing = False
        if self._input_stream:
            try:
                self._input_stream.stop()
                self._input_stream.close()
            except Exception:
                pass
            self._input_stream = None

    def _capture_callback(self, indata, frames, time_info, status):
        if not self._capturing:
            return
        arr = indata[:, 0].astype(np.float32)
        rms = float(np.sqrt(np.mean(arr ** 2))) / 32768.0
        self._bridge.set_recording_level(min(1.0, rms * 10))

        if self._bridge.host_ws:
            self._bridge.host_ws.send_audio(indata.tobytes())

    def _open_output(self):
        try:
            self._output_stream = sd.RawOutputStream(
                device=self._pulse_device,
                samplerate=SAMPLE_RATE,
                channels=CHANNELS,
                dtype=DTYPE,
                blocksize=CHUNK_FRAMES,
                callback=self._playback_callback,
            )
            self._output_stream.start()
            sink_label = self._output_sink or "default sink"
            log.info("Playback stream open (pulse -> %s)", sink_label)
        except Exception as exc:
            log.error("Failed to open output stream: %s", exc)

    def _stop_output(self):
        if self._output_stream:
            try:
                self._output_stream.stop()
                self._output_stream.close()
            except Exception:
                pass
            self._output_stream = None

    def play_chunk(self, audio_bytes: bytes):
        decoded = self._decode_audio_bytes(audio_bytes)
        if not decoded:
            return
        with self._play_lock:
            self._playback_buf += decoded

    def stop_playback(self):
        with self._play_lock:
            self._playback_buf = b""

    def _decode_audio_bytes(self, audio_bytes: bytes) -> bytes:
        """Decode WAV/MP3/etc into raw 16 kHz mono PCM for the output stream."""
        if not audio_bytes:
            return b""

        if len(audio_bytes) >= 4 and audio_bytes[:4] not in (b"RIFF", b"ID3\x04", b"ID3\x03"):
            if audio_bytes[:2] not in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
                return audio_bytes

        try:
            with av.open(io.BytesIO(audio_bytes), mode="r") as container:
                stream = next((s for s in container.streams if s.type == "audio"), None)
                if stream is None:
                    log.warning("No audio stream found in host payload")
                    return b""

                resampler = av.audio.resampler.AudioResampler(
                    format="s16",
                    layout="mono",
                    rate=SAMPLE_RATE,
                )

                pcm_parts = []
                for frame in container.decode(stream):
                    resampled = resampler.resample(frame)
                    if resampled is None:
                        continue
                    frames = resampled if isinstance(resampled, list) else [resampled]
                    for out_frame in frames:
                        pcm_parts.append(out_frame.to_ndarray().tobytes())

                decoded = b"".join(pcm_parts)
                if decoded:
                    log.info(
                        "Decoded host audio payload: %s bytes -> %s bytes PCM",
                        len(audio_bytes),
                        len(decoded),
                    )
                return decoded
        except Exception as exc:
            log.warning("Audio decode failed, falling back to raw PCM: %s", exc)
            return audio_bytes

    def _playback_callback(self, outdata, frames, time_info, status):
        needed = frames * 2
        with self._play_lock:
            available = len(self._playback_buf)
            if available >= needed:
                chunk = self._playback_buf[:needed]
                self._playback_buf = self._playback_buf[needed:]
            elif available > 0:
                chunk = self._playback_buf + b"\x00" * (needed - available)
                self._playback_buf = b""
            else:
                chunk = b"\x00" * needed
        outdata[:] = chunk
