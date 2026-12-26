"""Etapa 1: códigos de idade do SIM inválidos não podem virar idades válidas.

Layout: unidade + 2 dígitos (DATASUS, Estrutura_do_SIM_2025.pdf). Nos arquivos
reais do Acre (2000-2024) as unidades abaixo de 1 ano são 0 (minutos, 01-59),
1 (horas, 00-23), 2 (dias, 00-29) e 3 (meses, 01-11).
"""
import pytest

from mosaico_sus.datasus import _grupo_bytes
from mosaico_sus.idades import NG, grupo_da_idade


@pytest.mark.parametrize("codigo,grupo", [
    ("001", 0), ("059", 0), ("100", 0), ("123", 0), ("200", 0), ("229", 0),
    ("301", 0), ("311", 0), ("400", 0), ("401", 1), ("404", 1), ("405", 2),
    ("479", NG - 2), ("480", NG - 1), ("499", NG - 1), ("500", NG - 1), ("531", NG - 1),
])
def test_codigos_validos(codigo, grupo):
    assert _grupo_bytes(codigo.encode()) == grupo
    assert _grupo_bytes(("%s  " % codigo).encode()) == grupo


@pytest.mark.parametrize("codigo", [
    "612", "700", "845",          # unidades que não existem
    "999", "900",                 # ignorado
    "000", "060", "160", "230", "312", "399",  # fora dos limites da unidade
    "", "   ", "4", "45", "4500", "4a0", "-10", "4 5", "²²²",
])
def test_codigos_invalidos_sao_ignorados(codigo):
    assert _grupo_bytes(codigo.encode("latin-1")) is None


@pytest.mark.parametrize("idade", [-1, -80])
def test_idade_negativa_nao_vira_faixa(idade):
    with pytest.raises(ValueError, match="idade"):
        grupo_da_idade(idade)
