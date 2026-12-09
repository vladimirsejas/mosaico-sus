import pytest

from test_dbc import dbf_minimo
from mosaico_sus.causas import (
    filtrar_por_causa, prefixo_da_causa, tamanho_da_causa, validar_causa,
)
from mosaico_sus.datasus import contar_obitos
from test_causas import _ambiente

CAMPOS = [("SEXO", "C", 1), ("IDADE", "C", 3), ("CODMUNRES", "C", 6), ("CAUSABAS", "C", 4)]
REGISTROS = [
    ("1", "400", "120001", "B342"),
    ("1", "400", "120001", "B342"),
    ("1", "400", "120001", "B341"),
    ("1", "400", "120001", "B349"),
    ("1", "400", "120001", "U071"),
    ("1", "400", "120001", "I219"),
]


def _contagens(tamanho):
    dbf = dbf_minimo(CAMPOS, REGISTROS)
    return contar_obitos(dbf, preservar_causa=True, tamanho_causa=tamanho)[0]


def test_prefixo_de_quatro_caracteres_pega_so_a_subcategoria():
    c = _contagens(4)
    assert filtrar_por_causa(c, "B342") == {("120001", "1", 0): 2}
    assert filtrar_por_causa(c, "b342") == {("120001", "1", 0): 2}
    assert filtrar_por_causa(c, "U071") == {("120001", "1", 0): 1}


def test_prefixo_de_tres_caracteres_e_intervalo_dao_o_mesmo_resultado():
    c3, c4 = _contagens(3), _contagens(4)
    esperado = {("120001", "1", 0): 4}
    assert filtrar_por_causa(c3, "B34") == esperado
    assert filtrar_por_causa(c4, "B34") == esperado
    assert filtrar_por_causa(c3, "B34-B34") == esperado
    assert filtrar_por_causa(c4, "B34-B34") == esperado


def test_padrao_de_tres_caracteres_nao_mudou():
    c = _contagens(3)
    assert ("120001", "1", 0, "B34") in c
    dbf = dbf_minimo(CAMPOS, REGISTROS)
    assert contar_obitos(dbf, preservar_causa=True)[0] == c
    assert filtrar_por_causa(c, "circulatorias") == {("120001", "1", 0): 1}


def test_validacao_e_tamanho():
    assert tamanho_da_causa("B342") == 4
    assert tamanho_da_causa("B34") == 3
    assert tamanho_da_causa("I00-I99") == 3
    assert tamanho_da_causa("neoplasias") == 3
    assert prefixo_da_causa("neoplasias") is None
    validar_causa("B342")
    validar_causa("I00-I99")
    for invalida in ("xyz", "B3", "B3421", "42B", "J99-J00"):
        with pytest.raises(ValueError):
            validar_causa(invalida)


def test_expectativa_de_vida_com_prefixo_de_quatro_caracteres(monkeypatch, tmp_path):
    exp = _ambiente(monkeypatch)       # registros sintéticos incluem I219 e I10
    linhas = exp.expectativa_de_vida("AC", "2015", "municipio", "1", pasta_cache=tmp_path, periodos_incompletos="incluir",
                                     causa="I219")
    assert linhas[0]["obitos_causa"] == 1
    assert linhas[0]["obitos"] == 5
    tres = exp.expectativa_de_vida("AC", "2015", "municipio", "1", pasta_cache=tmp_path, periodos_incompletos="incluir",
                                   causa="I21")
    assert tres[0]["obitos_causa"] == 1
