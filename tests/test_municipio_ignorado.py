import pytest

from mosaico_sus.idades import NG
from mosaico_sus.territorio import agregar

CADASTRO = {"350000": {"micro": "35000", "uf": "35"},
            "354390": {"micro": "35019", "uf": "35"}}
MORTES = {("354390", "1", 10): 50, ("350000", "1", 10): 7}
POPULACAO = {("354390", "1"): [1000.0] * NG}


@pytest.mark.parametrize("nivel, codigos, obitos", [
    ("municipio", ["354390"], 50),
    ("microrregiao", ["35019"], 50),
    ("uf", ["35"], 57),
    ("brasil", ["BR"], 57),
])
def test_municipio_ignorado(nivel, codigos, obitos):
    linhas = agregar(MORTES, POPULACAO, CADASTRO, nivel)
    assert [l["codigo"] for l in linhas] == codigos
    assert sum(l["obitos"] for l in linhas) == obitos


def test_porte_nao_recebe_municipio_ignorado(monkeypatch, tmp_path):
    from mosaico_sus import expectativa as exp
    from mosaico_sus import taxas

    populacao = {("354390", "1"): [1000.0] * NG}
    contagens = {("354390", "1", 10, "I219"): 50, ("350000", "1", 10, "I219"): 7}
    monkeypatch.setattr(taxas, "ler_cadmun", lambda dbf: CADASTRO)
    monkeypatch.setattr(exp, "_ler_cache", lambda caminho, cache: b"")
    monkeypatch.setattr(exp, "_populacao_do_ano", lambda caminho, cache: populacao)
    monkeypatch.setattr(exp, "_contagens_sim", lambda caminho, cache: (contagens, {}, True))

    linhas = taxas.taxa_por_causa(
        "SP", "2015-2019", "porte", "I00-I99", sexo="1",
        pasta_cache=tmp_path, padrao=[1.0] * NG)

    assert sum(l["obitos"] for l in linhas) == 50 * 5
