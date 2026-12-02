#!/usr/bin/env python3
"""Generate a synthetic *application* log with many line variants, multi-line Java
stack traces, thread dumps without timestamps, JSON lines, and odd one-off error
messages, with a needle IP hidden in all of them.

Usage:
    make_app_log.py OUT_FILE [--events N] [--needle 203.0.113.77] [--needle-rate 0.003] [--seed 1]

Ground truth printed at the end:
  * needle LINES   - what `rg -c -F NEEDLE OUT_FILE` returns
  * needle EVENTS  - how many logical events (as the application intended them) contain it
Events that start without a timestamp (JSON lines, thread dumps, plain lines) are
deliberate: a "new event starts with a timestamp" multiline rule will glue them to the
previous event. Search must still find every needle LINE inside some returned event.
"""
import argparse
import random
import sys
from datetime import datetime, timedelta, timezone

NOISE_IPS = ["10.0.0.5", "10.0.0.51", "192.168.1.20", "172.16.4.9", "198.51.100.4",
             "203.0.113.7", "103.0.113.77", "203.0.113.7.7"]
LOGGERS = ["com.acme.OrderService", "com.acme.pay.PaymentClient", "o.a.c.c.CoyoteAdapter",
           "com.acme.db.PoolManager", "c.a.auth.TokenFilter"]
FRAMES = [
    "\tat com.acme.net.Client.connect(Client.java:{n}) ~[client-1.2.jar:?]",
    "\tat com.acme.pay.PaymentClient.charge(PaymentClient.java:{n})",
    "\tat java.base/java.net.Socket.connect(Socket.java:{n})",
    "\tat org.springframework.web.servlet.FrameworkServlet.service(FrameworkServlet.java:{n})",
    "\tat java.base/java.util.concurrent.ThreadPoolExecutor.runWorker(ThreadPoolExecutor.java:{n})",
]

# Each needle style returns a list of lines (an event) given needle ip {ip}, noise {n}.
def s_info(ip, n, ts):      return [f"{ts} INFO  [http-nio-8080-exec-3] com.acme.db.PoolManager - Connecting to {ip}:5432 pool=main"]
def s_error_head(ip, n, ts):
    return [f"{ts} ERROR [pay-worker-2] com.acme.pay.PaymentClient - Charge failed",
            f"java.net.ConnectException: Connection refused (Connection refused) to /{ip}:8080",
            FRAMES[0].format(n=88), FRAMES[2].format(n=591), "\t... 12 more"]
def s_caused_by(ip, n, ts):
    return [f"{ts} ERROR [main] com.acme.OrderService - Order 77 failed",
            "org.springframework.dao.DataAccessResourceFailureException: could not get connection",
            FRAMES[3].format(n=897),
            f"Caused by: java.sql.SQLTransientConnectionException: pool - Connection is not available, host={ip}",
            FRAMES[1].format(n=41), "\t... 33 common frames omitted"]
def s_suppressed(ip, n, ts):
    return [f"{ts} WARN  [retry-1] c.a.auth.TokenFilter - retry exhausted",
            "java.io.IOException: all retries failed", FRAMES[4].format(n=1128),
            f"\tSuppressed: java.net.SocketTimeoutException: Read timed out after 5000ms from peer {ip}",
            "\t\tat java.base/java.net.SocketInputStream.read(SocketInputStream.java:186)"]
def s_threaddump(ip, n, ts):
    return ['"pool-3-thread-1" #44 prio=5 os_prio=0 tid=0x00007f cpu=12.3ms nid=0x2a3 runnable',
            "   java.lang.Thread.State: RUNNABLE",
            "\tat sun.nio.ch.SocketDispatcher.read0(Native Method)",
            f"\t- locked <0x000000076b1a2c40> (a sun.nio.ch.SocketChannelImpl[connected local=/{n}:5522 remote=/{ip}:443])",
            ""]
