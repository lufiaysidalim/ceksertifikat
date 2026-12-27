from datetime import datetime, timedelta

from pemeriksa import riwayat

ORDER, SUB = "26.001-01", "26.001-01.01"


def data(status, cp="1"):
    return {SUB: [{"no": 10, "poin": "Nomor Seri", "status": status, "catatan": "x",
                   "ko": "-", "cp": cp, "ks": "2"}]}


def test_sembunyi_hapus_tampilkan(tmp_path, monkeypatch):
    monkeypatch.setattr(riwayat, "FOLDER", tmp_path / "laporan")
    riwayat.simpan(ORDER, data("BEDA"), [], datetime.now() - timedelta(days=100))
    riwayat.simpan(ORDER, data("BEDA"), [])
    t = riwayat.temuan(ORDER, data("BEDA"))
    riwayat.atur(t, "sembunyi")
    # berlaku untuk semua evaluasi yang temuannya sama
    assert all(riwayat.temuan(r["order"], r["data"]) == [] for r in riwayat.daftar())
    assert riwayat.terapkan(ORDER, data("BEDA"))[SUB][0]["status"] == "MANUAL"
    assert riwayat.pdf(riwayat.daftar()[0]).startswith(b"%PDF")
    # nilai berubah = temuan baru, tidak ikut tersembunyi
    assert len(riwayat.temuan(ORDER, data("BEDA", cp="9"))) == 1
    riwayat.atur(riwayat.tersembunyi(ORDER, data("BEDA")), None)
    assert len(riwayat.temuan(ORDER, data("BEDA"))) == 1
    riwayat.atur(t, "hapus")
    assert riwayat.temuan(ORDER, data("BEDA")) == [] == riwayat.tersembunyi(ORDER, data("BEDA"))
    assert riwayat.hapus_lama(90) == 1
    assert riwayat.hapus_lama(0) == 1


def test_urutkan():
    x = [("b", "2026-01-01"), ("a", "2026-02-01")]
    urut = lambda p: [o for o, _ in riwayat.urutkan(x, p, lambda i: i[0], lambda i: i[1])]
    assert [urut(p) for p in riwayat.URUTAN] == [["a", "b"], ["b", "a"], ["a", "b"], ["b", "a"]]


def test_nama_berkas_pdf(tmp_path, monkeypatch):
    monkeypatch.setattr(riwayat, "FOLDER", tmp_path / "laporan")
    assert riwayat.nama_bulan("2026-02") == "lapbul02februari2026"
    riwayat.simpan(ORDER, data("BEDA"), [], datetime(2026, 2, 3, 8, 0))
    ada = lambda: sorted(f.name for f in riwayat.FOLDER.glob("*.pdf"))
    assert ada() == sorted(["laporanorder26.001-01.pdf", "lapbul02februari2026.pdf", "rekaplaporanorder.pdf"])
    riwayat.hapus_lama(0)
    assert ada() == []


def test_gabung_order_sama(tmp_path, monkeypatch):
    monkeypatch.setattr(riwayat, "FOLDER", tmp_path / "laporan")
    baris = lambda status, catatan: [{"no": 10, "poin": "Nomor Seri", "status": status, "catatan": catatan,
                                      "ko": "-", "cp": "-", "ks": "-"}]
    s1, s2, s3 = (f"{ORDER}.0{i}" for i in (1, 2, 3))
    belum = lambda *s: [riwayat.BELUM + ", ".join(s)]
    riwayat.simpan(ORDER, {s1: baris("BEDA", "lama"), s2: baris("CEK", "tetap")}, belum(s3), datetime(2026, 11, 30, 8))
    riwayat.simpan(ORDER, {s1: baris("OK", "baru")}, belum(s2, s3), datetime(2026, 12, 2, 9))
    # sebelum digabung pun satu order hanya masuk satu bulan
    assert list(riwayat.bulan_order()) == ["2026-12"]
    assert not (riwayat.FOLDER / "lapbul11november2026.pdf").exists()
    assert riwayat.order_ganda() == [ORDER]
    assert riwayat.gabung() == [ORDER]
    [r] = riwayat.daftar()
    assert r["waktu"].startswith("2026-12-02")
    assert [r["data"][s][0]["catatan"] for s in (s1, s2)] == ["baru", "tetap"]
    assert r["masalah"] == belum(s3)
    assert riwayat.order_ganda() == [] == riwayat.gabung()
