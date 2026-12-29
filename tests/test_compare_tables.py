"""Compare two versions of a results table: what changed, and which
changes look like typos rather than new results. Rows align by key
column, columns by header, so reordering is not a change."""
import json

from anomalynerd.compare import compare_files, main

OLD = """method,accuracy,loss,note
ours,0.910,0.30,best
baseline,0.850,0.45,ok
ablation,0.880,0.40,ok
"""


def _write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return str(p)


def test_reordering_rows_and_columns_is_not_a_change(tmp_path):
    old = _write(tmp_path, "old.csv", OLD)
    new = _write(tmp_path, "new.csv", """loss,method,note,accuracy
0.40,ablation,ok,0.880
0.30,ours,best,0.910
0.45,baseline,ok,0.850
""")
    report = compare_files(old, new)
    assert report["changes"] == []
    assert report["summary"]["unchanged_cells"] == 9


def test_rounding_only_difference_is_not_a_change(tmp_path):
    old = _write(tmp_path, "old.csv", OLD)
    new = _write(tmp_path, "new.csv", OLD.replace("0.910", "0.91"))
    assert compare_files(old, new)["changes"] == []


def test_sign_flip_and_magnitude_jump_are_flagged_suspicious(tmp_path):
    old = _write(tmp_path, "old.csv", OLD)
    new = _write(tmp_path, "new.csv",
                 OLD.replace("0.30", "-0.30").replace("0.850", "8.50"))
    report = compare_files(old, new)
    kinds = {(c["row"], c["column"]): c["kind"] for c in report["changes"]}
    assert kinds[("ours", "loss")] == "sign_flip"
    assert kinds[("baseline", "accuracy")] == "magnitude_jump"
    assert report["summary"]["suspicious"] == 2


def test_ordinary_and_text_and_missing_changes(tmp_path):
    old = _write(tmp_path, "old.csv", OLD)
    new = _write(tmp_path, "new.csv",
                 OLD.replace("0.910", "0.920")
                    .replace("best", "tied")
                    .replace("0.40", ""))
    kinds = {(c["row"], c["column"]): c["kind"]
             for c in compare_files(old, new)["changes"]}
    assert kinds[("ours", "accuracy")] == "changed"
    assert kinds[("ours", "note")] == "text_changed"
    assert kinds[("ablation", "loss")] == "became_missing"


def test_added_and_removed_rows_and_columns(tmp_path):
    old = _write(tmp_path, "old.csv", OLD)
    new = _write(tmp_path, "new.csv", """method,accuracy,f1
ours,0.910,0.90
baseline,0.850,0.84
newmethod,0.930,0.92
""")
    report = compare_files(old, new)
    assert report["added_rows"] == ["newmethod"]
    assert report["removed_rows"] == ["ablation"]
    assert report["added_columns"] == ["f1"]
    assert report["removed_columns"] == ["loss", "note"]


def test_duplicate_key_is_an_error_not_a_silent_pick(tmp_path):
    old = _write(tmp_path, "old.csv", OLD)
    new = _write(tmp_path, "new.csv", OLD + "ours,0.999,0.10,dup\n")
    try:
        compare_files(old, new)
    except ValueError as exc:
        assert "duplicate" in str(exc)
    else:
        raise AssertionError("duplicate key accepted")


def test_explicit_key_column(tmp_path):
    old = _write(tmp_path, "old.csv", "dataset,method,acc\na,ours,0.9\n")
    new = _write(tmp_path, "new.csv", "dataset,method,acc\na,ours,0.8\n")
    report = compare_files(old, new, key="method")
    assert [(c["row"], c["column"]) for c in report["changes"]] == [
        ("ours", "acc")]


def test_cli_json_and_suspicious_exit_code(tmp_path, capsys):
    old = _write(tmp_path, "old.csv", OLD)
    same = _write(tmp_path, "same.csv", OLD)
    assert main([old, same, "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["changes"] == []

    flipped = _write(tmp_path, "flipped.csv", OLD.replace("0.30", "-0.30"))
    assert main([old, flipped]) == 1
    out = capsys.readouterr().out
    assert "sign_flip" in out and "ours" in out
