"""Covariáveis territoriais por período: PIB per capita e estrutura etária.

pib_per_capita usa o PIB dos Municípios do IBGE (SIDRA, tabela 5938,
variável 37, PIB a preços correntes em mil reais, anual de 2002 em diante)
e a população do POPSVS, a mesma da tábua de vida. estrutura_etaria usa só
o POPSVS. As duas agregam por município, microrregião, UF ou Brasil e pelos
períodos de territorio.PERIODOS, como expectativa_de_vida.
"""

import warnings

from .censo import _chave, baixar_sidra
from .datasus import CAMINHO_CADMUN, CAMINHO_POP, ler_cadmun
from .regioes import avisar_sem_regiao
from .territorio import (
    PERIODOS, _identificacao, _periodos_disponiveis, _unidade, validar_periodos_incompletos,
)

CONSULTA_PIB = "/t/5938/n6/all/v/37/p/%d"
PRIMEIRO_ANO_PIB = 2002
REVISAO_CACHE = 1
# Grupos 15-19, 20-24 e 25-29 de idades.INICIO.
GRUPOS_15_29 = (4, 5, 6)


def ler_pib(linhas):
    """Converte a resposta do SIDRA em {município de 6 dígitos: PIB em mil reais}."""
    if not linhas:
        raise ValueError("resposta vazia do SIDRA")
    cabecalho, dados = linhas[0], linhas[1:]
    k_mun = _chave(cabecalho, "Município (Código)")
    saida = {}
    for linha in dados:
        valor = str(linha["V"]).strip()
        if not valor.lstrip("-").isdigit():
            continue
        saida[str(linha[k_mun])[:6]] = int(valor)
    return saida


def _pib_do_ano(ano, cache):
    from . import expectativa as exp

    agregado = exp._arquivo_agregado("SIDRA_PIB_%d_R%d" % (ano, REVISAO_CACHE), cache)
    dados = exp._ler_agregado(agregado)
    if dados is None:
        pib = ler_pib(baixar_sidra(CONSULTA_PIB % ano))
        dados = {"versao": exp.VERSAO_AGREGADO, "ano": ano,
                 "municipios": [[m, v] for m, v in sorted(pib.items())]}
        exp._gravar_agregado(agregado, dados)
    return {m: v for m, v in dados["municipios"]}


def _preparar(ufs, anos, nivel, pasta_cache, periodos_incompletos, primeiro_ano=1979):
    from . import expectativa as exp

    if isinstance(ufs, str):
        ufs = [ufs]
    ufs = [str(uf).upper() for uf in ufs]
    desconhecidas = [uf for uf in ufs if uf not in exp.COD_UF]
    if desconhecidas:
        raise ValueError("UF inválida: " + ", ".join(desconhecidas))
    if nivel not in ("municipio", "microrregiao", "regiao_saude", "uf", "brasil"):
        raise ValueError("nível territorial inválido")
    validar_periodos_incompletos(periodos_incompletos)
    lista_anos = exp._anos(anos)
    if not lista_anos or any(a < primeiro_ano or a > 2100 for a in lista_anos):
        raise ValueError("faixa de anos inválida (primeiro ano disponível: %d)" % primeiro_ano)
    periodos, incompletos = _periodos_disponiveis(lista_anos, True, periodos_incompletos)
    if incompletos and periodos_incompletos == "excluir":
        warnings.warn("períodos incompletos não calculados: "
                      + "; ".join(nome for nome, _ in incompletos)
                      + ". Peça todos os anos do período ou use periodos_incompletos='incluir'.",
                      UserWarning, stacklevel=3)
    cache = exp._pasta_cache(pasta_cache)
    cadastro = ler_cadmun(exp._ler_cache(CAMINHO_CADMUN, cache))
    codigos_uf = {exp.COD_UF[uf] for uf in ufs}
    municipios = {m for m, item in cadastro.items() if item.get("uf") in codigos_uf}
    return exp, cache, cadastro, municipios, periodos


def _base(nivel, unidade, cadastro, periodo, anos_periodo):
    return {**_identificacao(nivel, unidade, cadastro), "periodo": periodo,
            "anos_periodo": ",".join(str(a) for a in anos_periodo),
            "periodo_completo": len(anos_periodo) == len(PERIODOS[periodo])}


