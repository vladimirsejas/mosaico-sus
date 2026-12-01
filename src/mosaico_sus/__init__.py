"""Indicadores territoriais construídos com dados públicos do SUS."""

from .idades import INICIO, LARG, NG, ROTULOS, grupo_da_idade
from .tabua import tabua_de_vida
from .incerteza import intervalo_95, intervalo_e0, sortear_poisson
from .arriaga import decompor

__version__ = "0.8.0"

__all__ = [
    "INICIO", "LARG", "NG", "ROTULOS", "grupo_da_idade",
    "tabua_de_vida", "sortear_poisson", "intervalo_95", "intervalo_e0",
    "decompor",
]
