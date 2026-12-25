"""Nível regiao_saude: regiões somam o estado e os níveis antigos não mudam.

Usa códigos de municípios reais do Acre (para casar com a lista do pacote),
com óbitos e população inventados.
"""
import csv
import warnings

import pytest

from sintetico_sus import MX, instalar, obitos_por_taxa, unir
from mosaico_sus import __main__ as cli
from mosaico_sus.covariaveis import estrutura_etaria
from mosaico_sus.decomposicao_territorial import decomposicao_territorial
from mosaico_sus.expectativa import expectativa_de_vida, procedencia
from mosaico_sus.idades import NG
from mosaico_sus.qualidade import qualidade_do_registro
from mosaico_sus.regioes import regioes_de_saude
from mosaico_sus.tabua import tabua_de_vida
from mosaico_sus.taxas import taxa_por_causa

# Um município de cada região do Acre e um segundo na primeira delas.
RIO_BRANCO, BRASILEIA, CRUZEIRO = "120040", "120010", "120020"
BUJARI = "120013"
MUNICIPIOS = [(RIO_BRANCO, "12", "1200"), (BUJARI, "12", "1200"),
              (BRASILEIA, "12", "1201"), (CRUZEIRO, "12", "1202")]
PESSOAS = {RIO_BRANCO: 20000, BUJARI: 5000, BRASILEIA: 9000, CRUZEIRO: 12000}
ANOS = "2022-2024"


def _ambiente(monkeypatch, extras=()):
    municipios = MUNICIPIOS + [(m, "12", "1200") for m in extras]
    pessoas = dict(PESSOAS, **{m: 3000 for m in extras})
    populacao = {(m, s): p for m, p in pessoas.items() for s in ("1", "2")}
    obitos = unir(*[obitos_por_taxa(m, s, [p] * NG, MX)
                    for m, p in pessoas.items() for s in ("1", "2")])
    instalar(monkeypatch, municipios, populacao, obitos)


def test_lista_do_pacote():
    mapa = regioes_de_saude()
    assert len(mapa) == 5572
    assert len(set(mapa.values())) == 439
    assert len({r for m, r in mapa.items() if m.startswith("12")}) == 3


def test_regioes_somam_o_estado(monkeypatch, tmp_path):
    _ambiente(monkeypatch)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        regioes = expectativa_de_vida("AC", ANOS, "regiao_saude", pasta_cache=tmp_path)
    estado = expectativa_de_vida("AC", ANOS, "uf", pasta_cache=tmp_path)
    assert len({l["codigo"] for l in regioes}) == 3
    for linha_uf in estado:
        do_sexo = [l for l in regioes if l["sexo"] == linha_uf["sexo"]]
        assert sum(l["obitos"] for l in do_sexo) == linha_uf["obitos"]
        assert sum(l["pessoas_ano"] for l in do_sexo) == pytest.approx(linha_uf["pessoas_ano"])


def test_soma_antes_da_tabua(monkeypatch, tmp_path):
    _ambiente(monkeypatch)
    linhas = expectativa_de_vida("AC", ANOS, "regiao_saude", "1", pasta_cache=tmp_path)
    baixo_acre = [l for l in linhas if l["codigo"] == regioes_de_saude()[RIO_BRANCO]][0]
    pessoas = PESSOAS[RIO_BRANCO] + PESSOAS[BUJARI]
    obitos = [3 * (round(MX[g] * PESSOAS[RIO_BRANCO]) + round(MX[g] * PESSOAS[BUJARI]))
              for g in range(NG)]
    esperado = tabua_de_vida(obitos, [3.0 * pessoas] * NG, "1")
    assert baixo_acre["e0"] == pytest.approx(esperado["e0"])


def test_municipio_fora_da_lista_e_avisado(monkeypatch, tmp_path):
    _ambiente(monkeypatch, extras=("120999", "120000"))
    with pytest.warns(UserWarning, match=r"2 código\(s\).*120000, 120999"):
        regioes = expectativa_de_vida("AC", ANOS, "regiao_saude", "0", pasta_cache=tmp_path)
    estado = expectativa_de_vida("AC", ANOS, "uf", "0", pasta_cache=tmp_path)[0]
    # 2 municípios fora, 2 sexos, 3 anos.
    fora = 2 * 2 * 3 * sum(round(MX[g] * 3000) for g in range(NG))
    assert estado["obitos"] - sum(l["obitos"] for l in regioes) == fora


@pytest.mark.parametrize("nivel", ["municipio", "microrregiao", "uf", "brasil"])
def test_niveis_antigos_nao_dependem_da_lista(monkeypatch, tmp_path, nivel):
    """Os níveis antigos dão os mesmos números com a lista vazia."""
    _ambiente(monkeypatch)
    antes = expectativa_de_vida("AC", ANOS, nivel, pasta_cache=tmp_path)
    monkeypatch.setattr("mosaico_sus.regioes._mapa", lambda: {})
    assert expectativa_de_vida("AC", ANOS, nivel, pasta_cache=tmp_path) == antes


def test_outros_indicadores_somam_o_estado(monkeypatch, tmp_path):
    _ambiente(monkeypatch)
    chamadas = [
        (lambda n: taxa_por_causa("AC", ANOS, n, "circulatorias", "0", pasta_cache=tmp_path,
                                  padrao=[1.0] * NG), "obitos"),
        (lambda n: qualidade_do_registro("AC", ANOS, n, "0", pasta_cache=tmp_path), "obitos"),
        (lambda n: decomposicao_territorial("AC", ANOS, n, pasta_cache=tmp_path), "obitos"),
        (lambda n: estrutura_etaria("AC", ANOS, n, pasta_cache=tmp_path), "pessoas_ano"),
    ]
    for chamar, campo in chamadas:
        regioes = chamar("regiao_saude")
        assert len(regioes) == 3
        total = chamar("microrregiao")
        assert sum(l[campo] for l in regioes) == pytest.approx(sum(l[campo] for l in total))


def test_linha_de_comando(monkeypatch, tmp_path):
    _ambiente(monkeypatch)
    saida = tmp_path / "s.csv"
    cli.main(["--uf", "AC", "--anos", ANOS, "--nivel", "regiao_saude", "--sexo", "0",
              "--cache", str(tmp_path), "--saida", str(saida)])
    with open(saida, encoding="utf-8") as arquivo:
        linhas = list(csv.DictReader(arquivo, delimiter=";"))
    assert [l["nivel"] for l in linhas] == ["regiao_saude"] * 3


@pytest.mark.parametrize("nivel", ["brasil", "porte"])
def test_decomposicao_recusa_nivel(nivel, capsys):
    with pytest.raises(SystemExit):
        cli.main(["--uf", "AC", "--anos", ANOS, "--nivel", nivel, "--decomposicao", "--saida", "x.csv"])
    assert "--decomposicao só aceita" in capsys.readouterr().err


def test_procedencia_registra_a_lista():
    fonte = procedencia("AC", ANOS, "regiao_saude")["fontes"]["REGIOES_DE_SAUDE"]
    assert fonte["referencia"] == "2026-06"
    assert "REGIOES_DE_SAUDE" not in procedencia("AC", ANOS, "uf")["fontes"]
