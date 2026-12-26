"""Etapa 5: extremos da tábua de vida, sexo "0" e simulação de Poisson."""
import math
import random

import pytest

from sintetico_sus import MX, instalar
from mosaico_sus.expectativa import expectativa_de_vida
from mosaico_sus.idades import NG
from mosaico_sus.incerteza import intervalo_causa, intervalo_e0, sortear_poisson
from mosaico_sus.tabua import tabua_de_vida

POP = [1000] * NG


def test_ninguem_sobrevive_aos_15_nao_quebra_nem_vira_numero():
    obitos = [2] * NG
    obitos[1] = 5000
    r = tabua_de_vida(obitos, POP, "1")
    assert math.isfinite(r["e0"])
    assert r["q15_60"] is None and r["e15"] is None and r["e60"] is None


def test_intervalo_nao_e_dado_quando_muitas_simulacoes_nao_tem_tabua():
    obitos = [2] * NG
    obitos[-1] = 1  # P(sortear zero) = 0,37: tábua sem faixa aberta
    r = intervalo_e0(obitos, POP, "1")
    assert r["e0"] > 0 and r["inferior"] is None and r["superior"] is None
    c = intervalo_causa([1] * (NG - 1) + [0], obitos, POP, "1")
    assert c["ganho_e0_ic_inf"] is None and c["e0_sem_causa_ic_sup"] is None


def test_com_muitos_obitos_poisson_concorda_com_o_calculo_normal():
    pop = [1e6] * NG
    obitos = [round(m * 1e6) for m in MX]
    r = intervalo_e0(obitos, pop, "1", simulacoes=1000)
    assert r["e0"] == tabua_de_vida(obitos, pop, "1")["e0"]
    assert r["inferior"] < r["e0"] < r["superior"] and r["superior"] - r["inferior"] < 0.2


def test_faixa_sem_obitos_nao_ganha_incerteza():
    """Limitação documentada: Poisson de média zero sorteia sempre zero."""
    assert {sortear_poisson(0, random.Random(1)) for _ in range(50)} == {0}


@pytest.mark.parametrize("valor", [-3, float("nan"), float("inf")])
def test_media_de_poisson_invalida_e_recusada(valor):
    with pytest.raises(ValueError, match="Poisson"):
        sortear_poisson(valor, random.Random(1))


@pytest.mark.parametrize("valor", [-5, float("nan")])
def test_obitos_da_causa_invalidos_sao_recusados(valor):
    with pytest.raises(ValueError, match="obitos_causa"):
        intervalo_causa([valor] * NG, [20] * NG, POP, "1")


def test_causa_acima_do_total_e_limitada_igual_no_ponto_e_na_simulacao():
    total = [20] * NG
    certo, excesso = [5] * NG, [5] * NG
    certo[5], excesso[5] = 20, 200
    assert intervalo_causa(excesso, total, POP, "1") == intervalo_causa(certo, total, POP, "1")


def test_sexo_zero_soma_os_sexos_e_usa_a_media_dos_coeficientes():
    pop = [10000] * NG
    obitos = [round(m * 10000) for m in MX]
    e = {s: tabua_de_vida(obitos, pop, s)["e0"] for s in ("1", "2", "0")}
    assert min(e["1"], e["2"]) <= e["0"] <= max(e["1"], e["2"])


def test_linhas_nunca_levam_nan(monkeypatch, tmp_path):
    obitos = {("120040", "1", g, "I219"): 20 for g in range(NG - 1)}
    obitos[("120040", "1", NG - 1, "I219")] = 1
    instalar(monkeypatch, [("120040", "12", "1200")], {("120040", "1"): 10000}, obitos)
    linha = expectativa_de_vida("AC", "2022-2024", "uf", "1", pasta_cache=tmp_path,
                                causa="circulatorias")[0]
    assert not [k for k, v in linha.items() if isinstance(v, float) and not math.isfinite(v)]
