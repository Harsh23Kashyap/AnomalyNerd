import pytest
from types import SimpleNamespace

from anomalynerd.arithmetic import arithmetic_checks

GOOD = "0.5 [0.1, 0.9]"


def T(cell):
    return SimpleNamespace(header=["Model", "Est"], rows=[["a", GOOD], ["b", cell]], name="t")


def kinds(cell):
    return [f.detail["kind"] for f in arithmetic_checks(T(cell))]


@pytest.mark.parametrize("cell", [
    "0.9 [\u22120.5, 0.2]",
    "\u22120.9 [\u22120.5, 0.2]",
    "2e-3 [5e-4, 1.5e-3]",
    "20.0% [10.1%, 14.0%]",
    "\u22120.9 (\u22120.5, 0.2)",
    "1.5E-2 [1E-3, 5E-3]",
    "95.0% [80.0%; 90.0%]",
])
def test_estimate_outside_interval_is_flagged_in_paper_notation(cell):
    assert kinds(cell) == ["estimate_outside_interval"]


@pytest.mark.parametrize("cell", [
    "\u22120.3 [\u22120.5, 0.2]",
    "1e-3 [5e-4, 1.5e-3]",
    "12.5% [10.1%, 14.0%]",
    "0.0 [\u22120.5, 0.2]",
    "\u22120.5 [\u22120.5, 0.2]",
])
def test_estimate_inside_interval_is_not_flagged_in_paper_notation(cell):
    assert kinds(cell) == []


def test_ascii_forms_still_work():
    assert kinds("0.9 [0.1, 0.5]") == ["estimate_outside_interval"]
    assert kinds("0.3 [0.1, 0.5]") == []
