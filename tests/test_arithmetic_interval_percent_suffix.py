"""Regression coverage for percent units printed after an interval."""
from types import SimpleNamespace

import pytest

from anomalynerd.arithmetic import arithmetic_checks


@pytest.mark.parametrize(("printed", "outside"), [
    ("0.50 [10, 14]%", True),
    ("0.12 [10, 14]%", False),
    ("18 (10, 14) %", True),
    ("12% (10; 14)%", False),
    ("0.50 [10%, 14%]", True),
    ("0.12 [10%, 14%]", False),
    ("20 [10, 14]", True),
    ("12 [10, 14]", False),
    ("0.1 [0.05, 0.2]", False),
    ("5 [10, 14]%%", False),
])
def test_interval_suffix_units(printed, outside):
    table = SimpleNamespace(
        header=["Model", "Est"],
        rows=[["a", "0.5 [0.1, 0.9]"], ["b", printed]],
        name="test",
    )
    found = [
        flag for flag in arithmetic_checks(table)
        if flag.detail["kind"] == "estimate_outside_interval"
    ]
    assert bool(found) is outside
    if outside:
        assert len(found) == 1
