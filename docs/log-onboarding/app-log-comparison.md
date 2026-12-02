# Application log with unknown variations: comparison and process for Graylog, Elastic, Splunk

Companion to [`guide.md`](guide.md) (read its section 3 first: why token search misses glued
terms). This document narrows the scenario to an **application log**:

* many different line shapes (log4j-style, JSON lines, plain text, one-off errors never seen before)
* **multi-line events**: Java stack traces (`Caused by:`, `... N more`, `Suppressed:`), thread dumps
  that have no timestamp at all
* the search term (e.g. an IP) can be anywhere inside any of that, and **must be found with no
  per-format or per-field preparation**
* ~100 GB

> **What was run:** the Elastic process below was executed end to end on Elasticsearch 8.15.3
> (single node) against a generated application log. Splunk and Graylog were **not** run; their
> configuration follows product documentation and is marked "verify". Numbers marked *(measured)*
> come from the Elastic run; everything else is *(estimate)*.

---

## 1. Requirements and what they imply

| Requirement | Implication |
|---|---|
| Unknown / varying line formats, unseen errors | Do **not** parse into fields. Keep the whole event as one raw text field. Parsing is allowed only to *help* (timestamp, extra IP field) and must never drop or reject an event. |
| Multi-line Java dumps | Decide how lines are grouped into events (section 3). The decision affects readability, **not** whether the term is found - unless a limit silently truncates data. |
| Term anywhere, no field knowledge | Search must target the raw text (Splunk `_raw`, Elastic/Graylog `message`), not named fields. |
| Term may be glued into larger strings | A plain token search is not enough (measured below). Need an index-time extraction or a substring-capable search. |
| 100 GB | Index-time work must stay cheap; query-time scans must be bounded by time/index. |

## 2. Test corpus and measured result (Elastic)

`scripts/make_app_log.py` generates 100,000 logical events (167,469 lines, 13.9 MB) in 12
deliberately different shapes with the needle `203.0.113.77` hidden in each:

| Shape | Example (abbreviated) |
|---|---|
| plain info line | `... Connecting to 203.0.113.77:5432 pool=main` |
| exception, first line | `java.net.ConnectException: Connection refused ... to /203.0.113.77:8080` |
| nested `Caused by:` | `Caused by: java.sql.SQLTransientConnectionException: ... host=203.0.113.77` |
| `Suppressed:` frame | `Suppressed: java.net.SocketTimeoutException: ... peer 203.0.113.77` |
| thread dump, **no timestamp** | `- locked <0x...> (a sun.nio.ch.SocketChannelImpl[connected local=/10.0.0.5:5522 remote=/203.0.113.77:443])` |
| JSON line | `{"ts":"...","ctx":{"hdr":{"x-real-ip":"203.0.113.77"},...}` |
| comma list | `x-forwarded-for=10.0.0.5,203.0.113.77,10.0.0.5` |
| glued prefix | `session client_ip203.0.113.77 created` |
| hostname | `dns lookup 203.0.113.77.nip.io failed` |
| URL-encoded | `target=/redirect?to=http%3A%2F%2F203.0.113.77%3A8080%2Fx` |
| unseen one-off error | `ERR-77x! sync failed for node 203.0.113.77 :: <<unexpected EOF>> (code=0xDEAD)` |
| plain line without timestamp | `WARNING something odd happened: peer=203.0.113.77 state=??` |

Ground truth: **298 lines contain the needle** (`rg -c -F 203.0.113.77`).

