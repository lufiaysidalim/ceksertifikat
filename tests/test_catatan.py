from pemeriksa import kuhpv, riwayat, sorot


def _data():
    return {"26.001-01.01": [{"no": 13, "poin": "Bahan", "status": "CEK", "catatan": "Bahan tidak sama.",
                              "ko": "Baja", "cp": "Kuningan", "ks": "Baja"}]}


def test_catatan_diubah_dipakai_di_semua(tmp_path, monkeypatch):
    monkeypatch.setattr(riwayat, "FOLDER", tmp_path)
    data = _data()
    riwayat.simpan("26.001-01", data, [])
    t = riwayat.temuan("26.001-01", data)
    riwayat.ubah_catatan(t, "Bahan di cerapan perlu diperbaiki.")

    baru = riwayat.temuan("26.001-01", data)
    assert baru[0]["catatan"] == "Bahan di cerapan perlu diperbaiki."
    assert baru[0]["asli"] == "Bahan tidak sama." and baru[0]["kunci"] == t[0]["kunci"]
    baris = riwayat.terapkan("26.001-01", data)["26.001-01.01"]
    assert baris[0]["catatan"] == baru[0]["catatan"]
    assert sorot.siapkan(baris)[0]["sorot"] == sorot.siapkan(data["26.001-01.01"])[0]["sorot"]
    assert kuhpv.keterangan(baru) == ["Bahan: Bahan di cerapan perlu diperbaiki."]

    # sembunyikan lalu tampilkan lagi: narasi tetap
    riwayat.atur(baru, "sembunyi")
    assert riwayat.tersembunyi("26.001-01", data)[0]["catatan"] == baru[0]["catatan"]
    riwayat.atur(baru, None)
    riwayat.ubah_catatan(baru, "")
    assert riwayat.temuan("26.001-01", data) == t
