"""Problema 4 da auditoria: registros descartados ficam visíveis nos metadados."""
import io
import json
import warnings
import zipfile

import pytest

from mosaico_sus import __main__ as cli
from test_dbc import dbf_minimo

CAMPOS = [("SEXO", "C", 1), ("IDADE", "C", 3), ("CODMUNRES", "C", 6), ("CAUSABAS", "C", 4)]
REGISTROS = [
    ("1", "400", "120001", "I219"),
    ("1", "400", "120001", "C349"),
    ("2", "405", "120001", "X950"),
    ("9", "400", "120001", "I10"),    # sexo ignorado
    ("1", "999", "120001", "I10"),    # idade ignorada
    ("1", "400", "000000", "I10"),    # município inválido
    ("1", "400", "130260", "I10"),    # residente fora das UFs pedidas
    ("1", "400", "130260", "I10"),
]


def _ambiente(monkeypatch):
    from mosaico_sus import expectativa

    cad = dbf_minimo(
        [("MUNCOD", "C", 6), ("UFCOD", "C", 2), ("MICROCOD", "C", 4)],
        [("120001", "12", "1201"), ("130260", "13", "1301")],
    )
    idades = (0, 1, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80)
    pop_dbf = dbf_minimo(
        [("COD_MUN", "C", 6), ("SEXO", "C", 1), ("IDADE", "N", 3), ("POP", "N", 8)],
        [("120001", s, "%03d" % i, "00500") for s in ("1", "2") for i in idades],
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("pop.dbf", pop_dbf)
    sim = dbf_minimo(CAMPOS, REGISTROS)

    def falso(caminho, cache):
        if caminho.endswith("CADMUN.DBF"):
            return cad
        if "POPSBR" in caminho:
            return buf.getvalue()
        return sim

    monkeypatch.setattr(expectativa, "_ler_cache", falso)
    monkeypatch.setattr(expectativa, "dbc_para_dbf", lambda b: b)
    return expectativa


def test_padrao_devolve_so_as_linhas(monkeypatch, tmp_path):
    exp = _ambiente(monkeypatch)
    linhas = exp.expectativa_de_vida("AC", "2015-2019", "municipio", pasta_cache=tmp_path)
    assert isinstance(linhas, list)


def test_metadados_trazem_os_descartes(monkeypatch, tmp_path):
    exp = _ambiente(monkeypatch)
    linhas, meta = exp.expectativa_de_vida("AC", "2015-2019", "municipio", pasta_cache=tmp_path,
                                           retornar_metadados=True)
    d = meta["registros_descartados"]
    assert (d["lidos"], d["sexo"], d["idade"], d["municipio"]) == (40, 5, 5, 5)
    assert d["municipio_fora_das_ufs"] == 10
    assert d["descartados"] == 25
    assert len(d["por_arquivo"]) == 5
    assert d["por_arquivo"][0] == {"uf": "AC", "ano": 2015, "lidos": 8, "sexo": 1, "idade": 1,
                                   "municipio": 1, "municipio_fora_das_ufs": 2, "descartados": 5}
    # os óbitos usados são os lidos menos os descartados
    assert sum(l["obitos"] for l in linhas) == d["lidos"] - d["descartados"]
    assert meta["periodos_incompletos"] == []
    assert (meta["simulacoes"], meta["semente"]) == (200, 20261124)


def test_metadados_nao_mudam_os_calculos(monkeypatch, tmp_path):
    exp = _ambiente(monkeypatch)
    sem = exp.expectativa_de_vida("AC", "2015-2019", "municipio", pasta_cache=tmp_path)
    com, _ = exp.expectativa_de_vida("AC", "2015-2019", "municipio", pasta_cache=tmp_path,
                                     retornar_metadados=True)
    assert sem == com


def test_descartes_com_causa(monkeypatch, tmp_path):
    exp = _ambiente(monkeypatch)
    _, meta = exp.expectativa_de_vida("AC", "2015-2019", "municipio", pasta_cache=tmp_path,
                                      causa="circulatorias", retornar_metadados=True)
    assert meta["registros_descartados"]["descartados"] == 25


def test_metadados_registram_periodo_incompleto(monkeypatch, tmp_path):
    exp = _ambiente(monkeypatch)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        linhas, meta = exp.expectativa_de_vida("AC", "2019", "municipio", pasta_cache=tmp_path,
                                               retornar_metadados=True)
    assert linhas == []
    assert meta["periodos_incompletos"] == [{
        "periodo": "2015-2019", "anos_presentes": [2019],
        "anos_faltantes": [2015, 2016, 2017, 2018], "calculado": False,
    }]


def test_cli_grava_metadados(monkeypatch, tmp_path):
    _ambiente(monkeypatch)
    saida, meta = tmp_path / "a.csv", tmp_path / "meta.json"
    cli.main(["--uf", "AC", "--nivel", "uf", "--anos", "2015-2019", "--cache", str(tmp_path),
              "--saida", str(saida), "--metadados", str(meta)])
    dados = json.loads(meta.read_text(encoding="utf-8"))
    assert dados["registros_descartados"]["descartados"] == 25
    assert saida.exists()
