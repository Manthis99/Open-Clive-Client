# Clive Pi Setup Guide

Run Clive on a Raspberry Pi 5 with a 5" touchscreen. The Pi handles the UI and microphone; a separate host machine handles STT, TTS, and the LLM.

## Hardware

- **Raspberry Pi 5** (4GB+ RAM recommended)
- **5" touchscreen** (HDMI or DSI)
- **USB microphone** or **I2S mic** (e.g., INMP441)
- **Speaker** (3.5mm, Bluetooth, or I2S amp like MAX98357A)
- **Host machine** on the same network (Mac, PC, or Linux box with GPU)

## Network Layout

```
[Pi + touchscreen + mic + speaker]
        |
        | WebSocket (ws://HOST_IP:3100)
        |
[Host machine (runs STT, TTS, LLM)]
```

## Pi Setup

### 1. Install OS

Use Raspberry Pi Imager to flash **Raspberry Pi OS (64-bit)** with desktop.

Enable SSH in the imager for headless setup.

### 2. Clone the Repo

```bash
git clone <YOUR-NEW-REPO-URL-HERE>
cd clive-pi-client
```

### 3. Install Pi UI Client

```bash
cd ui
npm install
```

The optional Picovoice dependencies may fail on Pi -- that's fine. The client works without them (wake word runs separately via the listener sidecar).

### 4. Configure Environment

```bash
cp .env.example .env
nano .env
```

Set `HOST_WS_URL` to point at your host machine:
```
HOST_WS_URL=ws://192.168.1.100:3100
```

Replace `192.168.1.100` with your host machine's local IP.

### 5. Start the Pi Client

```bash
cd ui
npm start
```

Open the Pi's browser to `http://localhost:3000` (or it auto-opens on the touchscreen).

### 6. (Optional) Wake Word Listener

The wake word listener runs as a Python sidecar, always listening for "Hey Clive":

> [!IMPORTANT]
> **Wake Word Model Required**
> The `listener/models/` directory is empty by default because we do not distribute the `.onnx` weight files. The listener will fail silently if no model is present. You **must** train and generate this file before running the listener!

```bash
# 1. Install Python dependencies
pip install -r listener/requirements.txt

# 2. Train the wake word model (requires ~1-2 mins on a host machine)
cd listener/tools
python train_wake_word.py --wake-word "hey clive" --epochs 2000

# This outputs `./models/hey_clive.onnx` automatically.
# 3. Run the listener
cd ..
python listener.py --host ws://HOST_IP:3100 --wake-word "hey clive" --sensitivity 7 --debug
```

The listener captures audio from the Pi's microphone, detects "Hey Clive", then sends audio to the host server via WebSocket.

### 7. Auto-Start on Boot

Create a systemd service for the Pi client:

```bash
sudo nano /etc/systemd/system/clive-ui.service
```

```ini
[Unit]
Description=Clive Pi UI
After=network.target

[Service]
Type=simple
User=pi
WorkingDirectory=/home/pi/clive-pi-client/ui
ExecStart=/usr/bin/node src/server.js
Restart=always
RestartSec=5
Environment=NODE_ENV=production

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable clive-ui
sudo systemctl start clive-ui
```

Optionally create a second service for the listener:

```bash
sudo nano /etc/systemd/system/clive-listener.service
```

```ini
[Unit]
Description=Clive Wake Word Listener
After=network.target clive-ui.service

[Service]
Type=simple
User=pi
WorkingDirectory=/home/pi/clive-pi-client/listener
ExecStart=/usr/bin/python3 listener.py --host ws://HOST_IP:3100 --wake-word "hey clive" --sensitivity 7
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Optionally create a third service to launch the touchscreen browser in **Kiosk Mode**:

```bash
sudo nano /etc/systemd/system/clive-kiosk.service
```

```ini
[Unit]
Description=Clive Kiosk Browser
After=graphical.target clive-ui.service

[Service]
Type=simple
User=pi
Environment=DISPLAY=:0
ExecStart=/usr/bin/chromium-browser --kiosk --incognito --disable-infobars --noerrdialogs http://localhost:3000
Restart=always
RestartSec=5

[Install]
WantedBy=graphical.target
```

Then enable and start everything:
```bash
sudo systemctl enable clive-ui clive-listener clive-kiosk
sudo systemctl start clive-ui clive-listener clive-kiosk
```

### Escaping Kiosk Mode

Because we passed `Restart=always`, closing Chromium natively will just cause it to instantly reopen.

1. **Hardware Rescue Button:** From the app, click Settings, scroll to the bottom, and click the red "Exit Kiosk" button.
2. **Terminal Rescue:** If you SSH into the Pi, stop the service before killing Chromium:
   ```bash
   sudo systemctl stop clive-kiosk clive-ui clive-listener
   ```



## Audio Setup on Pi

### USB Microphone & Audio Out (ALSA Default)

Linux often struggles entirely with what "default" audio device to pick when a USB dongle (like Logitech headsets) is plugged in. If the web UI or the Python listener can't hear you or output audio, you must hardcode the ALSA default.

1. **Find your device ID:**
   ```bash
   arecord -l   # List capture (mic) devices
   aplay -l     # List playback (speaker) devices
   ```
   *Look for your USB device and note its `card` number (e.g., `card 1`, `card 2`).*

2. **Set the ALSA Global Default:**
   Create or edit the `.asoundrc` file in your home directory:
   ```bash
   nano ~/.asoundrc
   ```
   Paste the following, replacing `1` with your actual card number:
   ```text
   pcm.!default {
       type hw
       card 1
   }
   ctl.!default {
       type hw
       card 1
   }
   ```
   Reboot your Pi (`sudo reboot`). Now, Chromium and the Python listener will automatically use your USB hardware!

### I2S Microphone (INMP441)

Add to `/boot/config.txt`:
```
dtoverlay=googlevoicehat-soundcard
```

Or for generic I2S:
```
dtoverlay=i2s-mmap
```

### Test Audio

```bash
# Record 5 seconds
arecord -d 5 -f S16_LE -r 16000 test.wav

# Play it back
aplay test.wav
```

## Troubleshooting

### Pi can't connect to host
- Check both machines are on the same network
- Verify host IP: `hostname -I` on the host
- Make sure port 3100 isn't blocked by firewall
- Test: `curl http://HOST_IP:3100` from the Pi

### No audio from Pi
- Check `aplay -l` for available devices
- Set default audio device in `/etc/asound.conf` if needed
- For Bluetooth speakers, pair first via `bluetoothctl`

### Listener can't access microphone
- Check `python -c "import sounddevice; print(sounddevice.query_devices())"` for available mics
- Make sure the mic isn't claimed by another process
- Try running with `--debug` to see device selection

### Wake word not detecting
- Run `python listener.py --record-templates` to record reference audio
- Try lower sensitivity: `--sensitivity 5`
- Check if the ONNX model exists: `ls clive-listener/models/hey_clive.onnx`
- If missing, retrain: `npm run train:wakeword`
