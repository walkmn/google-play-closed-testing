#!/usr/bin/env bash
# One-time setup of the Telegram sign-up bot. Run it yourself in a terminal:
#   ./telegram/setup.sh
# You'll paste two tokens (input is hidden); nothing is written to the repository except the
# KV namespace id in wrangler.toml. Needs: node, gh (logged in), a free Cloudflare account.
set -euo pipefail
cd "$(dirname "$0")"
REPO="walkmn/google-play-closed-testing"
W="npx --yes wrangler@4"

echo "1/6  Cloudflare login (a browser window opens)…"
$W whoami >/dev/null 2>&1 || $W login

if grep -q REPLACE_WITH_KV_ID wrangler.toml; then
  echo "2/6  Creating the KV namespace…"
  KV_ID=$($W kv namespace create USERS 2>&1 | grep -Eo '[0-9a-f]{32}' | head -1)
  [[ -n "$KV_ID" ]] || { echo "Could not read the KV id — run: $W kv namespace create USERS"; exit 1; }
  sed -i.bak "s/REPLACE_WITH_KV_ID/$KV_ID/" wrangler.toml && rm -f wrangler.toml.bak
else
  echo "2/6  KV namespace already set."
fi

echo "3/6  Secrets"
clean() { printf %s "$1" | tr -d '[:space:]'; }
while :; do
  read -rsp "Telegram bot token from @BotFather: " BOT; echo
  BOT=$(clean "$BOT"); BOT=${BOT#bot}
  if curl -fsS "https://api.telegram.org/bot$BOT/getMe" >/dev/null 2>&1; then echo "   ✓ bot token works"; break; fi
  echo "   ✗ Telegram doesn't accept this token. Copy it again from @BotFather (/mybots → your bot → API Token)."
done
while :; do
  read -rsp "GitHub fine-grained token (Issues: read & write, Contents: read, only this repo): " GHT; echo
  GHT=$(clean "$GHT")
  code=$(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $GHT" "https://api.github.com/repos/$REPO/issues?per_page=1")
  if [[ "$code" == 200 ]]; then echo "   ✓ GitHub token works"; break; fi
  echo "   ✗ GitHub answered $code. Check the token has access to $REPO with Issues: Read and write."
done
WEBHOOK_SECRET=$(openssl rand -hex 24)
NOTIFY_SECRET=$(openssl rand -hex 24)
printf %s "$BOT" | $W secret put BOT_TOKEN >/dev/null
printf %s "$GHT" | $W secret put GITHUB_TOKEN >/dev/null
printf %s "$WEBHOOK_SECRET" | $W secret put WEBHOOK_SECRET >/dev/null
printf %s "$NOTIFY_SECRET" | $W secret put NOTIFY_SECRET >/dev/null

echo "4/6  Deploying the Worker…"
URL=$($W deploy 2>&1 | tee /dev/stderr | grep -Eo 'https://[a-z0-9.-]+\.workers\.dev' | head -1)
[[ -n "$URL" ]] || { echo "Could not read the Worker URL from the deploy output."; exit 1; }

echo "5/6  Connecting Telegram to $URL/telegram…"
curl -fsS "https://api.telegram.org/bot$BOT/setWebhook" \
  --data-urlencode "url=$URL/telegram" --data-urlencode "secret_token=$WEBHOOK_SECRET" \
  --data-urlencode 'allowed_updates=["message","callback_query"]' >/dev/null
curl -fsS "https://api.telegram.org/bot$BOT/setMyCommands" -H "Content-Type: application/json" -d '{"commands":[
 {"command":"join","description":"Join the waitlist: /join Your app name"},
 {"command":"status","description":"Your place, or your circle's days left"},
 {"command":"app","description":"Register your app: /app package.name App Name"},
 {"command":"feedback","description":"Feedback: /feedback package.name: text"},
 {"command":"fixed","description":"Your fix: /fixed package.name: what changed"},
 {"command":"installed","description":"All circle apps are still on my phone"},
 {"command":"leave","description":"Leave the waitlist"}]}' >/dev/null
BOT_NAME=$(curl -fsS "https://api.telegram.org/bot$BOT/getMe" | grep -Eo '"username":"[^"]+"' | cut -d'"' -f4)

echo "6/6  Letting the circle bot on GitHub send Telegram messages…"
gh secret set TG_NOTIFY_URL -R "$REPO" --body "$URL/notify"
gh secret set TG_NOTIFY_SECRET -R "$REPO" --body "$NOTIFY_SECRET"

echo
echo "Done. Bot: https://t.me/$BOT_NAME — send it /start to try."
echo "Tell Claude the bot name ($BOT_NAME) to add the Telegram link to the site."
