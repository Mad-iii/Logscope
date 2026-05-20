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

**A worse choice:** Node.js. Not because it's bad, but because streaming a file line-by-line, computing percentiles, and printing coloured terminal output all require reaching for npm packages (readline, chalk, etc.) that a fresh machine might not have. The submission requirement is "runs on a fresh machine," and Python wins that race for CLI tools.

Another bad choice would be a compiled language (Go, Rust). The performance headroom isn't needed at log sizes described (a few hundred thousand lines processes in under a second in Python), and it adds a build step that makes "runs on a fresh machine" harder.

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

**Claude (Sonnet)** was used throughout this project.

- **Initial structure**: Asked for a skeleton of a multi-format log parser in Python. It suggested a `dataclass`-per-concern layout (parse → analyze → report), which I kept. It also suggested using `errors="replace"` in `open()` to handle binary-corrupted log files gracefully — that made it into the final code unchanged.

- **Regex patterns**: Asked for regexes covering the four timestamp formats. The epoch pattern it gave was `1[3-9]\d{8}` — correct for 2011–2033 but wrong for current timestamps (which start with `177...`). I changed it to `1\d{9}|2\d{9}` to cover the full realistic range.

- **Percentile function**: Asked for a fast pure-Python percentile implementation. It gave a correct linear-interpolation version, which I kept as-is — it's the standard approach and there was nothing to improve.

- **Terminal colour rendering**: Asked for ANSI colour codes for a report. The output it suggested used `\033[0;32m` style (semicolon-separated). I switched to the more portable `\033[92m` bright-colour form because it's more readable on dark and light terminals. I also added the bar-chart sparkline (`_bar()`) myself — the AI output was plain numbers.

---

## 5. Honest gap

The time-series view is missing. Right now the tool aggregates everything across the whole file. If a log covers 24 hours and there was a 5-minute error spike at 3am, you won't see it — the error rate just gets averaged in.

What I'd add with another day: bucket entries by minute or hour, then render a compact ASCII timeline showing request volume and error rate per bucket. Something like:

```
03:00  ████████████  842 req  [31% errors] ← spike
03:05  ██            140 req  [ 4% errors]
```

That's genuinely the most useful thing for someone who's on call and trying to figure out when something went wrong, not just what went wrong. The data is already there in the `timestamp` field of each `LogEntry`; it's purely a rendering and bucketing problem.
