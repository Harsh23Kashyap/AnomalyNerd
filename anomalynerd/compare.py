"""Compare two versions of a results table.

AnomalyNerd flags odd spots inside one table. The other moment a
number goes wrong is between versions: a result is re-run, a table is
copied into the camera-ready, a spreadsheet column is pasted one row
off. This compares the old and new CSV cell by cell and separates
ordinary movement from the shapes a typo makes:

    python -m anomalynerd.compare old.csv new.csv
    python -m anomalynerd.compare old.csv new.csv --key method --json

Rows align by key column (the first column, or --key) and columns by
header, so reordering rows or columns is not a change. A difference
that is only rounding (0.910 vs 0.91) is not a change either. What is
reported, per cell: sign flips, magnitude jumps (10x or more, the
classic misplaced decimal), large relative moves, values that became
missing or appeared, and plain changes, plus rows and columns that
were added or removed. It points at what to re-check; whether a
change is a correction or a mistake stays with the researcher.

Exit code is 1 when a suspicious change (sign flip, magnitude jump,
large move, became missing) is present, 0 otherwise, 2 on bad input,
so it can gate a results-table update in CI.
"""
from __future__ import annotations

import argparse
import json
import sys

from .ingest import _parse_number, _read_csv_rows
from .model import MISSING

SUSPICIOUS = {"sign_flip", "magnitude_jump", "large_change",
              "became_missing"}


def _load(path, key):
    header, rows = _read_csv_rows(path)
    header = [h.strip() for h in header]
    key_col = key if key is not None else header[0]
    if key_col not in header:
        raise ValueError(
            f"{path}: key column {key_col!r} not in header {header}")
    key_idx = header.index(key_col)
    table = {}
    for row in rows:
        cells = list(row) + [""] * (len(header) - len(row))
        name = cells[key_idx].strip()
        if name in table:
            raise ValueError(
                f"{path}: duplicate key {name!r} in column "
                f"{key_col!r}; rows cannot be aligned unambiguously")
        table[name] = {header[j]: cells[j].strip()
                       for j in range(len(header)) if j != key_idx}
    return key_col, header, table


def _printed_decimals(raw):
    """Decimals as printed in a plain decimal cell, else None."""
    text = raw.strip().rstrip("%*")
    if "." not in text:
        return 0 if text.lstrip("+-").isdigit() else None
    whole, _, frac = text.partition(".")
    if frac.isdigit() and whole.lstrip("+-").isdigit():
        return len(frac)
    return None


def _rounding_only(old_raw, new_raw, old_val, new_val):
    """True when the gap fits inside the coarser printed precision."""
    decimals = [d for d in (_printed_decimals(old_raw),
                            _printed_decimals(new_raw)) if d is not None]
    if len(decimals) < 2:
        return old_val == new_val
    return abs(old_val - new_val) <= 0.5 * 10 ** -min(decimals) + 1e-12


def _classify(old_raw, new_raw):
    """(kind, detail) for one aligned cell, or None if unchanged."""
    if old_raw == new_raw:
        return None
    old_val, new_val = _parse_number(old_raw), _parse_number(new_raw)
    old_missing, new_missing = old_val is MISSING, new_val is MISSING
    if old_missing and new_missing:
        # Both unreadable as numbers: a text change, unless the text
        # only differs in case/spacing, which _load already trimmed.
        return ("text_changed", {}) if old_raw != new_raw else None
    if new_missing and not old_missing:
        return "became_missing", {"old": old_val}
    if old_missing and not new_missing:
        return "became_present", {"new": new_val}
    if _rounding_only(old_raw, new_raw, old_val, new_val):
        return None
    detail = {"old": old_val, "new": new_val,
              "delta": new_val - old_val}
    if old_val != 0:
        detail["relative_change"] = (new_val - old_val) / abs(old_val)
    if old_val * new_val < 0:
        return "sign_flip", detail
    if old_val and new_val and not (0.1 < abs(new_val / old_val) < 10):
        return "magnitude_jump", detail
    if old_val and abs(detail["relative_change"]) >= 0.5:
        return "large_change", detail
    return "changed", detail


def compare_files(old_path, new_path, key=None):
    """Compare two CSV tables; return the report as a dict."""
    if key is None:
        # The old table's first column names the rows; the new table
        # may have reordered its columns, so align on that name.
        key = _read_csv_rows(old_path)[0][0].strip()
    old_key, old_header, old = _load(old_path, key)
    _, new_header, new = _load(new_path, key)
    old_cols = [c for c in old_header if c != old_key]
    new_cols = [c for c in new_header if c != old_key]
    shared_cols = [c for c in old_cols if c in new_cols]
    shared_rows = [r for r in old if r in new]

    changes, unchanged = [], 0
    for row in shared_rows:
        for col in shared_cols:
            result = _classify(old[row][col], new[row][col])
            if result is None:
                unchanged += 1
                continue
            kind, detail = result
            changes.append({"row": row, "column": col, "kind": kind,
                            "old_raw": old[row][col],
                            "new_raw": new[row][col], **detail})
    suspicious = sum(1 for c in changes if c["kind"] in SUSPICIOUS)
    return {
        "key_column": old_key,
        "changes": changes,
        "added_rows": [r for r in new if r not in old],
        "removed_rows": [r for r in old if r not in new],
        "added_columns": [c for c in new_cols if c not in old_cols],
        "removed_columns": [c for c in old_cols if c not in new_cols],
        "summary": {
            "compared_cells": len(shared_rows) * len(shared_cols),
            "unchanged_cells": unchanged,
            "changed_cells": len(changes),
            "suspicious": suspicious,
        },
    }


def _render(report):
    lines = []
    for change in report["changes"]:
        mark = "!!" if change["kind"] in SUSPICIOUS else "  "
        lines.append(
            f"{mark} [{change['kind']}] {change['row']} / "
            f"{change['column']}: {change['old_raw']!r} -> "
            f"{change['new_raw']!r}")
    for label in ("added_rows", "removed_rows",
                  "added_columns", "removed_columns"):
        if report[label]:
            lines.append(f"{label.replace('_', ' ')}: "
                         + ", ".join(report[label]))
    summary = report["summary"]
    if not lines:
        return (f"No changes: {summary['compared_cells']} cell(s) "
                "compared, all unchanged.")
    lines.append(
        f"{summary['changed_cells']} changed cell(s) of "
        f"{summary['compared_cells']} compared, "
        f"{summary['suspicious']} suspicious.")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="anomalynerd.compare",
        description="Compare two versions of a CSV results table and "
                    "flag changes that look like typos.")
    ap.add_argument("old", help="Path to the old CSV table")
    ap.add_argument("new", help="Path to the new CSV table")
    ap.add_argument("--key", help="Row key column (default: first column)")
    ap.add_argument("--json", action="store_true",
                    help="Emit the report as JSON")
    args = ap.parse_args(argv)
    try:
        report = compare_files(args.old, args.new, key=args.key)
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2) if args.json else _render(report))
    return 1 if report["summary"]["suspicious"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
