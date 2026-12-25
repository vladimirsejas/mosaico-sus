"""Mortes por causas evitáveis pela Lista Brasileira (Ministério da Saúde).

A lista tem duas partes: menores de cinco anos e de 5 a 74 anos (Malta et
al.). Os códigos estão em dados/causas_evitaveis.csv, transcritos das notas
técnicas do DATASUS (ORIGEM). Óbito fora dos grupos da lista é "demais"
(não claramente evitável).

As taxas são por 100 mil pessoas-ano da própria faixa etária, também para
menores de cinco anos (não são coeficientes por nascidos vivos). A
padronizada usa o método direto com a população do Brasil em 2010, restrita
às idades da faixa. A lista foi atualizada em 2010 (menores de cinco anos) e
em 2011 (5 a 74 anos).

"Evitável" classifica grupos de causa que o sistema de saúde poderia
reduzir; não significa que cada uma daquelas mortes teria sido evitada.
"""

import csv
import os
from functools import lru_cache

from .idades import NG
from .listas import ler_lista
from .privacidade import MINIMO_OBITOS, MINIMO_POPULACAO
from .taxas import POR, limites_poisson, padronizar, populacao_padrao
from .territorio_causas import somar_por_territorio

ORIGEM = {
    "0-4": "http://tabnet.datasus.gov.br/cgi/sim/Obitos_Evitaveis_0_a_4_anos.pdf",
    "5-74": "http://tabnet.datasus.gov.br/cgi/sim/Obitos_Evitaveis_5_a_74_anos.pdf",
    "consultado_em": "2026-12-25",
}
# Índices das faixas etárias (idades.INICIO) de cada parte da lista.
FAIXAS = {"0-4": range(0, 2), "5-74": range(2, 16)}
_ARQUIVO = os.path.join(os.path.dirname(__file__), "dados", "causas_evitaveis.csv")


_SHA256 = "7559cb7291273b52fbcd78c77f9c4b342b0196fc23754d876aae46d9906b145e"


def _intervalos(texto):
    pares = []
    for item in texto.split():
        inicio, _, fim = item.partition("-")
        pares.append((inicio, fim or inicio))
    return tuple(pares)


@lru_cache(maxsize=None)
def _lista():
    listas = {}
    with ler_lista(_ARQUIVO, _SHA256) as arquivo:
        for linha in csv.DictReader(arquivo, delimiter=";"):
            listas.setdefault(linha["lista"], []).append(
                (linha["grupo"], _intervalos(linha["codigos"]), _intervalos(linha["excluir"] or "")))
    return listas


def grupos_da_faixa(faixa):
    """Nomes dos grupos da lista, na ordem, terminando em 'demais'."""
    return tuple(grupo for grupo, _, _ in _lista()[faixa]) + ("demais",)


def _contem(codigo, intervalos):
    return any(len(codigo) >= len(inicio) and inicio <= codigo[:len(inicio)]
               and codigo[:len(fim)] <= fim for inicio, fim in intervalos)


def grupo_evitavel(codigo, faixa):
    """Grupo de um código de causa básica na lista da faixa ('0-4' ou '5-74')."""
    c = str(codigo).upper().replace(".", "").strip()
    for grupo, codigos, excluidos in _lista()[faixa]:
        if _contem(c, codigos) and not _contem(c, excluidos):
            return grupo
    return "demais"


def mortes_evitaveis(ufs, anos, nivel, sexo=None, pasta_cache=None,
                     periodos_incompletos="excluir", padrao=None):
    """Óbitos evitáveis por território, período, sexo e faixa (0-4 e 5-74).

    Cada linha traz obitos (todas as causas na faixa), evitaveis,
    prop_evitaveis, uma contagem por grupo da lista (vazia nos grupos da
    outra faixa), taxa_<grupo> (taxa bruta por 100 mil de cada grupo da
    lista), taxa_evitaveis e taxa_padronizada_evitaveis por 100 mil, com
    IC 95%. A supressão segue a de taxa_por_causa: territórios com poucos
    óbitos (todas as idades) ou população ficam sem taxas.
    """
    somas = somar_por_territorio(ufs, anos, nivel, sexo, pasta_cache, periodos_incompletos)
    pesos = list(padrao) if padrao is not None else populacao_padrao(pasta_cache)
    todos = list(dict.fromkeys(g for faixa in FAIXAS for g in grupos_da_faixa(faixa)))
    nao_evitaveis = ("mal_definidas", "demais")
    linhas = []
    for colunas, pessoas, causas in somas:
        total = sum(sum(v) for v in causas.values())
        motivos = []
        if total < MINIMO_OBITOS:
            motivos.append("obitos")
        if sum(pessoas) < MINIMO_POPULACAO:
            motivos.append("populacao")
        for faixa, idades in FAIXAS.items():
            contagem = {g: 0 for g in grupos_da_faixa(faixa)}
            por_idade = [0] * NG
            for causa, obitos in causas.items():
                grupo = grupo_evitavel(causa, faixa)
                n = sum(obitos[i] for i in idades)
                contagem[grupo] += n
                if grupo not in nao_evitaveis:
                    for i in idades:
                        por_idade[i] += obitos[i]
            obitos_faixa = sum(contagem.values())
            evitaveis = sum(por_idade)
            expostos = sum(pessoas[i] for i in idades)
            linha = {**colunas, "faixa": faixa, "obitos": obitos_faixa, "evitaveis": evitaveis,
                     "prop_evitaveis": evitaveis / obitos_faixa if obitos_faixa else None,
                     "pessoas_ano": expostos}
            linha.update({g: contagem.get(g) for g in todos})
            for g in todos:
                if g not in nao_evitaveis:
                    linha["taxa_" + g] = (contagem[g] / expostos * POR
                                          if g in contagem and expostos and not motivos else None)
            campos = ("taxa_evitaveis", "taxa_evitaveis_ic_inf", "taxa_evitaveis_ic_sup",
                      "taxa_padronizada_evitaveis", "taxa_padronizada_evitaveis_ic_inf",
                      "taxa_padronizada_evitaveis_ic_sup")
            if motivos or not expostos:
                linha.update(dict.fromkeys(campos))
            else:
                inf, sup = limites_poisson(evitaveis)
                padronizada = padronizar([por_idade[i] for i in idades],
                                         [pessoas[i] for i in idades], [pesos[i] for i in idades])
                linha.update(zip(campos, (evitaveis / expostos * POR, inf / expostos * POR,
                                          sup / expostos * POR) + padronizada))
            linha["suprimido_por"] = "+".join(motivos)
            linhas.append(linha)
    return linhas
