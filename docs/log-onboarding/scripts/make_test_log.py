#!/usr/bin/env python3
"""Generate a synthetic "unknown format" server log with a needle IP hidden in
many different shapes, plus a ground-truth count.

Usage:
    make_test_log.py OUT_FILE [--lines N] [--needle 203.0.113.77] [--seed 1]

Prints how many lines contain the needle per embedding style. After loading the
file into Graylog/Elastic/Splunk, the hit count of your search must equal the
"TOTAL lines containing needle" value (also verify with: rg -c -F NEEDLE OUT_FILE).
"""
import argparse
import random
import sys
from datetime import datetime, timedelta, timezone

NOISE_IPS = ["10.0.0.5", "10.0.0.51", "192.168.1.20", "172.16.4.9", "198.51.100.4",
             "203.0.113.7", "103.0.113.77", "203.0.113.7.7"]

# Each style embeds the needle differently. {ip} = needle, {n} = noise ip.
NEEDLE_STYLES = {
    "plain_token":       "client connected from {ip} session=abc123",
    "key_value":         "action=login src={ip} dst={n} result=ok",
    "ip_with_port":      "connect {ip}:443 -> {n}:8080 established",
    "brackets":          "request from [{ip}] rejected",
    "trailing_comma":    "peers={n},{ip},{n} state=up",
    "url":               "GET http://{ip}/admin/login.php?next=/ HTTP/1.1 404",
    "json_embedded":     '{{"evt":"auth","meta":{{"ctx":"remote={ip}"}},"ok":false}}',
    "ipv4_mapped_v6":    "accepted conn from ::ffff:{ip} port 5522",
    "glued_prefix":      "tag=ip{ip} flagged",
    "glued_suffix":      "addr={ip}x flagged",
    "underscore_glued":  "host_{ip}_prod restarted",
    "dash_glued":        "host-{ip}-prod restarted",
    "quoted_syslog":     'sshd[2211]: Failed password for root from {ip} port 40022 ssh2',
    "csv_cell":          "2024,login,{ip},ok,{n}",
    "base64_like_blob":  "payload=QUJD{ip}REVG end",
}

NOISE_TEMPLATES = [
    "service heartbeat ok latency_ms={lat} node=srv{node}",
    "action=logout src={n} dst={n2} result=ok",
    "cache miss key=user:{node}:{lat} ttl=300",
    "GET /index.html 200 {lat} from {n}",
    "disk usage {lat}% on /dev/sda{node}",
    "peer {n} ack seq={lat}",
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--lines", type=int, default=200_000)
    ap.add_argument("--needle", default="203.0.113.77")
    ap.add_argument("--needle-rate", type=float, default=0.001)
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args()

    rnd = random.Random(args.seed)
    t = datetime(2024, 3, 1, tzinfo=timezone.utc)
    counts = {k: 0 for k in NEEDLE_STYLES}
    styles = list(NEEDLE_STYLES)
    total = 0
    with open(args.out, "w", encoding="utf-8") as f:
        for i in range(args.lines):
            t += timedelta(milliseconds=rnd.randint(1, 400))
            ts = t.strftime("%d/%b/%Y:%H:%M:%S +0000")
            n, n2 = rnd.choice(NOISE_IPS), rnd.choice(NOISE_IPS)
            if rnd.random() < args.needle_rate:
                style = styles[total % len(styles)]
                body = NEEDLE_STYLES[style].format(ip=args.needle, n=n)
                counts[style] += 1
                total += 1
            else:
                body = rnd.choice(NOISE_TEMPLATES).format(
                    lat=rnd.randint(1, 999), node=rnd.randint(1, 9), n=n, n2=n2)
            f.write(f"[{ts}] pid={rnd.randint(100, 999)} lvl=INFO {body}\n")

    print(f"wrote {args.lines} lines to {args.out}")
    for k, v in counts.items():
        print(f"  {k:18s} {v}")
    print(f"TOTAL lines containing needle {args.needle}: {total}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
