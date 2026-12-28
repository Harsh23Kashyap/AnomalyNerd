"""Markdown input: GFM pipe tables are read exactly, prose is scanned for reported
statistics, fenced code is not mistaken for results, and no dependency is added."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from anomalynerd.markdown_ingest import parse_markdown            # noqa: E402
from anomalynerd.analyze_pdf import analyze_source, format_report  # noqa: E402
from anomalynerd.corpus_cli import SUPPORTED                       # noqa: E402

BASIC = """# Results

The study reports t(28)=2.40, p=.02 for the main effect.

| Method | RMSE |
|--------|------|
| ARIMA | 86.44 |
| MethodB | 48.72 |
| MethodC | 51.10 |
"""

FORMATTED = """Method | **Accuracy** | Note
:--- | ---: | :---:
**Ours** | `0.91` | see [paper](https://example.com) \\| appendix
Baseline | 0.83 | a<br>b
Short row | 0.80
"""

FENCED = """Example of the format (not results):

```markdown
| Method | RMSE |
|--------|------|
| Fake | 1.0 |
```

| Method | RMSE |
|--------|------|
| Real | 86.44 |
| Other | 48.72 |
| Third | 51.10 |
"""

NOT_A_TABLE = """Some prose with a | pipe | in it.
--- | ---
This delimiter row has fewer cells than the line above it claims.

| Only | Header |
|------|--------|
"""


def _write(tmp_path, body, name="paper.md"):
    p = tmp_path / name
    p.write_text(body, encoding="utf-8")
    return str(p)


def test_reads_a_simple_table(tmp_path):
    res = parse_markdown(_write(tmp_path, BASIC))
    usable = [t for t in res.tables if t.status in ("ok", "partial")]
    assert usable and any("RMSE" in (t.header or []) for t in usable)


def test_prose_statistics_are_collected(tmp_path):
    res = parse_markdown(_write(tmp_path, BASIC))
    assert any("t(28)" in s for s in res.stat_strings)


def test_end_to_end_statcheck_runs_on_prose(tmp_path):
    res = analyze_source(_write(tmp_path, BASIC))
    kinds = {s.kind for s in res.stat_findings}
    assert "statcheck" in kinds
    assert res.source_kind == "markdown"
    assert "Markdown document" in format_report(res)


def test_inline_formatting_and_escaped_pipes(tmp_path):
    res = parse_markdown(_write(tmp_path, FORMATTED))
    grid = res.tables[0].rows
    header = res.tables[0].header
    assert header == ["Method", "Accuracy", "Note"]
    flat = [c for row in grid for c in row]
    assert "Ours" in flat and "0.91" in flat
    assert any("paper | appendix" in c for c in flat)
    assert any(c == "a b" for c in flat)
    # a short body row is padded to the header width, not dropped or shifted
    assert any(row[0] == "Short row" and len(row) == 3 for row in grid)


def test_fenced_code_tables_are_not_results(tmp_path):
    res = parse_markdown(_write(tmp_path, FENCED))
    assert len(res.tables) == 1
    flat = [c for row in res.tables[0].rows for c in row]
    assert "Real" in flat and "Fake" not in flat


def test_mismatched_delimiter_is_not_a_table(tmp_path):
    res = parse_markdown(_write(tmp_path, NOT_A_TABLE))
    # the header-only table is reported (not silently dropped), the prose is not a table
    assert len(res.tables) == 1
    assert res.tables[0].status == "skipped"
    assert "too small" in res.tables[0].reason


def test_no_tables_is_reported_honestly(tmp_path):
    res = parse_markdown(_write(tmp_path, "# Notes\n\nNo results here yet.\n"))
    assert res.tables == []
    assert any("no tables" in n for n in res.notes)


def test_markdown_extensions_are_supported_everywhere(tmp_path):
    assert ".md" in SUPPORTED and ".markdown" in SUPPORTED
    res = analyze_source(_write(tmp_path, BASIC, name="paper.markdown"))
    assert res.source_kind == "markdown"
