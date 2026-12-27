import re
from pathlib import Path

from pemeriksa.versi import VERSI

AKAR = Path(__file__).parent.parent


def test_versi_sama_di_semua_berkas():
    html = (AKAR / "index.html").read_text(encoding="utf-8")
    nomor = VERSI.split()[1]
    assert set(re.findall(r"v b\d+\.\d+", html)) == {VERSI}
    assert set(re.findall(r"\?v=(b\d+\.\d+)", html)) == {nomor}
    assert f'const VERSI = "{nomor}";' in (AKAR / "app.js").read_text(encoding="utf-8")


def test_semua_modul_dimuat_versi_web():
    worker = (AKAR / "worker.js").read_text(encoding="utf-8")
    daftar = set(re.findall(r'"(\w+)"', worker.split("const MODUL = [")[1].split("]")[0]))
    assert daftar == {p.stem for p in (AKAR / "pemeriksa").glob("*.py")}
