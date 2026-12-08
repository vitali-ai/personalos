#!/bin/bash
# Installs the heartbeat check on a Linux server you own: one script and one cron line.
# The server address is HEARTBEAT_HOST (user@host) from <config folder>/net.env; it is never
# stored in this repository. Root access is needed on the server.
# Afterwards create /etc/personalos-heartbeat/env there (see heartbeat-check.sh) with mode 600.
set -euo pipefail
cd "$(dirname "$0")"
CONF_DIR="${PERSONALOS_CONF_DIR:-$HOME/.config/personalos}"
[ -f "$CONF_DIR/net.env" ] && . "$CONF_DIR/net.env"
: "${HEARTBEAT_HOST:?set HEARTBEAT_HOST=user@host in $CONF_DIR/net.env}"
KEY="${HEARTBEAT_SSH_KEY:-$HOME/.ssh/id_ed25519}"
KEY="${KEY/#\~/$HOME}"
S=(ssh -i "$KEY" -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=10 "$HEARTBEAT_HOST")
"${S[@]}" 'mkdir -p /var/lib/personalos-heartbeat /etc/personalos-heartbeat && chmod 700 /etc/personalos-heartbeat && cat > /usr/local/sbin/personalos-heartbeat-check && chmod 700 /usr/local/sbin/personalos-heartbeat-check' < heartbeat-check.sh
"${S[@]}" 'echo "*/5 * * * * root /usr/local/sbin/personalos-heartbeat-check" > /etc/cron.d/personalos-heartbeat && chmod 644 /etc/cron.d/personalos-heartbeat && touch /var/lib/personalos-heartbeat/last && rm -f /var/lib/personalos-heartbeat/alerted'
"${S[@]}" 'bash -n /usr/local/sbin/personalos-heartbeat-check && /usr/local/sbin/personalos-heartbeat-check; echo "check rc=$?"; ls -la /var/lib/personalos-heartbeat; cat /etc/cron.d/personalos-heartbeat; test -f /etc/personalos-heartbeat/env && echo "env: present" || echo "env: MISSING - create /etc/personalos-heartbeat/env"'
