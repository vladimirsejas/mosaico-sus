"""Indicadores territoriais construídos com dados públicos do SUS."""

from .idades import INICIO, LARG, NG, ROTULOS, grupo_da_idade
from .tabua import tabua_de_vida
from .incerteza import intervalo_95, intervalo_e0, sortear_poisson
from .arriaga import decompor
from .arriaga_causas import decompor_por_causa
from .expectativa import atualizando

__version__ = "0.17.0"

__all__ = [
    "INICIO", "LARG", "NG", "ROTULOS", "grupo_da_idade",
    "tabua_de_vida", "sortear_poisson", "intervalo_95", "intervalo_e0",
    "decompor", "decompor_por_causa", "atualizando",
]
