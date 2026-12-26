"""Probabilidade de morrer entre os 30 e os 70 anos (indicador ODS 3.4.1).

Método do documento da OMS "NCD Global Monitoring Framework: Indicator
Definitions and Specifications" (2014, p. 6), citado pelos metadados do ODS
3.4.1 (atualizados em 20/12/2024): para cada faixa de 5 anos de 30-34 a
65-69, 5Mx = óbitos / população; 5qx = 5Mx*5 / (1 + 5Mx*2,5); e
40q30 = 1 - produto(1 - 5qx). As quatro doenças crônicas são cardiovasculares
(I00-I99), câncer (C00-C97), diabetes (E10-E14) e respiratórias crônicas
(J30-J98), sem outras causas competindo.

Diferença em relação à estimativa da OMS: aqui não há redistribuição de
causas mal definidas nem correção de sub-registro.
"""

import random

from .causas import causa_no_intervalo
from .idades import INICIO, NG
from .incerteza import intervalo_95, sortear_poisson
from .privacidade import MINIMO_OBITOS, MINIMO_POPULACAO
from .territorio import SEMENTE, SIMULACOES, validar_simulacoes
from .territorio_causas import somar_por_territorio

ORIGEM = {
    "metodo": "https://www.who.int/publications/m/item/noncommunicable-diseases-global-"
              "monitoring-framework-indicator-definitions-and-specifications",
    "metadados": "https://unstats.un.org/sdgs/metadata/files/Metadata-03-04-01.pdf",
    "consultado_em": "2026-12-25",
}
CODIGOS = (("I00", "I99"), ("C00", "C97"), ("E10", "E14"), ("J30", "J98"))
FAIXAS = range(INICIO.index(30), INICIO.index(70))


def probabilidade_30_70(obitos, pessoas):
    """40q30 a partir de 18 faixas de óbitos e pessoas-ano; None sem população."""
    sobrevive = 1.0
    for i in FAIXAS:
        if pessoas[i] <= 0:
            return None
        m = obitos[i] / pessoas[i]
        sobrevive *= 1 - min(1.0, m * 5 / (1 + m * 2.5))
    return 1 - sobrevive


def morte_prematura(ufs, anos, nivel, sexo=None, pasta_cache=None,
                    periodos_incompletos="excluir", simulacoes=SIMULACOES):
    """Uma linha por território, período, sexo e grupo ("todas" e "dcnt").

    probabilidade é a chance (0 a 1) de morrer entre os 30 e os 70 anos, com
    IC 95% por simulação de Poisson dos óbitos (população fixa).
    """
    simulacoes = validar_simulacoes(simulacoes)
    somas = somar_por_territorio(ufs, anos, nivel, sexo, pasta_cache, periodos_incompletos)
    linhas = []
    for colunas, pessoas, causas in somas:
        totais = {"todas": [0] * NG, "dcnt": [0] * NG}
        for codigo, contagem in causas.items():
            cronica = any(causa_no_intervalo(codigo, i) for i in CODIGOS)
            for i in range(NG):
                totais["todas"][i] += contagem[i]
                if cronica:
                    totais["dcnt"][i] += contagem[i]
        motivos = []
        if sum(totais["todas"]) < MINIMO_OBITOS:
            motivos.append("obitos")
        if sum(pessoas) < MINIMO_POPULACAO:
            motivos.append("populacao")
        for grupo, obitos in totais.items():
            linha = dict(colunas, causa=grupo, obitos_30_69=sum(obitos[i] for i in FAIXAS),
                         pessoas_ano_30_69=sum(pessoas[i] for i in FAIXAS),
                         probabilidade=None, probabilidade_ic_inf=None,
                         probabilidade_ic_sup=None)
            valor = None if motivos else probabilidade_30_70(obitos, pessoas)
            if valor is not None:
                rng = random.Random(SEMENTE)
                sorteios = [probabilidade_30_70(
                    [sortear_poisson(obitos[i], rng) if i in FAIXAS else 0 for i in range(NG)],
                    pessoas) for _ in range(simulacoes)]
                inferior, superior = intervalo_95(sorteios)
                linha.update(probabilidade=valor, probabilidade_ic_inf=inferior,
                             probabilidade_ic_sup=superior)
            linha["suprimido_por"] = "+".join(motivos)
            linhas.append(linha)
    return linhas
