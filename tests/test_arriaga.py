import pytest

from mosaico_sus.idades import NG, ROTULOS
from mosaico_sus.tabua import tabua_de_vida
from mosaico_sus.arriaga import decompor


def dados(fator):
    py = [100000.0 * (0.9 ** i) for i in range(NG)]
    d = [max(1, int(p * (0.001 + i * 0.001) * fator)) for i, p in enumerate(py)]
    return d, py


def test_contribuicoes_somam_diferenca_e0():
    da, pa = dados(1.0)
    db, pb = dados(1.15)
    a = tabua_de_vida(da, pa, "1")
    b = tabua_de_vida(db, pb, "1")
    partes = decompor(a, b)
    assert sum(x["contribuicao"] for x in partes) == pytest.approx(b["e0"] - a["e0"], abs=1e-9)
    assert [x["faixa"] for x in partes] == ROTULOS


def test_tabua_igual_da_zero():
    d, py = dados(1.0)
    a = tabua_de_vida(d, py, "2")
    partes = decompor(a, a)
    assert all(x["contribuicao"] == 0 for x in partes)
