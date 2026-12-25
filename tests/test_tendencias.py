"""Tendência anual: valores de referência calculados à mão."""
import math

import pytest

from sintetico_sus import instalar
from mosaico_sus.tendencias import estimar, reta, tendencias

ANOS = [2015, 2016, 2017, 2018, 2019]


def test_reta_calculada_a_mao():
    # x centrado -2..2; y = 1,2,2,4,5: b = 10/10 = 1; resíduos .2,.2,-.8,.2,.2; SQR = 0,8
    b, inf, sup = reta(ANOS, [1, 2, 2, 4, 5])
    erro = math.sqrt(0.8 / 3 / 10)
    assert b == pytest.approx(1.0)
    assert inf == pytest.approx(1 - 3.182 * erro) and sup == pytest.approx(1 + 3.182 * erro)


def test_variacao_percentual_anual_exata():
    r = estimar(ANOS, [100 * 0.95 ** i for i in range(5)], True)
    assert r["variacao_anual"] == pytest.approx(-5.0) and r["classificacao"] == "caindo"
    assert r["ic_inf"] == pytest.approx(-5.0) and r["ic_sup"] == pytest.approx(-5.0)


def test_classificacoes():
    assert estimar(ANOS, [70, 71, 72, 73, 74], False)["classificacao"] == "subindo"
    assert estimar(ANOS, [70, 72, 69, 73, 70], False)["classificacao"] == "sem tendência distinguível"


@pytest.mark.parametrize("anos,valores,logaritmo,trecho", [
    (ANOS[:4], [1, 2, 3, 4], False, "menos de 5 anos"),
    (ANOS, [1, 2, None, 4, 5], False, "suprimido"),
    (ANOS, [1, 2, 0, 4, 5], True, "taxa zero em 2017"),
])
def test_nao_estima_e_explica(anos, valores, logaritmo, trecho):
    r = estimar(anos, valores, logaritmo)
    assert r["variacao_anual"] is None and r["classificacao"] == "não estimada"
    assert trecho in r["motivo"]


def test_serie_anual_de_um_municipio(monkeypatch, tmp_path):
    populacao = {("120040", s): 10000 for s in ("1", "2")}
    obitos = {("120040", s, g, "I219"): 10 for s in ("1", "2") for g in range(18)}
    instalar(monkeypatch, [("120040", "12", "1200")], populacao, obitos)
    serie, resumo = tendencias("AC", "2015-2019", "municipio", "0", pasta_cache=tmp_path,
                               padrao=[1.0] * 18)
    assert [l["ano"] for l in serie] == ANOS
    # 20 óbitos em 20 mil pessoas por faixa: taxa de 100 por 100 mil todos os anos.
    assert serie[0]["taxa_padronizada"] == pytest.approx(100.0)
    taxa = [l for l in resumo if l["indicador"] == "taxa_padronizada"][0]
    assert taxa["variacao_anual"] == pytest.approx(0, abs=1e-9)
    assert taxa["classificacao"] == "sem tendência distinguível"
    assert "autocorrelação" in taxa["avisos"] and "pandemia" not in taxa["avisos"]
