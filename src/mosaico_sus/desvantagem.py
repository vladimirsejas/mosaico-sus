"""Municípios com esperança de vida persistentemente abaixo da do estado.

Em cada período completo, a diferença município menos estado tem intervalo de
95% pelo método MOVER (comparar.diferenca_com_intervalo). O período conta
como "abaixo" quando o intervalo inteiro fica abaixo de zero. É persistente o
município abaixo em todos os períodos pedidos, com pelo menos MINIMO_PERIODOS.

O estado inclui o próprio município, e o método supõe estimativas
independentes; a correlação positiva entre os dois torna o intervalo mais
largo que o necessário (marca menos, não mais). Descritivo: não indica causa.
"""

from .comparar import diferenca_com_intervalo
from .expectativa import expectativa_de_vida

MINIMO_PERIODOS = 3


def _e0(linha):
    return (linha.get("e0"), linha.get("e0_ic_inf"), linha.get("e0_ic_sup"))


def classificar_municipio(avaliados, abaixo, pedidos):
    """(persistente, situacao) a partir das contagens de períodos."""
    if avaliados < MINIMO_PERIODOS:
        return None, "dados insuficientes: menos de %d períodos com dados" % MINIMO_PERIODOS
    if abaixo < avaliados:
        return False, "não persistente"
    if avaliados < pedidos:
        return None, ("dados insuficientes: abaixo em todos os períodos avaliados, mas há "
                      "períodos sem dados")
    return True, "persistente"


def desvantagem_persistente(ufs, anos, sexo="0", pasta_cache=None):
    """Uma linha por município e sexo, só com períodos completos.

    sexo: "0" (ambos, padrão), "1", "2" ou None (homens e mulheres separados).
    """
    comum = {"sexo": sexo, "pasta_cache": pasta_cache}
    municipios = expectativa_de_vida(ufs, anos, "municipio", **comum)
    estados = {(l["codigo"], l["periodo"], l["sexo"]): l
               for l in expectativa_de_vida(ufs, anos, "uf", **comum)}
    pedidos = sorted({p for _c, p, _s in estados})
    grupos = {}
    for l in municipios:
        grupos.setdefault((l["codigo"], l["sexo"]), []).append(l)
    saida = []
    for (codigo, sx), linhas in sorted(grupos.items()):
        avaliados, abaixo, diferencas = 0, [], []
        for l in sorted(linhas, key=lambda x: x["periodo"]):
            estado = estados.get((codigo[:2], l["periodo"], sx))
            if estado is None:
                continue
            d, _inferior, superior = diferenca_com_intervalo(_e0(estado), _e0(l))
            if d is None or superior is None or superior != superior:
                continue
            avaliados += 1
            diferencas.append(d)
            if superior < 0:
                abaixo.append(l["periodo"])
        persistente, situacao = classificar_municipio(avaliados, len(abaixo), len(pedidos))
        saida.append({
            "nivel": "municipio", "codigo": codigo, "nome": linhas[0].get("nome", ""),
            "sexo": sx, "periodos_pedidos": len(pedidos), "periodos_avaliados": avaliados,
            "periodos_abaixo": len(abaixo), "quais_abaixo": ", ".join(abaixo),
            "diferenca_media": sum(diferencas) / len(diferencas) if diferencas else None,
            "persistente": persistente, "situacao": situacao,
        })
    return saida
