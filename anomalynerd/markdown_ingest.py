"""Markdown input for AnomalyNerd.

Reads every GitHub-flavoured pipe table out of a local .md/.markdown file (a paper
draft, a README results section, an exported notebook) and scans the prose outside
the tables for reported statistics, exactly like the Word and HTML paths. Like HTML,
a Markdown table stores real cells, so extraction is exact: the header row, the
``|---|`` delimiter row (whose cell count must match the header, per GFM) and the
body rows are read as written, and each table passes the same quality gate
(pdf_ingest._assess_and_tidy, structured=True). Tables that are too small or have no
numeric column are reported as not analyzed, never dropped silently.

Inline formatting is unwrapped to the text a reader sees: emphasis, code spans,
links and images keep their visible text, ``<br>`` becomes a space, other HTML tags
are dropped, and an escaped ``\\|`` stays a literal pipe inside its cell. Fenced
code blocks are skipped entirely: a table shown as an example in code is not a
results table, and statistics quoted in code are not reported statistics.

Only the Python standard library is used, so this adds no dependency. Nothing is
fetched: links and image URLs in the file are never followed.
"""
from __future__ import annotations
import html
import re

from .pdf_ingest import PdfParse, _extract_stat_strings
from .office_ingest import _trim_grid, _finalize

MAX_MARKDOWN_CELLS = 100_000  # table cells allowed across the whole document

_DELIMITER_CELL = re.compile(r"^:?-+:?$")
_FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
_LINK = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
_TAG = re.compile(r"<[^>]+>")
_EMPHASIS = re.compile(r"(\*\*|__|\*|_|~~|`+)(.+?)\1")


def _split_row(line: str) -> list:
    """Split one pipe-table line into cells, honouring escaped ``\\|`` and code spans
    (a pipe inside backticks is cell text, not a separator)."""
    s = line.strip()
    cells, cur, i, ticks = [], [], 0, 0
    while i < len(s):
        ch = s[i]
        if ch == "\\" and i + 1 < len(s) and s[i + 1] == "|":
            cur.append("|")
            i += 2
            continue
        if ch == "`":
            run = 1
            while i + run < len(s) and s[i + run] == "`":
                run += 1
            ticks = 0 if ticks == run else (ticks or run)
            cur.append("`" * run)
            i += run
            continue
        if ch == "|" and not ticks:
            cells.append("".join(cur))
            cur = []
            i += 1
            continue
        cur.append(ch)
        i += 1
    cells.append("".join(cur))
    # the empty fragments outside a leading/trailing pipe are not cells
    if cells and cells[0].strip() == "" and s.startswith("|"):
        cells = cells[1:]
    if cells and cells[-1].strip() == "" and s.endswith("|") and not s.endswith("\\|"):
        cells = cells[:-1]
    return [_cell_text(c) for c in cells]


def _cell_text(cell: str) -> str:
    """The text a reader sees in one cell: links/images keep their label, <br> is a
    space, other tags and emphasis markers are dropped, entities are decoded."""
    s = cell.strip()
    s = _LINK.sub(r"\1", s)
    s = re.sub(r"<br\s*/?>", " ", s, flags=re.IGNORECASE)
    s = _TAG.sub("", s)
    prev = None
    while prev != s:  # nested emphasis, e.g. **_both_**
        prev = s
        s = _EMPHASIS.sub(r"\2", s)
    return " ".join(html.unescape(s).split())


def _is_delimiter(line: str, width: int) -> bool:
    """A GFM delimiter row: only pipes, hyphens, colons and spaces, one cell per
    header cell. Anything else means the line above was prose, not a header."""
    if "|" not in line and width != 1:
        return False
    cells = _split_row(line)
    return len(cells) == width and all(_DELIMITER_CELL.match(c) for c in cells)


def _read_text(path: str) -> str:
    """Decode the file as UTF-8 (BOM tolerated). Bad bytes are replaced, never fatal."""
    with open(path, "rb") as f:
        return f.read().decode("utf-8-sig", errors="replace")


def parse_markdown(path: str) -> PdfParse:
    """Parse a local Markdown file: every pipe table becomes a candidate results
    table, and the prose between tables is scanned for reported statistics."""
    lines = _read_text(path).splitlines()
    grids, prose = [], []
    cells_seen = 0
    fence = None  # the fence marker we are inside, if any
    i = 0
    while i < len(lines):
        line = lines[i]
        m = _FENCE.match(line)
        if fence is not None:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = None
            i += 1
            continue
        if m:
            fence = m.group(1)
            i += 1
            continue
        header = _split_row(line) if "|" in line else []
        if header and i + 1 < len(lines) and _is_delimiter(lines[i + 1], len(header)):
            grid = [header]
            i += 2
            while i < len(lines) and lines[i].strip() and "|" in lines[i] \
                    and not _FENCE.match(lines[i]):
                row = _split_row(lines[i])
                # GFM: short rows are padded, long rows truncated to the header width
                grid.append((row + [""] * len(header))[:len(header)])
                i += 1
            cells_seen += len(grid) * len(header)
            if cells_seen > MAX_MARKDOWN_CELLS:
                return PdfParse(path=path, n_pages=0, tables=[], stat_strings=[],
                                notes=[f"Markdown table cell limit ({MAX_MARKDOWN_CELLS}) "
                                       "exceeded; document not analyzed (no partial results kept)"])
            grid = _trim_grid(grid)
            if grid:
                grids.append(grid)
            continue
        prose.append(line)
        i += 1
    raw_tables = [(ti, grid) for ti, grid in enumerate(grids, start=1)]
    text = "\n".join(p.strip() for p in prose if p.strip())
    stats = _extract_stat_strings(text) if text else []
    return _finalize(path, raw_tables, stats, [],
                     n_pages=len(raw_tables), text_pages=1 if text else 0)
