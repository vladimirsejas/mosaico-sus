"""Morte prematura 30-70: conta feita à mão pela fórmula da OMS."""
import pytest

from sintetico_sus import instalar
from mosaico_sus.idades import NG
from mosaico_sus.prematura import FAIXAS, morte_prematura, probabilidade_30_70


def test_formula_da_oms_a_mao():
    # m = 0,01 nas 8 faixas: q = 0,05 / 1,025; P = 1 - (1 - q)^8
    assert list(FAIXAS) == list(range(7, 15))  # 30-34 a 65-69
    obitos, pessoas = [10] * NG, [1000] * NG
    assert probabilidade_30_70(obitos, pessoas) == pytest.approx(1 - (1 - 0.05 / 1.025) ** 8)
    # Fora de 30-69 nada muda o resultado.
    obitos[0] = obitos[17] = 999
    assert probabilidade_30_70(obitos, pessoas) == pytest.approx(1 - (1 - 0.05 / 1.025) ** 8)
    assert probabilidade_30_70(obitos, [0] * NG) is None


def test_codigos_das_quatro_doencas(monkeypatch, tmp_path):
    populacao = {("120040", s): 10000 for s in ("1", "2")}
    causas = ("I219", "C509", "E119", "J449",      # entram
              "C970", "D480", "E150", "J180", "J990", "X954")  # só C97 entra
    obitos = {("120040", "1", g, c): 2 for g in range(7, 15) for c in causas}
    instalar(monkeypatch, [("120040", "12", "1200")], populacao, obitos)
    linhas = morte_prematura("AC", "2022-2024", "uf", "1", pasta_cache=tmp_path)
    todas, dcnt = linhas
    assert todas["obitos_30_69"] == 3 * 8 * 2 * 10
    assert dcnt["obitos_30_69"] == 3 * 8 * 2 * 5  # I21, C50, E11, J44 e C97
    m = 10 / 10000
    assert dcnt["probabilidade"] == pytest.approx(1 - (1 - 5 * m / (1 + 2.5 * m)) ** 8)
    assert dcnt["probabilidade_ic_inf"] < dcnt["probabilidade"] < dcnt["probabilidade_ic_sup"]
