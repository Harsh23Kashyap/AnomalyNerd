"""A CSV that is not UTF-8 must fail with a message that names the file and the fix.

Before this change the CLI printed only "Error: 'utf-8' codec can't decode byte ...", with no
file name and no hint, which is what an Excel export in Windows-1252 produces."""
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from anomalynerd.ingest import read_csv

GOOD_TAIL = b"\n2,3\n3,4\n4,5\n"
ROOT = Path(__file__).resolve().parent.parent

BAD_FILES = {
    "latin1_accent": b"name,score\ncaf\xe9,1" + GOOD_TAIL,
    "cp1252_smart_quote": b"name,score\n\x93a\x94,1" + GOOD_TAIL,
    "cp1252_euro": b"price\n\x80 10\n11\n12\n",
    "lone_continuation_byte": b"v\n\x80\n2\n3\n",
    "truncated_multibyte": b"v\n1\n2\n\xe2\x82",
    "bad_byte_in_header": b"na\xffme,score\nA,1\nB,2\nC,3\n",
    "utf16_le_no_bom": "id,v\n1,2\n".encode("utf-16-le"),
    "utf16_with_bom": "id,v\n1,2\n".encode("utf-16"),
    "invalid_after_many_rows": b"id,v\n" + b"".join(b"%d,%d\n" % (i, i) for i in range(500)) + b"x\xfe,1\n",
    "overlong_sequence": b"v\n\xc0\xaf\n2\n3\n",
}


def write(tmp_path, data, name="table.csv"):
    path = tmp_path / name
    path.write_bytes(data)
    return path


@pytest.mark.parametrize("label", sorted(BAD_FILES))
def test_read_csv_reports_non_utf8_with_file_name_and_fix(tmp_path, label):
    path = write(tmp_path, BAD_FILES[label])
    with pytest.raises(ValueError) as info:
        read_csv(str(path))
    message = str(info.value)
    assert str(path) in message
    assert "UTF-8" in message
    assert "codec can't decode" not in message


def test_error_is_not_a_unicode_error_chain(tmp_path):
    path = write(tmp_path, BAD_FILES["latin1_accent"])
    with pytest.raises(ValueError) as info:
        read_csv(str(path))
    assert not isinstance(info.value, UnicodeDecodeError)
    assert info.value.__cause__ is None


def test_cli_prints_the_file_name_and_hint(tmp_path):
    path = write(tmp_path, BAD_FILES["cp1252_smart_quote"], "export.csv")
    result = subprocess.run([sys.executable, "-m", "anomalynerd.cli", str(path)], cwd=ROOT,
                            capture_output=True, text=True)
    output = result.stdout + result.stderr
    assert "export.csv" in output
    assert "UTF-8" in output
    assert "codec can't decode" not in output
    assert "Traceback" not in output


@pytest.mark.parametrize("data", [
    "name,score\ncafé,1\nB,2\nC,3\nD,4\n".encode("utf-8"),
    "name,score\ncafé,1\nB,2\nC,3\nD,4\n".encode("utf-8-sig"),
    "名前,score\n東京,1\n大阪,2\n京都,3\n奈良,4\n".encode("utf-8"),
])
def test_valid_utf8_files_still_load(tmp_path, data):
    path = write(tmp_path, data)
    table = read_csv(str(path))
    assert len(table.rows) >= 3


def test_utf16_without_bom_is_reported_not_crashed(tmp_path):
    path = write(tmp_path, BAD_FILES["utf16_le_no_bom"], "utf16.csv")
    result = subprocess.run([sys.executable, "-m", "anomalynerd.cli", str(path)], cwd=ROOT,
                            capture_output=True, text=True)
    output = result.stdout + result.stderr
    assert "utf16.csv" in output
    assert "UTF-8" in output
    assert "Traceback" not in output
    assert "line contains NUL" not in output


def test_stray_nul_in_a_utf8_file_is_reported(tmp_path):
    path = write(tmp_path, b"id,v\n1,2\n2,\x003\n3,4\n4,5\n")
    with pytest.raises(ValueError, match="NUL"):
        read_csv(str(path))
