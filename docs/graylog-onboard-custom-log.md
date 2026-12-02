# Onboarding an unknown / custom server log into Graylog

This guide walks through getting a log file in a format you have never seen before into Graylog,
making sure every line is stored and indexed, and then finding a term when you do not know which
field it lives in.

Applies to Graylog 5.x / 6.x (OpenSearch or Elasticsearch backend). Menu names are given as
`System > ...` etc. and may differ slightly between minor versions.

## Contents

1. [How Graylog treats data (the 2 minute model)](#1-how-graylog-treats-data)
2. [Step 0 - Look at the log](#2-step-0---look-at-the-log)
3. [Step 1 - Pick a transport](#3-step-1---pick-a-transport)
4. [Step 2 - Create a dedicated index set and stream](#4-step-2---create-a-dedicated-index-set-and-stream)
5. [Step 3 - Create the input (raw first, parse later)](#5-step-3---create-the-input-raw-first-parse-later)
6. [Step 4 - Ship the log](#6-step-4---ship-the-log)
7. [Step 5 - Verify that everything is indexed](#7-step-5---verify-that-everything-is-indexed)
8. [Step 6 - Parse the raw line into fields](#8-step-6---parse-the-raw-line-into-fields)
9. [Step 7 - Search for a term in an unknown field](#9-step-7---search-for-a-term-in-an-unknown-field)
10. [Troubleshooting checklist](#10-troubleshooting-checklist)

---

## 1. How Graylog treats data

- Every log line becomes a **message** made of fields. The unparsed line is kept in the `message`
  field, so nothing is lost even if you never write a parser.
- Graylog **indexes every field it receives** (dynamic mapping). "Index all data" therefore means:
  get all lines in, and make sure none are rejected (see [Step 5](#7-step-5---verify-that-everything-is-indexed)).
- Messages flow: **Input -> (Extractors) -> Stream routing -> Pipelines -> Index set (OpenSearch)**.
- Strategy for unknown formats: **ingest raw first, parse second.** Raw ingestion gives you full
  text search immediately; parsing into fields can be iterated on without re-shipping the data.
- Fields written by Graylog's default index template are mostly `keyword` (exact, case-sensitive).
  Only `message`, `full_message` and `source` are analyzed text. This matters for searching
  ([Step 7](#9-step-7---search-for-a-term-in-an-unknown-field)).

## 2. Step 0 - Look at the log

On the source server, grab a representative sample:

```bash
wc -l /var/log/myapp/server.log
head -n 20 /var/log/myapp/server.log
tail -n 20 /var/log/myapp/server.log
file /var/log/myapp/server.log          # encoding (UTF-8? UTF-16?)
ls -l /var/log/myapp/                   # rotation: server.log, server.log.1, .gz ...
```

Write down:

| Question | Why it matters |
|---|---|
| One event per line, or multi-line (stack traces)? | Needs multiline handling in the shipper |
| Where is the timestamp, which format, which time zone? | Wrong parsing = events appear hours off or at "now" |
| Delimiter style: JSON, `key=value`, CSV, fixed text? | Chooses the parser in Step 6 |
| Encoding | Garbled characters otherwise |
| Rotation scheme | Shipper must follow rotated files |
| Volume (lines/day, GB/day) | Index set sizing and retention |

## 3. Step 1 - Pick a transport

| Situation | Recommended transport | Graylog input |
|---|---|---|
| Log file on a server you control | **Filebeat** (or Graylog Sidecar managing Filebeat) | `Beats` |
| Many servers, central config wanted | **Graylog Sidecar** | `Beats` |
| App already writes to syslog | rsyslog / syslog-ng forwarding | `Syslog UDP/TCP` |
| One-off file import / testing | `nc` or a small script | `Raw/Plaintext TCP` |
| App can emit structured logs | HTTP/GELF | `GELF HTTP/TCP` |

For an unknown format use **Filebeat -> `Beats` input** (reliable, tracks file offsets, handles rotation
and multiline) or, for a quick test, **`Raw/Plaintext TCP`**. Both keep the whole line in `message`.

## 4. Step 2 - Create a dedicated index set and stream

A dedicated index set keeps the unknown log isolated, so its retention, field limits and mapping
conflicts cannot affect other data.

1. `System > Indices > Create index set`
   - Title: `myapp-server-log`
   - Index prefix: `myapp`
   - Analyzer: `standard`
   - Shards / replicas: per your cluster (e.g. 1 / 0 for a single node)
   - Rotation: `Index Time Size Optimizing` (Graylog 5+ default) or time based (e.g. 1 day)
   - Retention: delete or close after N indices, sized from the volume you measured in Step 0
2. `Streams > Create stream`
   - Title: `myapp-server-log`
   - **Index set:** `myapp-server-log`
   - Check **Remove matches from 'Default Stream'** (avoids storing the data twice).
3. Add a stream rule that selects your data once the input exists, e.g.
   `gl2_source_input must match exactly <input id>` or `source must match exactly <hostname>`.
   Start the stream afterwards.

> If you skip this and leave messages in the Default Stream they are still indexed, just into the
> `graylog_*` default index set.

## 5. Step 3 - Create the input (raw first, parse later)

`System > Inputs > Select input > Launch new input`

**Option A - Beats (Filebeat)**

- Type: `Beats`
- Node: global or a specific node
- Bind address `0.0.0.0`, port `5044`
- Title: `myapp-beats`
- Leave "Do not add Beats type as prefix" off unless you want clean field names.

**Option B - Raw/Plaintext TCP (quick test)**

- Type: `Raw/Plaintext TCP`
- Port `5555`, bind `0.0.0.0`
- Title: `myapp-raw`
- Keep the default delimiter (newline). Tick *Store full message* if offered.

Click **Launch**, then `Start input` and open **Show received messages** later to confirm traffic.

Make sure the firewall allows the port from the log source.

## 6. Step 4 - Ship the log

### Filebeat

`/etc/filebeat/filebeat.yml` on the log server:

```yaml
filebeat.inputs:
  - type: filestream
    id: myapp-server-log
    paths:
      - /var/log/myapp/server.log
      - /var/log/myapp/server.log.*      # include rotated files (skip .gz; Filebeat cannot read them)
    encoding: utf-8
    fields_under_root: true
    fields:
      log_type: myapp_server
    # Only if events span several lines (e.g. stack traces start with whitespace):
    # parsers:
    #   - multiline:
    #       type: pattern
    #       pattern: '^\s'
    #       negate: false
    #       match: after

# Graylog's Beats input speaks the Logstash (lumberjack) protocol:
output.logstash:
  hosts: ["graylog.example.com:5044"]
```

```bash
sudo filebeat test config
sudo filebeat test output
sudo systemctl enable --now filebeat
```

To backfill the whole existing file, make sure Filebeat has not already recorded an offset for
it (fresh install, or remove `/var/lib/filebeat/registry`) - by default it reads files from the start
the first time it sees them.

### Quick test or one-off import with netcat (Raw TCP input)

```bash
cat /var/log/myapp/server.log | nc graylog.example.com 5555
```

Note: Raw inputs set the message timestamp to the **time of receipt**, not the time in the line.
Fix this in Step 6 by parsing the timestamp.

## 7. Step 5 - Verify that everything is indexed

1. **Input is receiving:** `System > Inputs`, look at the throughput / network IO of your input.
2. **Message counts match:**
   - Source: `wc -l /var/log/myapp/server.log`
   - Graylog: search the stream, set time range to **Search in all messages** (or `Absolute`),
     and compare the hit count. Use `Streams > myapp-server-log` for the scope.
   - If the line count differs, check multiline handling (fewer events than lines is expected) and
     whether Filebeat is still shipping (`journalctl -u filebeat`).
3. **Nothing was rejected by the indexer:** `System > Overview > Indexer failures` must be empty.
   Common causes:
   - *Mapping conflict*: the same field arrives as a number in one message and text in another
     (`mapper_parsing_exception`). Fix by renaming or typing fields in a pipeline (e.g. `to_string()`),
     or by setting a custom field mapping on the index set and rotating.
   - *Field limit exceeded*: more than 1000 distinct field names in one index
     (`Limit of total fields [1000] has been exceeded`). Happens when you parse `key=value` data whose keys
     are dynamic. Avoid creating a field per unique key.
   - *Immense term*: a single `keyword` value over 32 766 bytes. Truncate long values in a pipeline.
4. **Timestamps are sane:** if all messages sit at "now", the timestamp was not parsed (Step 6).
   If they are shifted by hours, the time zone is wrong.
5. **Disk / retention:** `System > Indices` shows the index set filling and rotating.

## 8. Step 6 - Parse the raw line into fields

Look at a message in the UI: the full line is in `message`. Decide how to split it.

You can use **Extractors** (`System > Inputs > Manage extractors`, a point-and-click wizard that can
load a sample message) or **Pipelines** (`System > Pipelines`, more powerful and the recommended
approach). Attach the pipeline to your stream.

Example raw line:

```text
2026-12-02 09:41:07,318 ERROR [worker-3] order-service user=alice order=88231 msg="payment declined"
```

Pipeline rule that parses it with Grok, fixes the timestamp and extracts `key=value` pairs:

```text
rule "parse myapp server log"
when
  has_field("message") && !has_field("app_parsed")
then
  // 1. split the standard prefix
  let m = grok(
    pattern: "%{TIMESTAMP_ISO8601:log_time} %{LOGLEVEL:level} \\[%{DATA:thread}\\] %{NOTSPACE:component} %{GREEDYDATA:kv_part}",
    value: to_string($message.message),
    only_named_captures: true
  );
  set_fields(m);

  // 2. real event time instead of time of receipt (adjust format and time zone!)
  let t = parse_date(
    value: to_string(m.log_time),
    pattern: "yyyy-MM-dd HH:mm:ss,SSS",
    timezone: "Europe/Stockholm"
  );
  set_field("timestamp", t);

  // 3. split remaining key=value pairs into fields (keep keys few and stable!)
  let kv = key_value(
    value: to_string(m.kv_part),
    trim_value_chars: "\"",
    allow_dup_keys: false
  );
  set_fields(kv, "app_");

  set_field("app_parsed", true);
  remove_field("kv_part");
end
```

Tips:

- Keep `message` intact - never remove it. Raw text search keeps working even if the parser breaks.
- Use the **Simulator** in the pipeline editor with a real sample line before enabling the rule.
- Lines that do not match the grok pattern simply stay raw (the rule does nothing), so unknown
  variants are not lost. Search `NOT _exists_:app_parsed` to find them and refine the rules.
- For JSON logs use `parse_json(to_string($message.message))` and `set_fields(to_map(json))`.
- Pipeline changes apply to **new** messages only. To re-parse history, re-ship the data
  (or, on editions that support it, replay from an archive).

## 9. Step 7 - Search for a term in an unknown field

Goal: find the term `payment-7731` but you do not know which field holds it.

### 9.1 Start with the raw `message`

A bare term searches the `message` field only (Graylog's default field), which contains the whole
original line:

```text
payment-7731
"payment declined"
```

Use the time range picker (top right) - widen it to *Search in all messages* if you are unsure when
the event happened. Restrict scope with the stream selector or `streams:<id>`.

### 9.2 Find out which field matched

Once you have hits:

1. Expand a result: the field/value list shows which field contains the term.
2. In the sidebar `Fields` list, click **All** (not just *Default*) to see every field seen in the result set.
3. Click a field and choose **Show top values** / **Quick values** to see its distribution, or
   **Add to table** to display it as a column.

### 9.3 Search a specific field once you know it

```text
order:88231                      # exact match on a keyword field
level:ERROR AND component:order-service
app_user:alice
```

Because most dynamic fields are `keyword`, matching is **exact and case-sensitive**. For partial matches use
wildcards:

```text
app_msg:*declined*
app_msg:decl*
```

> A *leading* wildcard (`*declined`) is rejected unless `allow_leading_wildcard_searches = true` is set in
> `graylog.conf` (and the server restarted). It is slow on big indices, so prefer trailing wildcards or
> searching `message`.

### 9.4 Narrowing and exploring unknown data

```text
_exists_:app_order                        # messages that have the field at all
NOT _exists_:app_parsed                   # lines your parser did not understand
message:"payment" AND NOT level:INFO
source:web-01 AND level:(ERROR OR WARN)
timestamp:["2026-12-02 00:00:00.000" TO "2026-12-02 12:00:00.000"]
```

Use the **Aggregation widget** (group by `source`, `level`, ... count) to see which fields and values
dominate, and the field *Statistics* view to spot unexpected values.

### 9.5 Searching every field at once (when `message` is not enough)

Graylog's search bar does not offer a "search all fields" operator, so do one of these:

**a) Make sure `message` has the data you need.** If a parsed field is not present in the raw line
(for example it was added by a pipeline), use a pipeline rule to also append it to a searchable
field (for example `set_field("search_blob", concat(to_string($message.message), " ", to_string($message.app_user)))`).

**b) Query OpenSearch/Elasticsearch directly** with `query_string` over all fields and highlighting, which also tells you *which* field matched:

```bash
curl -s -u admin:admin -H 'Content-Type: application/json' \
  'https://opensearch.example.com:9200/myapp_*/_search?size=5' -d '
{
  "query": {
    "query_string": {
      "query": "payment-7731",
      "fields": ["*"],
      "lenient": true
    }
  },
  "highlight": {
    "require_field_match": false,
    "fields": { "*": {} }
  }
}'
```

The `highlight` section in each hit lists the field(s) where the term matched. Use that
field name in the Graylog search bar from then on (`that_field:payment-7731`).

For a list of every field in the index (to browse the unknown schema):

```bash
curl -s -u admin:admin 'https://opensearch.example.com:9200/myapp_*/_mapping?pretty'
```

(You must have access to the search backend, and with Graylog Data Node / managed setups the host, port and
credentials differ.)

**c) Use the REST API** to run the same Graylog queries from scripts (API browser at
`https://graylog.example.com/api/api-browser`, use a token with `curl -u <token>:token`).

### 9.6 Save and reuse

Once you have the field and query: **Save** the search, add it to a dashboard, or create an
**Event Definition** (alert) on it (`Alerts > Event Definitions`).

## 10. Troubleshooting checklist

| Symptom | Check |
|---|---|
| Input shows no traffic | Firewall, port, input started, `filebeat test output`, TLS mismatch |
| Messages arrive but not in my stream | Stream rule does not match; stream not started; message still in Default Stream |
| Line count in Graylog is lower than in the file | Indexer failures (Step 5), multiline merge, Filebeat registry offset, file rotated without being followed |
| All timestamps are "now" | Raw input uses receive time; parse the timestamp and `set_field("timestamp", ...)` |
| Timestamps are off by N hours | Wrong `timezone` in `parse_date` |
| Search for a term returns nothing but the text is visible | Field is `keyword` (exact, case-sensitive) - use wildcards or search `message`; check the time range and stream scope |
| `Limit of total fields [1000] exceeded` | Stop creating one field per dynamic key; keep key/value data in one field or raise `index.mapping.total_fields.limit` in index set settings |
| Mapping conflict / `mapper_parsing_exception` | Same field with different types; normalise in a pipeline, then rotate the index set |
| Garbled characters | Set `encoding` in Filebeat (e.g. `utf-16le`) |

### Recommended workflow in one sentence

Raw ingest into a dedicated index set -> verify counts and no indexer failures -> search `message`
to learn the data -> write a pipeline to parse timestamp and fields -> find unknown fields with
the *All fields* list or an OpenSearch highlight query -> save as search / dashboard / alert.
