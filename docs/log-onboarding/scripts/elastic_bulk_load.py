#!/usr/bin/env python3
"""Minimal threaded bulk loader: one raw line -> one doc {"message": line}.
Usage: elastic_bulk_load.py FILE INDEX [--es http://localhost:9200] [--threads 4] [--batch 10000]
                            [--multiline-start REGEX]
--multiline-start groups lines into events like Filebeat's multiline parser with
`pattern: REGEX, negate: true, match: after`: a line matching REGEX starts a new event,
every other line is appended to the previous event.
For production-size loads prefer Filebeat/Logstash; this exists for reproducible tests.
"""
import argparse, json, re, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

ap = argparse.ArgumentParser()
ap.add_argument("file"); ap.add_argument("index")
ap.add_argument("--es", default="http://localhost:9200")
ap.add_argument("--threads", type=int, default=4)
ap.add_argument("--batch", type=int, default=10000)
ap.add_argument("--multiline-start", default=None)
a = ap.parse_args()

def bulk(lines):
    body = "".join('{"create":{}}\n' + json.dumps({"message": l.rstrip("\n")}) + "\n" for l in lines)
    req = urllib.request.Request(f"{a.es}/{a.index}/_bulk", body.encode(),
                                 {"Content-Type": "application/x-ndjson"})
    res = json.load(urllib.request.urlopen(req))
    if res["errors"]:
        raise SystemExit([i for i in res["items"] if "error" in i["create"]][:2])
    return len(lines)

def events(f):
    if not a.multiline_start:
        yield from f
        return
    start, cur = re.compile(a.multiline_start), []
    for line in f:
        if start.match(line) and cur:
            yield "".join(cur); cur = []
        cur.append(line)
    if cur: yield "".join(cur)

t0, n, futs, buf = time.time(), 0, [], []
with ThreadPoolExecutor(a.threads) as ex, open(a.file, encoding="utf-8", errors="replace") as f:
    for line in events(f):
        buf.append(line)
        if len(buf) == a.batch:
            futs.append(ex.submit(bulk, buf)); buf = []
            if len(futs) > 2 * a.threads:
                n += futs.pop(0).result()
    if buf: futs.append(ex.submit(bulk, buf))
    n += sum(x.result() for x in futs)
dt = time.time() - t0
print(f"{n} docs in {dt:.1f}s = {n/dt:,.0f} docs/s")
