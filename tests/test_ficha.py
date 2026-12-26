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
    hospitais.write_text("tema;territorio;item;valor;ano;fonte\nleitos;%s;Leitos SUS;12;2024;CNES (dezembro de 2024)\n"
                         "leitos;AC;Leitos SUS;900;2024;CNES (dezembro de 2024)\n" % regiao, encoding="utf-8")
    saida = tmp_path / "f.md"
    cli.main(["--uf", "AC", "--anos", "2022-2024", "--nivel", "regiao_saude", "--ficha",
              "--territorio", regiao, "--cache", str(tmp_path), "--saida", str(saida),
              "--dados-hospitais", str(hospitais)])
    texto = saida.read_text(encoding="utf-8")
    for trecho in ("Confiança no registro", "Expectativa de vida", "Quem morre",
                   "| Leitos SUS | 12 | 900 |", "Fonte: CNES (dezembro de 2024).",
                   "## O que chama atenção", "## Palavras usadas", "Pergunta a investigar", "não mostrado"):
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


def _e0(e0, inf, sup):
    return {"e0": e0, "e0_ic_inf": inf, "e0_ic_sup": sup, "instavel": False}


def test_chama_atencao_segue_a_regra():
    frases = modulo.chama_atencao(
        "SP", (_e0(76.4, 76.0, 76.8), _e0(76.8, 76.7, 76.8)),  # intervalos se cruzam
        (0.088, 0.040),                                        # dobro e 2 pontos ou mais
        [("A", 50.0, 54.9), ("B", 60.0, 80.0), ("C", None, 10.0), ("D", 1.0, 2.5),
         ("E", 30.0, 40.0), ("F", 30.0, 37.0), ("G", 30.0, 36.0), ("H", 30.0, 35.0)])
    assert [f.split(":")[0] for f in frases] == [
        "Mortes com causa mal definida", "B", "E", "F", "G"]
    assert "menos na região" in frases[1]
    [frase] = modulo.chama_atencao("SP", (_e0(70, 69, 71), _e0(76, 75, 77)), (None, None), [])
    assert frase.startswith("Expectativa de vida") and "menor" in frase


@pytest.mark.parametrize("obitos,aparece", [(19, False), (20, True)])
def test_taxa_por_cor_exige_20_obitos(monkeypatch, tmp_path, obitos, aparece):
    _ambiente(monkeypatch)
    monkeypatch.setattr(modulo, "_censo_cor", lambda uf, cache: {(MUN, "15-29", "1"): 1000})
    monkeypatch.setattr(modulo, "_perfil", lambda uf, anos, cache: (
        {(MUN, "RACACOR", "1|15-29|homicidios", "1"): obitos // len(anos),
         (MUN, "RACACOR", "2|15-29|homicidios", "1"): obitos - obitos // len(anos)},
        {"RACACOR"}))
    from mosaico_sus.regioes import regiao_do_municipio

    texto = modulo.ficha("AC", "2022-2024", regiao_do_municipio(MUN), pasta_cache=tmp_path)
    assert ("| 15-29 | Branca |" in texto) is aparece


def test_percentual_do_csv():
    assert modulo._numero_de_percentual("68,2%") == 68.2
    assert modulo._numero_de_percentual("—") is None
