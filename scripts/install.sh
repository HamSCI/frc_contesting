#!/bin/bash
# Install both FRC services from this one checkout (sigmond's entry point for
# the frc-contesting component; see deploy.toml).
#
#   sudo scripts/install.sh               install frc-spot-store and frc-dashboard
#   sudo scripts/install.sh --enable      ...and enable + start both
#        scripts/install.sh --build-only  only (re)build the two venvs
#   --yes                                 accepted and ignored (sigmond passes it)
#
# FRC_SUITE_ROOT (default /opt/git/sigmond) is for tests.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
SUITE="${FRC_SUITE_ROOT:-/opt/git/sigmond}"
PASS=(); BUILD_ONLY=0
for arg in "$@"; do
  case "$arg" in
    --build-only) BUILD_ONLY=1; PASS+=("$arg") ;;
    --enable)     PASS+=("$arg") ;;
    --yes)        ;;
    *) echo "unknown option: $arg" >&2; exit 2 ;;
  esac
done

# Writer first: it creates the spots database the dashboard reads.
for client in frc-spot-store frc-dashboard; do
  "$ROOT/sigmond/$client/scripts/install.sh" ${PASS[@]+"${PASS[@]}"}
done
[ "$BUILD_ONLY" = 1 ] && exit 0

ln -sfn "$ROOT/sigmond/bin/frc-contesting" "${FRC_BIN_DIR:-/usr/local/bin}/frc-contesting"

# Before sigmond knew this component, a station linked each service into the
# suite folder by hand.  sigmond would now list them as two more clients that
# own the same units.  Remove a link only when it leads into THIS checkout.
for client in frc-spot-store frc-dashboard; do
  link="$SUITE/$client"
  if [ -L "$link" ] && [ "$(readlink -f "$link")" = "$ROOT/sigmond/$client" ]; then
    rm -f "$link"
    echo "[frc-contesting] removed the old link $link"
  fi
done
echo "[frc-contesting] installed"
