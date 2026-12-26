"""Qualidade do registro: causas mal definidas e intenção indeterminada."""

import io
import zipfile

import pytest

from test_dbc import dbf_minimo
from mosaico_sus import expectativa
from mosaico_sus.qualidade import classificar, intervalo_wilson, qualidade_do_registro

CAMPOS = [("SEXO", "C", 1), ("IDADE", "C", 3), ("CODMUNRES", "C", 6), ("CAUSABAS", "C", 4)]


def _registros():
    """Município 120001, homens: 200 óbitos com composição conhecida."""
    r = []
    r += [("1", "440", "120001", "R99")] * 30        # mal definidas
    r += [("1", "425", "120001", "X954")] * 25       # agressão por arma de fogo
    r += [("1", "425", "120001", "Y249")] * 10       # arma de fogo, intenção indeterminada
    r += [("1", "425", "120001", "Y349")] * 5        # intenção indeterminada, outro meio
    r += [("1", "430", "120001", "V892")] * 10       # transporte
    r += [("1", "470", "120001", "I219")] * 120      # circulatórias
    r += [("2", "470", "120001", "I219")] * 40       # mulheres: poucas
    r += [("1", "470", "130001", "R98")] * 7         # município de outra UF: fora
    r += [("1", "999", "120001", "R99")] * 3         # idade ignorada: fora do denominador
    return r


@pytest.fixture
def ambiente(monkeypatch):
    cad = dbf_minimo([("MUNCOD", "C", 6), ("UFCOD", "C", 2), ("MICROCOD", "C", 4)],
                     [("120001", "12", "1201"), ("130001", "13", "1301")])
    sim = dbf_minimo(CAMPOS, _registros())

    def falso(caminho, cache):
        if caminho.endswith("CADMUN.DBF"):
            return cad
        if "DOAC" in caminho:
            return sim
        raise AssertionError("arquivo inesperado: " + caminho)

    monkeypatch.setattr(expectativa, "_ler_cache", falso)
    monkeypatch.setattr(expectativa, "dbc_para_dbf", lambda b: b)


def test_wilson_confere_com_valor_de_referencia():
    inf, sup = intervalo_wilson(10, 100)
    assert inf == pytest.approx(0.0552, abs=1e-4)
    assert sup == pytest.approx(0.1744, abs=1e-4)
    assert intervalo_wilson(0, 0) is None
    assert intervalo_wilson(0, 50)[0] == pytest.approx(0.0, abs=1e-12)


def test_classificacao_dos_codigos():
    assert classificar("R99")["mal_definidas"] and not classificar("S00")["mal_definidas"]
    assert classificar("Y10")["indeterminadas"] and classificar("Y349")["indeterminadas"]
    assert not classificar("Y35")["indeterminadas"] and classificar("Y35")["externas"]
    assert classificar("Y22")["arma_indeterminada"] and not classificar("Y25")["arma_indeterminada"]
    assert classificar("X954")["externas"] and not classificar("X954")["indeterminadas"]


def test_contagens_e_proporcoes(ambiente, tmp_path):
    linhas = qualidade_do_registro("AC", "2015", "municipio", sexo="1", pasta_cache=tmp_path,
                                   periodos_incompletos="incluir")
    assert len(linhas) == 1
    l = linhas[0]
    assert (l["codigo"], l["periodo"], l["sexo"]) == ("120001", "2015-2019", "1")
    assert l["obitos"] == 200
    assert l["mal_definidas"] == 30
    assert l["externas"] == 50
    assert l["indeterminadas"] == 15
    assert l["arma_indeterminada"] == 10
    assert l["prop_mal_definidas"] == pytest.approx(0.15)
    assert l["prop_indeterminadas_externas"] == pytest.approx(0.30)
    assert l["prop_arma_indeterminada_externas"] == pytest.approx(0.20)
    assert l["prop_mal_definidas_ic_inf"] < 0.15 < l["prop_mal_definidas_ic_sup"]
    assert l["suprimido_por"] == "" and l["periodo_completo"] is False


def test_poucos_obitos_suprime_proporcoes(ambiente, tmp_path):
    linhas = qualidade_do_registro("AC", "2015", "municipio", pasta_cache=tmp_path,
                                   periodos_incompletos="incluir")
    mulheres = [l for l in linhas if l["sexo"] == "2"][0]
    assert mulheres["obitos"] == 40
    assert mulheres["prop_mal_definidas"] is None and mulheres["suprimido_por"] == "obitos"


def test_ambos_sexos_e_nivel_microrregiao(ambiente, tmp_path):
    linhas = qualidade_do_registro("AC", "2015", "microrregiao", sexo="0", pasta_cache=tmp_path,
                                   periodos_incompletos="incluir")
    assert [(l["codigo"], l["sexo"], l["obitos"]) for l in linhas] == [("1201", "0", 240)]


def test_periodo_incompleto_excluido_por_padrao(ambiente, tmp_path):
    with pytest.warns(UserWarning, match="períodos incompletos"):
        assert qualidade_do_registro("AC", "2015", "uf", pasta_cache=tmp_path) == []


def test_entradas_invalidas(tmp_path):
    with pytest.raises(ValueError):
        qualidade_do_registro("XX", "2015-2019", "uf", pasta_cache=tmp_path)
    with pytest.raises(ValueError):
        qualidade_do_registro("AC", "2015-2019", "bairro", pasta_cache=tmp_path)
    with pytest.raises(ValueError):
        qualidade_do_registro("AC", "1990-1994", "uf", pasta_cache=tmp_path)


def test_cli_qualidade(ambiente, tmp_path):
    from mosaico_sus.__main__ import main
    saida = tmp_path / "q.csv"
    main(["--uf", "AC", "--anos", "2015", "--nivel", "municipio", "--sexo", "1",
          "--qualidade", "--incluir-periodos-incompletos", "--cache", str(tmp_path),
          "--saida", str(saida)])
    texto = saida.read_text(encoding="utf-8")
    assert "prop_mal_definidas" in texto.splitlines()[0]
    assert ";200;30;50;15;10;" in texto
