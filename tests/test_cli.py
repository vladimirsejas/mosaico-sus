import json

import pytest

from mosaico_sus import __main__ as cli

LINHAS = [
    {"nivel": "uf", "codigo": "12", "periodo": "p", "sexo": "1", "obitos": 5, "e0": 70.5},
    {"nivel": "uf", "codigo": "13", "periodo": "p", "sexo": "1", "obitos": 7, "e0": None},
]


@pytest.fixture
def chamadas(monkeypatch):
    registro = []

    def falso(*args, **kwargs):
        registro.append((args, kwargs))
        return [dict(x) for x in LINHAS]

    monkeypatch.setattr(cli, "expectativa_de_vida", falso)
    return registro


BASE = ["--uf", "AC", "--nivel", "uf"]


def test_comando_antigo_chama_como_antes(chamadas, tmp_path):
    cli.main(BASE + ["--anos", "2015-2019", "--saida", str(tmp_path / "a.csv")])
    assert chamadas == [((["AC"], "2015-2019", "uf", None), {})]


def test_opcoes_novas(chamadas, tmp_path):
    cli.main(BASE + ["--ano-inicial", "2010", "--ano-final", "2012", "--sexo", "2",
                     "--cache", str(tmp_path), "--causa", "I00-I99",
                     "--saida", str(tmp_path / "a.csv")])
    args, kwargs = chamadas[0]
    assert args == (["AC"], "2010-2012", "uf", "2")
    assert kwargs == {"pasta_cache": str(tmp_path), "causa": "I00-I99"}


def test_anos_obrigatorio_de_algum_jeito(chamadas, tmp_path):
    with pytest.raises(SystemExit):
        cli.main(BASE + ["--saida", str(tmp_path / "a.csv")])
    with pytest.raises(SystemExit):
        cli.main(BASE + ["--anos", "2015", "--ano-inicial", "2015", "--ano-final", "2016",
                         "--saida", str(tmp_path / "a.csv")])


def test_json_nao_altera_csv(chamadas, tmp_path):
    so_csv = tmp_path / "so.csv"
    com_json = tmp_path / "com.csv"
    saida_json = tmp_path / "r.json"
    cli.main(BASE + ["--anos", "2015", "--saida", str(so_csv)])
    cli.main(BASE + ["--anos", "2015", "--saida", str(com_json), "--json", str(saida_json)])
    assert so_csv.read_bytes() == com_json.read_bytes()
    assert json.loads(saida_json.read_text(encoding="utf-8")) == LINHAS
