"""Etapa 7: módulos novos, listas oficiais e versão."""
import re
from pathlib import Path

import pytest

from sintetico_sus import instalar
from mosaico_sus import __version__, evitaveis, regioes
from mosaico_sus.prematura import morte_prematura
from mosaico_sus.territorio_causas import somar_por_territorio

RAIZ = Path(__file__).resolve().parents[1]


@pytest.fixture
def ambiente(monkeypatch, tmp_path):
    instalar(monkeypatch, [("120040", "12", "1200")], {("120040", "1"): 10000},
             {("120040", "1", g, "I219"): 20 for g in range(18)})
    return tmp_path


def test_poucas_simulacoes_sao_recusadas(ambiente):
    with pytest.raises(ValueError, match="simulacoes"):
        morte_prematura("AC", "2022-2024", "uf", "1", ambiente, simulacoes=5)


@pytest.mark.parametrize("argumentos,trecho", [
    ({"sexo": "3"}, "sexo"), ({"nivel": "bairro"}, "nível"), ({"ufs": "XX"}, "UF"),
])
def test_entradas_invalidas_nos_modulos_novos(ambiente, argumentos, trecho):
    kwargs = dict({"ufs": "AC", "anos": "2022-2024", "nivel": "uf", "pasta_cache": ambiente},
                  **argumentos)
    with pytest.raises(ValueError, match=trecho):
        somar_por_territorio(**kwargs)


@pytest.mark.parametrize("modulo,constante,carregar", [
    (evitaveis, "_ARQUIVO", evitaveis._lista), (regioes, "ARQUIVO", regioes._mapa),
], ids=["evitaveis", "regioes"])
def test_lista_alterada_e_recusada(monkeypatch, tmp_path, modulo, constante, carregar):
    original = Path(getattr(modulo, constante)).read_bytes()
    copia = tmp_path / "lista.csv"
    monkeypatch.setattr(modulo, constante, str(copia))
    try:
        for fim in (b"\n", b"\r\n"):  # o fim de linha do checkout não conta
            copia.write_bytes(original.replace(b"\r\n", b"\n").replace(b"\n", fim))
            carregar.cache_clear()
            assert carregar()
        copia.write_bytes(original.replace(b"1", b"2", 1) if b"1" in original[:400]
                          else original + b"x\n")
        carregar.cache_clear()
        with pytest.raises(ValueError, match="alterada"):
            carregar()
    finally:
        carregar.cache_clear()


def test_versao_igual_em_todos_os_lugares():
    for arquivo, padrao in (("pyproject.toml", r'^version = "([^"]+)"'),
                            ("CITATION.cff", r"^version: (\S+)")):
        texto = (RAIZ / arquivo).read_text(encoding="utf-8")
        assert re.search(padrao, texto, re.M).group(1) == __version__, arquivo
