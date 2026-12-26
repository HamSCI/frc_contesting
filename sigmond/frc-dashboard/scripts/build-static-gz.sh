#!/bin/bash
# Put a .gz beside each large file under static/vendor/ and each *.geojson,
# for nginx gzip_static.  Those change only on upgrade.  App JS and CSS change
# with every git pull, which does not run this script, so nginx gzips them on
# the fly instead; any .gz left beside them (from an earlier version of this
# script) is removed, as nginx would otherwise risk serving stale code.
# Run by frc-dashboard's install.sh; safe to run again (it skips fresh .gz files).
#   scripts/build-static-gz.sh [static-dir]
set -euo pipefail
DIR="${1:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd -P)/static}"
[ -d "$DIR" ] || { echo "no such directory: $DIR" >&2; exit 1; }
n=0
while IFS= read -r -d '' f; do
  if [ ! -e "$f.gz" ] || [ "$f" -nt "$f.gz" ]; then
    gzip -9 -n -c "$f" > "$f.gz.tmp" && mv -f "$f.gz.tmp" "$f.gz"
    n=$((n+1))
  fi
done < <(find "$DIR" -type f -size +1k \
           \( \( -path "$DIR/vendor/*" \
                 \( -name '*.js' -o -name '*.css' -o -name '*.json' -o -name '*.svg' \) \) \
              -o -name '*.geojson' \) -print0)
# Stale copies outside vendor/: nginx no longer serves them, so they only
# mislead.  (*.json.gz does not match *.geojson.gz.)
r=0
while IFS= read -r -d '' g; do
  rm -f "$g"
  r=$((r+1))
done < <(find "$DIR" -type f -not -path "$DIR/vendor/*" \
           \( -name '*.js.gz' -o -name '*.css.gz' -o -name '*.json.gz' -o -name '*.svg.gz' \) -print0)
echo "build-static-gz: $n file(s) compressed, removed $r stale app .gz under $DIR"
