#!/usr/bin/env python3
"""
main.py — Clive Pi native app entry point.

Single process: PyQt5/QML UI + audio capture/playback + host WebSocket + wake word.
"""

import logging
import os
import sys

# Load .env from repo root (two levels up from pi-app/)
_env_path = os.path.join(os.path.dirname(__file__), "..", ".env")
if os.path.exists(_env_path):
    with open(_env_path) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                os.environ.setdefault(k.strip(), v.strip())

# Ensure Qt5 QML plugins are found when running from a venv
import PyQt5
_pyqt5_dir = os.path.dirname(PyQt5.__file__)
os.environ.setdefault(
    "QML2_IMPORT_PATH",
    "/usr/lib/aarch64-linux-gnu/qt5/qml:" + os.path.join(_pyqt5_dir, "Qt5", "qml"),
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("clive")

# Qt must be imported after env setup
from PyQt5.QtCore import Qt, QUrl
from PyQt5.QtGui import QGuiApplication
from PyQt5.QtQml import QQmlApplicationEngine

from app.bridge import CliveBridge
from app.audio import AudioManager
from app.host_ws import HostWebSocket
from app.listener_status import ListenerStatusClient
from app.wake_word import WakeWordDetector

HOST_WS_URL = os.environ.get("HOST_WS_URL") or os.environ.get("CLIVE_HOST_WS_URL", "ws://localhost:3100")
MIC_DEVICE  = os.environ.get("CLIVE_MIC_DEVICE")
if MIC_DEVICE is not None:
    try:
        MIC_DEVICE = int(MIC_DEVICE)
    except ValueError:
        pass  # keep as string for name-based selection (AudioManager handles it)


def main():
    # High-DPI for Pi touchscreen
    QGuiApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
    QGuiApplication.setAttribute(Qt.AA_UseHighDpiPixmaps)

    app = QGuiApplication(sys.argv)
    app.setApplicationName("Clive")
    app.setOrganizationName("OpenClive")

    # ---- Build subsystems ----
    bridge    = CliveBridge()
    audio     = AudioManager(bridge)   # reads CLIVE_INPUT_SOURCE / CLIVE_OUTPUT_SINK from env
    host_ws   = HostWebSocket(HOST_WS_URL, bridge)
    listener_status = ListenerStatusClient(bridge)
    wake_word = WakeWordDetector(bridge)

    bridge.audio   = audio
    bridge.host_ws = host_ws

    # ---- Start background threads ----
    host_ws.start()
    audio.start()
    listener_status.start()
    wake_word.start()

    log.info("Connecting to host: %s", HOST_WS_URL)
    log.info("Mic device: %s", MIC_DEVICE)

    # ---- QML engine ----
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("bridge", bridge)

    qml_path = os.path.join(os.path.dirname(__file__), "app", "ui", "main.qml")
    engine.load(QUrl.fromLocalFile(qml_path))

    if not engine.rootObjects():
        log.error("Failed to load QML — check app/ui/main.qml")
        sys.exit(1)

    ret = app.exec_()

    # ---- Shutdown ----
    host_ws.stop()
    audio.stop()
    listener_status.stop()
    wake_word.stop()
    sys.exit(ret)


if __name__ == "__main__":
    main()
