import re

import pytest

from pemeriksa.proses import langkah
from pemeriksa.util import ORDER, SUB


def test_format_nomor_order():
    for ya in ("27.001-01", "V27.001-01"):
        assert re.fullmatch(ORDER, ya)
    for bukan in ("27.001-1", "27001-01", "X27.001-01", "VV27.001-01", "27.001-01.01", "2a.001-01", ""):
        assert not re.fullmatch(ORDER, bukan), bukan
        with pytest.raises(ValueError, match="Format nomor order"):
            next(langkah(bukan, None, [], []))


def test_nomor_sub_dari_nama_file():
    for nama, hasil in (("CP V27.001-01.02.pdf", "V27.001-01.02"), ("CP_V27.001-01.02.pdf", "V27.001-01.02"),
                        ("REV27.001-01.02.pdf", "27.001-01.02"), ("27.001-01.02.pdf", "27.001-01.02")):
        assert re.search(SUB, nama)[0] == hasil
