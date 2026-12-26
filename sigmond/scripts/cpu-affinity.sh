#!/bin/bash
# Keep a unit off radiod's cores by reusing sigmond's own "other"-role CPU set.
#
# A sigmond that lists the FRC units in lib/sigmond/cpu.py AFFINITY_UNITS writes
# their smd-cpu-affinity.conf itself; a drop-in this script did not write is
# sigmond's, and stays.  An older sigmond doesn't know them, so we copy the
# drop-in it generated for a known "other" unit: the CPU list then always
# matches this host's radiod placement (never hard-coded).
#   usage: cpu-affinity.sh <unit-name>   e.g. frc-spot-store@.service
set -euo pipefail
UNIT="$1"
SYSTEMD="${FRC_SYSTEMD_DIR:-/etc/systemd/system}"
own="$SYSTEMD/$UNIT.d/smd-cpu-affinity.conf"
if [ -f "$own" ] && ! grep -q 'by frc_contesting sigmond/scripts/cpu-affinity.sh' "$own"; then
  echo "[cpu-affinity] $UNIT: sigmond's own drop-in, left as is"
  exit 0
fi
for ref in hs-uploader.service 'psk-recorder@.service' 'wspr-recorder@.service' ka9q-web.service; do
  src="$SYSTEMD/$ref.d/smd-cpu-affinity.conf"
  if [ -f "$src" ]; then
    install -d "$SYSTEMD/$UNIT.d"
    { echo "# Copied from $src by frc_contesting sigmond/scripts/cpu-affinity.sh"
      echo "# Re-run the FRC install after 'smd admin diag cpu-affinity --apply' changes it."
      grep -v '^# Regenerate' "$src"; } > "$own"
    echo "[cpu-affinity] $UNIT pinned like $ref: $(grep -m1 '^CPUAffinity=[0-9]' "$src")"
    exit 0
  fi
done
echo "[cpu-affinity] no sigmond affinity drop-in found; $UNIT left unpinned" >&2
