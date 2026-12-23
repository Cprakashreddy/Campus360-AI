# Campus360 AI – Local Expo & Smartphone QR Demo Guide

## 1. Pre-Demo Checklist
1. Ensure laptop and demonstration smartphone connect to the **same Wi-Fi network or mobile hotspot** (enable private network profile if Windows Defender asks for port `3000` inbound access).
2. Find your laptop's active Wi-Fi LAN IPv4 address (`ipconfig` in PowerShell). Example: `192.168.1.42` (never use `localhost` or `127.0.0.1` inside QR codes meant for smartphones).
3. Update `backend/.env` and root `.env` (if present):
   ```dotenv
   PUBLIC_APP_BASE_URL="http://192.168.1.42:3000"
   CORS_ORIGINS="http://localhost:3000,http://127.0.0.1:3000,http://192.168.1.42:3000"
   ```
   *(If `backend/.env` was edited while servers were running, restart via `.\scripts\stop-demo.ps1` then `.\scripts\start-demo.ps1`.)*

## 2. One-Command Demo Startup
```powershell
Set-Location C:\Users\reddy\Campus360-AI
.\scripts\start-demo.ps1 -SeedExpoDemo
```
What `start-demo.ps1` performs automatically:
- Validates Python `.venv`, Node.js, and ML model artifacts (`backend/ml/artifacts/manifest.json`).
- Detects active LAN IPv4 addresses and warns cleanly if `PUBLIC_APP_BASE_URL` points to `localhost` or a mismatched IP.
- Applies Alembic migrations + idempotent baseline seed + `seed_expo_demo.py` (~100 synthetic historical complaints).
- Starts FastAPI cleanly bound to loopback (`127.0.0.1:8000`) and waits for `/api/v1/health`.
- Starts Next.js bound to `0.0.0.0:3000` so both laptop desktop (`http://localhost:3000`) and phone (`http://<LAN_IP>:3000`) use same-origin cookies cleanly.

## 3. Clean Teardown & Reset
- Stop servers cleanly: `.\scripts\stop-demo.ps1`
- Remove ONLY seeded `expo-demo-*` tickets (preserving your custom test records):
  ```powershell
  Set-Location C:\Users\reddy\Campus360-AI\backend
  .\.venv\Scripts\python.exe -m scripts.seed_expo_demo --reset-demo --confirm
  ```

## 4. Physical Smartphone QR Note
Automated Chromium desktop/mobile (`390x844`) testing validates the full QR URL redirect, authentication, AI category helper, and mobile complaint lifecycle. Physical handheld camera scanning over live college Wi-Fi should be executed on-site right after setting the venue's LAN IPv4 in `PUBLIC_APP_BASE_URL` and re-generating/printing labels.
