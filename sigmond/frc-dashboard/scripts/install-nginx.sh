#!/bin/bash
# Render frc-dashboard's nginx pieces, so the station's nginx serves the
# dashboard at /frc/.
#
#   sudo scripts/install-nginx.sh               render the http piece and the snippet
#   sudo scripts/install-nginx.sh --standalone  ...and a server block on port 8088
#                                               for a station-web with no nginx yet
#
# Both sigmond install paths run this script: install.sh calls it (`smd
# install`), and deploy.toml lists it as a [build] step (`smd update`), so an
# upgrade re-renders the snippet from the new checkout.  Safe to run again: a
# file whose content would not change is left alone.
#
# It writes only its own files: conf.d/frc-http.conf,
# snippets/frc-location.conf (@FRC_ROOT@ becomes the checkout path) and,
# once asked for, conf.d/frc-standalone.conf.  It never edits station-web's
# server block and never reloads nginx; it prints the line to add and the
# commands to run.
#
# Without nginx (no /etc/nginx) it does nothing and exits 0, so a build on a
# station without nginx still succeeds.
#
# Environment: FRC_ROOT (the checkout path put into the snippet),
# FRC_NGINX_DIR (default /etc/nginx) and FRC_WEB_USER (default www-data, the
# user nginx reads the static files as).
set -euo pipefail

CLIENT=frc-dashboard
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
FRC_ROOT="${FRC_ROOT:-$(cd "$REPO/../.." && pwd -P)}"
NGINX="${FRC_NGINX_DIR:-/etc/nginx}"
WEB_USER="${FRC_WEB_USER:-www-data}"
STANDALONE=0
for a in "$@"; do
  case "$a" in
    --standalone) STANDALONE=1 ;;
    *) echo "unknown option: $a" >&2; exit 2 ;;
  esac
done

if [ ! -d "$NGINX" ]; then
  if [ "$STANDALONE" = 1 ]; then
    echo "[$CLIENT] --nginx-standalone: $NGINX not found; install nginx first" >&2
    exit 1
  fi
  echo "[$CLIENT] nginx: $NGINX not found; skipped.  Once nginx is installed, run"
  echo "[$CLIENT]   sudo $REPO/scripts/install-nginx.sh"
  exit 0
fi
if [ ! -w "$NGINX" ]; then
  echo "[$CLIENT] nginx: cannot write $NGINX (run as root); skipped" >&2
  exit 0
fi

changed=0
# put <content-file> <dest>: install it mode 0644 if the content differs.
put() {
  if [ -f "$2" ] && cmp -s "$1" "$2"; then
    return
  fi
  install -m 0644 "$1" "$2"
  echo "[$CLIENT] nginx: wrote $2"
  changed=1
}

install -d -m 0755 "$NGINX/snippets" "$NGINX/conf.d"
put "$REPO/nginx/frc-http.conf" "$NGINX/conf.d/frc-http.conf"
tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT
sed "s#@FRC_ROOT@#$FRC_ROOT#g" "$REPO/nginx/frc-location.conf" > "$tmp"
put "$tmp" "$NGINX/snippets/frc-location.conf"
# Once rendered, the standalone block stays current on every later run.
if [ "$STANDALONE" = 1 ] || [ -f "$NGINX/conf.d/frc-standalone.conf" ]; then
  put "$REPO/nginx/frc-standalone.conf" "$NGINX/conf.d/frc-standalone.conf"
fi

# nginx reads the static files straight from the checkout, as WEB_USER.
as_web() {
  if [ "$(id -un)" = "$WEB_USER" ]; then "$@"; else sudo -n -u "$WEB_USER" "$@"; fi
}
if id "$WEB_USER" >/dev/null 2>&1 && ! as_web test -r "$FRC_ROOT/static/js/spotfeed.js" 2>/dev/null; then
  echo "[$CLIENT] WARNING: $WEB_USER cannot read $FRC_ROOT/static/js/spotfeed.js;" \
       "nginx will answer 403 for /frc/static/.  Give $WEB_USER read access to" \
       "$FRC_ROOT/static and search access to each directory above it." >&2
fi

if ! grep -rqsF "snippets/frc-location.conf" "$NGINX/nginx.conf" "$NGINX/conf.d" \
       "$NGINX/sites-enabled"; then
  echo "[$CLIENT] nginx: add this line to the server block that serves station-web:"
  echo "[$CLIENT]     include snippets/frc-location.conf;"
  changed=1
fi
if [ "$changed" = 1 ]; then
  echo "[$CLIENT] nginx: to apply: sudo nginx -t && sudo systemctl reload nginx"
else
  echo "[$CLIENT] nginx: snippets unchanged"
fi
