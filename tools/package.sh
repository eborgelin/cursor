#!/usr/bin/env bash
# Build dist/nis2_kommun_demo-<version>.tar.gz from the app directory, ready for AppInspect and upload.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APP=nis2_kommun_demo
VERSION=$(awk -F' = ' '/^version/ {print $2; exit}' "$ROOT/$APP/default/app.conf")
STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT

cp -r "$ROOT/$APP" "$STAGE/$APP"
rm -rf "$STAGE/$APP/local" "$STAGE/$APP/metadata/local.meta"
find "$STAGE/$APP" \( -name '__pycache__' -o -name '*.pyc' -o -name '.DS_Store' \) -prune -exec rm -rf {} +
printf 'demo_run,t0,loaded_at,events\n' > "$STAGE/$APP/lookups/nis2_demo_state.csv"

if grep -rIl $'\r' "$STAGE/$APP" >/dev/null; then
  echo "CRLF line endings found:" >&2
  grep -rIl $'\r' "$STAGE/$APP" >&2
  exit 1
fi

find "$STAGE/$APP" -type d -exec chmod 755 {} +
find "$STAGE/$APP" -type f -exec chmod 644 {} +

mkdir -p "$ROOT/dist"
OUT="$ROOT/dist/$APP-$VERSION.tar.gz"
tar --owner=0 --group=0 --numeric-owner --sort=name -C "$STAGE" -czf "$OUT" "$APP"
echo "$OUT"
