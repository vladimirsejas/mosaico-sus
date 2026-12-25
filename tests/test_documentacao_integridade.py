"""Etapa 8: a documentação descreve o comportamento atual."""
from pathlib import Path

import pytest

from mosaico_sus.territorio import LARGURA_INSTAVEL

RAIZ = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("trecho", [
    "## Dados inválidos e limitações conhecidas",
    "intervalo de `e0` mais largo que %d anos" % LARGURA_INSTAVEL,
    "`--atualizar`", "SHA-256", 'sexo="0"', "faixa sem óbitos observados",
    "mais de 2,5% das simulações", "FTP sem criptografia",
])
def test_readme(trecho):
    assert trecho in (RAIZ / "README.md").read_text(encoding="utf-8"), trecho


def test_readme_nao_repete_a_regra_antiga():
    texto = (RAIZ / "README.md").read_text(encoding="utf-8")
    assert "menos de 100 óbitos por sexo e período são marcadas como instáveis" not in texto


def test_changelog_registra_as_correcoes():
    assert "Correções de integridade" in (RAIZ / "CHANGELOG.md").read_text(encoding="utf-8")
