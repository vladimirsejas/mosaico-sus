"""Avisos de cobertura dos dados baixados. Nunca interrompem o cálculo."""

LIMITE_MUNICIPIOS = 0.5


def verificar_cobertura(anos, esperados, com_obitos, com_populacao,
                        limite=LIMITE_MUNICIPIOS):
    """Devolve uma lista de mensagens de aviso (vazia se estiver tudo bem).

    anos: anos pedidos. esperados: número de municípios esperados (CADMUN).
    com_obitos e com_populacao: dicionários ano -> conjunto de municípios
    que tiveram óbitos ou população naquele ano.
    """
    avisos = []
    for ano in anos:
        n_obitos = len(com_obitos.get(ano, ()))
        n_pop = len(com_populacao.get(ano, ()))
        if n_obitos == 0:
            avisos.append("ano %d sem nenhum óbito nos dados baixados" % ano)
        if n_pop == 0:
            avisos.append("ano %d sem população nos dados baixados" % ano)
        if esperados:
            if 0 < n_obitos < limite * esperados:
                avisos.append("ano %d: óbitos em só %d de %d municípios esperados"
                              % (ano, n_obitos, esperados))
            if 0 < n_pop < limite * esperados:
                avisos.append("ano %d: população em só %d de %d municípios esperados"
                              % (ano, n_pop, esperados))
    return avisos
