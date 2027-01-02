"""Grid-residual dedup must match the CELL, not just the value.

_drop_duplicate_outliers suppressed a grid_residual flag whenever any other
point_outlier flag carried the same rounded value, even at a completely
different row/column. Two cells that happen to share a value (e.g. both
9.99) therefore lost the grid finding for the second cell.
"""
from anomalynerd.analyze import _drop_duplicate_outliers
from anomalynerd.model import Flag


def _flag(coords, value, mode, axis=None, at=None):
    detail = {"value": value, "mode": mode}
    if at is not None:
        detail["at"] = at
    return Flag(type="point_outlier", table="t", axis=axis, coords=coords,
                detail=detail, strength=8.0, support=1.0)


def test_same_value_different_cell_is_kept():
    cluster = _flag({"method": "A"}, 9.99, "vs_cluster", axis="setting", at=1.0)
    grid = _flag({"method": "B", "setting": 2.0}, 9.99, "grid_residual")
    out = _drop_duplicate_outliers([cluster, grid])
    assert grid in out and cluster in out


def test_same_cell_is_still_deduplicated():
    cluster = _flag({"method": "A"}, 9.99, "vs_cluster", axis="setting", at=1.0)
    grid = _flag({"method": "A", "setting": 1.0}, 9.99, "grid_residual")
    out = _drop_duplicate_outliers([cluster, grid])
    assert out == [cluster]


def test_categorical_same_cell_is_deduplicated():
    cat = _flag({"method": "A", "setting": "large"}, 9.99, "categorical",
                axis="setting", at="large")
    grid = _flag({"method": "A", "setting": "large"}, 9.99, "grid_residual")
    assert _drop_duplicate_outliers([cat, grid]) == [cat]