Loaded as multi-line events with the most common rule ("a line starting with a timestamp starts a
new event"), `message` (text) + `message.wildcard` + extracted `ips`:

| Observation *(measured)* | Result |
|---|---|
| Events produced | **86,865**, not 100,000: JSON lines, thread dumps and timestamp-less lines were glued onto the previous event (13,135 events "lost" their boundary) |
| Token search on `message` | **223 / 298 needle lines (74.8%)**. Missed: comma list, glued prefix, URL-encoded |
| `term` on extracted `ips` | **298 / 298** |
| `*needle*` on `message.wildcard` | **298 / 298** |
| Leading wildcard on `text` (`message:*needle*`) | 298 / 298 (works here; slow on real term dictionaries) |
| Multi-token phrase with punctuation `to /203.0.113.77:8080` | wildcard field **25 / 25**; wildcard on `text` **0 / 25** (wildcards only work inside a single token) |
| Same file ingested **one line = one event** (no multiline) | 167,469 events, token 223, `ips` 298, wildcard 298: identical recall |
| Events with no `@timestamp` | 0 (the pipeline now defaults `@timestamp` to ingest time, then overrides it if a timestamp parses) |

Two conclusions that apply to all three products:

1. **Multi-line grouping quality does not change recall.** Even when 13 k events were mis-grouped,
   every needle line was still inside some returned event. It only changes how much unrelated
   context sits next to a hit, and how many "events" you count.
2. **Recall is decided by tokenization**, not by grouping. Plain token search lost a quarter of
   the hits; index-time IP extraction or a substring index lost none.

---

## 3. The multi-line decision (applies to every product)

| Strategy | Rule | Pros | Cons |
|---|---|---|---|
| **A. Timestamp starts an event** | New event when a line begins with a date | One regex; covers Java traces and thread dumps (they attach to the preceding event) | JSON/plain lines without timestamps glue onto the previous event (measured: 13 % of events); a second timestamp format needs a second alternative in the regex |
| **B. Java continuation rule** | Line is a *continuation* if it starts with whitespace + `at `, `Caused by:`, `Suppressed:`, `... N more`, or a quote (thread dump) | Keeps timestamp-less single lines as their own events | More rules to maintain, easier to mis-classify unseen formats |
| **C. No multiline** | One line = one event | Zero preparation, immune to unseen formats; every line is searchable on its own | Stack traces are split; rebuild context by sorting on file + offset (Elastic `log.file.offset` from Filebeat, Splunk `source`+`_cd`/`_time`, Graylog has no clean equivalent) |

Recommendation for "no preparation": start with **C** to prove recall, then add **A** once you want
readable traces. Because recall does not depend on the choice (section 2), A is safe to try.

**The real multi-line danger is silent truncation**, which *does* lose terms:

| Product | Limit that can cut a big dump | Default | Action |
|---|---|---|---|
| Filebeat/Agent multiline | `multiline.max_lines` | 500 lines; extra lines are discarded | raise (e.g. 100000) |
| Filebeat/Agent | `message_max_bytes` / `multiline.max_bytes` | 10 MiB | raise if thread dumps are larger |
| Splunk | `TRUNCATE` | 10,000 bytes per event; the rest is dropped | set `TRUNCATE = 0` |
| Splunk (linemerge mode) | `MAX_EVENTS` | 256 lines | prefer `LINE_BREAKER` with `SHOULD_LINEMERGE = false` |
| Graylog inputs | max message/frame size (2 MiB on several inputs) | verify per input | keep dumps below it or use strategy C |

**Canary test:** append a unique marker as the *last* line of your largest thread dump in the
sample, load, and search for the marker. If it is missing, something truncated.

---

## 4. Comparison

| Criterion | Graylog | Elastic | Splunk |
|---|---|---|---|
| Up-front schema for unknown formats | none beyond an index set | one index template (`message` text + `wildcard` + `ips`), `dynamic: false` | none; a sourcetype (line breaking, time) |
| Where multi-line is handled | **on the shipper only** (Filebeat/Sidecar); raw TCP splits at every newline | on the shipper (Filebeat/Agent multiline) or Logstash codec | **server-side** in `props.conf` (`LINE_BREAKER`); agent just streams bytes |
| Changing the grouping later | re-ingest | re-ingest (reindex cannot re-group events) | clean index and re-ingest |
| Default search scope without a field | `message` | `message` (and any other mapped field, via KQL free text) | **`_raw`**, all events, no field choice |
| Handles unseen messages without config change | yes | yes | yes |
| Glued-term recall, plain token search | ~75 % (same Lucene analyzer as Elastic, *expected*) | **74.8 %** *(measured)* | likely higher (breaker rules differ), misses letter-glued shapes - *verify* |
| Fix | `allow_leading_wildcard_searches` (slow); OpenSearch `wildcard` field if available | `ips` field (100 %) and/or `wildcard` field (100 %, +70 % disk) | index-time `ip_any` extraction, or `\| regex _raw=` scan |
| Multi-token substring with punctuation | only via phrase queries or a `wildcard` mapping | `wildcard` field: yes; `text`: no | `\| regex` / `search "phrase"` |
| Truncation risk | input size limits | `max_lines` 500, `max_bytes` | `TRUNCATE` 10,000 |
| Ops footprint | 3 components (Graylog, MongoDB, OpenSearch) | Elasticsearch (+ Kibana, Filebeat) | one product |
| Licence | Open: free | Basic includes the fields used here | metered per GB/day |
| Lab ingest of 100 GB, one node *(estimate)* | 5-14 h | 3-7 h | 1-3 h |
| Disk for 100 GB *(estimate)* | 60-100 GB | 60-80 GB; 150-200 GB with `wildcard` | ~50 GB + extracted fields |
| Needle search at 100 GB *(estimate)* | 0.2-3 s token; leading wildcard 10 s+ | `ips`/token 5 ms-2 s; `wildcard` 1-30 s | token 1-10 s; `regex` full scan 15-60 min |

Where each one wins for *this* scenario:

* **Splunk:** least preparation. Raw text is searched by default, multi-line is server-side, no
  mapping. Weakest point is the glued-term gap and a full scan being the guaranteed fallback.
* **Elastic:** best control of recall and speed. Index-time `ips` is cheap and exact (and supports
  CIDR); `wildcard` gives any-substring search at a disk cost. Needs one template and a shipper
  multiline rule.
* **Graylog:** simplest UI for streams/alerts, but the weakest for "find an arbitrary substring in
  100 GB": multi-line only via shipper, no multi-value IP extraction, substring needs a risky
  leading wildcard.

---

## 5. Process: Elastic *(executed)*

1. **Sample** 100 MB that includes traces, thread dumps and JSON lines. Do the profiling in
   `guide.md` section 2. Add a canary line after your longest dump.
2. **Stack:** Elasticsearch 8.x, Kibana, Filebeat (or Elastic Agent). 8-16 vCPU, 32-64 GB RAM,
   NVMe, >= 300 GB (500 GB with `wildcard`).
3. **Create the pipeline and template** (parsing never rejects an event; `@timestamp` defaults to
   ingest time):
   `scripts/elastic_setup.sh 1` (`1` = with `wildcard`, `0` = without).
   Pipeline: default `@timestamp` -> try `HTTPDATE` and `TIMESTAMP_ISO8601` -> `date` (3 formats,
   `ignore_failure`) -> extract **every** IPv4 into `ips` (Painless regex with digit lookarounds).
4. **Ship** with Filebeat, strategy A or C:

```yaml
filebeat.inputs:
  - type: filestream
    id: app
    paths: ["/data/app.log"]
    message_max_bytes: 52428800
    parsers:                      # remove this block for strategy C (one line = one event)
      - multiline:
          type: pattern
          pattern: '^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}'
          negate: true
          match: after
          max_lines: 100000       # default 500; extra lines are DROPPED
          timeout: 5s
setup.template.enabled: false
setup.ilm.enabled: false
output.elasticsearch: {hosts: ["http://localhost:9200"], index: "app-raw", worker: 4, bulk_max_size: 5000}
```

   (Filebeat config is untested here. The loader `scripts/elastic_bulk_load.py --multiline-start`
   reproduces the same grouping rule for testing.)
5. **Load the sample, then validate** with `scripts/elastic_coverage.py app-raw app.log`. It counts
   needle *lines* inside returned events and compares with `rg -c -F`. Do not proceed until every
   row you plan to use says `OK`. Check the canary and that no events lack `@timestamp`.
6. **Load 100 GB** (4-6 shards, replicas 0, `refresh_interval` 30 s; afterwards replicas 1,
   `forcemerge` optional). Searchable during the load.
7. **Search**, in order of cost:
   * `ips : "203.0.113.77"` or `ips : "203.0.113.0/24"` (exact, any position, any shape)
   * `message.wildcard : *203.0.113.77*` (any substring, including multi-token phrases)
   * `message : "203.0.113.77"` only as a convenience (misses ~25 % here)

**What to expect on the app log, measured:** 87 k multi-line events or 167 k single-line events
both gave 298/298 with `ips` or `wildcard`. With the wildcard field the index was 26.5 MB for
13.9 MB raw (1.9x) in strategy A and 31.4 MB (2.3x) in strategy C.

## 6. Process: Splunk *(not executed - verify on the sample)*

1. **Sample and canary** as above. Use *Settings > Add Data > Upload* on the sample; the preview
   shows line breaking and timestamp recognition and writes `props.conf` for you.
2. **Index** `app_raw` with `frozenTimePeriodInSecs` long enough that old events are not frozen,
   and a licence sized for 100 GB (metered per day of indexing).
3. **Sourcetype (`props.conf`), strategy A, server-side**:

```ini
[app:log]
SHOULD_LINEMERGE = false
LINE_BREAKER = ([\r\n]+)(?=\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2})
TIME_PREFIX = ^
MAX_TIMESTAMP_LOOKAHEAD = 40       # leave TIME_FORMAT unset so several date formats auto-detect
TRUNCATE = 0                       # default 10000 bytes silently drops the rest of long dumps
NO_BINARY_CHECK = true
CHARSET = AUTO
TRANSFORMS-ips = extract_all_ips   # optional index-time IP field, see guide.md 5.4
```

   Strategy C: leave `LINE_BREAKER` at its default (`([\r\n]+)`). Lines without a timestamp
   inherit the previous event's time.
4. **Ingest:** `splunk add oneshot` on the indexer, or a Universal Forwarder with `maxKBps = 0`
   (default is 256 KB/s). Split a single huge file to use more than one pipeline.
5. **Validate:** event count (`| stats count`), earliest/latest time, the canary, and the needle:

```spl
index=app_raw "203.0.113.77"                                   fast, token based
index=app_raw ip_any::203.0.113.77                              exact, if extracted at index time
index=app_raw | regex _raw="203\.0\.113\.77"                    guaranteed substring, scans raw
```

   One event can hold several lines, so compare against the line count from `rg -c -F`: count
   matching events, then check in a sample that no matching event contains more than one needle
   line (or extract lines with `rex max_match=0` and count them).
6. **Search without prep:** the default search is `_raw`, so `index=app_raw 203.0.113.77` needs no
   field. Expect the glued-to-letters shapes (`client_ip203.0.113.77`, `%2F203.0.113.77%3A`) to
   be the ones to check - they are the likely misses.

## 7. Process: Graylog *(not executed - verify on the sample)*

1. **Stack:** Graylog 6 + MongoDB + Data Node (OpenSearch 2.x). 8-16 vCPU, 32-64 GB RAM.
2. **Index set** `app-raw`: 4-6 shards, 0 replicas during load, size rotation, **retention = do
   nothing**. A stream routes to it.
3. **Ship with Filebeat or Sidecar** to a **Beats input**, using the multiline block from section 5
   (`max_lines` raised). Do **not** use a Raw/Plaintext TCP input for multi-line events: it splits
   at each newline, i.e. strategy C by force.
4. **Keep everything in `message`.** No extractors that replace it; pipeline rules (optional) only
   for the timestamp, and they must not drop messages.
5. **Validate** on the sample: message count vs the number of events produced by your multiline
   rule, the canary, and the needle in the Search page with "all messages".
6. **Search:**
   * `message:"203.0.113.77"` - token, same ~75 % gap as Elastic's token search.
   * set `allow_leading_wildcard_searches = true` in `server.conf`, restart, then
     `message:*203.0.113.77*` - finds terms glued inside a single token (it did on Elastic's text
     field) but not phrases with spaces, and is slow on a large dictionary. Scope by time and
     stream.
   * Graylog pipeline `regex`/`grok` returns the first match only: no equivalent of `ips[]`.
     If you need exact multi-IP search, extract in the shipper or consider the OpenSearch
     `wildcard` field in a custom template (version-dependent; verify).

---

## 8. Time and performance on this log type

Use the figures in `guide.md` sections 7 and 8; the multi-line case changes them only slightly:

* **Ingest rate is bytes-bound**, not events-bound. Application logs average larger events
  (0.3-1 KB with traces), so a 100 GB file is ~100-330 M events instead of ~500 M. Time per GB
  stays similar; per-event overhead (`_id`, seq numbers, Graylog processing) shrinks.
* **Measured on the 13.9 MB app log:** 86,865 multi-line events in 2.0-2.8 s (30-42 k docs/s) and
  167,469 single-line events in 1.1-3.5 s (48-149 k docs/s) with a Python loader on a 2 GB-heap
  single node. Do not extrapolate those small-run rates to 100 GB; use the 7.8 MB/s measured at
  425 MB in `guide.md` as the safer basis (~3.5 h for 100 GB).
* **Search time at 100 GB** (estimate): token or `ips` lookups stay in milliseconds-seconds
  regardless of multi-line; `wildcard`/regex 1-30 s; any raw scan (Splunk `regex`, Elastic regex
  without a 3-gram literal) is minutes to an hour. Multi-line events slightly raise the cost of
  scans because each event carries more text.

## 9. Pre-flight checklist for this scenario

1. Sample with a thread dump and a canary at the end of the largest dump.
2. Ground truth: `rg -c -F NEEDLE app.log` (lines).
3. Load with the intended multiline/line-break rule; compare **line-level** needle count.
4. Event count plausible vs the multiline rule; earliest/latest time correct.
5. Canary found; limits (`max_lines`, `TRUNCATE`, input size) raised.
6. Only then run the 100 GB.
