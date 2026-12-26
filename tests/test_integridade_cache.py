"""Etapa 3: o cache não devolve arquivo alterado, truncado ou desatualizado."""
import gzip
import json

import pytest

from test_dbc import dbf_minimo
from sintetico_sus import instalar
from mosaico_sus import __main__ as cli
from mosaico_sus import expectativa as exp
from mosaico_sus.datasus import CAMINHO_CADMUN, CAMINHO_SIM

CAMPOS = [("SEXO", "C", 1), ("IDADE", "C", 3), ("CODMUNRES", "C", 6), ("CAUSABAS", "C", 4)]
SIM = CAMINHO_SIM % ("AC", 2015)
CHAVE = ("120040", "1", 10, "I219")
LER_CACHE = exp._ler_cache


def _sim(n):
    return dbf_minimo(CAMPOS, [("1", "445", "120040", "I219")] * n)


def _cad(uf):
    return dbf_minimo([("MUNCOD", "C", 6), ("UFCOD", "C", 2), ("MICROCOD", "C", 4)],
                      [("120040", uf, "1200")])


@pytest.fixture
def servidor(monkeypatch):
    """Servidor falso: arquivos por nome e a lista do que foi baixado."""
    estado = {"arquivos": {SIM: _sim(3), CAMINHO_CADMUN: _cad("12")}, "baixados": []}

    def baixar(caminho, *a, **k):
        estado["baixados"].append(caminho)
        return estado["arquivos"][caminho]

    monkeypatch.setattr(exp, "baixar", baixar)
    monkeypatch.setattr(exp, "dbc_para_dbf", lambda b: b)
    return estado


def _contar(pasta):
    return exp._contagens_sim(SIM, pasta)[0][CHAVE]


def test_agregado_alterado_e_refeito(servidor, tmp_path):
    assert _contar(tmp_path) == 3
    destino = exp._arquivo_agregado(SIM, tmp_path)
    dados = json.loads(gzip.decompress(destino.read_bytes()))
    dados["contagens"][0][-1] = 999
    destino.write_bytes(gzip.compress(json.dumps(dados).encode()))
    assert _contar(tmp_path) == 3 and len(servidor["baixados"]) == 2


@pytest.mark.parametrize("corte", [0, 10, -4])
def test_agregado_truncado_e_refeito(servidor, tmp_path, corte):
    _contar(tmp_path)
    destino = exp._arquivo_agregado(SIM, tmp_path)
    destino.write_bytes(destino.read_bytes()[:corte])
    assert _contar(tmp_path) == 3 and len(servidor["baixados"]) == 2


def test_bruto_trocado_no_cache_refaz_o_agregado(servidor, tmp_path):
    (tmp_path / "DOAC2015.dbc").write_bytes(_sim(3))
    assert _contar(tmp_path) == 3
    (tmp_path / "DOAC2015.dbc").write_bytes(_sim(5))
    assert _contar(tmp_path) == 5 and not servidor["baixados"]


def test_bruto_baixado_e_depois_alterado_e_baixado_de_novo(servidor, tmp_path):
    exp._cadastro(tmp_path)
    (tmp_path / "CADMUN.DBF").write_bytes(_cad("35"))  # continua um DBF válido
    assert exp._cadastro(tmp_path)["120040"]["uf"] == "12"
    assert servidor["baixados"].count(CAMINHO_CADMUN) == 2


def test_atualizar_baixa_de_novo_uma_vez(servidor, tmp_path):
    assert _contar(tmp_path) == 3
    servidor["arquivos"][SIM] = _sim(7)  # o DATASUS republicou o arquivo
    assert _contar(tmp_path) == 3  # sem atualizar, vale o cache
    with exp.atualizando():
        assert _contar(tmp_path) == 7
        assert _contar(tmp_path) == 7
    assert len(servidor["baixados"]) == 2
    assert _contar(tmp_path) == 7 and len(servidor["baixados"]) == 2


@pytest.mark.parametrize("como", ["api", "cli"])
def test_opcao_atualizar(monkeypatch, tmp_path, como):
    instalar(monkeypatch, [("120040", "12", "1200")],
             {("120040", s): 10000 for s in "12"},
             {("120040", s, g, "I219"): 10 for s in "12" for g in range(18)})
    # instalar() troca _ler_cache; aqui o cache é o de verdade e só o download é falso.
    conteudo, baixados = exp._ler_cache, []

    def baixar(caminho, *a, **k):
        baixados.append(caminho)
        return conteudo(caminho, None)

    monkeypatch.setattr(exp, "_ler_cache", LER_CACHE)
    monkeypatch.setattr(exp, "baixar", baixar)

    def rodar(atualizar):
        if como == "api":
            exp.expectativa_de_vida("AC", "2022-2024", "uf", pasta_cache=tmp_path,
                                    atualizar=atualizar)
        else:
            cli.main(["--uf", "AC", "--anos", "2022-2024", "--nivel", "uf", "--cache",
                      str(tmp_path), "--saida", str(tmp_path / "s.csv")]
                     + (["--atualizar"] if atualizar else []))

    rodar(False)
    primeira = sorted(baixados)
    baixados.clear()
    rodar(False)
    assert baixados == []
    rodar(True)
    assert sorted(baixados) == primeira and len(primeira) == 7
