# Mobile Capture & Private Remote Access

## 1. Private Access via Tailscale
1. Install Tailscale on your MacBook and your iPhone (signed into the same tailnet).
2. Set `API_AUTH_TOKEN` in `.env` to a strong random string.
3. Run FastAPI bound to your Tailscale IP (or `0.0.0.0` behind Tailscale):
   ```bash
   uv --directory services/api run uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```
4. Open `http://<mac-tailscale-ip>:8000` (or the built PWA) on your iPhone Safari and **Add to Home Screen** to install the PWA.
5. Paste `API_AUTH_TOKEN` once in **Settings → Private Access Token**.

## 2. iOS Shortcut (Share Sheet Capture)
Create a new Apple Shortcut named **Save to Kept** with **Show in Share Sheet** enabled (accepting URLs and Text):
1. **Receive** `Shortcut Input` from Share Sheet.
2. **Get Contents of URL**:
   - URL: `http://<mac-tailscale-ip>:8000/api/items` (or your Cloudflare Relay `https://<worker>.workers.dev/capture` if your Mac may be asleep)
   - Method: `POST`
   - Headers: `Authorization: Bearer <YOUR_TOKEN>`, `Content-Type: application/json`
   - Request Body (JSON):
     - `url`: `Shortcut Input`
     - `import_method`: `share_sheet`
3. **Show Notification**: `"Saved to Kept"`.
