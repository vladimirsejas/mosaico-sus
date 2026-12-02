"""Faixa final aberta em 90 e mais, com os insumos do EXPVIDA (ampliação).

Os números em dados_expvida_ampliacao_brasil_2019.csv são os óbitos declarados do
SIM de 2019 (Brasil, sem correção de sub-registro) e as pessoas-ano usadas pela
ampliação do EXPVIDA (POPSVS com o 80+ repartido em 80-84, 85-89 e 90+ pelas
proporções da projeção do IBGE de 2024). Resultados esperados da tabua() de
calazans_ampliacao.py: e0 = 73,0972 (homens) e 79,7631 (mulheres).
"""

import csv
from pathlib import Path

import pytest

from mosaico_sus.idades import NG_90
from mosaico_sus.tabua import tabua_de_vida

ARQUIVO = Path(__file__).with_name("dados_expvida_ampliacao_brasil_2019.csv")
ESPERADO = {"1": 73.0972, "2": 79.7631}


def _carregar(sexo):
    with open(ARQUIVO, encoding="utf-8") as f:
        linhas = [r for r in csv.DictReader(f) if r["sexo"] == sexo]
    return [float(r["obitos"]) for r in linhas], [float(r["pessoas_ano"]) for r in linhas]


@pytest.mark.parametrize("sexo", ["1", "2"])
def test_e0_com_faixa_90_bate_com_expvida_ampliacao(sexo):
    d, py = _carregar(sexo)
    assert len(d) == NG_90 == 20
    t = tabua_de_vida(d, py, sexo, faixa_final=90)
    assert abs(t["e0"] - ESPERADO[sexo]) < 0.001


@pytest.mark.parametrize("sexo", ["1", "2"])
def test_padrao_continua_18_faixas_e_e0_80_nao_muda(sexo):
    d, py = _carregar(sexo)
    d18 = d[:17] + [sum(d[17:])]
    p18 = py[:17] + [sum(py[17:])]
    padrao = tabua_de_vida(d18, p18, sexo)
    assert len(padrao["l"]) == 18
    longa = tabua_de_vida(d, py, sexo, faixa_final=90)
    assert len(longa["l"]) == 20
    # anos vividos de 0 a 80 não dependem da faixa final
    assert longa["e0_80"] == pytest.approx(padrao["e0_80"], abs=1e-9)


def test_tamanho_errado_e_faixa_invalida():
    d, py = _carregar("1")
    with pytest.raises(ValueError):
        tabua_de_vida(d, py, "1")                       # 20 grupos sem faixa_final=90
    with pytest.raises(ValueError):
        tabua_de_vida(d[:18], py[:18], "1", faixa_final=90)
    with pytest.raises(ValueError):
        tabua_de_vida(d, py, "1", faixa_final=85)
