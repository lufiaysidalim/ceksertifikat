from pemeriksa import aturan, cerapan


def test_keping_bernominal_sama_dipasangkan():
    r = lambda nilai, kode: {"nominal": 10000.0, "bintang": False, "nilai": nilai, "u": .015, "kelas": "M1", "kode": kode}
    cp = {"hasil": [r(9999.74, ""), r(9999.832, "A"), r(9999.957, "B")]}
    ks = {"tabel": [[["No.", "Kode", "Massa\nNominal\n(g)", "Massa\nKonvensional\n(g)", "Ketidakpastian\n(g)"],
                     ["1.", "A", "10000", "9999,832", "± 0,015"], ["2.", "B", "10000", "9999,957", "± 0,015"],
                     ["3.", "C", "10000", "9999,740", "± 0,015"]]]}
    titik = cerapan.banding_anak_timbangan(cp, ks)
    nilai = [(t[2], t[3]) for t in titik if t[0] == "N"]
    assert nilai == [(9999.74, "9999,740"), (9999.832, "9999,832"), (9999.957, "9999,957")]


def test_nama_disingkat_dan_urutan_bertukar():
    sama = aturan._orang_sama
    assert sama(aturan._orang("Happy K. Windu, S.T."), aturan._orang("Happy Kartika Windu, S.T."))
    assert sama(aturan._orang("Andhang Windarto / Angga Wijaya N P"),
                aturan._orang("Angga Wijaya Narwa Putra, S.T. / Andhang Windarto, S.T."))
    assert not sama(aturan._orang("Happy K. Windu"), aturan._orang("Happy Sari Windu"))
