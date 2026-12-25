"""Mortes evitáveis, anos potenciais de vida perdidos e relatório (dados sintéticos)."""
import csv

import pytest

from sintetico_sus import instalar
from mosaico_sus import __main__ as cli
from mosaico_sus.apvp import anos_perdidos_por_faixa, anos_potenciais_perdidos
from mosaico_sus.evitaveis import grupo_evitavel, mortes_evitaveis
from mosaico_sus.relatorio import relatorio

RIO_BRANCO, BRASILEIA = "120040", "120010"
ANOS = "2022-2024"


@pytest.mark.parametrize("codigo,faixa,grupo", [
    ("G000", "5-74", "imunoprevencao"), ("G001", "5-74", "infecciosas"),
    ("G00", "5-74", "demais"), ("I219", "5-74", "nao_transmissiveis"),
    ("I426", "5-74", "nao_transmissiveis"), ("I420", "5-74", "demais"),
    ("N736", "5-74", "demais"), ("N730", "5-74", "infecciosas"),
    ("O95", "5-74", "maternas"), ("O279", "5-74", "demais"),
    ("X954", "5-74", "externas"), ("R95", "5-74", "demais"), ("R99", "5-74", "mal_definidas"),
    ("R95", "0-4", "promocao"), ("P95", "0-4", "mal_definidas"), ("P969", "0-4", "mal_definidas"),
    ("P968", "0-4", "recem_nascido"), ("A50", "0-4", "gestacao"), ("P21", "0-4", "parto"),
    ("J18", "0-4", "diagnostico_tratamento"), ("I219", "0-4", "demais"),
])
def test_grupos_da_lista(codigo, faixa, grupo):
    assert grupo_evitavel(codigo, faixa) == grupo


def test_anos_perdidos_por_faixa():
    perdidos = anos_perdidos_por_faixa(70)
    assert perdidos[0] == 69.5 and perdidos[1] == 67 and perdidos[2] == 62.5
    assert perdidos[15] == 0 and perdidos[14] == 2.5  # 70-74 fora, 65-69 dentro
    with pytest.raises(ValueError):
        anos_perdidos_por_faixa(72)


def _ambiente(monkeypatch):
    municipios = [(RIO_BRANCO, "12", "1200"), (BRASILEIA, "12", "1201")]
    populacao = {(m, s): 10000 for m in (RIO_BRANCO, BRASILEIA) for s in ("1", "2")}
    obitos = {}
    for m, extra in ((RIO_BRANCO, 0), (BRASILEIA, 10)):
        for s in ("1", "2"):
            obitos.update({(m, s, g, "I219"): 5 + extra for g in range(18)})
            obitos[(m, s, 0, "P219")] = 8
            obitos[(m, s, 6, "X954")] = 4 + extra
            obitos[(m, s, 12, "R99")] = 2
            obitos[(m, s, 12, "G20")] = 3
    instalar(monkeypatch, municipios, populacao, obitos)


def test_mortes_evitaveis_fecham(monkeypatch, tmp_path):
    _ambiente(monkeypatch)
    linhas = mortes_evitaveis("AC", ANOS, "uf", "0", pasta_cache=tmp_path, padrao=[1.0] * 18)
    jovens, adultos = sorted(linhas, key=lambda l: l["faixa"])
    # 2 municípios, 2 sexos, 3 anos.
    assert jovens["parto"] == 2 * 2 * 3 * 8
    assert adultos["externas"] == 3 * 2 * (4 + 14)
    assert adultos["nao_transmissiveis"] == 3 * 2 * (5 + 15) * 14  # 14 faixas de 5 a 74
    assert adultos["evitaveis"] == adultos["externas"] + adultos["nao_transmissiveis"]
    assert adultos["obitos"] == adultos["evitaveis"] + adultos["mal_definidas"] + adultos["demais"]
    assert adultos["taxa_evitaveis"] == pytest.approx(
        adultos["evitaveis"] / adultos["pessoas_ano"] * 1e5)
    assert adultos["pessoas_ano"] == 3 * 2 * 2 * 10000 * 14
    assert adultos["taxa_externas"] == pytest.approx(adultos["externas"] / adultos["pessoas_ano"] * 1e5)
    assert adultos["taxa_externas"] + adultos["taxa_nao_transmissiveis"] == pytest.approx(
        adultos["taxa_evitaveis"])
    assert adultos["taxa_parto"] is None and jovens["taxa_parto"] > 0


def test_apvp_fecha_no_total(monkeypatch, tmp_path):
    _ambiente(monkeypatch)
    linhas = anos_potenciais_perdidos("AC", ANOS, "uf", "0", pasta_cache=tmp_path,
                                      padrao=[1.0] * 18)
    total = [l for l in linhas if l["causa"] == "total"][0]
    partes = [l for l in linhas if l["causa"] != "total"]
    assert sum(l["apvp"] for l in partes) == pytest.approx(total["apvp"])
    assert sum(l["obitos"] for l in partes) == total["obitos"]
    homicidios = [l for l in partes if l["causa"] == "homicidios"][0]
    assert homicidios["apvp"] == pytest.approx(3 * 2 * (4 + 14) * (70 - 27.5))
    # Com populações iguais por faixa e pesos iguais, padronizada = bruta.
    assert total["taxa_padronizada_apvp"] == pytest.approx(total["taxa_apvp"])


def test_relatorio_compara_com_o_estado(monkeypatch, tmp_path):
    _ambiente(monkeypatch)
    texto = relatorio("AC", ANOS, "municipio", BRASILEIA, pasta_cache=tmp_path)
    for trecho in ("# 120010", "| Sexo | 120010 | AC |", "Diferença para AC", "Homicídios",
                   "### 0-4 anos", "### 5-74 anos", "antes dos 70 anos", "Qualidade do registro"):
        assert trecho in texto
    with pytest.raises(ValueError, match="não encontrado"):
        relatorio("AC", ANOS, "municipio", "999999", pasta_cache=tmp_path)


@pytest.mark.parametrize("opcao", ["--evitaveis", "--apvp"])
def test_linha_de_comando(monkeypatch, tmp_path, opcao):
    _ambiente(monkeypatch)
    saida = tmp_path / "s.csv"
    cli.main(["--uf", "AC", "--anos", ANOS, "--nivel", "uf", "--sexo", "0", opcao,
              "--cache", str(tmp_path), "--saida", str(saida)])
    with open(saida, encoding="utf-8") as arquivo:
        assert next(csv.DictReader(arquivo, delimiter=";"))["codigo"] == "12"


def test_linha_de_comando_relatorio(monkeypatch, tmp_path):
    _ambiente(monkeypatch)
    saida = tmp_path / "r.md"
    base = ["--uf", "AC", "--anos", ANOS, "--nivel", "uf", "--relatorio",
            "--cache", str(tmp_path), "--saida", str(saida)]
    with pytest.raises(SystemExit):
        cli.main(base)
    cli.main(base + ["--territorio", "AC"])
    assert saida.read_text(encoding="utf-8").startswith("# AC")
