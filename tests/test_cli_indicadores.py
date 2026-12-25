"""Linha de comando e relatório das tendências, morte prematura, persistência e redução."""
import csv

import pytest

from sintetico_sus import instalar
from mosaico_sus import __main__ as cli
from mosaico_sus.relatorio import relatorio

MUN = "120040"


def _ambiente(monkeypatch):
    populacao = {(MUN, s): 10000 for s in ("1", "2")}
    obitos = {(MUN, s, g, "I219"): 40 + 8 * g for s in ("1", "2") for g in range(18)}
    instalar(monkeypatch, [(MUN, "12", "1200")], populacao, obitos)


def _rodar(tmp_path, *extra, anos="2010-2024", nivel="municipio"):
    saida = tmp_path / "s.csv"
    cli.main(["--uf", "AC", "--anos", anos, "--nivel", nivel, "--cache", str(tmp_path),
              "--saida", str(saida)] + list(extra))
    with open(saida, encoding="utf-8") as arquivo:
        return list(csv.DictReader(arquivo, delimiter=";"))


def test_tendencia_com_serie(monkeypatch, tmp_path):
    _ambiente(monkeypatch)
    linhas = _rodar(tmp_path, "--tendencia", "--sexo", "0", "--serie", str(tmp_path / "a.csv"))
    assert [l["indicador"] for l in linhas] == ["e0", "taxa_padronizada"]
    assert linhas[0]["n_anos"] == "15" and "pandemia" in linhas[0]["avisos"]
    assert len((tmp_path / "a.csv").read_text(encoding="utf-8").splitlines()) == 16


def test_prematura_persistencia_e_reducao(monkeypatch, tmp_path):
    _ambiente(monkeypatch)
    assert {l["causa"] for l in _rodar(tmp_path, "--prematura")} == {"todas", "dcnt"}
    assert _rodar(tmp_path, "--persistencia")[0]["persistente"] == "False"
    linha = _rodar(tmp_path, "--causa", "circulatorias", "--reducao", "20", "--sexo", "0")[0]
    assert linha["reducao_percentual"] == "20.0" and "e0_cenario" in linha


@pytest.mark.parametrize("extra,nivel,trecho", [
    (["--persistencia"], "uf", "--nivel municipio"),
    (["--reducao", "20"], "uf", "--causa"),
    (["--causa", "externas", "--reducao", "150"], "uf", "0 a 100"),
    (["--prematura", "--causa", "externas"], "uf", "não aceitam --causa"),
    (["--serie", "x.csv"], "uf", "--tendencia"),
])
def test_mensagens_para_leigos(tmp_path, capsys, extra, nivel, trecho):
    with pytest.raises(SystemExit):
        _rodar(tmp_path, *extra, nivel=nivel)
    assert trecho in capsys.readouterr().err


def test_relatorio_tem_as_secoes_novas(monkeypatch, tmp_path):
    _ambiente(monkeypatch)
    texto = relatorio("AC", "2010-2024", "municipio", MUN, pasta_cache=tmp_path)
    for trecho in ("entre os 30 e os 70 anos", "Tendência ano a ano", "não é joinpoint",
                   "abaixo da do estado ao longo do tempo", "em 0 de 4 períodos"):
        assert trecho in texto, trecho
    curto = relatorio("AC", "2022-2024", "municipio", MUN, pasta_cache=tmp_path)
    assert "pelo menos 5 anos" in curto and "ao longo do tempo" not in curto


def test_nome_sem_acento_e_reconhecido():
    from mosaico_sus.relatorio import _achar

    linhas = [{"codigo": "120010", "nome": "Brasiléia"}]
    assert _achar(linhas, "brasileia", "municipio") == "120010"
