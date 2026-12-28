import json

import pytest

from pemeriksa import riwayat


def _data():
    return {"26.001-01.01": [{"no": n, "poin": "P", "status": "CEK", "catatan": f"c{n}",
                              "ko": "a", "cp": "b", "ks": "a"} for n in (13, 14)]}


def _ubah(order, data):
    t = riwayat.temuan(order, data)
    riwayat.atur(t[:1], "permanen")
    riwayat.ubah_catatan(t[1:], "narasi saya")


def test_kembali_ke_awal_hanya_order_itu(tmp_path, monkeypatch):
    monkeypatch.setattr(riwayat, "FOLDER", tmp_path)
    data = _data()
    for order in ("26.001-01", "26.002-01"):
        riwayat.simpan(order, data, [])
        _ubah(order, data)
    assert riwayat.jumlah_ubahan("26.001-01") == 2 and riwayat.jumlah_ubahan() == 4
    riwayat.kembalikan_awal("26.001-01")
    assert [x["catatan"] for x in riwayat.temuan("26.001-01", data)] == ["c13", "c14"]
    assert riwayat.jumlah_ubahan() == 2
    riwayat.kembalikan_awal()
    assert riwayat.jumlah_ubahan() == 0


def test_cadangkan_lalu_pulihkan(tmp_path, monkeypatch):
    monkeypatch.setattr(riwayat, "FOLDER", tmp_path / "a")
    data = _data()
    riwayat.simpan("26.001-01", data, [])
    _ubah("26.001-01", data)
    teks = riwayat.cadangan()
    sebelum = riwayat.temuan("26.001-01", data)

    monkeypatch.setattr(riwayat, "FOLDER", tmp_path / "b")  # komputer lain
    riwayat.simpan("26.002-01", data, [])
    assert riwayat.pulihkan(teks) == 1
    assert {r["order"] for r in riwayat.daftar()} == {"26.001-01", "26.002-01"}
    assert riwayat.temuan("26.001-01", data) == sebelum
    riwayat.pulihkan(teks, ganti=True)
    assert [r["order"] for r in riwayat.daftar()] == ["26.001-01"]
    assert (tmp_path / "b" / "laporanorder26.001-01.pdf").exists()
    assert not (tmp_path / "b" / "laporanorder26.002-01.pdf").exists()

    # file salah atau nakal: ditolak, data tidak berubah
    nakal = json.loads(teks)
    nakal["evaluasi"] = {"../x_y": next(iter(nakal["evaluasi"].values()))}
    for salah in ("bukan json", "{}", "[]", json.dumps(nakal)):
        with pytest.raises(ValueError):
            riwayat.pulihkan(salah, ganti=True)
    assert [r["order"] for r in riwayat.daftar()] == ["26.001-01"]
