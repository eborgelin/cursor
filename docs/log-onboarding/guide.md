# Onboarding an unknown / custom server log into Graylog, Elastic and Splunk

Goal: take a 100 GB log file in an **unknown format**, index **everything**, and be able to find a
term (example: an IP address) **wherever it sits** - in a known field, an unknown field, or glued
into the middle of a message string.

> **How much of this was actually run?**
> - **Elastic:** run end to end on a local single node (Elasticsearch 8.15.3, 8 vCPU, 2 GB heap).
>   The recall results and the timing/size numbers marked *(measured)* come from there.
> - **Splunk and Graylog:** *not* run (no licensed Splunk / no Graylog+MongoDB stack was available).
>   Their configs follow the product documentation and should be validated on a sample first -
>   the test-corpus procedure in section 2 exists for exactly that.
> - **100 GB numbers** are extrapolations: *(measured)* = scaled from my run, *(estimate)* =
>   rule-of-thumb from vendor sizing guidance. Treat them as order of magnitude and re-measure
>   on 1% of your data (section 8).

---

## 1. TL;DR

| | Graylog | Elastic | Splunk |
|---|---|---|---|
| Strategy for unknown format | Keep whole line in `message`, parse nothing | Keep whole line in `message`, parse nothing | Keep whole line in `_raw`, parse nothing |
| What finds "the IP anywhere" | Analyzed `message` + leading wildcard (slow) | `message` (text) **+** index-time `ips[]` (type `ip`) **+** optional `message.wildcard` | `_raw` terms + `\| regex`/`rex`, or index-time extracted `ip_any` |
| Recall of plain token search on the glued-IP test corpus | ~67% *(Lucene standard analyzer, same as Elastic - measured on Elastic)* | **67%** *(measured: 261/391)* | Expected ~80% (misses IPs glued to letters) - **verify** |
| Recall with the recommended extra step | ~100% with `*term*` | **100%** *(measured: 391/391)* via `ips[]` or `wildcard` | 100% via index-time `ip_any` or `\| regex _raw` |
| 100 GB ingest, one decent node *(estimate)* | 5-14 h | 3-7 h (1-2 h on 3 nodes) | 1-3 h |
| Disk for 100 GB *(estimate)* | 60-100 GB | 60-80 GB (no `wildcard`) / 150-200 GB (with `wildcard`) | ~50 GB (+ extracted fields) |
| Needle-in-haystack search, 100 GB *(estimate)* | 0.2-3 s | 5-500 ms (token / `ips`), 1-30 s (`wildcard`) | 1-10 s (token), 15-60 min (full `regex` scan) |

The one idea that matters: **a term that is not a separate token in the index cannot be found by an
ordinary token search.** `src=1.2.3.4:443` and `ip1.2.3.4x` are different cases for every engine
below. Section 3 shows what actually happens.

---

## 2. Before you touch any tool: profile the file and build a test corpus

Do this once; it applies to all three products.

```bash
F=/data/server.log
ls -lh $F; file $F                       # size, encoding, CRLF?
wc -l $F                                 # event count -> avg line size = bytes / lines
head -n 20 $F; tail -n 5 $F              # visual format check
awk '{ if (length($0)>m) m=length($0) } END {print "longest line:", m}' $F
rg -c '^\s' $F                           # lines starting with whitespace => multi-line events (stack traces)?
rg -o '\b\d{1,3}(\.\d{1,3}){3}\b' $F | sort | uniq -c | sort -rn | head   # IP population
```

Decide four things and write them down:

1. **Event boundary** - one line = one event? Or are there multi-line events? (Do not guess; look.)
2. **Timestamp** - is there one, where, which format, which timezone? If not, accept ingest time.
3. **Average line size** - sets event count: 100 GB / 200 B = ~500 M events; 100 GB / 1 KB = ~100 M.
4. **Ground truth** - the exact count of lines containing your needle. `rg` does 100 GB in about
   1-2 minutes on NVMe *(estimate; I measured 0.24 s for 425 MB cached = ~1.8 GB/s)*:

