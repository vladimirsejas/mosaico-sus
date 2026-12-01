import math

import pytest

from mosaico_sus.idades import NG, grupo_da_idade
from mosaico_sus.tabua import tabua_de_vida
from referencia_expvida import tabua


@pytest.mark.parametrize("sexo", ["1", "2"])
@pytest.mark.parametrize("multiplicador", [0.7, 1.0, 1.3])
def test_igual_referencia(sexo, multiplicador):
    py = [10000.0 * multiplicador * (0.88 ** i) for i in range(NG)]
    d = [max(1, int(p * (0.0005 + i * 0.001))) for i, p in enumerate(py)]
    esperado = tabua(d, py, sexo)
    obtido = tabua_de_vida(d, py, sexo)
    for chave, valor in esperado.items():
        assert obtido[chave] == pytest.approx(valor, abs=1e-12)


@pytest.mark.parametrize("idade,grupo", [(0, 0), (1, 1), (4, 1), (5, 2), (79, 16), (80, 17), (100, 17)])
def test_grupo_idade(idade, grupo):
    assert grupo_da_idade(idade) == grupo


def test_e0_em_faixa_razoavel():
    py = [100000.0 * (0.9 ** i) for i in range(NG)]
    d = [max(1, int(p * (0.001 + i * 0.001))) for i, p in enumerate(py)]
    r = tabua_de_vida(d, py, "1")
    assert 0 < r["e0"] < 120


def test_populacao_zero_retorna_none():
    py = [1000.0] * NG
    py[4] = 0
    assert tabua_de_vida([1] * NG, py, "1") is None


def test_obitos_zero_na_faixa_aberta_retorna_none():
    py = [1000.0] * NG
    d = [1] * NG
    d[-1] = 0
    assert tabua_de_vida(d, py, "1") is None
