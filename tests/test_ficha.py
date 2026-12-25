"""Ficha da Região de Saúde: regras de supressão e geração de ponta a ponta."""
import pytest

from sintetico_sus import instalar
from mosaico_sus import __main__ as cli
from mosaico_sus import ficha as modulo

MUN = "120040"


def test_celulas_pequenas_nao_aparecem_nem_por_subtracao():
    assert modulo.distribuicao([50, 3, 20]) == [50 / 73, None, None]
    assert modulo.distribuicao([50, 3, 2]) == [50 / 55, None, None]
    assert modulo.distribuicao([10, 5]) == [None, None]  # base menor que 20
    assert modulo._contagem(3) == "menos de 5" and modulo._contagem(0) == "0"


def test_campo_abaixo_de_80_por_cento_nao_aparece():
    recorte = {"LOCOCOR": {(MUN, "", "1"): 79, (MUN, "", ""): 21}}
    assert not modulo._visivel(recorte, "LOCOCOR", {"LOCOCOR"})
    recorte = {"LOCOCOR": {(MUN, "", "1"): 80, (MUN, "", ""): 20}}
    assert modulo._visivel(recorte, "LOCOCOR", {"LOCOCOR"})


def _ambiente(monkeypatch):
    populacao = {(MUN, s): 10000 for s in ("1", "2")}
    obitos = {(MUN, s, g, "I219"): 40 + 8 * g for s in ("1", "2") for g in range(18)}
    instalar(monkeypatch, [(MUN, "12", "1200")], populacao, obitos)
    monkeypatch.setattr(modulo, "_censo_cor", lambda uf, cache: {})


def test_ficha_pela_linha_de_comando(monkeypatch, tmp_path):
    _ambiente(monkeypatch)
    hospitais = tmp_path / "h.csv"
    from mosaico_sus.regioes import regiao_do_municipio

    regiao = regiao_do_municipio(MUN)
    hospitais.write_text("tema;territorio;item;valor\nleitos;%s;Leitos SUS;12\n"
                         "leitos;AC;Leitos SUS;900\n" % regiao, encoding="utf-8")
    saida = tmp_path / "f.md"
    cli.main(["--uf", "AC", "--anos", "2022-2024", "--nivel", "regiao_saude", "--ficha",
              "--territorio", regiao, "--cache", str(tmp_path), "--saida", str(saida),
              "--dados-hospitais", str(hospitais)])
    texto = saida.read_text(encoding="utf-8")
    for trecho in ("Confiança no registro", "Expectativa de vida", "Quem morre",
                   "| Leitos SUS | 12 | 900 |", "Pergunta a investigar", "não mostrado"):
        assert trecho in texto, trecho


def test_territorio_errado_tem_mensagem(monkeypatch, tmp_path):
    _ambiente(monkeypatch)
    with pytest.raises(ValueError, match="não encontrado"):
        modulo.ficha("AC", "2022-2024", "Rio Claro", pasta_cache=tmp_path)


def test_arquivo_de_hospitais_sem_colunas(tmp_path):
    arquivo = tmp_path / "h.csv"
    arquivo.write_text("a;b\n1;2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="colunas"):
        modulo._ler_hospitais(arquivo, "x", "AC")
