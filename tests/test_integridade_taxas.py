"""Etapa 4: pesos, denominadores e valores não finitos."""
import math

import pytest

from test_dbc import dbf_minimo
from test_integridade_arquivos import POP, _zip
from sintetico_sus import instalar
from mosaico_sus.apvp import anos_potenciais_perdidos
from mosaico_sus.datasus import ler_populacao
from mosaico_sus.espacial import _preparar
from mosaico_sus.plausibilidade import _numero
from mosaico_sus.taxas import padronizar, taxa_por_causa

NAN, INF = float("nan"), float("inf")


@pytest.mark.parametrize("pesos", [[1, NAN], [1, INF], [1, -INF], [1, -1], [0, 0], [1], [1, "a"]])
def test_pesos_invalidos_sao_recusados(pesos):
    with pytest.raises(ValueError, match="peso"):
        padronizar([1, 1], [100, 100], pesos)


def test_zero_obitos_com_populacao_e_zero_de_verdade():
    assert padronizar([0, 0], [100, 100], [1, 1])[0] == 0.0


@pytest.mark.parametrize("obitos,pessoas", [
    ([1, 1], [100, 0]),   # óbito sem denominador
    ([1, 0], [100, 0]),   # 0 / 0 numa faixa com peso
    ([0, 0], [0, 0]),     # nada observado
])
def test_faixa_sem_populacao_nao_vira_taxa_zero(obitos, pessoas):
    assert padronizar(obitos, pessoas, [1, 1]) == (None, None, None)


def test_faixa_sem_peso_nao_precisa_de_populacao():
    assert padronizar([1, 0], [100, 0], [1, 0])[0] == pytest.approx(1000.0)


@pytest.mark.parametrize("pop", ["nan", "inf", "-inf"])
def test_populacao_nao_finita_e_recusada(pop):
    with pytest.raises(ValueError, match="população"):
        ler_populacao(_zip(dbf_minimo(POP, [("120040", "1", "30", pop)])))


@pytest.mark.parametrize("funcao", ["taxa", "apvp"])
def test_padrao_com_nan_e_recusado(monkeypatch, tmp_path, funcao):
    instalar(monkeypatch, [("120040", "12", "1200")], {("120040", "1"): 10000},
             {("120040", "1", 10, "I219"): 200})
    padrao = [1.0] * 17 + [NAN]
    with pytest.raises(ValueError, match="peso"):
        if funcao == "taxa":
            taxa_por_causa("AC", "2022-2024", "uf", "circulatorias", "1", tmp_path, padrao=padrao)
        else:
            anos_potenciais_perdidos("AC", "2022-2024", "uf", "1", tmp_path, padrao=padrao)


def test_valor_nao_finito_de_csv_e_tratado_como_ausente():
    vizinhos = {k: [n for n in "abcd" if n != k] for k in "abcd"}
    saida = _preparar({"a": 1.0, "b": 2.0, "c": 3.0, "d": INF}, vizinhos)
    assert saida[0] == ["a", "b", "c"]
    assert _numero("nan") is None and _numero("inf") is None and _numero("2.5") == 2.5
