from pemeriksa.cerapan import _baris_uji_timbangan, _nol_tare

POLA = (r"(?<![\d.,])(\d+(?:[.,]\d+)?) ([\d.,]+) ([\d.,]+)(?: [\d.,]+ [\d.,]+)??"
        r" (-?\d+[.,]\d{2,4}) (-?\d+[.,]\d{2,4}) \d[.,]\d{7} [^\n]*?± ?([\d.,]+)")


def test_angka_tabel_sebelah_tidak_terbaca_sebagai_muatan():
    teks = "1000,001 0,000435 1 1 0,999 0,0000 -0,0010 0,0002687 0,0000018 2,01 ± 0,0064"
    assert _baris_uji_timbangan(POLA, teks) == [("1", "0,0000", "-0,0010", "0,0064")]


def test_zero_tidak_diuji():
    teks = "ACCURACY ZERO SETTING TEST\nXXXXX XXXXX XXXXX 610 609,999 0,01 0,01 0,0000"
    assert _nol_tare(teks) == (None, ("610", "0,0000"))
