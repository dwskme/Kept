# Kept Capture Relay (Cloudflare Worker + KV)

Lightweight, $0/month always-on capture inbox so your iOS Shortcut or phone browser can save Reels/TikToks/links even when your MacBook is asleep.

## Setup

1. Install Wrangler: `npm i -g wrangler` and `wrangler login`.
2. Create KV namespace: `wrangler kv namespace create KEPT_QUEUE` and paste the ID into `wrangler.toml`.
3. Set your secret bearer token: `wrangler secret put RELAY_TOKEN`.
4. Deploy: `wrangler deploy`.
5. Set `CAPTURE_RELAY_URL` and `CAPTURE_RELAY_TOKEN` in your Mac's `.env`.