def pib_per_capita(ufs, anos, nivel, pasta_cache=None, periodos_incompletos="excluir"):
    """PIB per capita médio por território e período, também relativo ao Brasil.

    Em cada período, pib_per_capita = soma do PIB (reais correntes) dividida
    pela soma das pessoas-ano do POPSVS, contando só os municípios-ano que
    têm PIB e população. Como os valores são correntes, comparações entre
    períodos devem usar pib_per_capita_relativo_brasil (razão com o PIB per
    capita do Brasil no mesmo período), que não depende da inflação. O PIB
    dos Municípios começa em 2002.
    """
    exp, cache, cadastro, municipios, periodos = _preparar(
        ufs, anos, nivel, pasta_cache, periodos_incompletos, PRIMEIRO_ANO_PIB)
    linhas = []
    for periodo, anos_periodo in periodos.items():
        soma, br = {}, [0, 0.0]
        for ano in anos_periodo:
            pib = _pib_do_ano(ano, cache)
            populacao = exp._populacao_do_ano(CAMINHO_POP % (ano % 100), cache)
            pessoas = {}
            for (municipio, _sexo), grupos in populacao.items():
                pessoas[municipio] = pessoas.get(municipio, 0.0) + sum(grupos)
            avisar_sem_regiao(nivel, municipios & set(pessoas))
            for municipio, valor in pib.items():
                if municipio not in pessoas:
                    continue
                br[0] += valor
                br[1] += pessoas[municipio]
                if municipio not in municipios:
                    continue
                unidade = _unidade(municipio, cadastro, nivel)
                if unidade is None:
                    continue
                destino = soma.setdefault(unidade, [0, 0.0])
                destino[0] += valor
                destino[1] += pessoas[municipio]
        referencia = br[0] * 1000.0 / br[1] if br[1] else None
        for unidade, (valor, pessoas) in sorted(soma.items()):
            linha = _base(nivel, unidade, cadastro, periodo, anos_periodo)
            per_capita = valor * 1000.0 / pessoas if pessoas else None
            linha.update({
                "pib_mil_reais": valor, "pessoas_ano": pessoas,
                "pib_per_capita": per_capita,
                "pib_per_capita_brasil": referencia,
                "pib_per_capita_relativo_brasil": (per_capita / referencia
                                                   if per_capita and referencia else None),
            })
            linhas.append(linha)
    return linhas


def estrutura_etaria(ufs, anos, nivel, pasta_cache=None, periodos_incompletos="excluir"):
    """Proporção de homens de 15 a 29 anos na população, por território e período.

    É a faixa que concentra os homicídios no Brasil; serve para controlar a
    composição etária ao comparar territórios. Usa as pessoas-ano do POPSVS.
    Traz também a proporção de pessoas (ambos os sexos) de 15 a 29 anos.
    """
    exp, cache, cadastro, municipios, periodos = _preparar(
        ufs, anos, nivel, pasta_cache, periodos_incompletos)
    linhas = []
    for periodo, anos_periodo in periodos.items():
        soma = {}
        for ano in anos_periodo:
            populacao = exp._populacao_do_ano(CAMINHO_POP % (ano % 100), cache)
            avisar_sem_regiao(nivel, {m for m, _ in populacao if m in municipios})
            for (municipio, sexo), grupos in populacao.items():
                if municipio not in municipios:
                    continue
                unidade = _unidade(municipio, cadastro, nivel)
                if unidade is None:
                    continue
                jovens = sum(grupos[g] for g in GRUPOS_15_29)
                destino = soma.setdefault(unidade, [0.0, 0.0, 0.0])
                destino[0] += sum(grupos)
                destino[1] += jovens
                if sexo == "1":
                    destino[2] += jovens
        for unidade, (total, jovens, homens) in sorted(soma.items()):
            linha = _base(nivel, unidade, cadastro, periodo, anos_periodo)
            linha.update({
                "pessoas_ano": total, "pessoas_ano_15_29": jovens,
                "pessoas_ano_homens_15_29": homens,
                "prop_15_29": jovens / total if total else None,
                "prop_homens_15_29": homens / total if total else None,
            })
            linhas.append(linha)
    return linhas
