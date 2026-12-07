#!/usr/bin/env bash
# Copy the app into a local Splunk Enterprise instance, keeping the demo state lookup.
set -euo pipefail
SPLUNK_HOME="${SPLUNK_HOME:-/opt/splunk}"
SRC="$(cd "$(dirname "$0")/.." && pwd)/nis2_kommun_demo"
DEST="$SPLUNK_HOME/etc/apps/nis2_kommun_demo"
STATE="$DEST/lookups/nis2_demo_state.csv"
TMP_STATE=""
if [ -f "$STATE" ]; then
  TMP_STATE="$(mktemp)"
  cp "$STATE" "$TMP_STATE"
fi
rm -rf "$DEST"
cp -r "$SRC" "$DEST"
if [ -n "$TMP_STATE" ]; then
  cp "$TMP_STATE" "$STATE"
  rm -f "$TMP_STATE"
fi
echo "Synced $SRC -> $DEST"
