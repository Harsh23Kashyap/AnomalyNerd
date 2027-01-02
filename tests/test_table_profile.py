import json, os, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from anomalynerd.profile import profile_rows, profile_csv_text

ROWS = [
 ["method","accuracy","split"],
 ["A","0.91","test"],["B","0.85","test"],["C","","dev"],["A","0.91","test"],
]

def test_shape_and_duplicate_rows():
    r = profile_rows(ROWS)
    assert r["rows"] == 4 and r["columns"] == 3 and r["duplicate_rows"] == 1

def test_numeric_column_stats():
    col = [c for c in profile_rows(ROWS)["column_profiles"] if c["name"]=="accuracy"][0]
    assert col["kind"] == "numeric" and col["missing"] == 1
    assert col["min"] == 0.85 and col["max"] == 0.91 and col["distinct"] == 2

def test_text_column_top_values():
    col = [c for c in profile_rows(ROWS)["column_profiles"] if c["name"]=="split"][0]
    assert col["kind"] == "text" and col["top_values"][0] == {"value":"test","count":3}

def test_percent_and_missing_tokens():
    r = profile_csv_text("m,score\nA,91%\nB,NA\nC,-\n")
    col = r["column_profiles"][1]
    assert col["kind"] == "numeric" and col["missing"] == 2 and col["max"] == 91.0

def test_empty_input():
    r = profile_rows([])
    assert r["rows"] == 0 and r["column_profiles"] == []

def test_cli_json(tmp_path):
    p = tmp_path / "t.csv"; p.write_text("a,b\n1,x\n2,y\n")
    root = os.path.join(os.path.dirname(__file__), "..")
    out = subprocess.run([sys.executable,"-m","anomalynerd.profile",str(p),"--json"], capture_output=True, text=True, cwd=root)
    assert out.returncode == 0 and json.loads(out.stdout)["rows"] == 2
