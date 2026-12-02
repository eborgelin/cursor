#!/usr/bin/env python3
"""Run the needle search several ways and print hit counts + latency.
Usage: elastic_compare.py INDEX [NEEDLE] [--es http://localhost:9200]
Compare each count with:  rg -c -F NEEDLE FILE   (ground truth)
"""
import json, sys, time, urllib.request
idx = sys.argv[1]
needle = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else "203.0.113.77"
es = "http://localhost:9200"
if "--es" in sys.argv: es = sys.argv[sys.argv.index("--es") + 1]

def count(name, query):
    req = urllib.request.Request(f"{es}/{idx}/_count", json.dumps({"query": query}).encode(),
                                 {"Content-Type": "application/json"})
    t = time.time()
    try:
        c = json.load(urllib.request.urlopen(req))["count"]
    except Exception as e:  # e.g. field not mapped in this variant
        print(f"{name:52s} n/a ({e})"); return
    print(f"{name:52s} hits={c:>9,d}  {1000*(time.time()-t):7.0f} ms")

esc = needle.replace(".", "\\.")
count("A  match_phrase on message (analyzed tokens)", {"match_phrase": {"message": needle}})
count("B  term on extracted ips[] (ip type)", {"term": {"ips": needle}})
count("C  wildcard *needle* on message.wildcard", {"wildcard": {"message.wildcard": f"*{needle}*"}})
count("D  regexp on message.wildcard", {"regexp": {"message.wildcard": f".*{esc}.*"}})
count("E  query_string message:*needle* (text, slow)", {"query_string": {"query": f"message:*{needle}*"}})
