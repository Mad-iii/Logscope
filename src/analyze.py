"""
analyze.py — compute stats from parsed log entries.
"""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Optional
from .parse import LogEntry


@dataclass
class EndpointStat:
    path: str
    hits: int
    errors: int           # 4xx + 5xx
    p50_ms: float
    p95_ms: float
    p99_ms: float
    max_ms: float


@dataclass
class Report:
    total_lines: int
    parsed: int
    skipped: int
    skip_reasons: dict

    # traffic
    status_counts: dict        # {200: n, 404: n, ...}
    method_counts: dict
    top_ips: list              # [(ip, count), ...]
    top_paths: list            # [(path, count), ...]

    # errors
    error_paths: list          # top 4xx/5xx paths
    error_rate: float          # 0-1

    # latency
    slowest_endpoints: list    # [EndpointStat, ...]
    overall_p95_ms: Optional[float]
    overall_p99_ms: Optional[float]

    # time range
    start: Optional[object]
    end: Optional[object]

    # format info
    json_lines: int
    missing_status: int


def _percentile(sorted_vals, p):
    if not sorted_vals:
        return None
    k = (len(sorted_vals) - 1) * p / 100
    lo, hi = int(k), min(int(k) + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (k - lo)


def analyze(entries: list, skip_reasons: dict, total_lines: int) -> Report:
    parsed = len(entries)
    skipped = total_lines - parsed

    status_counts: Counter = Counter()
    method_counts: Counter = Counter()
    ip_counts: Counter = Counter()
    path_counts: Counter = Counter()
    error_paths: Counter = Counter()

    path_times: dict = defaultdict(list)
    all_times: list = []

    json_lines = 0
    missing_status = 0
    timestamps = []

    for e in entries:
        if e.source == "json":
            json_lines += 1

        if e.status is None:
            missing_status += 1
        else:
            status_counts[e.status] += 1
            if e.status >= 400:
                error_paths[e.path] += 1

        method_counts[e.method] += 1
        ip_counts[e.ip] += 1
        path_counts[e.path] += 1

        if e.response_ms is not None:
            path_times[e.path].append(e.response_ms)
            all_times.append(e.response_ms)

        if e.timestamp:
            timestamps.append(e.timestamp)

    all_times.sort()
    total_errors = sum(v for k, v in status_counts.items() if k >= 400)
    total_with_status = sum(status_counts.values())
    error_rate = total_errors / total_with_status if total_with_status else 0.0

    # per-endpoint stats
    endpoint_stats = []
    for path, times in path_times.items():
        times.sort()
        hits = path_counts[path]
        errors = error_paths.get(path, 0)
        endpoint_stats.append(EndpointStat(
            path=path,
            hits=hits,
            errors=errors,
            p50_ms=_percentile(times, 50) or 0,
            p95_ms=_percentile(times, 95) or 0,
            p99_ms=_percentile(times, 99) or 0,
            max_ms=times[-1] if times else 0,
        ))

    slowest = sorted(endpoint_stats, key=lambda s: s.p95_ms, reverse=True)[:10]

    return Report(
        total_lines=total_lines,
        parsed=parsed,
        skipped=skipped,
        skip_reasons=skip_reasons,
        status_counts=dict(status_counts.most_common()),
        method_counts=dict(method_counts.most_common()),
        top_ips=ip_counts.most_common(10),
        top_paths=path_counts.most_common(10),
        error_paths=error_paths.most_common(10),
        error_rate=error_rate,
        slowest_endpoints=slowest,
        overall_p95_ms=_percentile(all_times, 95),
        overall_p99_ms=_percentile(all_times, 99),
        start=min(timestamps) if timestamps else None,
        end=max(timestamps) if timestamps else None,
        json_lines=json_lines,
        missing_status=missing_status,
    )
