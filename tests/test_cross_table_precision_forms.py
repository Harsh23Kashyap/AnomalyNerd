"""Cross-table rounding tolerance must match the cell forms ingest accepts.

_parse_number reads magnitude suffixes ("1.5M" -> 1500000) and the unicode
minus ("-1.61" with U+2212). _rounding_tolerance ignored both: "1.5M" got
a tolerance of 0.05 instead of 50000, so "1.5M" vs "1.54M" (consistent at
the printed precision) was flagged as a contradiction; and a unicode-minus
cell got tolerance 0.5 instead of 0.005, so a real contradiction between
the unicode-minus forms of -1.61 and -1.83 was missed.
"""
from anomalynerd.model import TidyTable, Axis
from anomalynerd.cross_table import find_cross_table_inconsistencies, _rounding_tolerance


def mk(name, rows):
    return TidyTable(name, {"method": Axis("method", "unordered_cat")},
                     "method", "params", False, rows)


def test_magnitude_suffix_tolerance_scales():
    assert _rounding_tolerance("1.5M", 1500000.0) == 50000.0
    assert _rounding_tolerance("1.54M", 1540000.0) == 5000.0
    assert _rounding_tolerance("300K", 300000.0) == 500.0
    assert _rounding_tolerance("2B", 2000000000.0) == 500000000.0


def test_magnitude_suffix_consistent_values_not_flagged():
    a = mk("t1", [{"method": "A", "value": 1500000.0, "_raw": "1.5M"},
                  {"method": "B", "value": 2000000.0, "_raw": "2.0M"}])
    b = mk("t2", [{"method": "A", "value": 1540000.0, "_raw": "1.54M"},
                  {"method": "B", "value": 2000000.0, "_raw": "2.0M"}])
    flags, _ = find_cross_table_inconsistencies([a, b])
    assert flags == []


def test_magnitude_suffix_real_contradiction_still_flagged():
    a = mk("t1", [{"method": "A", "value": 1500000.0, "_raw": "1.5M"},
                  {"method": "B", "value": 2000000.0, "_raw": "2.0M"}])
    b = mk("t2", [{"method": "A", "value": 1900000.0, "_raw": "1.9M"},
                  {"method": "B", "value": 2000000.0, "_raw": "2.0M"}])
    flags, _ = find_cross_table_inconsistencies([a, b])
    assert len(flags) == 1


def test_unicode_minus_tolerance_and_flag():
    assert _rounding_tolerance("\u22121.61", -1.61) == 0.005
    a = mk("t1", [{"method": "A", "value": -1.61, "_raw": "\u22121.61"},
                  {"method": "B", "value": -2.0, "_raw": "\u22122.00"}])
    b = mk("t2", [{"method": "A", "value": -1.83, "_raw": "\u22121.83"},
                  {"method": "B", "value": -2.0, "_raw": "\u22122.00"}])
    flags, _ = find_cross_table_inconsistencies([a, b])
    assert len(flags) == 1
