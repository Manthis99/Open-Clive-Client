# AGENTS.md

This file is for future coding agents working inside `Open-Clive-Client`.

## Repo Purpose

This repo is the complete Raspberry Pi client/device for Clive.

Treat it like a dedicated appliance, not just a demo app:

- the Pi is the touchscreen and audio device
- the host machine is separate and runs the remote host server / AI stack
- the goal is repeatable deployment to additional Pis from this repo alone

## Main Architecture

### `pi-app/`
Native PyQt/QML touchscreen app.

Important files:
- `pi-app/main.py`: entrypoint
- `pi-app/app/bridge.py`: QML bridge, settings persistence, system actions
- `pi-app/app/audio.py`: playback + local capture routing
- `pi-app/app/listener_status.py`: consumes local listener RMS and wake-word events
- `pi-app/app/ui/screens/HomeScreen.qml`: primary device screen
- `pi-app/app/ui/screens/SettingsScreen.qml`: device controls

### `listener/`
Always-on wake word + VAD sidecar.

Important files:
- `listener/listener.py`: main listener loop
- `listener/mic.py`: mic device selection
- `listener/wake_word.py`: wake word model/template logic
- `listener/models/hey_clive_templates.pkl`: current wake word template bundle

### `ui/`
Local Node server and browser fallback/debug UI.

Important files:
- `ui/src/server.js`
- `ui/public/clive-ui.js`
- `ui/public/styles.css`
- `ui/deploy/systemd/*.service`

## Source Of Truth For Deployment

Use this repo as the only source of truth for new Pi installs.

Deployment flow should be:
1. clone repo
2. run `sudo ./install-pi-client.sh`
3. edit `/etc/default/clive-pi`
4. restart services
5. verify logs

## Service Model

System services:
- `clive-app.service`
- `clive-listener.service`
- `clive-ui.service`

These are installed from `ui/deploy/systemd/`.

## Machine-Local State

Do not commit these:
- `runtime/client-settings.json`
- `.venv/` directories
- `ui/node_modules/`
- `__pycache__/`

`runtime/client-settings.json` is where the device stores:
- selected mic
- selected output sink
- reply guard seconds

## Audio Expectations

- Input selection is by device name for the listener.
- Output selection is by Pulse/PipeWire sink name for the native app.
- If playback selection fails, inspect `pactl list short sinks` and match the exact sink name.
- If wake word works but the UI feels unresponsive, inspect `pi-app/app/listener_status.py` and the local `listener-status` websocket path.

## When Modifying UI

Prefer updating the native app first. The native app is the primary Clive device experience.

The browser UI is secondary and mainly useful for:
- fallback
- remote inspection
- debugging

## Bring-Up Checklist For A New Pi

1. Confirm Raspberry Pi OS Desktop is installed.
2. Confirm the host machine is reachable on the LAN.
3. Run installer.
4. Fill `/etc/default/clive-pi` with host IP/URLs.
5. Start services.
6. Verify wake word model exists in `listener/models/`.
7. Verify audio playback and mic routing.
8. Verify the settings screen can save input/output device choices.

## Commands

```bash
sudo ./install-pi-client.sh
sudo systemctl restart clive-app clive-listener clive-ui
journalctl -u clive-app.service -f
journalctl -u clive-listener.service -f
journalctl -u clive-ui.service -f
```
