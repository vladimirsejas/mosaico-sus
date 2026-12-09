"""Problema 3 da auditoria: validação explícita da entrada da tábua de vida."""
import math

import pytest

from mosaico_sus.idades import NG
from mosaico_sus.tabua import tabua_de_vida

PY = [10000.0 * (0.9 ** i) for i in range(NG)]
D = [max(1, int(p * (0.001 + i * 0.001))) for i, p in enumerate(PY)]


def _troca(lista, indice, valor):
    nova = list(lista)
    nova[indice] = valor
    return nova


@pytest.mark.parametrize("valor,trecho", [
    (float("nan"), "NaN"), (math.inf, "infinito"), (-math.inf, "infinito"),
    (-1, "não podem ser negativos"), (None, "não é numérico"), ("3", "não é numérico"),
    (True, "não é numérico"),
])
def test_obitos_invalidos(valor, trecho):
    with pytest.raises(ValueError, match=r"obitos\[5\].*" + trecho):
        tabua_de_vida(_troca(D, 5, valor), PY, "1")


@pytest.mark.parametrize("valor,trecho", [
    (float("nan"), "NaN"), (math.inf, "infinito"), (-10.0, "população não pode ser negativa"),
    (None, "não é numérico"),
])
def test_pessoas_ano_invalidas(valor, trecho):
    with pytest.raises(ValueError, match=r"pessoas_ano\[3\].*" + trecho):
        tabua_de_vida(D, _troca(PY, 3, valor), "2")


def test_populacao_zero_continua_none():
    assert tabua_de_vida(D, _troca(PY, 0, 0), "1") is None
    assert tabua_de_vida(D, _troca(PY, NG - 1, 0.0), "1") is None


def test_entrada_valida_nao_muda():
    a = tabua_de_vida(D, PY, "1")
    b = tabua_de_vida([float(x) for x in D], PY, "1")
    assert a["e0"] == b["e0"] and 0 < a["e0"] < 120


def test_faixa_final_90_tambem_valida():
    py90 = [1000.0] * 20
    with pytest.raises(ValueError, match="NaN"):
        tabua_de_vida(_troca([1] * 20, 19, float("nan")), py90, "1", faixa_final=90)
