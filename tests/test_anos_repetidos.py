"""Problema 2 da auditoria: anos repetidos são rejeitados explicitamente."""
import pytest

from mosaico_sus.expectativa import _anos, expectativa_de_vida, procedencia


def test_anos_repetidos_sao_rejeitados():
    with pytest.raises(ValueError, match="anos repetidos: 2015"):
        _anos([2015, 2015])
    with pytest.raises(ValueError, match="2015, 2016"):
        _anos([2016, 2015, 2016, 2015, 2017])


def test_formas_validas_nao_mudam():
    assert _anos("2015-2017") == (2015, 2016, 2017)
    assert _anos("2015") == (2015,)
    assert _anos([2017, 2015]) == (2017, 2015)
    assert _anos(("2015", 2016)) == (2015, 2016)


def test_rejeicao_antes_de_baixar(monkeypatch, tmp_path):
    from mosaico_sus import expectativa

    def nao_baixa(*args, **kwargs):
        raise AssertionError("não deveria baixar nada")

    monkeypatch.setattr(expectativa, "_ler_cache", nao_baixa)
    with pytest.raises(ValueError, match="anos repetidos"):
        expectativa_de_vida("AC", [2015, 2015], "uf", pasta_cache=tmp_path)


def test_procedencia_tambem_rejeita():
    with pytest.raises(ValueError, match="anos repetidos"):
        procedencia("AC", [2019, 2019], "uf")
