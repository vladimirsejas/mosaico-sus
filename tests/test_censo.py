"""Urbanização pelos Censos 2000, 2010 e 2022 (IBGE/SIDRA)."""

import pytest

from test_dbc import dbf_minimo
from mosaico_sus import censo, expectativa

CABECALHO = {"NC": "Nível Territorial (Código)", "NN": "Nível Territorial",
             "MC": "Unidade de Medida (Código)", "MN": "Unidade de Medida", "V": "Valor",
             "D1C": "Município (Código)", "D1N": "Município",
             "D2C": "Variável (Código)", "D2N": "Variável",
             "D3C": "Ano (Código)", "D3N": "Ano",
             "D4C": "Situação do domicílio (Código)", "D4N": "Situação do domicílio"}


def _linha(mun, sit, valor):
    return {"NC": "6", "NN": "Município", "MC": "45", "MN": "Pessoas", "V": valor,
            "D1C": mun, "D1N": "x", "D2C": "93", "D2N": "População residente",
            "D3C": "2022", "D3N": "2022", "D4C": sit, "D4N": "x"}


RESPOSTA = [CABECALHO,
            _linha("1200013", "0", "1000"), _linha("1200013", "1", "600"), _linha("1200013", "2", "400"),
            _linha("1200054", "0", "3000"), _linha("1200054", "1", "2700"), _linha("1200054", "2", "300"),
            _linha("1300029", "0", "500"), _linha("1300029", "1", "500"), _linha("1300029", "2", "-"),
            _linha("1200104", "0", "..."), _linha("1200104", "1", "..."), _linha("1200104", "2", "...")]


@pytest.fixture
def ambiente(monkeypatch):
    cad = dbf_minimo([("MUNCOD", "C", 6), ("UFCOD", "C", 2), ("MICROCOD", "C", 4)],
                     [("120001", "12", "1201"), ("120005", "12", "1202"),
                      ("130002", "13", "1301"), ("120010", "12", "1202")])
    chamadas = []

    def falso_sidra(consulta, *a, **k):
        chamadas.append(consulta)
        return RESPOSTA

    monkeypatch.setattr(expectativa, "_ler_cache", lambda caminho, cache: cad)
    monkeypatch.setattr(censo, "baixar_sidra", falso_sidra)
    return chamadas


def test_ler_sidra_converte_codigo_e_ignora_ausentes():
    lido = censo.ler_sidra(RESPOSTA)
    assert lido["120001"] == {"total": 1000, "urbana": 600, "rural": 400}
    assert lido["130002"] == {"total": 500, "urbana": 500}
    assert "120010" not in lido


def test_total_do_censo_2022_tem_codigo_6795():
    """Na tabela 9923 o total da situação do domicílio é a categoria 6795, não 0."""
    resposta = [CABECALHO, _linha("3543907", "6795", "201418"),
                _linha("3543907", "1", "198673"), _linha("3543907", "2", "2745")]
    assert censo.ler_sidra(resposta) == {"354390": {"total": 201418, "urbana": 198673,
                                                    "rural": 2745}}


def test_ler_sidra_exige_colunas():
    with pytest.raises(ValueError, match="Situação"):
        censo.ler_sidra([{"V": "Valor", "D1C": "Município (Código)"}])


def test_municipio_e_uf(ambiente, tmp_path):
    mun = censo.urbanizacao("AC", "municipio", anos_censo=[2022], pasta_cache=tmp_path)
    assert [(l["codigo"], l["populacao"], l["prop_urbana"]) for l in mun] == [
        ("120001", 1000, 0.6), ("120005", 3000, 0.9)]
    uf = censo.urbanizacao("AC", "uf", anos_censo=[2022], pasta_cache=tmp_path)
    assert len(uf) == 1 and uf[0]["populacao"] == 4000
    assert uf[0]["prop_urbana"] == pytest.approx(3300 / 4000)
    assert uf[0]["municipios"] == 2


def test_microrregiao_e_brasil(ambiente, tmp_path):
    micro = censo.urbanizacao(["AC", "AM"], "microrregiao", anos_censo=[2022], pasta_cache=tmp_path)
    assert [(l["codigo"], l["populacao"]) for l in micro] == [("1201", 1000), ("1202", 3000), ("1301", 500)]
    br = censo.urbanizacao(["AC", "AM"], "brasil", anos_censo=[2022], pasta_cache=tmp_path)
    assert br[0]["codigo"] == "BR" and br[0]["populacao"] == 4500


