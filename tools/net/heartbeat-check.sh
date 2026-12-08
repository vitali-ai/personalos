#!/bin/bash
# Server side of the heartbeat (Linux, cron every 5 min; installed by heartbeat-install.sh).
# The computer running tools/net/monitor.sh touches $DIR/last every ~2.5 min. If the mark is
# older than LIMIT seconds, this script tells you once in Telegram; when the mark is fresh
# again, it says so once.
# Settings come from /etc/personalos-heartbeat/env (mode 600, never printed):
#   TELEGRAM_TOKEN   token of a bot that may write to you
#   ALERT_CHAT_ID    your chat id with that bot
#   NAME             how to call the watched computer in messages (default "The computer")
#   TZ_NAME          time zone for the "last signal" time, e.g. Europe/Berlin (default UTC)
DIR=/var/lib/personalos-heartbeat
LIMIT=900
ENV=/etc/personalos-heartbeat/env
[ -f "$ENV" ] || exit 0
set -a; . "$ENV"; set +a
[ -n "$TELEGRAM_TOKEN" ] && [ -n "$ALERT_CHAT_ID" ] || exit 0
[ -f "$DIR/last" ] || exit 0
NAME="${NAME:-The computer}"
# The token goes to curl on stdin (-K -), not on the command line, so it never shows in `ps`.
say() { printf 'url = "https://api.telegram.org/bot%s/sendMessage"\n' "$TELEGRAM_TOKEN" | \
  curl -s -m 15 -o /dev/null -K - --data-urlencode "chat_id=${ALERT_CHAT_ID}" --data-urlencode "text=$1"; }
last=$(stat -c %Y "$DIR/last")
age=$(( $(date +%s) - last ))
if [ "$age" -gt "$LIMIT" ]; then
  if [ ! -f "$DIR/alerted" ]; then
    say "⚠️ $NAME has been silent for $((age / 60)) min; the assistant is probably offline. Last signal: $(TZ="${TZ_NAME:-UTC}" date -d @"$last" '+%d.%m %H:%M')." && touch "$DIR/alerted"
  fi
elif [ -f "$DIR/alerted" ]; then
  say "✅ $NAME is back online." && rm -f "$DIR/alerted"
fi
