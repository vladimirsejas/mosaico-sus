"""Anos potenciais de vida perdidos (APVP) por grupo de causa.

Cada óbito antes da idade limite (padrão 70 anos) conta a distância entre o
limite e o ponto médio da sua faixa etária (0,5 para menores de um ano, 3
para 1-4, 7,5 para 5-9 e assim por diante). Os óbitos de menores de um ano
entram no cálculo. Os grupos de causa são os de
decomposicao_territorial.GRUPOS, que não se sobrepõem.

taxa_apvp é por mil pessoas-ano abaixo do limite; taxa_padronizada_apvp usa o
método direto com a população do Brasil em 2010 abaixo do limite.
"""

from .decomposicao_territorial import GRUPOS, grupo_da_causa
from .idades import INICIO, LARG, NG
from .privacidade import MINIMO_OBITOS, MINIMO_POPULACAO
from .taxas import populacao_padrao, validar_pesos
from .territorio_causas import somar_por_territorio

LIMITE_PADRAO = 70
POR = 1000.0


def anos_perdidos_por_faixa(limite=LIMITE_PADRAO):
    """APVP de um óbito em cada faixa etária (0 nas faixas a partir do limite)."""
    if limite not in INICIO[3:]:
        raise ValueError("a idade limite deve ser múltiplo de 5, de 10 a 80")
    return [limite - (INICIO[i] + LARG[i] / 2) if INICIO[i] < limite else 0.0 for i in range(NG)]


def anos_potenciais_perdidos(ufs, anos, nivel, sexo=None, pasta_cache=None,
                             periodos_incompletos="excluir", limite=LIMITE_PADRAO, padrao=None):
    """APVP por território, período, sexo e grupo de causa (mais a linha 'total').

    obitos conta só os óbitos abaixo do limite. prop_apvp é a parte do grupo
    no total de APVP do território. Territórios com poucos óbitos ou
    população ficam sem taxas.
    """
    perdidos = anos_perdidos_por_faixa(limite)
    idades = [i for i in range(NG) if INICIO[i] < limite]
    somas = somar_por_territorio(ufs, anos, nivel, sexo, pasta_cache, periodos_incompletos)
    pesos = validar_pesos(padrao if padrao is not None else populacao_padrao(pasta_cache))
    peso_total = float(sum(pesos[i] for i in idades))
    linhas = []
    for colunas, pessoas, causas in somas:
        motivos = []
        if sum(sum(v) for v in causas.values()) < MINIMO_OBITOS:
            motivos.append("obitos")
        if sum(pessoas) < MINIMO_POPULACAO:
            motivos.append("populacao")
        grupos = {g: [0] * NG for g in ("total",) + GRUPOS}
        for causa, obitos in causas.items():
            for nome in ("total", grupo_da_causa(causa)):
                for i in idades:
                    grupos[nome][i] += obitos[i]
        expostos = sum(pessoas[i] for i in idades)
        apvp_total = sum(grupos["total"][i] * perdidos[i] for i in idades)
        for nome, obitos in grupos.items():
            apvp = sum(obitos[i] * perdidos[i] for i in idades)
            linha = {**colunas, "causa": nome, "limite": limite,
                     "obitos": sum(obitos[i] for i in idades), "apvp": apvp,
                     "prop_apvp": apvp / apvp_total if apvp_total else None,
                     "pessoas_ano": expostos}
            if motivos or not expostos:
                linha["taxa_apvp"] = linha["taxa_padronizada_apvp"] = None
            else:
                linha["taxa_apvp"] = apvp / expostos * POR
                # Faixa com peso e sem população: a taxa não existe (não é zero).
                linha["taxa_padronizada_apvp"] = None if any(
                    pesos[i] > 0 and not pessoas[i] > 0 for i in idades) else sum(
                    pesos[i] * obitos[i] * perdidos[i] / pessoas[i]
                    for i in idades if pesos[i] > 0) / peso_total * POR
            linha["suprimido_por"] = "+".join(motivos)
            linhas.append(linha)
    return linhas
