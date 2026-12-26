"""Etapa 6: estimativa imprecisa publicada precisa sair marcada como instável."""
import pytest

from sintetico_sus import MX, instalar, obitos_por_taxa, unir
from mosaico_sus.expectativa import expectativa_de_vida
from mosaico_sus.idades import NG
from mosaico_sus.relatorio import relatorio
from mosaico_sus.territorio import LARGURA_INSTAVEL

GRANDE, PEQUENO = "120040", "120013"


@pytest.fixture
def linhas(monkeypatch, tmp_path):
    pessoas = {GRANDE: 200000, PEQUENO: 60}
    populacao = {(m, s): p for m, p in pessoas.items() for s in "12"}
    partes = [obitos_por_taxa(m, s, [p] * NG, MX) for m, p in pessoas.items() for s in "12"]
    instalar(monkeypatch, [(m, "12", "1200") for m in pessoas], populacao, unir(*partes))
    saida = expectativa_de_vida("AC", "2022-2024", "municipio", "0", pasta_cache=tmp_path)
    return {l["codigo"]: l for l in saida}, tmp_path


def test_publicada_com_intervalo_largo_e_marcada(linhas):
    pequeno = linhas[0][PEQUENO]
    assert pequeno["suprimido_por"] == "" and pequeno["obitos"] >= 100
    assert (pequeno["e0_ic_inf"] is None
            or pequeno["e0_ic_sup"] - pequeno["e0_ic_inf"] > LARGURA_INSTAVEL)
    assert pequeno["instavel"] is True
    assert linhas[0][GRANDE]["instavel"] is False


def test_relatorio_avisa_estimativa_instavel(linhas):
    texto = relatorio("AC", "2022-2024", "municipio", PEQUENO, pasta_cache=linhas[1])
    assert "instável" in texto
    assert "instável" not in relatorio("AC", "2022-2024", "municipio", GRANDE,
                                       pasta_cache=linhas[1]).split("## Chance")[0]
