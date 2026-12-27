"""Uji aturan dengan data rekaan (bukan data pelanggan)."""
import copy

import pytest

from pemeriksa.aturan import periksa
from pemeriksa.ekstrak import _di_kanan_atas
from pemeriksa.proses import jalankan

KO = {"order": "26.001-01", "tgl_order": "02-Jan-26", "pesanan": "A001",
      "pemilik": "UPTD CONTOH", "alamat": "Jl. Contoh No. 1",
      "alat": {1: {"nama": "Anak Timbangan Kelas F2", "merek": "ABC", "model": "-", "seri": "77",
                   "nominal": "10 kg", "jumlah": "1", "teknisi": ["Budi"], "penyelia": "Sari"}}}
CP = {"jenis": "anak_timbangan", "order": "26.001-01.01", "teks": "", "nama": "Anak Timbangan",
      "kelas": "F2", "merek": "ABC", "model": "-", "seri": "77", "nominal": "10 kg", "bahan": "",
      "tanggal": "1/5/2026", "lokasi": "Lab Massa", "suhu": "20.0 ± 1.0", "lembap": "50.0 ± 3.0",
      "standar": "F1 (NS: 12345)", "metode": "OIML R 111-1 (2004)", "telusur": "SI melalui BSML Regional II",
      "teknisi": ["Budi Santoso, S.T."], "penyelia": "Sari Dewi", "koef": "", "standar_id": ["12345"],
      "standar_kelas": "F1", "k": {"2"}, "jumlah_titik": 1, "versi": ["26.11.17"],
      "pengesahan": [{"hal": 1, "orang": [
          {"peran": "penguji", "nama": "Budi", "ketemu": True, "paraf": True, "tanggal": "06 Januari 2026"},
          {"peran": "penyelia", "nama": "Sari", "ketemu": True, "paraf": True, "tanggal": "08 January 2026"}]}],
      "hasil": [{"nominal": 10000, "bintang": False, "nilai": 10000.014, "u": 0.011, "k": "2"}]}
KS = {"no_sert": "1/PKTN.4.2/025/EX/01/2026", "no_sert_h2": "1/PKTN.4.2/025/EX/01/2026",
      "order": "26.001-01.01", "pesanan": "A001", "tgl_order": "02 Januari 2026", "nama": "ANAK TIMBANGAN",
      "merek": "ABC", "model": "-", "seri": "77", "nominal": "10 kg", "kelas": "F2", "bahan": "", "koef": "",
      "pemilik": "UPTD CONTOH", "alamat": "Jl. Contoh No. 1", "berlaku": "05 Januari 2028",
      "tgl_ttd": "09 Januari 2026", "metode": "OIML R 111-1, edisi 2004",
      "standar": "Anak Timbangan Standar Kelas F1 (NS: 12345)",
      "telusur": "Balai Standardisasi Metrologi Legal Regional II", "tanggal": "05 Januari 2026",
      "teknisi": "Budi Santoso, S.T.", "lokasi": "Laboratorium Massa", "suhu": "20,0 ± 1,0",
      "lembap": "50,0 ± 3,0", "k": "2", "logo_kan": True, "merah": [], "teks": "Massa (g)",
      "tabel": [[["Massa Nominal (g)", "Massa Konvensional (g)", "Ketidakpastian (g)"], ["10000", "10000,014", "± 0,011"]]]}


def tabel(nilai, u):
    return [[KS["tabel"][0][0], ["10000", nilai, u]]]


def temuan(**ubah):
    ks = copy.deepcopy(KS)
    ks.update(ubah)
    return {b["no"] for b in periksa("26.001-01.01", KO, CP, ks) if b["status"] != "OK" and b["status"] != "NA"}


def test_dokumen_benar_tanpa_temuan():
    assert temuan() == set()


def test_kesalahan_tertangkap():
    assert temuan(seri="78") == {10}
    assert temuan(pemilik="UPTD CONOTH") == {4}
    assert temuan(berlaku="05 Januari 2027") == {21}
    assert temuan(suhu="20,1 ± 1,0") == {19}
    assert temuan(tabel=tabel("10000,041", "± 0,011")) == {25}
    assert temuan(tabel=tabel("10000,014", "± 0,012")) == {26}
    assert temuan(logo_kan=False) == {30}
    assert temuan(merah=["hal 1: abc"]) == {31}
    assert temuan(teks="(g) verfikasi") == {32}


def test_kartu_order_wajib():
    with pytest.raises(ValueError):
        jalankan("26.001-01", None, [], [])


def test_logo_kan_boleh_bergeser():
    class Halaman:
        width, height = 595, 842

    def gambar(x, y, lebar=83, tinggi=50):
        return {"x0": x, "x1": x + lebar, "top": y, "bottom": y + tinggi, "width": lebar}

    assert all(_di_kanan_atas(gambar(x, y), Halaman) for x, y in [(445, 143), (380, 90), (500, 260)])
    assert not _di_kanan_atas(gambar(42, 25), Halaman)      # logo kop di kiri
    assert not _di_kanan_atas(gambar(420, 700), Halaman)    # tanda tangan di bawah
