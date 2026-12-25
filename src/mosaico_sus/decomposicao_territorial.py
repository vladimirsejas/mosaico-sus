"""Decomposição de Arriaga por idade e causa de cada território contra uma referência.

Para cada território e período, compara a tábua de vida do território (B)
com a da referência (A: a soma de todas as UFs pedidas; com as 27 UFs, o
Brasil) e reparte e0(B) - e0(A) entre grupos de causa, com a mesma regra
de alocação de arriaga_causas.decompor_por_causa (Arriaga, 1989; Preston,
Heuveline e Guillot, 2001), aqui com grupos mais finos e mutuamente
exclusivos (GRUPOS). Resultado descritivo, sem interpretação causal.

Grupos (precedência de cima para baixo): covid (B34.2 e U07, códigos usados
no SIM), infecciosas (A00-B99), neoplasias (C00-D48), circulatorias
(I00-I99), respiratorias (J00-J99), mal_definidas (R00-R99), transporte
(V01-V99), homicidios (X85-Y09, Y22-Y24, Y35), outras_externas (demais de
V01-Y98) e outras.
"""

import warnings
from math import fsum

from .arriaga import decompor
from .datasus import CAMINHO_CADMUN, CAMINHO_POP, CAMINHO_SIM, ler_cadmun
from .idades import NG
from .privacidade import MINIMO_OBITOS
from .regioes import avisar_sem_regiao
from .tabua import tabua_de_vida
from .territorio import (
    PERIODOS, _identificacao, _periodos_disponiveis, _unidade, validar_periodos_incompletos,
)

GRUPOS = ("covid", "infecciosas", "neoplasias", "circulatorias", "respiratorias",
          "mal_definidas", "transporte", "homicidios", "outras_externas", "outras")


def grupo_da_causa(codigo):
    """Grupo de GRUPOS de um código de causa básica (3 ou 4 caracteres)."""
    c = str(codigo).upper().strip()
    c3 = c[:3]
    if c.startswith("B342") or c3 == "U07":
        return "covid"
    if "A00" <= c3 <= "B99":
        return "infecciosas"
    if "C00" <= c3 <= "D48":
        return "neoplasias"
    if "I00" <= c3 <= "I99":
        return "circulatorias"
    if "J00" <= c3 <= "J99":
        return "respiratorias"
    if "R00" <= c3 <= "R99":
        return "mal_definidas"
    if "V01" <= c3 <= "V99":
        return "transporte"
    if "X85" <= c3 <= "Y09" or "Y22" <= c3 <= "Y24" or c3 == "Y35":
        return "homicidios"
    if "V01" <= c3 <= "Y98":
        return "outras_externas"
    return "outras"


def alocar_por_grupos(contribuicoes_idade, taxas_a, taxas_b, totais_a, totais_b,
                      grupos=GRUPOS, tolerancia=1e-12):
    """Reparte a contribuição de cada idade entre grupos que somam a taxa total.

    taxas_a e taxas_b: {grupo: 18 taxas}. A contribuição da idade i vai para
    cada grupo na proporção (taxa_b - taxa_a do grupo) / (total_b - total_a);
    se a diferença total é zero, vai para residuo. Devolve ({grupo: soma},
    residuo).
    """
    totais = {g: 0.0 for g in grupos}
    residuo = 0.0
    for i, item in enumerate(contribuicoes_idade):
        contribuicao = float(item["contribuicao"])
        diferenca = totais_b[i] - totais_a[i]
        if abs(diferenca) <= tolerancia:
            residuo += contribuicao
            continue
        parcelas = {g: contribuicao * (taxas_b[g][i] - taxas_a[g][i]) / diferenca for g in grupos}
        parcelas[grupos[-1]] += contribuicao - fsum(parcelas.values())
        for g in grupos:
            totais[g] += parcelas[g]
    return totais, residuo


def _vazio():
    return {"pop": [0.0] * NG, "obt": [0] * NG, "grp": {g: [0] * NG for g in GRUPOS}}


def _somar(destino, origem):
    for i in range(NG):
        destino["pop"][i] += origem["pop"][i]
        destino["obt"][i] += origem["obt"][i]
        for g in GRUPOS:
            destino["grp"][g][i] += origem["grp"][g][i]


