"""Profile a results table before running the detectors on it.

The detectors flag suspicious cells; this answers the prior question
"what is actually in this table": shape, duplicate rows, and per
column kind (numeric/text), missing count, distinct count, numeric
range/mean, and the most common text values. That catches the boring
failures first (a column that is half missing, a metric pasted as
text, the same row twice) without claiming anything is an anomaly.
Standard library only; cell parsing follows the ingest conventions
(percent signs, missing-value tokens).

    python -m anomalynerd.profile results.csv          # Markdown
    python -m anomalynerd.profile results.csv --json
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from collections import Counter
from typing import Any

_MISSING = {"", "-", "--", "na", "n/a", "nan", "none", "null", "not reported"}


def _number(cell: str) -> float | None:
    text = cell.strip().replace(",", "").replace("−", "-")
    if text.lower() in _MISSING:
        return None
    if text.endswith("%"):
        text = text[:-1].strip()
    try:
        return float(text)
    except ValueError:
        return None


def _is_missing(cell: str) -> bool:
    return cell.strip().lower() in _MISSING


def profile_rows(rows: list[list[Any]]) -> dict:
    rows = [[("" if c is None else str(c)) for c in row] for row in rows or [] if row]
    if not rows:
        return {"rows": 0, "columns": 0, "duplicate_rows": 0, "column_profiles": []}
    header, body = rows[0], rows[1:]
    width = len(header)
    body = [(row + [""] * width)[:width] for row in body]
    seen, duplicates = set(), 0
    for row in body:
        key = tuple(c.strip() for c in row)
        duplicates += key in seen
        seen.add(key)
    profiles = []
    for idx, name in enumerate(header):
        cells = [row[idx] for row in body]
        present = [c.strip() for c in cells if not _is_missing(c)]
        numbers = [_number(c) for c in present]
        numeric = bool(present) and all(n is not None for n in numbers)
        profile = {
            "name": name.strip() or f"column_{idx + 1}",
            "kind": "numeric" if numeric else "text",
            "missing": len(cells) - len(present),
            "distinct": len(set(present)),
        }
        if numeric:
            vals = [n for n in numbers if n is not None]
            profile.update({"min": min(vals), "max": max(vals),
                            "mean": round(sum(vals) / len(vals), 6)})
        else:
            profile["top_values"] = [
                {"value": v, "count": n} for v, n in Counter(present).most_common(5)
            ]
        profiles.append(profile)
    return {"rows": len(body), "columns": width,
            "duplicate_rows": duplicates, "column_profiles": profiles}


def profile_csv_text(text: str) -> dict:
    return profile_rows(list(csv.reader(io.StringIO(text))))


def render_markdown(profile: dict) -> str:
    lines = ["# Table profile", "",
             f"Rows: {profile['rows']}  |  Columns: {profile['columns']}  |  "
             f"Duplicate rows: {profile['duplicate_rows']}", "",
             "| Column | Kind | Missing | Distinct | Range / top values |",
             "| --- | --- | --- | --- | --- |"]
    for col in profile["column_profiles"]:
        detail = (f"{col['min']} to {col['max']} (mean {col['mean']})" if col["kind"] == "numeric"
                  else ", ".join(f"{t['value']} x{t['count']}" for t in col["top_values"]))
        lines.append(f"| {col['name']} | {col['kind']} | {col['missing']} | {col['distinct']} | {detail} |")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("path", help="CSV file to profile")
    parser.add_argument("--json", action="store_true", help="print structured JSON")
    args = parser.parse_args(argv)
    try:
        with open(args.path, encoding="utf-8-sig", newline="") as fh:
            profile = profile_csv_text(fh.read())
    except OSError as exc:
        print(f"error: cannot read {args.path}: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(profile, indent=2) if args.json else render_markdown(profile),
          end="" if not args.json else "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
