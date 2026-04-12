#!/usr/bin/env bash
set -euo pipefail

if [[ ${EUID:-$(id -u)} -ne 0 ]]; then
  echo "Run this installer with sudo."
  exit 1
fi

TARGET_USER="${SUDO_USER:-${USER:-pi}}"
USER_HOME="$(getent passwd "$TARGET_USER" | cut -d: -f6)"
REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
ENV_TEMPLATE="$REPO_DIR/ui/deploy/clive-pi.env.example"
ENV_FILE="/etc/default/clive-pi"
SYSTEMD_DIR="$REPO_DIR/ui/deploy/systemd"

apt-get update
apt-get install -y \
  nodejs npm python3 python3-venv python3-pip \
  python3-pyqt5 qml-module-qtquick-controls2 qml-module-qtquick-layouts qml-module-qtquick2 \
  libportaudio2 portaudio19-dev ffmpeg python3-av python3-numpy python3-sounddevice

mkdir -p "$REPO_DIR/runtime"
touch "$REPO_DIR/runtime/.gitkeep"

pushd "$REPO_DIR/ui" >/dev/null
npm install
popd >/dev/null

python3 -m venv "$REPO_DIR/listener/.venv"
"$REPO_DIR/listener/.venv/bin/pip" install --upgrade pip
"$REPO_DIR/listener/.venv/bin/pip" install -r "$REPO_DIR/listener/requirements.txt"

python3 -m venv --system-site-packages "$REPO_DIR/pi-app/.venv"
"$REPO_DIR/pi-app/.venv/bin/pip" install --upgrade pip
"$REPO_DIR/pi-app/.venv/bin/pip" install -r "$REPO_DIR/pi-app/requirements.txt"

if [[ ! -f "$ENV_FILE" ]]; then
  sed \
    -e "s|^CLIVE_PROJECT_DIR=.*|CLIVE_PROJECT_DIR=$REPO_DIR|" \
    -e "s|^XAUTHORITY=.*|XAUTHORITY=$USER_HOME/.Xauthority|" \
    "$ENV_TEMPLATE" > "$ENV_FILE"
  echo "Created $ENV_FILE from template. Update host IPs before first use."
else
  echo "$ENV_FILE already exists; leaving it unchanged."
fi

install -m 644 "$SYSTEMD_DIR/clive-ui.service" /etc/systemd/system/clive-ui.service
install -m 644 "$SYSTEMD_DIR/clive-listener.service" /etc/systemd/system/clive-listener.service
install -m 644 "$SYSTEMD_DIR/clive-app.service" /etc/systemd/system/clive-app.service

systemctl daemon-reload
systemctl enable clive-ui.service clive-listener.service clive-app.service

echo
echo "Install complete."
echo "Next steps:"
echo "1. Edit $ENV_FILE and set the host IP/URLs."
echo "2. Restart services: sudo systemctl restart clive-ui clive-listener clive-app"
echo "3. Verify logs with: journalctl -u clive-app.service -f"
