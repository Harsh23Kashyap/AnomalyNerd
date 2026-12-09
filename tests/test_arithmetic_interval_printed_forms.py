import pytest
from types import SimpleNamespace

from anomalynerd.arithmetic import arithmetic_checks

GOOD = "0.5 [0.1, 0.9]"


def T(cell):
    return SimpleNamespace(header=["Model", "Est"], rows=[["a", GOOD], ["b", cell]], name="t")


def kinds(cell):
    return [f.detail["kind"] for f in arithmetic_checks(T(cell))]


@pytest.mark.parametrize("cell", [
    "\uFF0D0.9 [\uFF0D0.5, 0.2]",      # fullwidth minus, outside below
    "1,500 [1,200, 1,300]",           # thousands separators, outside above
    "1,500.0 [1,200.0, 1,300.0]",     # thousands with decimals, outside
    "1,9 [1,2, 1,8]",                 # decimal commas, outside
    "0.50 [10%, 14%]",                # percent dropped on the estimate: 50% is outside
    "0.09 [10%, 14%]",                # 9% is outside below
    "1,9 [1,2; 1,8]",                 # decimal commas with a semicolon separator
])
def test_estimate_outside_interval_is_flagged_in_more_printed_forms(cell):
    assert kinds(cell) == ["estimate_outside_interval"]


@pytest.mark.parametrize("cell", [
    "\uFF0D0.3 [\uFF0D0.5, 0.2]",     # fullwidth minus, inside
    "1,250 [1,200, 1,300]",           # thousands separators, inside
    "1,250.5 [1,200.0, 1,300.0]",     # thousands with decimals, inside
    "1,5 [1,2, 1,8]",                 # decimal commas, inside
    "0.12 [10%, 14%]",                # percent dropped on the estimate: 12% is inside
    "0.10 [10%, 14%]",                # exactly the lower bound
    "12.5% [10%, 14%]",               # percent on both sides still works
])
def test_estimate_inside_interval_is_not_flagged_in_more_printed_forms(cell):
    assert kinds(cell) == []


def test_plain_and_earlier_forms_still_behave():
    assert kinds("0.9 [0.1, 0.5]") == ["estimate_outside_interval"]
    assert kinds("0.3 [0.1, 0.5]") == []
    assert kinds("20.0% [10.1%, 14.0%]") == ["estimate_outside_interval"]
    assert kinds("not an interval") == []


def test_unrelated_cells_are_not_misread():
    assert kinds("7") == []
    assert kinds("[10, 14]") == []
