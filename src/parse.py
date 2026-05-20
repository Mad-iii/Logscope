"""
parse.py — tolerant log line parser.
Handles multiple timestamp formats, response-time units, missing status,
JSON-formatted lines, and extra trailing fields.
"""

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

# ── timestamp patterns ────────────────────────────────────────────────────────
_TS_PATTERNS = [
    # 2024-03-15T14:23:01Z  /  2024-03-15T14:23:01+00:00
    (re.compile(r"^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2}))"), "%Y-%m-%dT%H:%M:%SZ"),
    # 2024/03/15 14:23:01
    (re.compile(r"^(\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2})"), "%Y/%m/%d %H:%M:%S"),
    # 15-Mar-2024 14:23:01
    (re.compile(r"^(\d{2}-[A-Za-z]{3}-\d{4} \d{2}:\d{2}:\d{2})"), "%d-%b-%Y %H:%M:%S"),
    # Unix epoch: 10-digit timestamp (covers 2001-2286)
    (re.compile(r"^(1\d{9}|2\d{9})(?=\s)"), None),
]

_RT_RE = re.compile(r"^(\d+(?:\.\d+)?)(ms|s)?$", re.IGNORECASE)
_STANDARD_RE = re.compile(
    r"(\S+)\s+"          # IP
    r"(GET|POST|PUT|DELETE|PATCH|HEAD|OPTIONS)\s+"  # method
    r"(\S+)\s+"          # path
    r"(-|\d{3})\s+"      # status (or -)
    r"(\S+)"             # response time
)


def _parse_timestamp(raw: str) -> Optional[datetime]:
    for pattern, fmt in _TS_PATTERNS:
        m = pattern.match(raw)
        if m:
            tok = m.group(1)
            if fmt is None:  # Unix epoch
                try:
                    return datetime.fromtimestamp(int(tok), tz=timezone.utc)
                except (OSError, OverflowError, ValueError):
                    return None
            if "T" in fmt:
                # ISO format — normalise timezone suffix
                tok = tok.replace("+00:00", "Z")
                if not tok.endswith("Z"):
                    tok += "Z"
            try:
                return datetime.strptime(tok, fmt).replace(tzinfo=timezone.utc)
            except ValueError:
                return None
    return None


def _parse_response_time_ms(raw: str) -> Optional[float]:
    m = _RT_RE.match(raw)
    if not m:
        return None
    val = float(m.group(1))
    unit = (m.group(2) or "ms").lower()
    return val * 1000 if unit == "s" else val


@dataclass
class LogEntry:
    timestamp: Optional[datetime]
    ip: str
    method: str
    path: str
    status: Optional[int]        # None when field is "-"
    response_ms: Optional[float]
    raw: str
    source: str = "standard"     # "standard" | "json"


@dataclass
class ParseResult:
    entries: list = field(default_factory=list)
    skipped: int = 0
    skip_reasons: dict = field(default_factory=dict)  # reason -> count


def _record_skip(result: ParseResult, reason: str):
    result.skipped += 1
    result.skip_reasons[reason] = result.skip_reasons.get(reason, 0) + 1


def _try_json(line: str, result: ParseResult) -> Optional[LogEntry]:
    try:
        obj = json.loads(line)
    except (json.JSONDecodeError, ValueError):
        return None

    if not isinstance(obj, dict):
        _record_skip(result, "json-not-object")
        return None

    # flexible key names
    ts_raw = obj.get("time") or obj.get("timestamp") or obj.get("ts")
    ip = obj.get("ip") or obj.get("remote_addr") or obj.get("host") or ""
    method = (obj.get("method") or obj.get("verb") or "").upper()
    path = obj.get("path") or obj.get("url") or obj.get("uri") or ""
    status_raw = obj.get("status") or obj.get("status_code")
    dur = obj.get("duration_ms") or obj.get("response_time") or obj.get("latency")

    ts = None
    if isinstance(ts_raw, (int, float)):
        try:
            ts = datetime.fromtimestamp(ts_raw, tz=timezone.utc)
        except (OSError, OverflowError):
            pass
    elif isinstance(ts_raw, str):
        ts = _parse_timestamp(ts_raw)

    try:
        status = int(status_raw) if status_raw not in (None, "-") else None
    except (ValueError, TypeError):
        status = None

    rt = None
    if isinstance(dur, (int, float)):
        rt = float(dur)
    elif isinstance(dur, str):
        rt = _parse_response_time_ms(dur)

    return LogEntry(
        timestamp=ts, ip=ip, method=method, path=path,
        status=status, response_ms=rt, raw=line, source="json"
    )


def _try_standard(line: str, result: ParseResult) -> Optional[LogEntry]:
    # strip optional leading whitespace (some formatters indent continuation)
    line = line.lstrip()

    # split off the timestamp token(s)
    ts = None
    rest = line
    for pattern, fmt in _TS_PATTERNS:
        m = pattern.match(line)
        if m:
            tok = m.group(1)
            if fmt is None:
                try:
                    ts = datetime.fromtimestamp(int(tok), tz=timezone.utc)
                except (OSError, OverflowError, ValueError):
                    pass
            else:
                parse_tok = tok
                if "T" in fmt:  # only ISO format needs Z normalisation
                    parse_tok = tok.replace("+00:00", "Z")
                    if not parse_tok.endswith("Z"):
                        parse_tok += "Z"
                try:
                    ts = datetime.strptime(parse_tok, fmt).replace(tzinfo=timezone.utc)
                except ValueError:
                    pass
            rest = line[m.end():].lstrip()
            break

    if ts is None:
        _record_skip(result, "no-parseable-timestamp")
        return None

    m = _STANDARD_RE.match(rest)
    if not m:
        _record_skip(result, "no-field-match-after-timestamp")
        return None

    ip, method, path, status_raw, rt_raw = m.groups()

    status = None if status_raw == "-" else int(status_raw)
    rt = _parse_response_time_ms(rt_raw)

    return LogEntry(
        timestamp=ts, ip=ip, method=method, path=path,
        status=status, response_ms=rt, raw=line, source="standard"
    )


def parse_file(path: str) -> ParseResult:
    result = ParseResult()
    with open(path, "r", errors="replace") as fh:
        for raw in fh:
            line = raw.rstrip("\n")

            if not line.strip():
                _record_skip(result, "blank")
                continue

            # try JSON first (cheap check)
            if line.lstrip().startswith("{"):
                entry = _try_json(line, result)
                if entry:
                    result.entries.append(entry)
                    continue
                # fall through to standard if JSON parse failed structurally
                _record_skip(result, "malformed-json")
                continue

            entry = _try_standard(line, result)
            if entry:
                result.entries.append(entry)

    return result