```bash
rg -c -F '203.0.113.77' $F
```

Every search you build later must return **that** number. If it returns fewer, you found a
recall gap, not "a different result".

### Synthetic test corpus (use this to validate each platform before the real 100 GB)

`scripts/make_test_log.py` generates a log in an invented format with the needle embedded in 15
different shapes (key=value, `ip:port`, brackets, URL, embedded JSON, `::ffff:` mapped, comma lists,
glued to letters, underscore/dash neighbours, CSV cell, base64-like blob) plus decoys
(`103.0.113.77`, `203.0.113.7.7`):

```bash
python3 scripts/make_test_log.py /tmp/test.log --lines 200000 --needle 203.0.113.77 --needle-rate 0.002
rg -c -F 203.0.113.77 /tmp/test.log     # -> 391 for the default seed
```

---

## 3. Why "just search for the IP" misses things (measured on Elastic/Lucene)

Elastic and Graylog (OpenSearch) index text fields with the **standard analyzer** (Unicode UAX#29
word-break rules). Search `message:"203.0.113.77"` on the 391-hit test corpus:

| Embedding in the line | Found by token search? | Why |
|---|---|---|
| `from 203.0.113.77 session` | yes | whitespace boundaries |
| `src=203.0.113.77 dst=...`, `[203.0.113.77]`, `http://203.0.113.77/x`, `...:203.0.113.77:443`, `::ffff:203.0.113.77`, JSON-embedded, CSV cell, `host-203.0.113.77-prod` | yes | `=`, `[`, `/`, `:`, `"`, `,`(between letters), `-` are break characters |
| `peers=203.0.113.7,203.0.113.77,203.0.113.7` | **no** (23 of 26) | a comma between digits does *not* break a token, so the whole list is one token |
| `tag=ip203.0.113.77` | **no** | token is `ip203.0.113.77` |
| `addr=203.0.113.77x` | **no** | token is `203.0.113.77x` |
| `host_203.0.113.77_prod` | **no** | `_` joins tokens |
| `payload=QUJD203.0.113.77REVG` | **no** | one opaque token |

Result: **261 of 391 found (66.8%)**. A search that "works" in testing and silently drops a third
of the hits is the main risk in this exercise. Splunk uses different breaker rules (section 5) and
has different gaps, but the same class of problem.

Three ways to close the gap, in order of cost:

1. **Extract the IPs at index time** into a typed multi-value field. Cheap (11 MB of index for 5 M
   events, *measured*), 100% recall for IPs, enables CIDR search. Does not help for non-IP terms.
2. **Substring-capable index structure** (Elastic `wildcard` field). Any substring, any term;
   expensive on disk (section 4.4).
3. **Leading-wildcard / regex scan at query time.** No index cost, slow on 100 GB.

---

## 4. Elastic (Elasticsearch 8.x + Kibana)

All commands below are in `scripts/` and were run on Elasticsearch 8.15.3.

### 4.1 Stack
Single node for a lab: 8-16 vCPU, 32-64 GB RAM (half to heap, max ~30 GB), NVMe SSD with
>= 300 GB free (>= 500 GB if you add `wildcard`). Kibana for the UI. For production-like 100 GB, use
3 data nodes.

### 4.2 Index design for "unknown structure"

* Do **not** let dynamic mapping explode on an unknown format (`index.mapping.total_fields.limit`
  is 1000 and a wrong guess is permanent). Use `"dynamic": false`: every field you did not map stays
  in `_source` (visible, exportable) but is not indexed.
* Keep the **entire raw line in `message`**. Everything you need to search is in there,
  whatever the structure. If the line is JSON, still keep the raw line in `message`
  (parse into extra fields only if you need them).
* Sub-fields on `message` give you different search behaviours:

