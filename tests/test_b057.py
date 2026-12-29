from pemeriksa import cerapan


def cek(jenis, **isi):
    return cerapan._terisi(jenis, isi)


def test_bourje():
    hasil = {("Diameter", "1L"): 1, ("Kedalaman", "1L"): 1}
    assert not cek("bourje", hasil=hasil, unit=1, baris_ok=2)
    assert "2 unit" in cek("bourje", hasil=hasil, unit=2, baris_ok=2)
    assert "berisi 3" in cek("bourje", hasil=hasil, unit=1, baris_ok=3)


def test_neraca():
    teks = "NILAI SKALA\n1 0 2.3 84.2 ± 1.5 8.4 PASS\n2 1000 0.8 246 ± 13 24 PASS\nKETIDAKTETAPAN\n"
    lain = {("Ketidaktetapan", "1"): 1, ("Perbandingan Lengan", "1"): 1}
    assert not cek("neraca", teks=teks, hasil={("Nilai Skala", "0"): 1, ("Nilai Skala", "1000"): 1, **lain})
    assert "berisi 2" in cek("neraca", teks=teks, hasil={("Nilai Skala", "0"): 1, **lain})
    assert "tidak terbaca" in cek("neraca", teks=teks, hasil={("Nilai Skala", "0"): 1, ("Nilai Skala", "1000"): 1})


def test_mass_comparator():
    teks = "Standar Deviasi DI 0.0001 0.0002 #DIV/0!\nu E ± 0.000017 g\n"
    assert not cek("mass_comparator", teks=teks, hasil={"ulang": {1: 1, 2: 1}, "eks": {50: 1}})
    assert "berisi 2" in cek("mass_comparator", teks=teks, hasil={"ulang": {1: 1}, "eks": {50: 1}})
    assert "eksentrisitas" in cek("mass_comparator", teks=teks, hasil={"ulang": {1: 1, 2: 1}, "eks": {}})
