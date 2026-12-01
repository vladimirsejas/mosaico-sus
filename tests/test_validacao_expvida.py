"""Validação externa com dados públicos; exige acesso ao FTP do DATASUS."""

import pytest

from mosaico_sus.expectativa import expectativa_de_vida


@pytest.mark.rede
def test_acre_2015_2019_compativel_com_resultado_publicado():
    linhas = expectativa_de_vida("AC", "2015-2019", "uf", sexo="1")
    acre = next(l for l in linhas if l["codigo"] == "12" and l["sexo"] == "1")
    assert abs(acre["e0"] - 72.1677) <= 0.05
