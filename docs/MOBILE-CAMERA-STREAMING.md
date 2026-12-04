# Real-time mobile camera streaming

The **Flux caméra drone** card can now switch between the existing simulated optical/IR source and a real phone camera. The phone captures the rear camera with `getUserMedia`; a `RTCPeerConnection` sends the encrypted media directly to the dashboard. FastAPI relays only short WebRTC signaling messages (offer, answer, ICE candidates and lifecycle state). It never receives or stores video frames.

## Two-device test with real video

Camera access on a phone requires a secure context. Opening `http://192.168.x.x:3000` is not sufficient on normal mobile browsers. Use one HTTPS origin that can reach the Next.js application and proxy `/backend` (including WebSocket upgrades) to FastAPI.

1. Install and start the project:

   ```bash
   cp .env.example .env
   .venv/bin/pip install -e '.[test]'
   cd frontend && npm install && cd ..
   make dev
   ```

2. For a quick remote test, expose `http://127.0.0.1:3000` through an HTTPS tunnel that supports WebSockets (Cloudflare Tunnel, ngrok, or equivalent). Set the generated origin before starting/building Next.js:

   ```bash
   export NEXT_PUBLIC_CAMERA_PUBLIC_URL=https://your-tunnel.example
   # Leave NEXT_PUBLIC_CAMERA_SIGNALING_URL empty when /backend is proxied by that origin.
   make dev
   ```

3. Open that same HTTPS URL on the laptop. In the right sidebar, under **Flux caméra drone**, click **Connecter un téléphone**.
4. Scan the QR code with the phone. The link contains a short-lived broadcaster token in the URL fragment; it is not sent in the initial HTTP request.
5. On the phone, tap **Démarrer la diffusion**, allow camera access, then point the rear camera at a moving subject.
6. The sidebar changes to **PHONE • LIVE** and shows measured FPS, video resolution, and peer data-channel round-trip latency. Test **plein écran**, **changer de caméra**, **arrêter**, reconnecting after a short network interruption, and the sidebar disconnect button.

For a LAN-only setup, terminate HTTPS with Caddy/nginx/Traefik using a certificate trusted by the phone. Proxy `/` to Next.js on port 3000 and `/backend/` to FastAPI on port 8000, with WebSocket upgrade headers enabled. Set `NEXT_PUBLIC_CAMERA_PUBLIC_URL` to that LAN HTTPS origin.

## Configuration

| Variable | Purpose |
| --- | --- |
| `P2P3_CAMERA_SESSION_TTL_SECONDS` | QR/session validity, 600 seconds by default |
| `P2P3_CAMERA_ALLOWED_ORIGINS` | Comma-separated WebSocket origins; set explicit HTTPS origins in production |
| `P2P3_WEBRTC_STUN_URLS` | Comma-separated STUN URLs |
| `P2P3_WEBRTC_TURN_URLS` | Comma-separated TURN/TURNS URLs |
| `P2P3_WEBRTC_TURN_USERNAME` | TURN username |
| `P2P3_WEBRTC_TURN_CREDENTIAL` | TURN credential; keep server-side only |
| `NEXT_PUBLIC_CAMERA_PUBLIC_URL` | Public HTTPS frontend origin placed in the QR code |
| `NEXT_PUBLIC_CAMERA_SIGNALING_URL` | Optional public `wss://` API base; otherwise same-origin `/backend` is used |

Use TURN in production: STUN alone fails on some carrier-grade NATs, enterprise firewalls, and symmetric NATs. Prefer `turns:` on port 443 as one option. Restrict `P2P3_CAMERA_ALLOWED_ORIGINS`, rotate TURN credentials, terminate TLS, and rate-limit session creation at the reverse proxy/auth layer.

The included signaling registry is intentionally in-memory and suitable for a single persistent FastAPI process. For multiple API replicas, use sticky routing or replace the registry/relay with a shared signaling service (for example Redis pub/sub) before scaling horizontally.

## Production topology

Serve the Next.js frontend and FastAPI behind HTTPS. The reverse proxy must support WebSocket upgrades for `/backend/api/v1/camera/ws/*`. Build the frontend only after setting its `NEXT_PUBLIC_*` variables. The signaling endpoint uses independent high-entropy viewer and broadcaster tokens, expires sessions automatically on access, permits one connection per role, and closes both peers when the operator disconnects.

Automated checks:

```bash
.venv/bin/python -m pytest tests/test_camera_signaling.py
cd frontend && npm run lint && npm run build
```
