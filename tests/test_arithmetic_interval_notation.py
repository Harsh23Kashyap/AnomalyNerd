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


@pytest.mark.parametrize("cell", [
    "\uff0d0.9 [\uff0d0.5, 0.2]",          # fullwidth minus
    "\uff11\uff12.\uff15% [\uff11\uff10.\uff11%, \uff11\uff14.\uff10%]",  # fullwidth digits/percent, inside -> no flag below
    "1,234 [1,000, 1,100]",               # thousands separators, outside
    "12,345.6 [10,000, 12,000]",
    "0.20 [10.1%, 14.0%]",                # proportion estimate, percent bounds
    "20.0% [0.101, 0.140]",               # percent estimate, proportion bounds
])
def test_followup_notations_flagged_or_not(cell):
    expect = [] if cell.startswith("\uff11") else ["estimate_outside_interval"]
    assert kinds(cell) == expect


@pytest.mark.parametrize("cell", [
    "\uff0d0.3 [\uff0d0.5, 0.2]",
    "1,050 [1,000, 1,100]",
    "0.125 [10.1%, 14.0%]",
    "12.5% [0.101, 0.140]",
    "20% [10, 30]",                       # percent points, unsigned bounds > 1
    "0.5 [0.1, 0.9]",                     # bound comma is not a thousands separator
])
def test_followup_notations_inside_not_flagged(cell):
    assert kinds(cell) == []


@pytest.mark.parametrize("cell", [
    "\uff10.\uff19 \uff3b\uff10.\uff11, \uff10.\uff15\uff3d",                     # fullwidth digits and brackets, outside
    "\uff10.9 \uff3b\uff10.1\uff05, \uff10.5\uff05\uff3d",                        # fullwidth percent bounds, outside
    "\uff10.20 \uff3b\uff11\uff10.\uff11\uff05, \uff11\uff14.\uff10\uff05\uff3d",  # fullwidth percent/proportion mix, outside
])
def test_fullwidth_forms_are_flagged_when_outside(cell):
    assert kinds(cell) == ["estimate_outside_interval"]


def test_fullwidth_percent_proportion_mix_inside_is_not_flagged():
    assert kinds("\uff10.125 \uff3b\uff11\uff10.\uff11\uff05, \uff11\uff14.\uff10\uff05\uff3d") == []
