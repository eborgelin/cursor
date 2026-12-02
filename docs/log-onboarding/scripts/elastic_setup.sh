#!/usr/bin/env bash
# Creates the ingest pipeline + index template used in the guide (Elasticsearch 8.x).
# Usage: ES=http://localhost:9200 ./elastic_setup.sh [WILDCARD=1|0]
set -euo pipefail
ES="${ES:-http://localhost:9200}"
WILDCARD="${1:-1}"
H='Content-Type: application/json'

if [ "$WILDCARD" = "1" ]; then
  MSG='"message": {"type": "text", "fields": {"wildcard": {"type": "wildcard"}}}'
else
  MSG='"message": {"type": "text"}'
fi

curl -sf -XPUT "$ES/_ingest/pipeline/custom-raw" -H "$H" -d '{
  "description": "Best-effort timestamp + extract EVERY IPv4 in the raw line into ips[]",
  "processors": [
    {"set": {"field": "@timestamp", "value": "{{{_ingest.timestamp}}}"}},
    {"grok": {"field": "message", "patterns": ["^\\[%{HTTPDATE:_ts}\\]", "^%{TIMESTAMP_ISO8601:_ts}"], "ignore_failure": true}},
    {"date": {"field": "_ts", "formats": ["dd/MMM/yyyy:HH:mm:ss Z", "yyyy-MM-dd HH:mm:ss,SSS", "ISO8601"], "target_field": "@timestamp", "ignore_failure": true}},
    {"script": {"lang": "painless", "ignore_failure": true, "source":
      "def m = /(?<![0-9])(?:25[0-5]|2[0-4][0-9]|1?[0-9]{1,2})(?:\\.(?:25[0-5]|2[0-4][0-9]|1?[0-9]{1,2})){3}(?![0-9])/.matcher(ctx.message); def l = new ArrayList(); while (m.find()) { l.add(m.group()); } if (l.size() > 0) { ctx.ips = l; }"}},
    {"remove": {"field": "_ts", "ignore_missing": true}}
  ]}' ; echo

curl -sf -XPUT "$ES/_index_template/custom-raw" -H "$H" -d '{
  "index_patterns": ["custom-raw*","app-raw*"],
  "template": {
    "settings": {
      "number_of_shards": 1, "number_of_replicas": 0, "refresh_interval": "30s",
      "codec": "best_compression", "index.default_pipeline": "custom-raw"},
    "mappings": {"dynamic": false, "properties": {
      "@timestamp": {"type": "date"},
      '"$MSG"',
      "ips": {"type": "ip"}
    }}}}' ; echo
