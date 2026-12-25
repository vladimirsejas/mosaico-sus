"""Desvantagem persistente: município com o dobro da mortalidade do resto do estado."""
import pytest

from sintetico_sus import MX, instalar, obitos_por_taxa, unir
from mosaico_sus.desvantagem import classificar_municipio, desvantagem_persistente
from mosaico_sus.idades import NG

GRANDE, RUIM, MINUSCULO = "120040", "120010", "120013"


def _ambiente(monkeypatch):
    pessoas = {GRANDE: 200000, RUIM: 50000, MINUSCULO: 20}
    populacao = {(m, s): p for m, p in pessoas.items() for s in ("1", "2")}
    partes = [obitos_por_taxa(m, s, [p] * NG, [x * (2 if m == RUIM else 1) for x in MX])
              for m, p in pessoas.items() for s in ("1", "2")]
    instalar(monkeypatch, [(m, "12", "1200") for m in pessoas], populacao, unir(*partes))


@pytest.mark.parametrize("avaliados,abaixo,pedidos,esperado", [
    (3, 3, 3, True), (3, 2, 3, False), (2, 2, 2, None), (3, 3, 4, None),
])
def test_regra(avaliados, abaixo, pedidos, esperado):
    assert classificar_municipio(avaliados, abaixo, pedidos)[0] is esperado


def test_marca_so_quem_fica_abaixo_em_todos(monkeypatch, tmp_path):
    _ambiente(monkeypatch)
    linhas = {l["codigo"]: l for l in
              desvantagem_persistente("AC", "2010-2019", pasta_cache=tmp_path)}
    # 2010-2014 e 2015-2019: só 2 períodos.
    assert linhas[RUIM]["periodos_abaixo"] == 2 and linhas[RUIM]["persistente"] is None
    linhas = {l["codigo"]: l for l in
              desvantagem_persistente("AC", "2005-2019", pasta_cache=tmp_path)}
    assert linhas[RUIM]["persistente"] is True and linhas[RUIM]["diferenca_media"] < 0
    assert linhas[GRANDE]["persistente"] is False
    assert "insuficientes" in linhas[MINUSCULO]["situacao"]
