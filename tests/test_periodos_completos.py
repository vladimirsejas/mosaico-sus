"""Problema 1 da auditoria: períodos incompletos não podem sair como completos."""
import warnings

import pytest

from mosaico_sus.territorio import PERIODOS, agregar, periodos_incompletos_dos_anos
from test_causas import _ambiente

CAD = {"120001": {"micro": "1201", "uf": "12"}}
PY = [10000.0 * (0.9 ** i) for i in range(18)]


def _dados(anos):
    cont, pop = {}, {}
    for ano in anos:
        pop[(ano, "120001", "1")] = PY
        for g in range(18):
            cont[(ano, "120001", "1", g)] = 20 + g + (ano - 2015)
    return cont, pop


def test_periodo_parcial_nao_e_calculado_por_padrao_e_avisa():
    cont, pop = _dados((2015, 2016))
    with pytest.warns(UserWarning, match="2015-2019 .anos presentes: 2015, 2016"):
        r = agregar(cont, pop, CAD, "municipio")
    assert r == []


def test_periodo_completo_e_calculado_sem_aviso():
    cont, pop = _dados(range(2015, 2020))
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        r = agregar(cont, pop, CAD, "municipio")
    assert [x["periodo"] for x in r] == ["2015-2019"]
    assert r[0]["periodo_completo"] is True
    assert r[0]["anos_periodo"] == "2015,2016,2017,2018,2019"


def test_so_o_periodo_parcial_e_descartado():
    cont, pop = _dados(list(range(2015, 2020)) + [2020])
    with pytest.warns(UserWarning, match="2020-2021 pandemia"):
        r = agregar(cont, pop, CAD, "municipio")
    assert [x["periodo"] for x in r] == ["2015-2019"]


def test_completo_igual_nos_dois_modos():
    cont, pop = _dados(list(range(2015, 2020)) + [2020])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        estrito = agregar(cont, pop, CAD, "municipio")
    incluir = agregar(cont, pop, CAD, "municipio", periodos_incompletos="incluir")
    assert estrito == [x for x in incluir if x["periodo"] == "2015-2019"]


def test_incluir_reproduz_o_comportamento_anterior_e_marca_o_periodo():
    cont, pop = _dados((2015, 2016))
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # opção explícita: não avisa
        r = agregar(cont, pop, CAD, "municipio", periodos_incompletos="incluir")
    assert len(r) == 1
    linha = r[0]
    assert linha["periodo"] == "2015-2019"
    assert linha["periodo_completo"] is False
    assert linha["anos_periodo"] == "2015,2016"
    # mesmos números de antes: soma só dos anos presentes
    assert linha["obitos"] == sum(20 + g for g in range(18)) + sum(21 + g for g in range(18))
    assert linha["pessoas_ano"] == pytest.approx(2 * sum(PY))


def test_dados_sem_ano_nao_mudam():
    cont = {("120001", "1", g): 20 + g for g in range(18)}
    pop = {("120001", "1"): PY}
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        r = agregar(cont, pop, CAD, "municipio")
    assert r[0]["periodo"] == "periodo_total"
    assert "periodo_completo" not in r[0] and "anos_periodo" not in r[0]


def test_opcao_invalida():
    cont, pop = _dados(range(2015, 2020))
    with pytest.raises(ValueError, match="periodos_incompletos"):
        agregar(cont, pop, CAD, "municipio", periodos_incompletos="sim")


def test_lista_de_periodos_incompletos():
    assert periodos_incompletos_dos_anos(range(2015, 2020)) == []
    assert periodos_incompletos_dos_anos([2019, 2020]) == [
        ("2015-2019", (2019,), (2015, 2016, 2017, 2018)),
        ("2020-2021 pandemia", (2020,), (2021,)),
    ]
    assert set(PERIODOS) >= {"2015-2019", "2020-2021 pandemia"}


def test_expectativa_de_vida_ano_unico(monkeypatch, tmp_path):
    exp = _ambiente(monkeypatch)
    with pytest.warns(UserWarning, match="faltam 2016, 2017, 2018, 2019"):
        assert exp.expectativa_de_vida("AC", "2015", "municipio", "1", pasta_cache=tmp_path) == []
    linhas = exp.expectativa_de_vida("AC", "2015", "municipio", "1", pasta_cache=tmp_path,
                                     periodos_incompletos="incluir")
    assert linhas[0]["periodo"] == "2015-2019"
    assert linhas[0]["anos_periodo"] == "2015"
    assert linhas[0]["periodo_completo"] is False


def test_expectativa_de_vida_periodo_completo(monkeypatch, tmp_path):
    exp = _ambiente(monkeypatch)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        linhas = exp.expectativa_de_vida("AC", "2015-2019", "municipio", "1", pasta_cache=tmp_path)
    assert [l["periodo"] for l in linhas] == ["2015-2019"]
    assert linhas[0]["obitos"] == 5 * 5      # 5 óbitos masculinos por ano, 5 anos
    assert linhas[0]["periodo_completo"] is True
