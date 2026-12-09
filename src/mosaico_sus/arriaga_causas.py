
"""Decomposição de Arriaga por causa de morte.

Reparte a contribuição de cada faixa etária, obtida com a decomposição de
Arriaga por idade, entre as causas de morte na proporção da diferença das
taxas específicas de cada causa em relação à diferença das taxas totais.
É o método padrão de decomposição por idade e causa (Arriaga, 1989;
Preston, Heuveline e Guillot, 2001). O teste
tests/test_arriaga_por_causa_referencia.py o compara com a decomposição
contínua de Horiuchi, Wilmoth e Pletcher (2008).

O resultado é descritivo e não deve receber interpretação causal.
"""

from math import fsum, isfinite

from .idades import ROTULOS

CAUSAS_CONHECIDAS = (
    "neoplasias",
    "circulatorias",
    "respiratorias",
    "externas",
)

CAUSAS = CAUSAS_CONHECIDAS + ("outras",)


def _validar_taxas(taxas, nome):
    """Valida um vetor de 18 taxas não negativas e finitas."""
    if not isinstance(taxas, (list, tuple)) or len(taxas) != 18:
        raise ValueError(nome + " deve conter 18 taxas")

    valores = [float(valor) for valor in taxas]

    if any(not isfinite(valor) or valor < 0 for valor in valores):
        raise ValueError(nome + " deve conter taxas finitas e não negativas")

    return valores


def _outras_causas(total, conhecidas, tolerancia):
    """Calcula outras causas como total menos causas conhecidas."""
    resultado = []

    for i, taxa_total in enumerate(total):
        soma_conhecidas = fsum(
            conhecidas[causa][i] for causa in CAUSAS_CONHECIDAS
        )
        outras = taxa_total - soma_conhecidas

        if outras < -tolerancia:
            raise ValueError(
                "a soma das causas conhecidas supera a taxa total "
                "na faixa " + ROTULOS[i]
            )

        resultado.append(max(0.0, outras))

    return resultado


def decompor_por_causa(
    contribuicoes_idade,
    taxas_a,
    taxas_b,
    taxas_totais_a,
    taxas_totais_b,
    tolerancia=1e-12,
):
    """Distribui a contribuição de Arriaga por idade entre cinco causas.

    taxas_a e taxas_b são dicionários com as quatro causas conhecidas.
    Cada causa contém 18 taxas, uma por faixa etária.

    taxas_totais_a e taxas_totais_b contêm as taxas totais de mortalidade
    dos territórios A e B, também com 18 faixas.

    A contribuição de cada idade é repartida proporcionalmente à
    diferença das taxas por causa. Quando a diferença total de taxas
    é zero ou quase zero, a contribuição vai para residuo_alocacao.

    É a decomposição de Arriaga por causa (Arriaga, 1989; Preston,
    Heuveline e Guillot, 2001). O resultado é descritivo e não deve receber
    interpretação causal. Parcelas negativas ou superiores a 100% podem
    ocorrer quando causas atuam em sentidos opostos.
    """
    if not isinstance(contribuicoes_idade, (list, tuple)):
        raise ValueError("contribuicoes_idade deve ser uma sequência")

    if len(contribuicoes_idade) != 18:
        raise ValueError("são necessárias 18 contribuições por idade")

    if not isinstance(taxas_a, dict) or not isinstance(taxas_b, dict):
        raise ValueError("taxas_a e taxas_b devem ser dicionários")

    if not isfinite(tolerancia) or tolerancia < 0:
        raise ValueError("a tolerância deve ser finita e não negativa")

    conhecidas_a = {}
    conhecidas_b = {}

    for causa in CAUSAS_CONHECIDAS:
        if causa not in taxas_a or causa not in taxas_b:
            raise ValueError("taxa ausente para a causa: " + causa)

        conhecidas_a[causa] = _validar_taxas(
            taxas_a[causa], "taxas_a[" + causa + "]"
        )
        conhecidas_b[causa] = _validar_taxas(
            taxas_b[causa], "taxas_b[" + causa + "]"
        )

    total_a = _validar_taxas(taxas_totais_a, "taxas_totais_a")
    total_b = _validar_taxas(taxas_totais_b, "taxas_totais_b")

    outras_a = _outras_causas(total_a, conhecidas_a, tolerancia)
    outras_b = _outras_causas(total_b, conhecidas_b, tolerancia)

    taxas_completas_a = {
        **conhecidas_a,
        "outras": outras_a,
    }
    taxas_completas_b = {
        **conhecidas_b,
        "outras": outras_b,
    }

    tabela = []
    totais = {causa: 0.0 for causa in CAUSAS}
    residuo_total = 0.0

    for i, item in enumerate(contribuicoes_idade):
        if item.get("faixa") != ROTULOS[i]:
            raise ValueError("faixas etárias fora da ordem esperada")

        contribuicao = float(item["contribuicao"])

        if not isfinite(contribuicao):
            raise ValueError("contribuição deve ser finita")

        diferencas = {
            causa: taxas_completas_b[causa][i]
            - taxas_completas_a[causa][i]
            for causa in CAUSAS
        }

        diferenca_total = total_b[i] - total_a[i]

        parcelas = {causa: 0.0 for causa in CAUSAS}
        residuo = 0.0

        if abs(diferenca_total) <= tolerancia:
            residuo = contribuicao
        else:
            for causa in CAUSAS:
                parcelas[causa] = (
                    contribuicao * diferencas[causa] / diferenca_total
                )

            # Corrige apenas a diferença numérica de ponto flutuante,
            # preservando o fechamento da tabela por idade.
            parcelas["outras"] += (
                contribuicao - fsum(parcelas.values())
            )

        for causa in CAUSAS:
            totais[causa] += parcelas[causa]

        residuo_total += residuo

        tabela.append({
            "faixa": ROTULOS[i],
            **parcelas,
            "residuo_alocacao": residuo,
            "contribuicao": contribuicao,
        })

    diferenca_e0 = fsum(
        item["contribuicao"] for item in tabela
    )

    return {
        "metodo": "alocacao_proporcional_descritiva",
        "por_idade": tabela,
        "totais_por_causa": totais,
        "residuo_total": residuo_total,
        "diferenca_total_e0": diferenca_e0,
    }
