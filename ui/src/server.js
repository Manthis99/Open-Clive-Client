/**
 * Pi Client — local UI server for Clive's touchscreen.
 *
 * Production architecture:
 * 1. Chromium kiosk loads this UI locally on the Pi.
 * 2. The Python listener owns the microphone and wake word detection.
 * 3. The browser is display-first and only uses browser mic capture as a fallback.
 *
 * /listener-status WebSocket relay:
 * - The Python listener connects with ?role=listener and sends status events
 *   (audio levels, state changes, wake word detections).
 * - Browser UI clients connect without that param and receive the relayed events.
 * - This gives the UI real-time visibility into what the listener hears.
 */

const express = require('express');
const http = require('http');
const path = require('path');
const { exec } = require('child_process');
const { WebSocketServer } = require('ws');

const PI_UI_PORT = parseInt(process.env.PI_UI_PORT || '3000', 10);
const DEFAULT_HOSTNAME = process.env.CLIVE_HOSTNAME || 'localhost';
const HOST_HTTP_URL = process.env.CLIVE_HOST_HTTP_URL || `http://${DEFAULT_HOSTNAME}:3100`;
const HOST_WS_URL = process.env.CLIVE_HOST_WS_URL || `ws://${DEFAULT_HOSTNAME}:3100`;

const app = express();

app.get('/clive-config.js', (_req, res) => {
  res.type('application/javascript');
  res.set('Cache-Control', 'no-store');
  res.send(
    `window.CLIVE_CONFIG = ${JSON.stringify({
      hostHttpUrl: HOST_HTTP_URL,
      hostWsUrl: HOST_WS_URL,
      uiPort: PI_UI_PORT,
    })};`
  );
});

app.use(express.static(path.join(__dirname, '../public')));

app.post('/api/exit-kiosk', (_req, res) => {
  console.log('[Pi] Killing Chromium kiosk via UI hardware button...');
  exec('pkill chromium', (err) => {
    if (err) console.error('[Pi] Could not kill Chromium (may not be running).', err);
    res.sendStatus(200);
  });
});

// ---- Listener status WebSocket relay ----

const server = http.createServer(app);

const wss = new WebSocketServer({ server, path: '/listener-status' });

let listenerWs = null;
const uiClients = new Set();

wss.on('connection', (ws, req) => {
  const isListener = (req.url || '').includes('role=listener');

  if (isListener) {
    listenerWs = ws;
    console.log('[Pi] Listener status channel connected');

    ws.on('message', (data, isBinary) => {
      // Always relay as text so the browser can JSON.parse() it.
      // The listener sends JSON text frames; Node receives them as Buffer.
      const text = isBinary ? data : data.toString('utf8');
      for (const client of uiClients) {
        if (client.readyState === 1 /* OPEN */) {
          client.send(text);
        }
      }
    });

    ws.on('close', () => {
      listenerWs = null;
      console.log('[Pi] Listener status channel disconnected');
      const msg = JSON.stringify({ type: 'listener_disconnected' });
      for (const client of uiClients) {
        if (client.readyState === 1) client.send(msg);
      }
    });

    ws.on('error', (err) => {
      console.error('[Pi] Listener WS error:', err.message);
    });
  } else {
    uiClients.add(ws);

    ws.on('close', () => {
      uiClients.delete(ws);
    });

    ws.on('error', () => {
      uiClients.delete(ws);
    });

    // If listener is already connected, let the new UI client know immediately
    if (listenerWs) {
      ws.send(JSON.stringify({ type: 'state', state: 'standby' }));
    }
  }
});

server.listen(PI_UI_PORT, () => {
  console.log(`[Pi] UI serving on http://localhost:${PI_UI_PORT}`);
  console.log(`[Pi] Host HTTP: ${HOST_HTTP_URL}`);
  console.log(`[Pi] Host WS: ${HOST_WS_URL}`);
});