def test_cache_evita_nova_consulta(ambiente, tmp_path):
    censo.urbanizacao("AC", "uf", anos_censo=[2022], pasta_cache=tmp_path)
    censo.urbanizacao("AC", "municipio", anos_censo=[2022], pasta_cache=tmp_path)
    assert ambiente == [censo.CONSULTAS[2022]]


def test_tres_censos_e_entradas_invalidas(ambiente, tmp_path):
    linhas = censo.urbanizacao("AC", "uf", pasta_cache=tmp_path)
    assert [l["ano_censo"] for l in linhas] == [2000, 2010, 2022]
    with pytest.raises(ValueError):
        censo.urbanizacao("AC", "uf", anos_censo=[2015], pasta_cache=tmp_path)
    with pytest.raises(ValueError):
        censo.urbanizacao("XX", "uf", pasta_cache=tmp_path)
    with pytest.raises(ValueError):
        censo.urbanizacao("AC", "bairro", pasta_cache=tmp_path)


def test_cli_urbanizacao(ambiente, tmp_path):
    from mosaico_sus.__main__ import main
    saida = tmp_path / "u.csv"
    main(["--uf", "AC", "--nivel", "uf", "--urbanizacao", "--cache", str(tmp_path),
          "--saida", str(saida)])
    linhas = saida.read_text(encoding="utf-8").splitlines()
    assert linhas[0].startswith("nivel;codigo;nome;ano_censo;municipios;populacao")
    assert len(linhas) == 4


@pytest.mark.rede("apisidra.ibge.gov.br")
def test_rio_claro_confere_com_o_sidra():
    """Valores publicados pelo IBGE para Rio Claro (SP), código 3543907."""
    linhas = censo.urbanizacao("SP", "municipio")
    rc = {l["ano_censo"]: l for l in linhas if l["codigo"] == "354390"}
    assert (rc[2000]["populacao"], rc[2000]["populacao_urbana"]) == (168218, 163477)
    assert (rc[2010]["populacao"], rc[2010]["populacao_urbana"]) == (186253, 181720)
    assert (rc[2022]["populacao"], rc[2022]["populacao_urbana"]) == (201418, 198673)


def test_ler_sidra_rejeita_resposta_vazia_e_ignora_situacoes_desconhecidas():
    with pytest.raises(ValueError, match="resposta vazia"):
        censo.ler_sidra([])
    linha = _linha("1200013", "99", "123")
    assert censo.ler_sidra([CABECALHO, linha]) == {}


def test_ler_sidra_nao_soma_registros_com_valor_nao_numerico():
    resposta = [CABECALHO, _linha("1200013", "0", "X"),
                _linha("1200013", "1", "600"), _linha("1200013", "2", "400")]
    assert censo.ler_sidra(resposta) == {"120001": {"urbana": 600, "rural": 400}}


def test_baixar_sidra_repete_falha_transitoria(monkeypatch):
    from unittest.mock import Mock, call
    resposta = Mock()
    resposta.__enter__ = Mock(return_value=resposta)
    resposta.__exit__ = Mock(return_value=False)
    resposta.read.return_value = b'[{"V":"100"}]'
    abrir = Mock(side_effect=[OSError("timeout"), resposta])
    dormir = Mock()
    monkeypatch.setattr(censo.urllib.request, "urlopen", abrir)
    monkeypatch.setattr(censo.time, "sleep", dormir)
    assert censo.baixar_sidra("/consulta") == [{"V": "100"}]
    assert abrir.call_count == 2
    assert dormir.call_args_list == [call(5)]


def test_baixar_sidra_falha_apos_quatro_tentativas(monkeypatch):
    from unittest.mock import Mock, call
    abrir = Mock(side_effect=OSError("indisponível"))
    dormir = Mock()
    monkeypatch.setattr(censo.urllib.request, "urlopen", abrir)
    monkeypatch.setattr(censo.time, "sleep", dormir)
    with pytest.raises(RuntimeError, match="Falha ao consultar o SIDRA"):
        censo.baixar_sidra("/consulta")
    assert abrir.call_count == 4
    assert dormir.call_args_list == [call(5), call(10), call(15)]


def test_urbanizacao_total_zero_retorna_proporcao_nula(ambiente, monkeypatch, tmp_path):
    monkeypatch.setattr(censo, "_populacao_censo", lambda ano, cache: {
        "120001": {"total": 0, "urbana": 0, "rural": 0}
    })
    linhas = censo.urbanizacao("AC", "municipio", anos_censo=[2022], pasta_cache=tmp_path)
    assert len(linhas) == 1
    assert linhas[0]["populacao"] == 0
    assert linhas[0]["prop_urbana"] is None
