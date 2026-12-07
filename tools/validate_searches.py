#!/usr/bin/env python3
"""Run every Dashboard Studio search in the app against a Splunk instance and report errors or empty results.

Usage: SPLUNK_URL=https://localhost:8089 SPLUNK_USER=admin SPLUNK_PASSWORD=... python3 tools/validate_searches.py [-v]
"""

import base64
import json
import os
import re
import ssl
import sys
import urllib.parse
import urllib.request

APP = "nis2_kommun_demo"
VIEWS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", APP, "default", "data", "ui", "views")
URL = os.environ.get("SPLUNK_URL", "https://localhost:8089")
AUTH = base64.b64encode(f"{os.environ.get('SPLUNK_USER', 'admin')}:{os.environ['SPLUNK_PASSWORD']}".encode()).decode()
CTX = ssl._create_unverified_context()


def run(query, earliest, latest):
    data = urllib.parse.urlencode({"search": query if query.startswith(("|", "search ")) else "search " + query,
                                   "exec_mode": "oneshot", "output_mode": "json", "count": 0,
                                   "earliest_time": earliest, "latest_time": latest}).encode()
    req = urllib.request.Request(f"{URL}/servicesNS/admin/{APP}/search/jobs", data=data,
                                 headers={"Authorization": f"Basic {AUTH}"})
    try:
        with urllib.request.urlopen(req, context=CTX, timeout=300) as r:
            body = json.load(r)
    except urllib.error.HTTPError as e:
        return None, [e.read().decode()[:300]]
    msgs = [m["text"] for m in body.get("messages", []) if m.get("type") in ("ERROR", "FATAL", "WARN")]
    return body.get("results", []), msgs


def main():
    verbose = "-v" in sys.argv
    failures = 0
    for fn in sorted(os.listdir(VIEWS)):
        xml = open(os.path.join(VIEWS, fn), encoding="utf-8").read()
        definition = json.loads(re.search(r"<definition><!\[CDATA\[(.*?)\]\]></definition>", xml, re.S).group(1))
        qp = definition["defaults"]["dataSources"]["ds.search"]["options"]["queryParameters"]
        earliest = qp.get("earliest", "-15d@d")
        earliest = "-15d@d" if earliest.startswith("$") else earliest
        titles = {v["dataSources"]["primary"]: v.get("title", k) for k, v in definition["visualizations"].items()
                  if "dataSources" in v}
        for ds_id, ds in definition["dataSources"].items():
            rows, msgs = run(ds["options"]["query"], earliest, "now")
            status = "OK"
            if rows is None or msgs:
                status = "ERROR"
            elif not rows:
                status = "EMPTY"
            if status != "OK":
                failures += 1
            if status != "OK" or verbose:
                preview = json.dumps(rows[:2], ensure_ascii=False)[:300] if rows else ""
                print(f"[{status}] {fn} :: {titles.get(ds_id, ds_id)} rows={len(rows or [])} {msgs} {preview}")
    print(f"done, problems: {failures}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
