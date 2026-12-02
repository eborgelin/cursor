#!/usr/bin/env python3
"""Line-level recall check for multi-line / glued events.

Fetches every event matching the needle (substring query on message.wildcard, or `ips`),
counts the LINES inside the returned events that contain the needle, and compares with
`rg -c -F NEEDLE FILE`. Equal => nothing was missed, even if events were over-grouped.

Usage: elastic_coverage.py INDEX FILE [NEEDLE] [--es URL]
"""
import json, subprocess, sys, urllib.request
idx, path = sys.argv[1], sys.argv[2]
needle = sys.argv[3] if len(sys.argv) > 3 and not sys.argv[3].startswith("--") else "203.0.113.77"
es = sys.argv[sys.argv.index("--es") + 1] if "--es" in sys.argv else "http://localhost:9200"
truth = int(subprocess.run(["rg", "-c", "-F", needle, path], capture_output=True, text=True).stdout or 0)

def lines_found(query, label, needle=needle, truth=truth):
    body = {"query": query, "size": 10000, "_source": ["message"], "track_total_hits": True}
    req = urllib.request.Request(f"{es}/{idx}/_search", json.dumps(body).encode(), {"Content-Type": "application/json"})
    hits = json.load(urllib.request.urlopen(req))["hits"]["hits"]
    n = sum(1 for h in hits for ln in h["_source"]["message"].split("\n") if needle in ln)
    print(f"{label:50s} events={len(hits):5d}  needle-lines={n:5d}  truth={truth}  {'OK' if n == truth else 'MISSING ' + str(truth - n)}")

lines_found({"match_phrase": {"message": needle}}, "token search  (message)")
lines_found({"term": {"ips": needle}}, "extracted ip field (ips)")
lines_found({"wildcard": {"message.wildcard": f"*{needle}*"}}, "substring (message.wildcard)")
lines_found({"query_string": {"query": f"message:*{needle}*"}}, "leading wildcard on text (message:*x*)")
span = "to /" + needle + ":8080"
span_truth = int(subprocess.run(["rg", "-c", "-F", span, path], capture_output=True, text=True).stdout or 0)
lines_found({"wildcard": {"message.wildcard": f"*{span}*"}}, f"multi-token '{span}' (wildcard field)", span, span_truth)
lines_found({"wildcard": {"message": f"*{span}*"}}, f"multi-token '{span}' (text field)", span, span_truth)
