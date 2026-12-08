#!/bin/bash
# Connectivity monitor (macOS): every 30 s writes one line to <config folder>/netlog.tsv,
# so that a "Wi-Fi is on but nothing loads" moment shows which layer failed.
# Columns: time, router IP, ping router, ping 1.1.1.1, DNS via router, DNS via 1.1.1.1,
# HTTPS by name, open TCP connections.
# Start: nohup tools/net/monitor.sh &      Stop: pkill -f tools/net/monitor.sh
# Test the self-healing once: tools/net/monitor.sh --test-heal
#
# Optional parts are configured in <config folder>/net.env (see config.example/net.env):
#   SELF_HEAL=yes        after ~3 min of "router answers, internet does not" turn Wi-Fi off
#                        for a quiet pause and on again (pauses grow: 1, 5, 15, 30 min);
#   HOTSPOT_PREFIX       never self-heal on this network (a phone hotspot);
#   OUTAGE_NOTIFY_CHAT   Telegram chat id for a note after a long outage (via telegram.py);
#   HEARTBEAT_HOST       user@host: every ~2.5 min touch a file there over SSH, so a server
#                        you own can warn you when this computer goes silent
#                        (server side: heartbeat-check.sh, installed by heartbeat-install.sh).
CONF_DIR="${PERSONALOS_CONF_DIR:-$HOME/.config/personalos}"
[ -f "$CONF_DIR/net.env" ] && . "$CONF_DIR/net.env"
SELF_HEAL="${SELF_HEAL:-no}"
HOTSPOT_PREFIX="${HOTSPOT_PREFIX:-172.20.10.}"
HEARTBEAT_SSH_KEY="${HEARTBEAT_SSH_KEY:-$HOME/.ssh/id_ed25519}"
HEARTBEAT_SSH_KEY="${HEARTBEAT_SSH_KEY/#\~/$HOME}"
LOG="$CONF_DIR/netlog.tsv"
mkdir -p -m 700 "$CONF_DIR"
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
WIFI=$(networksetup -listallhardwareports | awk '/Wi-Fi/{getline; print $2}')
CHECK_URL="https://www.apple.com/library/test/success.html"
fails=0; heals=0; down_since=""; next_heal=0; beat=9
ok() { "$@" >/dev/null 2>&1 && echo ok || echo FAIL; }

if [ "$1" = "--test-heal" ]; then   # Wi-Fi off 8 s, on, wait for the web; prints the result
  networksetup -setairportpower "$WIFI" off; echo "off rc=$?"; sleep 8
  networksetup -setairportpower "$WIFI" on; echo "on rc=$?"
  for i in $(seq 1 30); do curl -s -m 3 -o /dev/null "$CHECK_URL" && { echo "web back after ~$((i*2)) s"; exit 0; }; sleep 2; done
  echo "web NOT back in 60 s"; exit 1
fi

while true; do
  gw=$(route -n get default 2>/dev/null | awk '/gateway:/{print $2}')
  p_gw=$(ok ping -c 1 -t 2 "$gw")
  p_wan=$(ok ping -c 1 -t 2 1.1.1.1)
  d_gw=$(ok dig +time=2 +tries=1 +short apple.com @"$gw")
  d_wan=$(ok dig +time=2 +tries=1 +short apple.com @1.1.1.1)
  web=$(ok curl -s -m 4 -o /dev/null "$CHECK_URL")
  conns=$(netstat -an -p tcp 2>/dev/null | grep -c ESTABLISHED)
  printf '%s\t%s\tgw=%s\twan=%s\tdns_gw=%s\tdns_wan=%s\tweb=%s\tconns=%s\n' \
    "$(date '+%Y-%m-%d %H:%M:%S')" "$gw" "$p_gw" "$p_wan" "$d_gw" "$d_wan" "$web" "$conns" >> "$LOG"

  # --- heartbeat (optional) ----------------------------------------------------
  # Runs in the background under a 20 s alarm: a stalled SSH session must never block this loop.
  beat=$((beat + 1))
  if [ "$web" = ok ] && [ "$beat" -ge 5 ] && [ -n "$HEARTBEAT_HOST" ]; then
    ( perl -e 'alarm 20; exec @ARGV' ssh -i "$HEARTBEAT_SSH_KEY" -o IdentitiesOnly=yes \
        -o BatchMode=yes -o ConnectTimeout=5 -o ServerAliveInterval=5 -o ServerAliveCountMax=2 \
        "$HEARTBEAT_HOST" 'touch /var/lib/personalos-heartbeat/last' >/dev/null 2>&1 ) &
    beat=0
  fi

  # --- outage bookkeeping and optional note --------------------------------------
  if [ "$web" = FAIL ] && [ -n "$gw" ]; then
    fails=$((fails + 1)); [ -z "$down_since" ] && down_since=$(date '+%d.%m %H:%M')
  else
    if [ "$web" = ok ] && [ -n "$down_since" ] && [ "$fails" -ge 6 ] && [ -n "$OUTAGE_NOTIFY_CHAT" ]; then
      sig=$(cd "$REPO/tools" && python3 -c 'import _config; print(_config.get("assistant_signature"))')
      ( cd "$REPO" && python3 tools/telegram/telegram.py send "$OUTAGE_NOTIFY_CHAT" \
        "The network was down from $down_since to $(date '+%H:%M'). Wi-Fi restarts: $heals. Working now.

$sig" --yes >/dev/null 2>&1 ) &
    fi
    [ "$web" = ok ] && { fails=0; heals=0; down_since=""; }
  fi

  # --- self-healing (optional) ---------------------------------------------------
  # Some routers block a computer after a burst of connections and keep the block while
  # retries go on; a quiet pause with Wi-Fi off lets the block expire.
  case "$gw" in "$HOTSPOT_PREFIX"*) can_heal=no ;; *) can_heal=yes ;; esac
  if [ "$SELF_HEAL" = yes ] && [ "$fails" -ge 6 ] && [ "$can_heal" = yes ] && [ "$(date +%s)" -ge "$next_heal" ]; then
    heals=$((heals + 1))
    case "$heals" in 1) pause=60 ;; 2) pause=300 ;; 3) pause=900 ;; *) pause=1800 ;; esac
    networksetup -setairportpower "$WIFI" off; rc_off=$?
    sleep "$pause"
    networksetup -setairportpower "$WIFI" on; rc_on=$?
    printf '%s\tHEAL\tattempt=%s\tpause=%ss\toff_rc=%s\ton_rc=%s\n' \
      "$(date '+%Y-%m-%d %H:%M:%S')" "$heals" "$pause" "$rc_off" "$rc_on" >> "$LOG"
    next_heal=$(( $(date +%s) + 180 ))   # give the network 3 min before judging again
    sleep 20
  fi
  sleep 30
done
