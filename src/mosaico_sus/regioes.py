"""Regiões de Saúde do SUS: lista município → região que vem com o pacote.

O arquivo dados/regioes_saude.csv (municipio, regiao, uf) tem 5.572
municípios em 439 regiões. É a mesma lista do pacote territorio-sus
(https://github.com/vladimirsejas/territorio-sus), copiada sem alteração.
A origem é a base territorial do DATASUS; a lista é idêntica, nos nomes e no
agrupamento dos municípios, às tabelas rl_municip_regsaud e tb_regsaud do
arquivo 06-base_territorial_jun26.zip (junho de 2026), em
ftp.datasus.gov.br/territorio/tabelas/2026/.

As regiões mudam com o tempo. Todos os anos pedidos são agregados pelas
regiões de junho de 2026, mesmo os anteriores.
"""

import csv
import warnings
from functools import lru_cache
from pathlib import Path

from .listas import ler_lista

ARQUIVO = Path(__file__).parent / "dados" / "regioes_saude.csv"
NIVEL = "regiao_saude"
ORIGEM = {
    "arquivo_do_pacote": "mosaico_sus/dados/regioes_saude.csv",
    "fonte": "DATASUS, base territorial (rl_municip_regsaud e tb_regsaud)",
    "arquivo_de_origem": "ftp.datasus.gov.br/territorio/tabelas/2026/06-base_territorial_jun26.zip",
    "referencia": "2026-06",
    "municipios": 5572,
    "regioes": 439,
}


SHA256 = "1082d59ea98468703ad687c72c07769bb610bb3528132ab6c18e12e4e1c8e15d"


@lru_cache(maxsize=1)
def _mapa():
    with ler_lista(ARQUIVO, SHA256) as arquivo:
        return {linha["municipio"]: linha["regiao"] for linha in csv.DictReader(arquivo)}


def regioes_de_saude():
    """Dicionário {código IBGE de 6 dígitos: nome da Região de Saúde}."""
    return dict(_mapa())


def regiao_do_municipio(municipio):
    """Nome da Região de Saúde do município, ou None se ele não está na lista."""
    return _mapa().get(municipio)


def avisar_sem_regiao(nivel, municipios, obitos=None, stacklevel=2):
    """Avisa sobre municípios com dados que não estão na lista de regiões.

    Só age com nivel="regiao_saude". municipios são os códigos presentes nos
    dados; obitos (opcional) é {município: óbitos}, para dizer quantos óbitos
    ficaram fora. Devolve a lista ordenada dos códigos sem região.
    """
    if nivel != NIVEL:
        return []
    mapa = _mapa()
    fora = sorted({m for m in municipios if m not in mapa})
    if not fora:
        return []
    mensagem = "regiao_saude: %d código(s) de município fora da lista de regiões (%s%s)" % (
        len(fora), ", ".join(fora[:20]), ", ..." if len(fora) > 20 else "")
    if obitos is not None:
        mensagem += ", com %d óbito(s)" % sum(obitos.get(m, 0) for m in fora)
    mensagem += (". Eles não entram em nenhuma região, mas continuam nos totais de UF e Brasil."
                 " Códigos terminados em 0000 são 'município ignorado'.")
    warnings.warn(mensagem, UserWarning, stacklevel=stacklevel + 1)
    return fora