| Field | Type | Gives you |
|---|---|---|
| `message` | `text` (standard analyzer) | tokenized full-text, phrase, fuzzy |
| `message.wildcard` | `wildcard` | fast arbitrary substring/regex (`*203.0.113.77*`) |
| `ips` | `ip` (array) | exact + CIDR search on every IPv4 in the line, regardless of surrounding characters |

`scripts/elastic_setup.sh [1|0]` creates both the ingest pipeline and index template (`1` = with
`wildcard`, `0` = without). The pipeline does three things: best-effort `@timestamp` (grok + date),
extract **all** IPv4 addresses into `ips` with a Painless regex (`(?<![0-9])...(?![0-9])` lookarounds
make it work when glued to letters), drop the helper fields. It uses the default
`script.painless.regex.enabled: limited`; if your cluster disables regex, enable it or do the
extraction in Logstash/Filebeat instead.

For IPv6 or other patterns (MACs, emails, hostnames) add one more regex to the same script or
a second `ip`/`keyword` array field.

### 4.3 Ingest

Options, from simplest to most robust:

1. **Bulk loader script** (`scripts/elastic_bulk_load.py`): fine for tests and one-off loads.
2. **Filebeat** `filestream` input (untested here - verify against your Beats version):

```yaml
filebeat.inputs:
  - type: filestream
    id: custom-raw
    paths: ["/data/server.log"]
    # parsers:
    #   - multiline: {type: pattern, pattern: '^\[', negate: true, match: after}   # only if events span lines
setup.template.enabled: false      # we manage our own template
setup.ilm.enabled: false
output.elasticsearch:
  hosts: ["http://localhost:9200"]
  index: "custom-raw"              # pipeline comes from the template's default_pipeline
  worker: 4
  bulk_max_size: 5000
queue.mem: {events: 32768, flush.min_events: 5000, flush.timeout: 1s}
```

   Filebeat reads one file with one harvester, so one 100 GB file can become the bottleneck.
   `split -C 2G server.log part_` and glob the parts to parallelize.
3. **Logstash** with `file`/`stdin` input and `pipeline.workers` >= cores, for heavier parsing.

Not viable at this size: Kibana "Upload a file" (limit is ~100 MB).

Bulk-load tuning for 100 GB:

* 4-6 primary shards (aim for 10-50 GB per shard; `wildcard` makes shards much larger than the raw text).
* `number_of_replicas: 0` and `refresh_interval: 30s` (or `-1`) during load; afterwards set replicas
  to 1 and `refresh_interval` back to `1s`.
* Bulk requests of 5-15 MB, 4-8 concurrent writers.
* After load, `POST custom-raw/_forcemerge?max_num_segments=1` for faster searches (read-only data only).

### 4.4 What it costs on disk *(measured, 5 M events, 425 MB raw, avg 85 B/line)*

| Component | Size |
|---|---|
| `message.wildcard` | 580 MB (**70% of the index**, 1.4x the raw text) |
| `message` (text) | 71 MB |
| `_source` | 74 MB |
| `_id` + `_seq_no` + `@timestamp` + `ips` | 106 MB |
| **Total with wildcard** | **832 MB (1.96x raw)** |
| **Total without wildcard** | **~250 MB (0.6x raw)** |

Short lines exaggerate per-document overhead; with ~200-1000 B lines expect ~0.6-0.8x raw without
`wildcard` and roughly 1.5-2x with it. Rule of thumb for 100 GB: **plan 150-200 GB per copy with
`wildcard`, 60-80 GB without.** Decide consciously: if "find any IP anywhere" is the requirement,
`message` + `ips` gets 100% IP recall at a fraction of the cost; add `wildcard` only if you need
substring search on arbitrary non-IP terms.

### 4.5 Searching

Kibana Discover (KQL) / Lens, or Dev Tools:

```
# KQL in Discover (data view custom-raw*)
ips : "203.0.113.77"                    # exact, any position in any line
ips : "203.0.113.0/24"                  # CIDR
message.wildcard : *203.0.113.77*       # any substring (if you mapped wildcard)
message : "203.0.113.77"                # token search - the 67% one, do not rely on it alone
```

