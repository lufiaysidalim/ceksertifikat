from datetime import date

from pemeriksa import aturan


def test_tahun_dari_nomor_order():
    assert aturan._tahun_order("26.156-25.17") == 2026
    assert aturan._tahun_order("V27.001-01.01") == 2027
    assert aturan._pada_tahun(date(2027, 11, 18), 2026) == date(2026, 11, 18)
    assert aturan._pada_tahun(date(2028, 2, 29), 2027) == date(2027, 2, 28)
