"""
wake_word.py — Porcupine wake word detection in a background thread.

Requires PICOVOICE_ACCESS_KEY env var. Falls back silently to
push-to-talk-only mode if the key is missing or Porcupine fails.
"""

import logging
import os
import threading

log = logging.getLogger("wake_word")


class WakeWordDetector:
    def __init__(self, bridge, access_key: str = None, keyword_path: str = None, sensitivity: float = 0.5):
        self._bridge = bridge
        self._access_key = access_key or os.environ.get("PICOVOICE_ACCESS_KEY", "")
        self._keyword_path = keyword_path or os.environ.get("PORCUPINE_KEYWORD_PATH", "")
        self._sensitivity = float(os.environ.get("PORCUPINE_SENSITIVITY", str(sensitivity)))
        self._thread = threading.Thread(target=self._run, daemon=True, name="wake-word")
        self._running = True

    def start(self):
        self._thread.start()

    def stop(self):
        self._running = False

    def _run(self):
        if not self._access_key:
            log.info("No PICOVOICE_ACCESS_KEY — wake word disabled. Use PTT.")
            return

        try:
            from pvporcupine import Porcupine, BuiltinKeyword
            from pvrecorder import PvRecorder

            if self._keyword_path and os.path.exists(self._keyword_path):
                porcupine = Porcupine(
                    access_key=self._access_key,
                    keyword_paths=[self._keyword_path],
                    sensitivities=[self._sensitivity],
                )
                log.info("Porcupine: custom keyword %s (sensitivity=%.2f)", self._keyword_path, self._sensitivity)
            else:
                porcupine = Porcupine(
                    access_key=self._access_key,
                    keywords=[BuiltinKeyword.PORCUPINE],
                    sensitivities=[self._sensitivity],
                )
                log.info("Porcupine: built-in 'Porcupine' keyword (sensitivity=%.2f)", self._sensitivity)

            recorder = PvRecorder(frame_length=porcupine.frame_length, device_index=-1)
            recorder.start()
            log.info("Wake word listening…")

            while self._running:
                pcm = recorder.read()
                idx = porcupine.process(pcm)
                if idx >= 0:
                    log.info("Wake word detected!")
                    self._bridge.on_wake_word()

            recorder.stop()
            recorder.delete()
            porcupine.delete()

        except ImportError:
            log.info("pvporcupine not installed — wake word disabled.")
        except Exception as e:
            log.warning("Wake word init failed: %s — using PTT only.", e)