```json
GET custom-raw/_search
{ "query": { "bool": { "should": [
    { "term":     { "ips": "203.0.113.77" } },
    { "wildcard": { "message.wildcard": "*203.0.113.77*" } } ] } },
  "_source": ["@timestamp", "message"] }
```

`scripts/elastic_compare.py custom-raw 203.0.113.77` runs the variants side by side.
Measured result on the 200 k-line / 391-needle corpus:

| Query | Hits (truth = 391) |
|---|---|
| `match_phrase` on `message` | **261** |
| `term` on `ips` | 391 |
| `wildcard` `*needle*` on `message.wildcard` | 391 |
| `regexp` on `message.wildcard` | 391 |
| `query_string message:*needle*` (leading wildcard on text) | 391 |

Do not use leading wildcards on a `text` field in production on 100 GB: it passes on this synthetic
corpus only because the term dictionary is tiny; on real logs (IDs, hashes, paths) the dictionary
has 10^7-10^8 terms, the query becomes very slow, and clusters often forbid it
(`search.allow_expensive_queries: false`).

---

## 5. Splunk (Enterprise or Cloud)

*Not executed in this exercise - validate with the test corpus.*

### 5.1 Setup
* Install Splunk Enterprise on the lab box (8-16 vCPU, 16-32 GB RAM, NVMe, >= 150 GB free).
* **Licensing:** ingest is metered per day of *indexing*, not event time. 100 GB loaded in one day
  is a 100 GB/day license event. Trial/Free/Developer licenses are far below that (check current
  limits); spread the load over days or use a license sized for it.
* **Retention trap:** events older than `frozenTimePeriodInSecs` (default ~6 years) are frozen
  (deleted) almost immediately. Historical logs need a longer value.

### 5.2 Index and sourcetype for an unknown format

`indexes.conf`
```ini
[custom_raw]
homePath   = $SPLUNK_DB/custom_raw/db
coldPath   = $SPLUNK_DB/custom_raw/colddb
thawedPath = $SPLUNK_DB/custom_raw/thaweddb
maxTotalDataSizeMB = 400000
frozenTimePeriodInSecs = 315360000      ; 10 years, so old events are not aged out
```

`props.conf` (adapt the timestamp lines to what you found in section 2; use *Settings > Add Data >
Upload* with a 100 MB sample to preview and tune interactively):
```ini
[custom:serverlog]
SHOULD_LINEMERGE = false                 # one line = one event
LINE_BREAKER = ([\r\n]+)
TIME_PREFIX = ^\[
TIME_FORMAT = %d/%b/%Y:%H:%M:%S %z
MAX_TIMESTAMP_LOOKAHEAD = 32
TRUNCATE = 0                             # never cut long lines (default 10000 bytes)
NO_BINARY_CHECK = true
CHARSET = AUTO
# no timestamp at all?  DATETIME_CONFIG = CURRENT
# Optional index-time extraction of every IPv4 (section 5.4):
TRANSFORMS-ips = extract_all_ips
```

### 5.3 Ingest

* **Fastest/simplest for one file:** on the indexer
  `splunk add oneshot /data/server.log -index custom_raw -sourcetype custom:serverlog`
* **Forwarder:** a Universal Forwarder is throttled to **256 KB/s by default** (`[thruput]
  maxKBps = 256` in `limits.conf`) - at that rate 100 GB takes ~4.5 days. Set `maxKBps = 0`.
* One file is parsed by one pipeline. To use more cores split the file into parts and ingest them
  concurrently, and/or set `parallelIngestionPipelines = 2` in `server.conf`.

### 5.4 Searching, and why Splunk also has gaps

Splunk's lexicon stores *segments*. Major breakers (space, `[ ] ( ) { } | ; , " ' & ? +` ...) cut
segments; minor breakers (`/ : = @ . - $ # % \ _`) cut sub-segments. A search for `203.0.113.77` is
evaluated as a phrase of sub-segments (`203`,`0`,`113`,`77`) and verified against `_raw`. Expected
behaviour on the test corpus (**please verify**):

