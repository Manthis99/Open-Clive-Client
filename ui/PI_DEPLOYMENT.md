# Clive Pi Deployment

This repo is the complete Pi-side client package for a dedicated Clive device.

## Services

- `clive-app.service`: native touchscreen app
- `clive-listener.service`: wake word, VAD, and mic capture
- `clive-ui.service`: local browser fallback/debug server

## Fresh Install

```bash
git clone <your-repo-url> /home/pi/Open-Clive-Client
cd /home/pi/Open-Clive-Client
sudo ./install-pi-client.sh
sudo nano /etc/default/clive-pi
sudo systemctl restart clive-ui clive-listener clive-app
```

## Required Host Config

Set these in `/etc/default/clive-pi`:

- `CLIVE_HOSTNAME`
- `CLIVE_HOST_HTTP_URL`
- `CLIVE_HOST_WS_URL`
- `CLIVE_LISTENER_HOST`
- `HOST_WS_URL`

## Verification

```bash
systemctl status clive-app clive-listener clive-ui
journalctl -u clive-app.service -n 50 --no-pager
journalctl -u clive-listener.service -n 50 --no-pager
journalctl -u clive-ui.service -n 50 --no-pager
```

Expected:
- native app launches on the Pi display
- listener connects to host websocket
- native app connects to host websocket
- wake word works
- playback works through the configured output sink or Pulse default

## Useful Commands

```bash
sudo systemctl restart clive-app.service
sudo systemctl restart clive-listener.service
sudo systemctl restart clive-ui.service
sudo systemctl stop clive-app.service
sudo systemctl stop clive-listener.service
sudo systemctl stop clive-ui.service
journalctl -u clive-app.service -f
journalctl -u clive-listener.service -f
journalctl -u clive-ui.service -f
```

## Local Device State

The native app writes per-device settings to:

- `runtime/client-settings.json`

Do not commit that file.

## Notes For Future Agents

- Prefer the native app over the browser UI when making UX changes.
- Treat the repo as the deployment source of truth for new Pis.
- If the wake word works but the native UI feels slow to reflect it, inspect the local listener-status relay used by the native app.
