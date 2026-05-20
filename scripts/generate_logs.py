#!/usr/bin/env python3
"""Generate a representative log file for testing logscope."""

import random
import sys
import time
from datetime import datetime, timezone

PATHS = [
    "/api/users", "/api/users/12", "/api/login", "/api/logout",
    "/api/products", "/api/products/99", "/api/orders", "/api/health",
    "/static/main.js", "/static/style.css", "/favicon.ico",
]
METHODS = ["GET", "GET", "GET", "POST", "POST", "PUT", "DELETE"]
IPS = [f"192.168.1.{i}" for i in range(1, 20)] + [f"10.0.0.{i}" for i in range(1, 10)]
STATUS = [200, 200, 200, 200, 201, 204, 301, 400, 401, 403, 404, 404, 500, 502]
USER_AGENTS = [
    '"Mozilla/5.0 (Windows NT 10.0)"',
    '"curl/7.68.0"',
    '"python-requests/2.28"',
]

def rand_ts(epoch):
    fmt = random.choice(["iso", "slash", "human", "epoch"])
    dt = datetime.fromtimestamp(epoch, tz=timezone.utc)
    if fmt == "iso":
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    elif fmt == "slash":
        return dt.strftime("%Y/%m/%d %H:%M:%S")
    elif fmt == "human":
        return dt.strftime("%d-%b-%Y %H:%M:%S")
    else:
        return str(int(epoch))

def rand_rt():
    ms = random.randint(5, 5000)
    fmt = random.choice(["ms", "s", "bare"])
    if fmt == "ms":
        return f"{ms}ms"
    elif fmt == "s":
        return f"{ms/1000:.3f}s"
    else:
        return str(ms)

def normal_line(epoch):
    ts = rand_ts(epoch)
    ip = random.choice(IPS)
    method = random.choice(METHODS)
    path = random.choice(PATHS)
    status = random.choice(STATUS)
    rt = rand_rt()
    extra = f" {random.choice(USER_AGENTS)}" if random.random() < 0.15 else ""
    return f"{ts} {ip} {method} {path} {status} {rt}{extra}"

def json_line(epoch):
    ts = int(epoch)
    ip = random.choice(IPS)
    method = random.choice(METHODS)
    path = random.choice(PATHS)
    status = random.choice(STATUS)
    ms = random.randint(5, 5000)
    return (
        f'{{"time":{ts},"ip":"{ip}","method":"{method}",'
        f'"path":"{path}","status":{status},"duration_ms":{ms}}}'
    )

def bad_line():
    options = [
        "",
        "   ",
        "WARN: disk usage at 92%",
        "Exception in thread main java.lang.NullPointerException",
        "\tat com.example.App.run(App.java:42)",
        "2024-03-15T14:23:01Z INCOMPLETE",
        "not a log line at all %%%",
        "- - - -",
    ]
    return random.choice(options)

def missing_status_line(epoch):
    ts = rand_ts(epoch)
    ip = random.choice(IPS)
    method = random.choice(METHODS)
    path = random.choice(PATHS)
    rt = rand_rt()
    return f"{ts} {ip} {method} {path} - {rt}"

def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    out = sys.argv[2] if len(sys.argv) > 2 else "test.log"

    base = time.time() - 86400
    lines = []
    for i in range(n):
        epoch = base + i * (86400 / n)
        r = random.random()
        if r < 0.78:
            lines.append(normal_line(epoch))
        elif r < 0.88:
            lines.append(json_line(epoch))
        elif r < 0.94:
            lines.append(bad_line())
        else:
            lines.append(missing_status_line(epoch))

    with open(out, "w") as f:
        f.write("\n".join(lines) + "\n")

    print(f"Generated {n} lines → {out}")

if __name__ == "__main__":
    main()
