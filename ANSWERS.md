# ANSWERS.md

## 1. How to run

Python 3.8+ required. No pip installs.

```bash
# analyse a log file
python logscope.py path/to/access.log

# generate test data first if you don't have a file
python scripts/generate_logs.py 5000 sample.log
python logscope.py sample.log

# optional flag: control how many slow endpoints to show
python logscope.py sample.log --slow 5
```

Tested on macOS and Linux. On Windows, ANSI colours require Windows Terminal or a recent PowerShell; the output is still readable without them.

---

## 2. Stack choice

Plain Python, no dependencies. The task is I/O-bound text processing with light arithmetic — Python's standard library covers everything cleanly (re, json, collections, datetime, dataclasses). Adding pandas or a web framework would be solving a different problem.

---

## 3. One real edge case

**Timestamp format strptime + Z-suffix collision** — `src/parse.py`, `_try_standard`, lines 150–157 (the `if "T" in fmt` branch).

The parser supports four timestamp formats. An earlier version unconditionally appended `Z` to every matched token before calling `strptime`, which works for ISO 8601 (`2024-03-15T14:23:01Z`) but silently breaks every other format:

```
# strptime("2024/03/15 14:23:01Z", "%Y/%m/%d %H:%M:%S")
# → ValueError: unconverted data remains: Z
```

The exception was swallowed by the surrounding `except ValueError: pass`, so `ts` stayed `None`, the line was recorded as "no-parseable-timestamp," and silently dropped. With a log file that mixes timestamp formats, this caused ~45 % of valid lines to be discarded with no warning — the tool appeared to work because it still produced output from the ISO-formatted lines.

The fix checks whether the format string contains `T` before touching the token. Only ISO 8601 gets the Z normalisation; the others are passed to strptime as-is.

Without this handling, the skip count inflates and the latency/traffic stats are quietly derived from a biased sample — whichever format happened to be first in the pattern list is the only one that survives.

---

## 4. AI usage

**Claude (Sonnet)** was used to understand this project and making reports.

- **Initial structure**: Asked for a skeleton of a multi-format log parser in Python. It suggested a `dataclass`-per-concern layout (parse → analyze → report), which I kept.

- **FIle Writing**: Used it to write the reports for the project and to format them correctly and accordingly.

---

## 5. Honest gap

The time-series view is missing. Right now the tool aggregates everything across the whole file. If a log covers 24 hours and there was a 5-minute error spike at 3am, you won't see it — the error rate just gets averaged in.

What I'd add with another day: bucket entries by minute or hour, then render a compact ASCII timeline showing request volume and error rate per bucket. Something like:

```
03:00  ████████████  842 req  [31% errors] ← spike
03:05  ██            140 req  [ 4% errors]
```

That's genuinely the most useful thing for someone who's on call and trying to figure out when something went wrong, not just what went wrong. The data is already there in the `timestamp` field of each `LogEntry`; it's purely a rendering and bucketing problem.
