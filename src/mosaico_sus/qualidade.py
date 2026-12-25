"""Qualidade do registro de óbitos por território e período.

Calcula, a partir das mesmas contagens do SIM usadas na tábua de vida, duas
medidas clássicas de qualidade da causa básica:

* proporção de óbitos com causa mal definida (capítulo XVIII da CID-10,
  R00-R99) entre todos os óbitos;
* proporção de óbitos por eventos de intenção indeterminada (Y10-Y34) entre
  os óbitos por causas externas (V01-Y98), com destaque para os de arma de
  fogo de intenção indeterminada (Y22-Y24), que entram na definição de
  homicídios de causas.GRUPOS_COMPOSTOS.

Cada proporção sai com intervalo de 95% de Wilson. Os denominadores são os
óbitos com sexo, idade e município de residência válidos, os mesmos da tábua
de vida. Não baixa nada além do SIM e do cadastro de municípios.
"""

import math
import warnings
from collections import defaultdict

from .causas import CAUSAS, causa_no_intervalo
from .datasus import CAMINHO_CADMUN, CAMINHO_SIM, ler_cadmun
from .privacidade import MINIMO_OBITOS
from .regioes import avisar_sem_regiao
from .territorio import (
    PERIODOS, _identificacao, _periodos_disponiveis, _unidade, validar_periodos_incompletos,
)

MAL_DEFINIDAS = ("R00", "R99")
INDETERMINADAS = ("Y10", "Y34")
ARMA_INDETERMINADA = ("Y22", "Y24")
Z_95 = 1.959963984540054


def intervalo_wilson(eventos, total, z=Z_95):
    """Intervalo de Wilson para uma proporção; None se total for zero."""
    if total <= 0:
        return None
    p = eventos / total
    denominador = 1 + z * z / total
    centro = (p + z * z / (2 * total)) / denominador
    margem = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominador
    return max(0.0, centro - margem), min(1.0, centro + margem)


def classificar(codigo):
    """Devolve as marcas de qualidade de um código de causa básica."""
    return {
        "mal_definidas": causa_no_intervalo(codigo, MAL_DEFINIDAS),
        "externas": causa_no_intervalo(codigo, CAUSAS["externas"]),
        "indeterminadas": causa_no_intervalo(codigo, INDETERMINADAS),
        "arma_indeterminada": causa_no_intervalo(codigo, ARMA_INDETERMINADA),
    }


CONTAGENS = ("obitos", "mal_definidas", "externas", "indeterminadas", "arma_indeterminada")


def medidas(contagem, minimo_obitos=MINIMO_OBITOS):
    """Transforma as contagens de uma unidade nas proporções com intervalo."""
    linha = dict(contagem)
    total, externas = contagem["obitos"], contagem["externas"]
    suprimir = total < minimo_obitos
    pares = (
        ("prop_mal_definidas", contagem["mal_definidas"], total),
        ("prop_indeterminadas_externas", contagem["indeterminadas"], externas),
        ("prop_arma_indeterminada_externas", contagem["arma_indeterminada"], externas),
    )
    for nome, eventos, base in pares:
        ic = None if suprimir else intervalo_wilson(eventos, base)
        linha[nome] = None if ic is None else eventos / base
        linha[nome + "_ic_inf"] = None if ic is None else ic[0]
        linha[nome + "_ic_sup"] = None if ic is None else ic[1]
    linha["suprimido_por"] = "obitos" if suprimir else ""
    return linha


def qualidade_do_registro(ufs, anos, nivel, sexo=None, pasta_cache=None,
                          periodos_incompletos="excluir"):
    """Qualidade da causa básica do SIM por território, período e sexo.

    Aceita ufs, anos, nivel, sexo ("1", "2", "0" para ambos somados ou None
    para uma linha por sexo), pasta_cache e periodos_incompletos como
    expectativa.expectativa_de_vida. Devolve uma lista de dicionários com
    obitos, mal_definidas, externas, indeterminadas, arma_indeterminada e as
    proporções prop_mal_definidas (sobre todos os óbitos),
    prop_indeterminadas_externas e prop_arma_indeterminada_externas (sobre
    as causas externas), cada uma com _ic_inf e _ic_sup (Wilson, 95%).
    Unidades com menos de privacidade.MINIMO_OBITOS óbitos no período ficam
    com as proporções em None e suprimido_por="obitos".
    """
    from . import expectativa as exp

    if isinstance(ufs, str):
        ufs = [ufs]
    ufs = [str(uf).upper() for uf in ufs]
    desconhecidas = [uf for uf in ufs if uf not in exp.COD_UF]
    if desconhecidas:
        raise ValueError("UF inválida: " + ", ".join(desconhecidas))
    if nivel not in ("municipio", "microrregiao", "regiao_saude", "uf", "brasil"):
        raise ValueError("nível territorial inválido")
    if sexo not in (None, "1", "2", "0"):
        raise ValueError("sexo deve ser None, '1', '2' ou '0' (ambos os sexos somados)")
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
    periodo_do_ano = {a: nome for nome, lista in periodos.items() for a in lista}

    soma = defaultdict(lambda: dict.fromkeys(CONTAGENS, 0))
    marcas = {}
    obitos_mun = defaultdict(int)
    for ano in lista_anos:
        periodo = periodo_do_ano.get(ano)
        if periodo is None:
            continue
        for uf in ufs:
            contagens, _ignorados, tem_causa = exp._contagens_sim(CAMINHO_SIM % (uf, ano), cache)
            if not tem_causa:
                raise ValueError("DBF do SIM sem o campo CAUSABAS")
            for (municipio, sx, _grupo, causa), n in contagens.items():
                if municipio not in municipios:
                    continue
                if sexo in ("1", "2") and sx != sexo:
                    continue
                obitos_mun[municipio] += n
                unidade = _unidade(municipio, cadastro, nivel)
                if unidade is None:
                    continue
                chave = (unidade, periodo, "0" if sexo == "0" else sx)
                if causa not in marcas:
                    marcas[causa] = classificar(causa)
                destino = soma[chave]
                destino["obitos"] += n
                for nome, sim in marcas[causa].items():
                    if sim:
                        destino[nome] += n

    avisar_sem_regiao(nivel, obitos_mun, obitos_mun)
    linhas = []
    for (unidade, periodo, sx), contagem in sorted(soma.items()):
        anos_periodo = periodos[periodo]
        base = {**_identificacao(nivel, unidade, cadastro), "periodo": periodo, "sexo": sx,
                "anos_periodo": ",".join(str(a) for a in anos_periodo),
                "periodo_completo": len(anos_periodo) == len(PERIODOS[periodo])}
        base.update(contagem)
        linhas.append(medidas(base))
    return linhas
