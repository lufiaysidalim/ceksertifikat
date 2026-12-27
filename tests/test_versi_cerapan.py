from pemeriksa import alat


def test_cek_versi(monkeypatch):
    monkeypatch.setitem(alat.VERSI_DATABASE, "bejana", ["26.01.01", "26.07.16"])
    cek = lambda *v: alat.cek_versi("bejana", list(v))
    assert cek("26.07.16") == (True, "")
    for versi, kata in (("26.01.01", "Versi lama"), ("27.01.05", "LEBIH BARU"), ("25.12.30", "LEBIH LAMA"),
                        ("26.03.03", "TIDAK SESUAI")):
        sesuai, catatan = cek(versi)
        assert not sesuai and kata in catatan
    assert not cek()[0]
    assert alat.cek_versi("thermohygro", ["26.01.06"])[0] and not alat.cek_versi("thermohygro", [])[0]


def test_tabel_menampilkan_versi_terbaru(monkeypatch):
    monkeypatch.setitem(alat.VERSI_DATABASE, "bejana", ["26.07.16", "27.02.01"])
    versi = {a["nama"]: a["versi"] for a in alat.daftar()}
    assert versi["bejana ukur"] == "27.02.01"
    assert versi["labu ukur"] == versi["gelas ukur"] == "26.01.26"
    assert versi["jangka sorong"] == "26.06.10" and versi["thermohygro"] == "26.01.06"
