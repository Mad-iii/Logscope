# logscope

A CLI tool that takes a web server log file and produces an on-call-ready summary: parse health, traffic breakdown, error rates, latency percentiles, and top offending endpoints.

```
logscope  test.log

Parse summary
────────────────────────────────────────────────────
  Lines read                3,000
  Parsed                    2,814  (93.8%)
  Skipped                     186
    · no-parseable-timestamp    104
    · blank                      46
  JSON-format lines           300
  Missing status (-)          190
  Time range             2026-05-19 21:02 → 2026-05-20 21:01

Latency
────────────────────────────────────────────────────
  p95 overall            4.75s

  endpoint                               p50    p95    p99    max
  /api/login                           2.39s  4.77s  4.91s  4.92s
  ...
```

## Requirements

Python 3.8+. No third-party packages needed.

## Run

```bash
# on any log file
python logscope.py path/to/access.log

# limit slowest-endpoint table
python logscope.py path/to/access.log --slow 5
```

## Generate test data

```bash
# default: 2000 lines → test.log
python scripts/generate_logs.py

# custom size and output path
python scripts/generate_logs.py 50000 big.log
```

The generator produces all four timestamp variants (ISO 8601, `YYYY/MM/DD`, `DD-Mon-YYYY`, Unix epoch), three response-time units (`ms`, `s`, bare integer), missing-status lines, JSON-formatted lines, extra trailing fields, and a spread of blank/malformed lines — roughly matching the 5–10 % deviation rate described in the spec.

## Project layout

```
logscope/
├── logscope.py          # CLI entry point
├── src/
│   ├── parse.py         # tolerant multi-format line parser
│   ├── analyze.py       # stats (percentiles, top-N, error rate)
│   └── report.py        # ANSI terminal renderer
└── scripts/
    └── generate_logs.py # test data generator
```
