from pemeriksa import riwayat


def test_mundur_maju(tmp_path, monkeypatch):
    monkeypatch.setattr(riwayat, "FOLDER", tmp_path)
    data = {"26.001-01.01": [{"no": n, "poin": "P", "status": "CEK", "catatan": f"c{n}",
                              "ko": "a", "cp": "b", "ks": "a"} for n in (13, 14)]}
    riwayat.simpan("26.001-01", data, [])

    def lihat():
        return ([x["catatan"] for x in riwayat.temuan("26.001-01", data)],
                len(riwayat.tersembunyi("26.001-01", data)), len(riwayat.terhapus("26.001-01", data)))
    awal = lihat()
    t = riwayat.temuan("26.001-01", data)
    riwayat.atur(t[:1], "sembunyi")
    satu = lihat()
    riwayat.atur(t[:1], "sembunyi")  # tidak ada yang berubah: bukan langkah baru
    riwayat.ubah_catatan(t[1:], "narasi")
    dua = lihat()
    riwayat.kembalikan_awal("26.001-01")
    assert lihat() == awal and riwayat.jumlah_jejak("26.001-01") == {"mundur": 3, "maju": 0}

    for harap in (dua, satu, awal):
        riwayat.geser("26.001-01", "mundur")
        assert lihat() == harap
    assert riwayat.jumlah_jejak("26.001-01") == {"mundur": 0, "maju": 3}
    assert riwayat.geser("26.001-01", "mundur") == []
    riwayat.geser("26.001-01", "maju")
    assert lihat() == satu
    riwayat.atur(riwayat.temuan("26.001-01", data), "hapus")  # perubahan baru: "setelahnya" hilang
    assert riwayat.jumlah_jejak("26.001-01") == {"mundur": 2, "maju": 0}
