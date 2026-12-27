from pemeriksa.alat import FORM, VERSI_DATABASE, masa_berlaku
from pemeriksa.cerapan import JENIS
from pemeriksa.cerapan_alat import banding_bidur


def test_alat_baru_terdaftar():
    for nama in ("jangka_sorong", "bourje", "neraca", "bidur", "bath"):
        assert nama in JENIS and VERSI_DATABASE[nama]
    assert set(FORM.values()) <= set(VERSI_DATABASE)
    assert masa_berlaku("NERACA", "A") == 1 and masa_berlaku("ANAK TIMBANGAN", "M2") == 1
    assert masa_berlaku("HIGH TEMPERATURE CALIBRATION BATH", "") == 1


def test_bidur_nomor_seri_ganda_dipasangkan_berurutan():
    cp = {"hasil": [(23, 20000.16), (23, 20000.26)], "u": 0.11}
    ks = {"tabel": [[["23.", "23", "20000,16", "± 0,11", "24.", "23", "20000,16", "± 0,11"]]]}
    nilai = [t for t in banding_bidur(cp, ks) if t[0] == "N"]
    assert [(t[2], t[3]) for t in nilai] == [(20000.16, "20000,16"), (20000.26, "20000,16")]