| Shape | Expected |
|---|---|
| space / `=` / `:` / `[ ]` / `/` / `,` / `-` / `_` separated | found |
| `ip203.0.113.77`, `203.0.113.77x`, `QUJD203.0.113.77REVG` | **not found** - first/last sub-segment is glued to letters |

Search options:

```spl
index=custom_raw "203.0.113.77"                                  fast, token-based, may miss glued
index=custom_raw "*203.0.113.77*"                                 leading wildcard; slower, still not a guarantee across minor breakers
index=custom_raw earliest=0 | regex _raw="203\.0\.113\.77"        guaranteed substring, scans raw data
index=custom_raw | rex max_match=0 "(?<ip>(?<!\d)(?:\d{1,3}\.){3}\d{1,3}(?!\d))"
                 | mvexpand ip | where cidrmatch("203.0.113.0/24", ip)       CIDR over every IP in the line
```

**Guaranteed + fast: index-time extraction** (same idea as Elastic's `ips[]`):

`transforms.conf`
```ini
[extract_all_ips]
REGEX = (?<![0-9])((?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){3})(?![0-9])
FORMAT = ip_any::$1
WRITE_META = true
MV_ADD = true
REPEAT_MATCH = true       # multiple IPs per event; confirm in transforms.conf.spec for your version
LOOKAHEAD = 65535         # default 4096 bytes would ignore IPs late in long lines
```
`fields.conf` (search head): `[ip_any]` / `INDEXED = true`

```spl
index=custom_raw ip_any::203.0.113.77
| tstats count where index=custom_raw ip_any=203.0.113.77 by _time span=1h
```
Extracted indexed fields cost disk (one lexicon entry + posting per distinct IP per event) but do
not require touching raw data, so `tstats` over 100 GB returns in seconds.

---

## 6. Graylog (6.x with Data Node/OpenSearch + MongoDB)

*Not executed in this exercise - validate with the test corpus.*

### 6.1 Stack
Graylog server + MongoDB + Graylog Data Node (or external OpenSearch 2.x). Lab: 8-16 vCPU, 32-64
GB RAM (Graylog JVM ~8 GB, OpenSearch heap ~16 GB), NVMe >= 300 GB.

### 6.2 Inputs, index set, parsing

1. **System > Inputs:** Beats input (port 5044) with Filebeat reading the file (tracks offsets,
   back-pressure aware) - or a *Raw/Plaintext TCP* input (`nc graylog 5555 < server.log`, simplest
   for a one-off). The whole line becomes `message`; keep it that way - **do not use Extractors
   that remove or replace `message`.**
2. **System > Indices > Create index set** `custom-raw`: 4-6 shards, 0 replicas during load,
   rotation by size (e.g. 30-50 GB) and **retention = do nothing/close**, otherwise the default
   retention can delete your data. Create a stream routing to this index set (and remove from the
   default stream) so you can drop or re-load it independently.
3. **Timestamp (optional):** Graylog stamps `timestamp` with the receive time. If you want event
   time, add a pipeline rule on the stream (verify function syntax in your version):

```
rule "custom_raw timestamp"
when
  regex("^\\[([^\\]]+)\\]", to_string($message.message)).matches == true
then
  let m = regex("^\\[([^\\]]+)\\]", to_string($message.message));
  set_field("timestamp", parse_date(to_string(m["0"]), "dd/MMM/yyyy:HH:mm:ss Z", "en", "UTC"));
end
```

   Graylog pipeline `regex`/`grok` return only the *first* match, so there is no clean equivalent
   of Elastic's multi-value `ips[]`. For IP recall rely on the query-time options below, or put
   Logstash/Filebeat scripting in front to add a field.

### 6.3 Searching

* The search bar (Lucene syntax) searches `message` by default. Graylog's index template maps
  `message` as `text` with the standard analyzer - the same as Elastic's `message` above - so
  `"203.0.113.77"` has the **same ~67% recall gap** on glued IPs.
* Substring search needs a leading wildcard, which Graylog forbids by default. In `server.conf`:
  `allow_leading_wildcard_searches = true` (restart), then `message:*203.0.113.77*`. It works (it
  scans the term dictionary - see the caveat in 4.5) but is the slow path on 100 GB; scope it with
  a time range and stream.
* Fastest path for a *known* IP-ish term: quoted phrase `message:"203.0.113.77"`.
* Fields in unknown format: since everything is in `message`, nothing needs field names. A query
  that names an unknown field (`src_ip:...`) will only work after you parse that field.
* Better substring/regex support (OpenSearch `wildcard` field, available in recent OpenSearch 2.x
  releases) requires a custom index template/mapping for the index set - confirm availability in
  the OpenSearch version your Data Node ships.

---

## 7. Time to ingest and prepare, 100 GB

Assumptions: one VM with 8-16 vCPU, 32-64 GB RAM, local NVMe; ~200 B average line (~500 M events);
log file already on the box (see transfer row if not); first-time setup by someone who has read
this guide. *(estimate)* unless marked otherwise.

| Phase | Graylog | Elastic | Splunk |
|---|---|---|---|
| Stack install / bring-up | 1-2 h (3 components) | 0.5-1 h | 0.5 h |
| Profile file + design parsing/mapping on a 100 MB sample | 1 h | 1 h | 0.5-1 h |
| Transfer of the 100 GB file (1 GbE: ~20 min; 100 Mbit/s: ~3 h; over 10 GbE/local: negligible) | same | same | same |
| **Bulk ingest, single node** | **5-14 h** (10-25 k msg/s) | **3-7 h** (20-50 k docs/s) | **1-3 h** (60-120 k events/s, one pipeline-limited) |
| Bulk ingest, 3 nodes / tuned | 3-4 h | 1-2 h | 1-1.5 h (3 indexers) |
| Post-load (forcemerge, replicas, bucket roll) | 0.5-1.5 h | 0.5-1.5 h | minutes |
| **Wall clock to "searchable & fully indexed"** | **~8-20 h** | **~5-11 h** | **~2.5-5.5 h** |

Evidence behind the Elastic row: I indexed **5 M lines / 425 MB in 54 s with `message.wildcard`,
the grok+date+Painless pipeline, 1 shard, 2 GB heap and a Python loader = ~92 k docs/s,
~7.8 MB/s** *(measured)*. At 7.8 MB/s, 100 GB is ~3.5 h; real larger lines raise MB/s but a larger
shard count adds merge work, which is why the range is 3-7 h. The plain `message` + `ips` variant
without `wildcard` is noticeably faster.

What dominates ingest time (check these first if you are slower):

* Elastic: single-file Filebeat harvester, too few shards, `refresh_interval` 1 s, replicas on,
  heavy ingest pipeline, small bulk sizes.
* Splunk: UF `maxKBps` throttle, one big file = one pipeline, forwarding over WAN.
* Graylog: process/output buffer sizes and processor count (`processbuffer_processors`,
  `outputbuffer_processors`), pipeline rules per message, OpenSearch bulk throughput.

Hands-on effort is dominated by getting the timestamp and event boundary right on the sample,
not by the 100 GB run itself - **always test on a 100 MB sample first**; a wrong LINE_BREAKER or
timestamp format discovered after hour 3 costs the whole load.

---

## 8. Expected search performance at 100 GB

Assumptions as above, data already indexed, warm OS cache for rows marked *warm*; NVMe. These are
order-of-magnitude *(estimate)* except where a measurement is noted.

| Search | Graylog | Elastic | Splunk |
|---|---|---|---|
| Rare token (~1 k hits), whole data set | 0.2-3 s (UI adds overhead) | 5-500 ms warm, 1-5 s cold | 1-10 s |
| Same, via extracted IP field (`ips` / `ip_any`) | n/a | 5-100 ms | `tstats`: 1-3 s |
| Dense term (10%+ of events), count only | 1-5 s | 0.1-3 s | seconds (`tstats`) / minutes (event search) |
| Dense term, first page of results | < 1 s | < 100 ms | seconds (streams results) |
| Arbitrary substring `*term*` | 10 s - minutes (leading wildcard) | 1-30 s with `wildcard`; minutes on `text` | 1-10+ min, not guaranteed across breakers |
| Guaranteed substring by scanning raw (`regex`) | n/a | `regexp` on `wildcard`: 5-60 s | **15-60 min** one indexer / 5-15 min with 3 |
| CIDR / range over every IP in the line | n/a | `ips` CIDR: sub-second to few s | `ip_any`+`tstats`: seconds; `rex`+`cidrmatch`: scan, 15-60 min |
| Reference: `rg -F` over the raw file | 1-2 min warm/NVMe (~1.8 GB/s measured on cached 425 MB), 10+ min on spinning disk |||

Measured on 5 M events, Elastic, single node, warm *(first execution, no request cache)*:

| Query | Hits | Latency |
|---|---|---|
| `match_phrase` token | 344 | 37 ms |
| `term` on `ips` | 514 | 4 ms |
| `wildcard *needle*` on `message.wildcard` | 514 | 342 ms |
| `regexp` on `message.wildcard` | 514 | 240 ms |
| `ips` CIDR /24 (782 k hits, count) | 782,213 | 13 ms |
| dense substring `*10.0.0.5*` on wildcard (782 k hits) | 781,609 | 271 ms |

Scaling guidance for 100 GB (~235x more data): index-lookup queries (token, `term` on `ips`) scale
roughly with the number of matching documents and segments, not data size - expect milliseconds to
low seconds. `wildcard`/regex queries scale with the candidate set after the 3-gram prefilter -
expect seconds to tens of seconds. Anything that falls back to scanning raw data (Splunk `regex`,
Elastic regex with no 3-gram literal, Graylog leading wildcard on a huge dictionary) scales
linearly with data: minutes to an hour.

Rules that keep searches fast on 100 GB:

* Always bound by time range / index / sourcetype when you can. Spreading events over time and
  rolling indices by time makes this free.
* Put the cheap filter first and the expensive one second (token or `ips` filter, then regex).
* Prefer extracted, typed fields (`ip`) over text matching for anything you will search repeatedly.
* Cold cache is the real enemy: 100 GB of index does not fit in 32-64 GB RAM, so first queries
  after a restart or on a rare term hit disk. NVMe makes this tolerable; spinning disk does not.

---

## 9. Validation checklist (do this before trusting any search)

1. Generate the corpus (section 2) and load it into the platform with the *same* config you will use
   for the real log.
2. Run the needle search; compare with `rg -c -F`. Any gap -> find the missing lines
   (`rg -F needle test.log` minus returned events) and fix the extraction or use a different search.
3. Check event count in the platform equals `wc -l` of the file (catches truncation, bad line
   breaking, rejected bulk items, license/retention drops).
4. Check the earliest/latest timestamps match the file; check no events sit at "1970" or ingest time
   because of a timestamp parse failure.
5. Only then load the 100 GB.

## 10. Files in this directory

| File | Purpose |
|---|---|
| `scripts/make_test_log.py` | Synthetic unknown-format log with the needle in 15 shapes + ground truth |
| `scripts/elastic_setup.sh` | Ingest pipeline + index template (`1` = with `wildcard`, `0` = without) |
| `scripts/elastic_bulk_load.py` | Threaded bulk loader for tests |
| `scripts/elastic_compare.py` | Runs the needle search 5 ways and prints hits + latency |
| `app-log-comparison.md` | Application-log scenario (multi-line Java dumps, unseen errors): comparison and per-product process |
| `scripts/make_app_log.py` | Application-log generator (12 line shapes, stack traces, thread dumps, JSON) |
| `scripts/elastic_coverage.py` | Line-level recall check for multi-line events |
