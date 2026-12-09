"""Grupos de causas violentas: transporte, suicídios, agressões e homicídios."""

import pytest

from test_dbc import dbf_minimo
from mosaico_sus.causas import (
    CAUSAS, GRUPOS_COMPOSTOS, filtrar_por_causa, intervalo_da_causa,
    intervalos_da_causa, validar_causa,
)
from mosaico_sus.datasus import contar_obitos

CAMPOS = [("SEXO", "C", 1), ("IDADE", "C", 3), ("CODMUNRES", "C", 6), ("CAUSABAS", "C", 4)]
# Um óbito em cada código de interesse, todos homens de 25 anos (grupo 6).
CODIGOS = {
    "V01": "transporte", "V892": "transporte", "V99": "transporte",
    "X60": "suicidio", "X700": "suicidio", "X84": "suicidio",
    "X85": "agressao", "X954": "agressao", "Y09": "agressao",
    "Y22": "indeterminado_arma", "Y24": "indeterminado_arma",
    "Y35": "intervencao_legal",
    "Y10": "indeterminado_outro", "Y25": "indeterminado_outro",
    "Y36": "guerra", "W19": "queda", "I219": "infarto",
}
REGISTROS = [("1", "425", "120001", codigo) for codigo in CODIGOS]


def _contagens():
    dbf = dbf_minimo(CAMPOS, REGISTROS)
    return contar_obitos(dbf, preservar_causa=True)[0]


def _total(contagens, causa):
    return sum(filtrar_por_causa(contagens, causa).values())


def test_contagem_de_cada_grupo():
    contagens = _contagens()
    assert _total(contagens, "transporte") == 3
    assert _total(contagens, "suicidios") == 3
    assert _total(contagens, "agressoes") == 3
    # homicídios = agressões + indeterminados por arma de fogo + intervenção legal
    assert _total(contagens, "homicidios") == 3 + 2 + 1
    # indeterminados que não são por arma de fogo e guerra (Y36) ficam fora
    assert _total(contagens, "externas") == 16


def test_subgrupos_nao_se_sobrepoem():
    contagens = _contagens()
    soma = sum(_total(contagens, c) for c in ("transporte", "suicidios", "homicidios"))
    assert soma <= _total(contagens, "externas")
    assert _total(contagens, "transporte") + _total(contagens, "suicidios") + \
        _total(contagens, "homicidios") == 12


def test_homicidios_igual_a_soma_dos_intervalos():
    contagens = _contagens()
    soma = sum(_total(contagens, "%s-%s" % par) for par in GRUPOS_COMPOSTOS["homicidios"])
    assert _total(contagens, "homicidios") == soma


def test_grupos_antigos_nao_mudam():
    assert CAUSAS["externas"] == ("V01", "Y98")
    assert CAUSAS["neoplasias"] == ("C00", "D48")
    assert intervalos_da_causa("circulatorias") == [("I00", "I99")]
    assert intervalos_da_causa("I20-I25") == [("I20", "I25")]


def test_grupo_composto_e_valido_mas_nao_tem_intervalo_unico():
    validar_causa("homicidios")
    with pytest.raises(ValueError):
        intervalo_da_causa("homicidios")
    with pytest.raises(ValueError):
        validar_causa("homicidio")  # nome errado continua sendo rejeitado


def test_causa_eliminada_aceita_homicidios(monkeypatch, tmp_path):
    from test_causas import _ambiente
    exp = _ambiente(monkeypatch)
    linhas = exp.expectativa_de_vida("AC", "2015", "municipio", "2", pasta_cache=tmp_path,
                                     periodos_incompletos="incluir", causa="homicidios")
    # no ambiente de teste, o único óbito violento de mulher é X950 (agressão)
    assert linhas[0]["obitos_causa"] == 1
    assert linhas[0]["causa"] == "homicidios"
