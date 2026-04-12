# Open-Clive-Client

Standalone Raspberry Pi client for Clive.

This repository is the complete Pi-side package for a dedicated Clive device. A future agent should be able to clone this repo onto a fresh Raspberry Pi OS Desktop install, run the installer, fill in the host IP, and bring the device online.

## What This Repo Contains

- `pi-app/`: native PyQt/QML touchscreen app
- `listener/`: wake word, VAD, and microphone listener sidecar
- `ui/`: local Node server and browser fallback / debug surface
- `install-pi-client.sh`: one-shot installer for a fresh Pi
- `ui/deploy/systemd/`: systemd units for the Pi services
- `listener/models/hey_clive_templates.pkl`: trained wake-word template bundle used by the listener

The host machine still runs the remote host server, STT, TTS, and LLM stack. This repo is only the client/device side.

## Runtime Model

Primary runtime on the Pi:

- `clive-app.service`: native touchscreen app
- `clive-listener.service`: wake word + mic capture
- `clive-ui.service`: local web server for fallback / debugging

The native app is the main experience. Chromium kiosk is no longer required.

## Fresh Pi Install

```bash
git clone <your-repo-url> /home/pi/Open-Clive-Client
cd /home/pi/Open-Clive-Client
sudo ./install-pi-client.sh
```

Then configure the host machine in:

```bash
sudo nano /etc/default/clive-pi
```

At minimum, set:

- `CLIVE_HOSTNAME`
- `CLIVE_HOST_HTTP_URL`
- `CLIVE_HOST_WS_URL`
- `CLIVE_LISTENER_HOST`
- `HOST_WS_URL`

Then restart services:

```bash
sudo systemctl restart clive-ui clive-listener clive-app
```

## Verification

Check service health:

```bash
systemctl status clive-app clive-listener clive-ui
```

Tail logs:

```bash
journalctl -u clive-app.service -f
journalctl -u clive-listener.service -f
journalctl -u clive-ui.service -f
```

Expected behavior:

- native app opens on the Pi touchscreen
- listener connects to the host websocket
- native app connects to the host websocket
- wake word works with the included `hey_clive_templates.pkl`
- TTS playback sounds normal on the Pi

## Device Settings

The native app stores local device settings in:

- `runtime/client-settings.json`

These are machine-local and should not be committed. They currently include:

- selected mic device
- selected output sink
- post-speech reply guard

## Output + Input Notes

- Listener input device selection uses the saved mic name from `runtime/client-settings.json`, falling back to `CLIVE_MIC_DEVICE`.
- Native app playback output uses the saved output sink from `runtime/client-settings.json`, falling back to `CLIVE_OUTPUT_SINK`.
- If no explicit sink/source is set, the app falls back to Pulse/PipeWire defaults.

## Files To Know

- `install-pi-client.sh`: installer entry point
- `AGENTS.md`: agent-oriented architecture and setup notes
- `ui/PI_DEPLOYMENT.md`: deployment commands and verification checklist
- `ui/deploy/clive-pi.env.example`: template for `/etc/default/clive-pi`

## Current Caveats

- The client has listener-side self-hearing guards, but true PipeWire acoustic echo cancellation is not yet configured by default.
- The native app now reacts to local wake-word events and listener RMS levels so the listening state is more visible.
