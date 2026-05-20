"""
report.py — render a Report to the terminal with ANSI colour.
"""

from .analyze import Report

RESET = "\033[0m"
BOLD  = "\033[1m"
DIM   = "\033[2m"
RED   = "\033[91m"
YEL   = "\033[93m"
GRN   = "\033[92m"
CYN   = "\033[96m"
WHT   = "\033[97m"


def _bar(ratio: float, width: int = 24) -> str:
    filled = round(ratio * width)
    return "█" * filled + "░" * (width - filled)


def _status_colour(code: int) -> str:
    if code < 300:
        return GRN
    if code < 400:
        return CYN
    if code < 500:
        return YEL
    return RED


def _fmt_ms(ms: float) -> str:
    if ms is None:
        return "—"
    if ms >= 1000:
        return f"{ms/1000:.2f}s"
    return f"{ms:.0f}ms"


def _section(title: str):
    print(f"\n{BOLD}{WHT}{title}{RESET}")
    print(DIM + "─" * 52 + RESET)


def render(r: Report, path: str, errors_only: bool = False):
    print(f"\n{BOLD}{CYN}logscope{RESET}  {DIM}{path}{RESET}")

    # ── parse summary ─────────────────────────────────────────────────────────
    _section("Parse summary")
    ok_pct = r.parsed / r.total_lines * 100 if r.total_lines else 0
    skip_col = RED if r.skipped / max(r.total_lines, 1) > 0.15 else YEL if r.skipped else GRN
    print(f"  {'Lines read':<22} {r.total_lines:>8,}")
    print(f"  {'Parsed':<22} {GRN}{r.parsed:>8,}{RESET}  ({ok_pct:.1f}%)")
    print(f"  {'Skipped':<22} {skip_col}{r.skipped:>8,}{RESET}")
    if r.skip_reasons:
        for reason, n in sorted(r.skip_reasons.items(), key=lambda x: -x[1]):
            print(f"    {DIM}· {reason:<26} {n:>6,}{RESET}")
    if r.json_lines:
        print(f"  {'JSON-format lines':<22} {r.json_lines:>8,}")
    if r.missing_status:
        print(f"  {'Missing status (-)':<22} {YEL}{r.missing_status:>8,}{RESET}")

    if r.start and r.end:
        print(f"  {'Time range':<22} {r.start.strftime('%Y-%m-%d %H:%M')} → {r.end.strftime('%Y-%m-%d %H:%M')}")

    # ── traffic ───────────────────────────────────────────────────────────────
    if not errors_only:
        _section("Traffic")
        if r.status_counts:
            total = sum(r.status_counts.values())
            for code, n in sorted(r.status_counts.items()):
                col = _status_colour(code)
                bar = _bar(n / total)
                print(f"  {col}{code}{RESET}  {bar}  {n:>7,}")

        print()
        for method, n in r.method_counts.items():
            print(f"  {CYN}{method:<8}{RESET} {n:,}")

    # ── error rate ────────────────────────────────────────────────────────────
    _section("Error rate")
    col = RED if r.error_rate > 0.05 else YEL if r.error_rate > 0.01 else GRN
    bar = _bar(min(r.error_rate, 1.0))
    print(f"  {col}{r.error_rate*100:.2f}%{RESET}  {bar}")

    if r.error_paths:
        print(f"\n  {DIM}top error paths:{RESET}")
        for path, n in r.error_paths[:5]:
            print(f"    {RED}{path:<38}{RESET}  {n:>6,}")

    # ── latency ───────────────────────────────────────────────────────────────
    if not errors_only:
        _section("Latency")
        print(f"  {'p95 overall':<22} {_fmt_ms(r.overall_p95_ms)}")
        print(f"  {'p99 overall':<22} {_fmt_ms(r.overall_p99_ms)}")

        if r.slowest_endpoints:
            print(f"\n  {'endpoint':<38} {'p50':>6} {'p95':>6} {'p99':>6} {'max':>6}")
            print(f"  {DIM}{'─'*38} {'─'*6} {'─'*6} {'─'*6} {'─'*6}{RESET}")
            for s in r.slowest_endpoints:
                p95_col = RED if s.p95_ms > 2000 else YEL if s.p95_ms > 500 else ""
                print(
                    f"  {s.path:<38} "
                    f"{_fmt_ms(s.p50_ms):>6} "
                    f"{p95_col}{_fmt_ms(s.p95_ms):>6}{RESET} "
                    f"{_fmt_ms(s.p99_ms):>6} "
                    f"{_fmt_ms(s.max_ms):>6}"
                )

    # ── top IPs ───────────────────────────────────────────────────────────────
    if not errors_only:
        _section("Top IPs")
        total_reqs = r.parsed
        for ip, n in r.top_ips[:8]:
            bar = _bar(n / total_reqs if total_reqs else 0, 18)
            print(f"  {ip:<18} {bar}  {n:>7,}")

    print()
