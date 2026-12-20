# Mobile Capture & Private Remote Access

## 1. Easiest Cross-Platform Capture: Private Telegram Bot (iPhone & Android)
Share any Reel, TikTok, YouTube video, link, or note straight to your private Telegram bot — **Telegram buffers messages automatically even when your MacBook is asleep**.

1. In Telegram, message `@BotFather` → `/newbot` → copy the `TELEGRAM_BOT_TOKEN`.
2. Send any message to your new bot, then open `https://api.telegram.org/bot<TOKEN>/getUpdates` once to read your `chat.id`.
3. Add both to `.env`:
   ```env
   TELEGRAM_BOT_TOKEN=123456:ABC...
   TELEGRAM_ALLOWED_CHAT_ID=your_numeric_chat_id
   ```
4. Share from Instagram/TikTok → **Telegram** → your bot (you can include `#tags` and notes in the same message). Kept's background worker polls and ingests them automatically, replying with confirmation (or merging if it's a duplicate).

## 2. Android PWA Share Target
On Android (Chrome), installing Kept as a PWA registers it directly in the native **Share** menu (`/share` route).

## 3. Private Access via Tailscale
1. Install Tailscale on your MacBook and phone (signed into the same tailnet).
2. Set `API_AUTH_TOKEN` in `.env` to a strong random string.
3. Start Kept: `./scripts/start_kept.sh --tailscale`
4. Open `http://<mac-tailscale-ip>:8000` on your phone and **Add to Home Screen** (installable PWA).
5. Paste `API_AUTH_TOKEN` once in **Settings → Private Access Token**.

## 4. Optional: iOS Shortcut + Cloudflare Relay
For native iOS Share Sheet without Telegram, point an Apple Shortcut (`POST` with `url` + `import_method: "share_sheet"`) at either `http://<mac-tailscale-ip>:8000/api/items` or `services/relay/` (`https://<worker>.workers.dev/capture`).