def decomposicao_territorial(ufs, anos, nivel, sexo="0", pasta_cache=None,
                             periodos_incompletos="excluir"):
    """e0 de cada território menos e0 da referência, repartido por grupo de causa.

    sexo: "1", "2" ou "0" (ambos somados). Cada linha traz e0, e0_referencia,
    diferenca_e0, contrib_<grupo> para cada grupo de GRUPOS e residuo (soma
    das faixas em que a taxa total é igual nos dois). A soma das contribuições
    e do resíduo é igual a diferenca_e0. Territórios com menos de
    privacidade.MINIMO_OBITOS óbitos no período, ou cuja tábua não é
    calculável (alguma faixa sem população), saem com suprimido_por
    preenchido e sem decomposição.
    """
    from . import expectativa as exp

    if isinstance(ufs, str):
        ufs = [ufs]
    ufs = [str(uf).upper() for uf in ufs]
    desconhecidas = [uf for uf in ufs if uf not in exp.COD_UF]
    if desconhecidas:
        raise ValueError("UF inválida: " + ", ".join(desconhecidas))
    if nivel not in ("municipio", "microrregiao", "regiao_saude", "uf"):
        raise ValueError("nivel deve ser municipio, microrregiao, regiao_saude ou uf")
    if sexo not in ("1", "2", "0"):
        raise ValueError("sexo deve ser '1', '2' ou '0' (ambos)")
    validar_periodos_incompletos(periodos_incompletos)
    lista_anos = exp._anos(anos)
    if not lista_anos or any(a < 1996 or a > 2100 for a in lista_anos):
        raise ValueError("faixa de anos inválida (o SIM com CID-10 começa em 1996)")
    cache = exp._pasta_cache(pasta_cache)
    cadastro = ler_cadmun(exp._ler_cache(CAMINHO_CADMUN, cache))
    codigos_uf = {exp.COD_UF[uf] for uf in ufs}
    municipios = {m for m, item in cadastro.items() if item.get("uf") in codigos_uf}
    periodos, incompletos = _periodos_disponiveis(lista_anos, True, periodos_incompletos)
    if incompletos and periodos_incompletos == "excluir":
        warnings.warn("períodos incompletos não calculados: "
                      + "; ".join(nome for nome, _ in incompletos)
                      + ". Peça todos os anos do período ou use periodos_incompletos='incluir'.",
                      UserWarning, stacklevel=2)
    grupo_cache = {}
    linhas = []
    for periodo, anos_periodo in periodos.items():
        por_unidade = {}
        obitos_mun = {}
        for ano in anos_periodo:
            for (m, s), grupos in exp._populacao_do_ano(CAMINHO_POP % (ano % 100), cache).items():
                if m in municipios and (sexo == "0" or s == sexo):
                    unidade = _unidade(m, cadastro, nivel)
                    if unidade is not None:
                        destino = por_unidade.setdefault(unidade, _vazio())
                        for i in range(NG):
                            destino["pop"][i] += grupos[i]
            for uf in ufs:
                contagens, _ign, tem_causa = exp._contagens_sim(CAMINHO_SIM % (uf, ano), cache)
                if not tem_causa:
                    raise ValueError("DBF do SIM sem o campo CAUSABAS")
                for (m, s, g, c), n in contagens.items():
                    if m not in municipios or (sexo != "0" and s != sexo):
                        continue
                    obitos_mun[m] = obitos_mun.get(m, 0) + n
                    unidade = _unidade(m, cadastro, nivel)
                    if unidade is None:
                        continue
                    if c not in grupo_cache:
                        grupo_cache[c] = grupo_da_causa(c)
                    destino = por_unidade.setdefault(unidade, _vazio())
                    destino["obt"][g] += n
                    destino["grp"][grupo_cache[c]][g] += n
        avisar_sem_regiao(nivel, obitos_mun, obitos_mun)
        referencia = _vazio()
        for dados in por_unidade.values():
            _somar(referencia, dados)
        tab_a = tabua_de_vida(referencia["obt"], referencia["pop"], sexo)
        if tab_a is None:
            continue
        taxas_a = {g: [referencia["grp"][g][i] / referencia["pop"][i] for i in range(NG)] for g in GRUPOS}
        totais_a = [referencia["obt"][i] / referencia["pop"][i] for i in range(NG)]
        for unidade, dados in sorted(por_unidade.items()):
            linha = {**_identificacao(nivel, unidade, cadastro), "periodo": periodo, "sexo": sexo,
                     "anos_periodo": ",".join(str(a) for a in anos_periodo),
                     "periodo_completo": len(anos_periodo) == len(PERIODOS[periodo]),
                     "obitos": sum(dados["obt"]), "pessoas_ano": sum(dados["pop"]),
                     "e0_referencia": tab_a["e0"]}
            tab_b = tabua_de_vida(dados["obt"], dados["pop"], sexo)
            motivo = ""
            if linha["obitos"] < MINIMO_OBITOS:
                motivo = "obitos"
            elif tab_b is None:
                motivo = "tabua_nao_calculavel"
            if motivo:
                linha.update({"e0": None, "diferenca_e0": None, "residuo": None})
                linha.update({"contrib_" + g: None for g in GRUPOS})
            else:
                taxas_b = {g: [dados["grp"][g][i] / dados["pop"][i] for i in range(NG)] for g in GRUPOS}
                totais_b = [dados["obt"][i] / dados["pop"][i] for i in range(NG)]
                contribuicoes = decompor(tab_a, tab_b)
                por_grupo, residuo = alocar_por_grupos(contribuicoes, taxas_a, taxas_b,
                                                       totais_a, totais_b)
                linha.update({"e0": tab_b["e0"], "diferenca_e0": tab_b["e0"] - tab_a["e0"],
                              "residuo": residuo})
                linha.update({"contrib_" + g: por_grupo[g] for g in GRUPOS})
            linha["suprimido_por"] = motivo
            linhas.append(linha)
    return linhas
