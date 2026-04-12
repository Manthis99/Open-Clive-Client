"""
bridge.py — QML ↔ Python signal bridge.

All state lives here. Audio, WebSocket, and wake word threads
emit Python signals; QML binds to properties and slots.
"""

import json
import os
import subprocess
import threading
import time
from pathlib import Path

import sounddevice as sd
from PyQt5.QtCore import QObject, pyqtSignal, pyqtSlot, pyqtProperty, QTimer


VALID_STATES = {"idle", "listening", "thinking", "speaking", "working", "confirming", "error"}


def _project_dir() -> Path:
    env_dir = os.environ.get("CLIVE_PROJECT_DIR", "").strip()
    if env_dir:
        return Path(env_dir)
    return Path(__file__).resolve().parents[2]


def _settings_path() -> Path:
    path = _project_dir() / "runtime" / "client-settings.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _load_runtime_settings() -> dict:
    path = _settings_path()
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text())
    except Exception:
        return {}


def _list_input_devices():
    devices = []
    try:
        for dev in sd.query_devices():
            if dev.get("max_input_channels", 0) >= 1:
                devices.append(dev["name"])
    except Exception:
        pass
    return devices


def _list_output_devices():
    devices = []
    try:
        result = subprocess.run(["pactl", "list", "short", "sinks"], capture_output=True, text=True, timeout=3)
        if result.returncode == 0:
            for line in result.stdout.splitlines():
                parts = line.split("	")
                if len(parts) >= 2:
                    devices.append(parts[1].strip())
    except Exception:
        pass
    if not devices:
        try:
            for dev in sd.query_devices():
                if dev.get("max_output_channels", 0) >= 1:
                    devices.append(dev["name"])
        except Exception:
            pass
    return devices


