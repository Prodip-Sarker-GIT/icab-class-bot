# ICAB Class Bot — GitHub + Cloudflare + Telegram

Class auto-join + recording + Drive upload + Telegram update.
Bot nije record kore na — GitHub Actions server browser chaliye record kore,
Cloudflare Worker bot update pathay.

## Ja ja ache
- `worker/worker.js` — Telegram bot (Cloudflare Worker): /schedule /status
  /recordings /record, button menu, pre-class notice, status notify endpoint
- `.github/workflows/record-class.yml` — Mon/Fri/Sat 18:50 Dhaka auto run,
  manual dispatch-o ache
- `scripts/join_record.py` — Teams join (mic/camera off) + ffmpeg record
- `config/schedule.json` — class schedule

## Setup (Prodip-er kaj, ekbar)
1. Telegram-e @BotFather → /newbot → bot token nao
2. GitHub-e private repository banao, ei folder-er filegulo upload koro
3. Cloudflare account-e Worker deploy koro, KV namespace `STATE` banao
4. Secrets boshao:
   - Worker: BOT_TOKEN, ADMIN_CHAT_ID, GITHUB_TOKEN, GITHUB_REPO, NOTIFY_SECRET
   - GitHub Actions: NOTIFY_URL, NOTIFY_SECRET, CMS_REG, CMS_PASSWORD, RCLONE_CONFIG
5. Telegram webhook set koro: https://api.telegram.org/bot<TOKEN>/setWebhook?url=<worker-url>

Baki configuration ar test Muse kore debe — token/repo access pelei.

## Drive config delivery
Rclone config is stored in Worker KV (key rclone_config) via POST /config
with x-notify-secret; GitHub job fetches it with GET /config. No Drive
token in GitHub secrets or chat.
