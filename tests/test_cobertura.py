import warnings

from mosaico_sus.cobertura import verificar_cobertura
from test_causas import _ambiente


def test_tudo_certo_nao_avisa():
    assert verificar_cobertura([2015], 10, {2015: set("abcdefg")}, {2015: set("abcdefghij")}) == []


def test_ano_sem_dados_e_poucos_municipios():
    avisos = verificar_cobertura([2015, 2016], 10, {2015: {"a"}}, {2015: set("abcdefghij"), 2016: set("abcdefghij")})
    texto = " | ".join(avisos)
    assert "ano 2016 sem nenhum óbito" in texto
    assert "ano 2015: óbitos em só 1 de 10" in texto


def test_aviso_nao_muda_resultado_nem_levanta_erro(monkeypatch, tmp_path):
    exp = _ambiente(monkeypatch)
    # CADMUN sintético tem 1 município e dados completos: sem avisos
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        limpo = exp.expectativa_de_vida("AC", "2015", "municipio", "1", pasta_cache=tmp_path, periodos_incompletos="incluir")
    # forçar aviso: mais municípios esperados do que com dados
    monkeypatch.setattr(exp, "verificar_cobertura", lambda *a, **k: ["teste"])
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        igual = exp.expectativa_de_vida("AC", "2015", "municipio", "1", pasta_cache=tmp_path, periodos_incompletos="incluir")
    assert igual == limpo
    assert any("cobertura: teste" in str(x.message) for x in w)


def test_ausencia_e_cobertura_baixa_de_populacao_e_obitos():
    avisos = verificar_cobertura(
        [2020, 2021], 10,
        {2020: {"a", "b"}, 2021: set()},
        {2020: {"a", "b", "c"}, 2021: set()},
        limite=0.5,
    )
    texto = " | ".join(avisos)
    assert "óbitos em só 2 de 10" in texto
    assert "população em só 3 de 10" in texto
    assert "ano 2021 sem nenhum óbito" in texto
    assert "ano 2021 sem população" in texto


def test_sem_municipios_esperados_nao_calcula_proporcao_de_cobertura():
    assert verificar_cobertura([2020], 0, {2020: {"a"}}, {2020: {"a"}}) == []


def test_limite_zero_nao_avisa_para_conjuntos_nao_vazios():
    assert verificar_cobertura([2020], 10, {2020: {"a"}}, {2020: {"a"}}, limite=0) == []