class CliveBridge(QObject):
    # ---- Signals → QML ----
    stateChanged        = pyqtSignal(str)          # ui state machine
    transcriptChanged   = pyqtSignal(str)          # live user speech text
    responseChanged     = pyqtSignal(str)          # Clive's response text
    statusChanged       = pyqtSignal(str)          # bottom status note
    waveformDataChanged = pyqtSignal('QVariantList')  # bar heights [0.0–1.0] x N
    connectionChanged   = pyqtSignal(bool)         # host WS connected
    historyUpdated      = pyqtSignal('QVariantList')  # list of {role, text} dicts
    confirmationRequest = pyqtSignal(str)          # message for confirm dialog
    errorOccurred       = pyqtSignal(str)
    settingsChanged     = pyqtSignal()

    # Internal signals (cross-thread safe)
    _setState   = pyqtSignal(str)
    _setTranscript = pyqtSignal(str)
    _setResponse = pyqtSignal(str)
    _setConnected = pyqtSignal(bool)
    _triggerWakeWord = pyqtSignal()
    _audioReady = pyqtSignal(bytes)        # raw PCM from host to play
    _audioEnd   = pyqtSignal()
    _setConfirm = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._state = "idle"
        self._transcript = ""
        self._response = ""
        self._connected = False
        self._history = []
        self._runtime_settings = _load_runtime_settings()
        self._host_url = os.environ.get("HOST_WS_URL") or os.environ.get("CLIVE_HOST_WS_URL", "ws://localhost:3100")
        self._mic_device = str(self._runtime_settings.get("mic_device") or os.environ.get("CLIVE_MIC_DEVICE", "default"))
        self._output_device = str(self._runtime_settings.get("output_sink") or os.environ.get("CLIVE_OUTPUT_SINK", "default sink"))
        self._wake_word = os.environ.get("CLIVE_WAKE_WORD", "hey clive")
        self._post_speech_guard = float(self._runtime_settings.get("post_speech_cooldown_s") or os.environ.get("CLIVE_POST_SPEECH_COOLDOWN_S", "3.5"))
        self._mic_devices = _list_input_devices()
        self._output_devices = _list_output_devices()
        if self._mic_device and self._mic_device not in self._mic_devices:
            self._mic_devices.insert(0, self._mic_device)
        if self._output_device and self._output_device not in self._output_devices:
            self._output_devices.insert(0, self._output_device)
        self._waveform_bars = [0.15] * 20   # non-zero so bars are visible immediately
        self._is_recording = False
        self._recording_level = 0.0
        self._listener_level = 0.0

        # Wire internal cross-thread signals to slots
        self._setState.connect(self._on_set_state)
        self._setTranscript.connect(self._on_set_transcript)
        self._setResponse.connect(self._on_set_response)
        self._setConnected.connect(self._on_set_connected)
        self._triggerWakeWord.connect(self._on_wake_word)
        self._setConfirm.connect(self._on_set_confirm)

        # Idle waveform animation timer
        self._idle_timer = QTimer()
        self._idle_timer.setInterval(80)
        self._idle_timer.timeout.connect(self._tick_idle_waveform)
        self._idle_phase = 0.0
        self._idle_timer.start()

        # References set by main.py after init
        self.audio = None
        self.host_ws = None

    # ---- Properties read by QML ----

    @pyqtProperty(str, notify=stateChanged)
    def state(self):
        return self._state

    @pyqtProperty(str, notify=transcriptChanged)
    def transcript(self):
        return self._transcript

    @pyqtProperty(str, notify=responseChanged)
    def response(self):
        return self._response

    @pyqtProperty(bool, notify=connectionChanged)
    def connected(self):
        return self._connected

    @pyqtProperty('QVariantList', notify=historyUpdated)
    def history(self):
        return self._history

    @pyqtProperty('QVariantList', notify=waveformDataChanged)
    def waveformData(self):
        return self._waveform_bars


    @pyqtProperty(str, constant=True)
    def hostUrl(self):
        return self._host_url

    @pyqtProperty(str, constant=True)
    def micDeviceLabel(self):
        return str(self._mic_device)

    @pyqtProperty(str, constant=True)
    def wakeWordLabel(self):
        return self._wake_word or "push to talk"

    @pyqtProperty(str, constant=True)
    def standbyGuardLabel(self):
        return f"{self._post_speech_guard}s"


    @pyqtProperty('QVariantList', notify=settingsChanged)
    def availableMicDevices(self):
        return self._mic_devices

    @pyqtProperty('QVariantList', notify=settingsChanged)
    def availableOutputDevices(self):
        return self._output_devices

    @pyqtProperty(str, notify=settingsChanged)
    def selectedMicDevice(self):
        return self._mic_device

    @pyqtProperty(str, notify=settingsChanged)
    def selectedOutputDevice(self):
        return self._output_device

    @pyqtProperty(float, notify=settingsChanged)
    def replyGuardSeconds(self):
        return float(self._post_speech_guard)

    # ---- Slots called by QML ----

    @pyqtSlot()
    def pttStart(self):
        if self._state in ("speaking", "working", "thinking"):
            self._interrupt()
            return
        if self._state in ("idle", "listening"):
            self._start_recording()

    @pyqtSlot()
    def pttEnd(self):
        self._stop_recording()

    @pyqtSlot(bool)
    def confirmResponse(self, confirmed):
        if self.host_ws:
            self.host_ws.send_message("confirmation_response", {"confirmed": confirmed})

    @pyqtSlot()
    def cancel(self):
        self._interrupt()

    @pyqtSlot(str, str, float)
    def saveAudioSettings(self, mic_device, output_device, reply_guard_seconds):
        mic_device = (mic_device or "").strip()
        output_device = (output_device or "").strip()
        if mic_device:
            self._mic_device = mic_device
        if output_device:
            self._output_device = output_device
        self._post_speech_guard = max(1.0, min(8.0, float(reply_guard_seconds)))
        current = _load_runtime_settings()
        current["mic_device"] = self._mic_device
        current["output_sink"] = self._output_device
        current["post_speech_cooldown_s"] = round(self._post_speech_guard, 2)
        _settings_path().write_text(json.dumps(current, indent=2) + "\n")
        self.settingsChanged.emit()
        self.statusChanged.emit("Saving audio settings and restarting Clive audio services…")
        self._run_system_command(["sudo", "-n", "systemctl", "restart", "clive-listener.service", "clive-app.service"], "")

    @pyqtSlot(float)
    def setReplyGuardSeconds(self, reply_guard_seconds):
        self._post_speech_guard = max(1.0, min(8.0, float(reply_guard_seconds)))
        self.settingsChanged.emit()

    @pyqtSlot()
    def restartVoiceServices(self):
        self.statusChanged.emit("Restarting Clive voice services…")
        self._run_system_command(["sudo", "-n", "systemctl", "restart", "clive-listener.service"], "Voice listener restarted.")

    @pyqtSlot()
    def rebootDevice(self):
        self.statusChanged.emit("Rebooting Clive device…")
        self._run_system_command(["sudo", "-n", "systemctl", "reboot"], "")

    @pyqtSlot()
    def shutdownDevice(self):
        self.statusChanged.emit("Shutting down Clive device…")
        self._run_system_command(["sudo", "-n", "systemctl", "poweroff"], "")

    def _run_system_command(self, command, success_message):
        def worker():
            try:
                subprocess.run(command, check=True, timeout=15)
                if success_message:
                    self.statusChanged.emit(success_message)
            except Exception as exc:
                self.errorOccurred.emit(str(exc))
                self.statusChanged.emit(f"System action failed: {exc}")

        threading.Thread(target=worker, daemon=True).start()

    # ---- Internal state handlers (always on Qt main thread) ----

    def _on_set_state(self, new_state):
        if new_state not in VALID_STATES:
            return
        if new_state == self._state:
            return
        self._state = new_state
        self.stateChanged.emit(new_state)
        note = {
            "idle":       "Ready. Say the wake word or hold to talk.",
            "listening":  "Listening…",
            "thinking":   "Thinking…",
            "speaking":   "Speaking…",
            "working":    "Working on it…",
            "confirming": "Awaiting confirmation…",
            "error":      "Something went wrong.",
        }.get(new_state, "")
        self.statusChanged.emit(note)

    def _on_set_transcript(self, text):
        self._transcript = text
        self.transcriptChanged.emit(text)

    def _on_set_response(self, text):
        self._response = text
        self.responseChanged.emit(text)

    def _on_set_connected(self, connected):
        self._connected = connected
        self.connectionChanged.emit(connected)

    def _on_wake_word(self):
        if self._state in ("speaking", "working", "thinking"):
            self._interrupt()
        self._start_recording()

    def _on_set_confirm(self, message):
        self.confirmationRequest.emit(message)

    # ---- Recording control ----

    def _start_recording(self):
        if self._is_recording:
            return
        self._is_recording = True
        self._setState.emit("listening")
        if self.audio:
            self.audio.start_capture()
        if self.host_ws:
            self.host_ws.send_message("press_to_talk_start", {})

    def _stop_recording(self):
        if not self._is_recording:
            return
        self._is_recording = False
        if self.audio:
            self.audio.stop_capture()
        if self.host_ws:
            self.host_ws.send_message("press_to_talk_end", {})

    def _interrupt(self):
        self._stop_recording()
        if self.audio:
            self.audio.stop_playback()
        if self.host_ws:
            self.host_ws.send_message("cancel", {})
        self._setState.emit("idle")

    # ---- Waveform animation ----

    def _tick_idle_waveform(self):
        import math
        n = len(self._waveform_bars)
        self._idle_phase += 0.12

        if self._state == "idle":
            # Idle still breathes, but now it also responds to real mic energy from the listener sidecar.
            lv = max(self._listener_level, 0.0)
            bars = [
                min(0.95, max(0.12, 0.18 + 0.08 * math.sin(self._idle_phase + i * 0.45) + lv * (0.55 + 0.20 * abs(math.sin(self._idle_phase * 2.3 + i * 0.40)))))
                for i in range(n)
            ]
        elif self._state == "listening":
            # Input level drives height; fall back to animated wave when quiet.
            lv = max(self._recording_level, self._listener_level, 0.0)
            bars = [
                min(1.0, max(0.20, 0.10 + lv * (0.95 + 0.35 * abs(math.sin(self._idle_phase * 2.5 + i * 0.55)))))
                for i in range(n)
            ]
        elif self._state == "speaking":
            # Pseudo-speech-like animation
            bars = [
                0.35 + 0.40 * abs(math.sin(self._idle_phase * 2.2 + i * 0.48))
                for i in range(n)
            ]
        elif self._state == "thinking":
            # Slow rolling wave
            bars = [
                0.20 + 0.14 * math.sin(self._idle_phase * 0.7 + i * 0.65)
                for i in range(n)
            ]
        elif self._state in ("working", "confirming"):
            bars = [
                0.18 + 0.10 * abs(math.sin(self._idle_phase * 1.2 + i * 0.5))
                for i in range(n)
            ]
        else:
            bars = [0.14] * n

        self._waveform_bars = bars
        self.waveformDataChanged.emit(bars)

    def set_recording_level(self, level: float):
        """Called from audio thread with RMS level [0–1]."""
        self._recording_level = max(0.0, min(1.0, level))

    def set_listener_level(self, level: float):
        """Called from the local listener-status client with RMS level [0–1]."""
        level = max(0.0, min(1.0, level))
        # Smooth upward quickly and decay gently so the meter feels alive but stable.
        if level >= self._listener_level:
            self._listener_level = 0.55 * level + 0.45 * self._listener_level
        else:
            self._listener_level = 0.25 * level + 0.75 * self._listener_level

    # ---- Called by host_ws on messages from host ----

    def on_host_state(self, state: str):
        self._setState.emit(state)

    def on_host_transcript(self, text: str):
        self._setTranscript.emit(text)

    def on_host_response(self, text: str, streaming: bool):
        self._setResponse.emit(text)
        if not streaming:
            self._push_history("clive", text)

    def on_host_audio_end(self):
        self._audioEnd.emit()

    def on_host_confirmation(self, message: str):
        self._setConfirm.emit(message)

    def on_host_error(self, message: str):
        self._setState.emit("error")
        self.errorOccurred.emit(message)

    def on_host_connected(self, connected: bool):
        self._setConnected.emit(connected)

    def on_wake_word(self):
        self._triggerWakeWord.emit()

    def on_listener_wake_word(self):
        self._recording_level = max(self._recording_level, 0.28)
        self._listener_level = max(self._listener_level, 0.32)
        self._setState.emit("listening")
        self.statusChanged.emit("Wake word detected. Listening…")

    def on_listener_level(self, rms: float, state: str | None = None):
        self.set_listener_level(rms * 10.0)
        if state == "listening" and self._state == "idle":
            self._setState.emit("listening")

    def _push_history(self, role: str, text: str):
        entry = {"role": role, "text": text}
        self._history.append(entry)
        if len(self._history) > 20:
            self._history = self._history[-20:]
        self.historyUpdated.emit(self._history)

    def push_user_transcript(self, text: str):
        self._push_history("user", text)