def s_json(ip, n, ts):
    return ['{"ts":"%s","level":"WARN","logger":"c.a.auth","msg":"token rejected","ctx":{"hdr":{"x-real-ip":"%s"},"attempt":3}}' % (ts.replace(" ", "T").replace(",", "."), ip)]
def s_comma_list(ip, n, ts): return [f"{ts} INFO  [exec-9] c.a.auth.TokenFilter - x-forwarded-for={n},{ip},{n} path=/api/v2/items"]
def s_glued_prefix(ip, n, ts): return [f"{ts} INFO  [exec-1] c.a.auth.TokenFilter - session client_ip{ip} created"]
def s_hostname(ip, n, ts):    return [f"{ts} WARN  [exec-4] com.acme.net.Client - dns lookup {ip}.nip.io failed: NXDOMAIN"]
def s_urlenc(ip, n, ts):      return [f"{ts} WARN  [exec-4] o.a.c.c.CoyoteAdapter - bad request target=/redirect?to=http%3A%2F%2F{ip}%3A8080%2Fx"]
def s_unseen(ip, n, ts):      return [f"ERR-77x! sync failed for node {ip} :: <<unexpected EOF>> (code=0xDEAD)"]
def s_plain_nots(ip, n, ts):  return [f"WARNING something odd happened: peer={ip} state=??"]

STYLES = [s_info, s_error_head, s_caused_by, s_suppressed, s_threaddump, s_json, s_comma_list,
          s_glued_prefix, s_hostname, s_urlenc, s_unseen, s_plain_nots]

def noise(rnd, ts, n):
    k = rnd.random()
    if k < 0.55:
        return [f"{ts} INFO  [exec-{rnd.randint(1,9)}] {rnd.choice(LOGGERS)} - handled request id={rnd.randint(1000,99999)} from {n} in {rnd.randint(1,900)}ms"]
    if k < 0.70:
        return [f"{ts} DEBUG [exec-{rnd.randint(1,9)}] {rnd.choice(LOGGERS)} - cache miss key=user:{rnd.randint(1,999)}"]
    if k < 0.80:
        return ['{"ts":"%s","level":"INFO","msg":"heartbeat","node":"%s"}' % (ts.replace(" ", "T").replace(",", "."), n)]
    if k < 0.97:
        return [f"{ts} ERROR [exec-{rnd.randint(1,9)}] {rnd.choice(LOGGERS)} - Request failed",
                f"java.lang.IllegalStateException: unexpected state {rnd.randint(1,9)} for {n}",
                FRAMES[rnd.randint(0, 4)].format(n=rnd.randint(10, 999)),
                FRAMES[rnd.randint(0, 4)].format(n=rnd.randint(10, 999)),
                f"\t... {rnd.randint(2,40)} more"]
    return [f"WARNING unexpected message variant {rnd.randint(1,99999)} peer={n}"]

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--events", type=int, default=100_000)
    ap.add_argument("--needle", default="203.0.113.77")
    ap.add_argument("--needle-rate", type=float, default=0.003)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    rnd = random.Random(a.seed)
    t = datetime(2024, 3, 1, tzinfo=timezone.utc)
    ev_hits = line_hits = k = 0
    with open(a.out, "w", encoding="utf-8") as f:
        for _ in range(a.events):
            t += timedelta(milliseconds=rnd.randint(1, 400))
            ts = t.strftime("%Y-%m-%d %H:%M:%S,") + f"{t.microsecond // 1000:03d}"
            n = rnd.choice(NOISE_IPS)
            if rnd.random() < a.needle_rate:
                lines = STYLES[k % len(STYLES)](a.needle, n, ts); k += 1; ev_hits += 1
            else:
                lines = noise(rnd, ts, n)
            for ln in lines:
                if a.needle in ln:
                    line_hits += 1
                f.write(ln + "\n")
    print(f"wrote {a.events} events to {a.out}")
    print(f"needle LINES  (rg -c -F {a.needle}): {line_hits}")
    print(f"needle EVENTS (as the app intended): {ev_hits}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
