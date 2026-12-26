#!/bin/bash
# frc-dashboard installer (standalone-safe; deploy.toml is the source of truth).
#
#   sudo scripts/install.sh               build venv, link binaries/units, render config
#   sudo scripts/install.sh --build-only  just (re)build the venv (sigmond [build] step)
#   sudo scripts/install.sh --enable      ...and enable + start frc-dashboard@default
#   sudo scripts/install.sh --nginx-standalone
#                                         ...and add a server block on port 8088 for
#                                            stations whose station-web has no nginx yet
#   --yes                                 accepted and ignored (sigmond passes it)
#
# The dashboard listens on a unix socket; nginx serves it at /frc/.  When
# /etc/nginx exists, scripts/install-nginx.sh renders the nginx snippets
# (FRC_ROOT overrides the checkout path put into them).  deploy.toml runs that
# script as a [build] step too, so `smd update` re-renders them.  Neither ever
# reloads nginx: run `nginx -t` and reload it yourself.
set -euo pipefail

CLIENT=frc-dashboard
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
SHARED="$(cd "$REPO/.." && pwd -P)/scripts"
PY="${PYTHON:-python3}"
BUILD_ONLY=0; ENABLE=0; STANDALONE=0
FRC_ROOT="${FRC_ROOT:-$(cd "$REPO/../.." && pwd -P)}"
for a in "$@"; do
  case "$a" in
    --build-only) BUILD_ONLY=1 ;;
    --enable)     ENABLE=1 ;;
    --nginx-standalone) STANDALONE=1 ;;
    --yes)        ;;
    *) echo "unknown option: $a" >&2; exit 2 ;;
  esac
done

echo "[$CLIENT] building venv in $REPO/venv"
[ -x "$REPO/venv/bin/python" ] || "$PY" -m venv "$REPO/venv"
"$REPO/venv/bin/pip" install -q --upgrade pip setuptools wheel
"$REPO/venv/bin/pip" install -q -e "$REPO"
# Waterfall tab: radiod spectrum channels via ka9q-python.  Prefer the
# station's shared checkout (what every other sigmond client uses) so the
# wire protocol matches the installed radiod; fall back to PyPI.
if [ -d /opt/git/sigmond/ka9q-python ]; then
  "$REPO/venv/bin/pip" install -q -e /opt/git/sigmond/ka9q-python
else
  "$REPO/venv/bin/pip" install -q ka9q-python
fi
# .gz files beside the large static files, for nginx gzip_static.
"$REPO/scripts/build-static-gz.sh" "$FRC_ROOT/static"
[ "$BUILD_ONLY" = 1 ] && exit 0

[ "$(id -u)" = 0 ] || { echo "install needs root (sudo)" >&2; exit 1; }

"$SHARED/ensure-user.sh"
# Spots database directory, shared with frc-spot-store (both run as frc).
install -d -m 0750 -o frc -g frc /var/lib/frc

ln -sfn "$REPO/venv/bin/$CLIENT"              "/usr/local/bin/$CLIENT"
ln -sfn "$REPO/systemd/$CLIENT@.service"     "/etc/systemd/system/$CLIENT@.service"
ln -sfn "$REPO/systemd/$CLIENT.service"      "/etc/systemd/system/$CLIENT.service"

install -d -m 0755 "/etc/$CLIENT" "/etc/$CLIENT/env"
# CLIENT-CONTRACT s5.1: env/<instance>.env is what makes `default` a
# *configured* instance for smd start/stop/status.  Per-instance overrides
# (e.g. FRC_LOG_LEVEL=DEBUG) go in this file.
if [ ! -f "/etc/$CLIENT/env/default.env" ]; then
  echo "# Per-instance environment for $CLIENT@default (sigmond CLIENT-CONTRACT s4/s5.1)" \
    > "/etc/$CLIENT/env/default.env"
fi
# Named <client>-config.toml: sigmond treats any other /etc/<client>/*.toml
# as a per-instance config and would invent a phantom <client>@<stem> unit.
CONF="/etc/$CLIENT/$CLIENT-config.toml"
if [ -f "/etc/$CLIENT/$CLIENT.toml" ] && [ ! -f "$CONF" ]; then
  mv "/etc/$CLIENT/$CLIENT.toml" "$CONF"          # migrate pre-0.1.0 name
  echo "[$CLIENT] migrated config to $CONF"
fi
if [ ! -f "$CONF" ]; then
  install -m 0644 -o root -g frc "$REPO/config/$CLIENT-config.toml.template" "$CONF"
  echo "[$CLIENT] rendered $CONF"
fi

"$SHARED/cpu-affinity.sh" "$CLIENT@.service"

# nginx: render the snippets; @FRC_ROOT@ becomes the checkout path.  The
# script warns if www-data cannot read the static files.
if [ "$STANDALONE" = 1 ]; then
  FRC_ROOT="$FRC_ROOT" "$REPO/scripts/install-nginx.sh" --standalone
else
  FRC_ROOT="$FRC_ROOT" "$REPO/scripts/install-nginx.sh"
fi

systemctl daemon-reload
if [ "$ENABLE" = 1 ]; then
  systemctl enable "$CLIENT.service" "$CLIENT@default.service"
  systemctl restart "$CLIENT@default.service"
fi
echo "[$CLIENT] installed.  Start: sudo systemctl enable --now $CLIENT@default"
