"""Supressão de indicadores de unidades territoriais pequenas."""

MINIMO_OBITOS = 100
MINIMO_POPULACAO = 1000


def suprimir(resultados, minimo_obitos=MINIMO_OBITOS, minimo_populacao=MINIMO_POPULACAO):
    """Oculta indicadores quando óbitos ou população ficam abaixo dos limites.

    A linha é copiada. Os campos de identificação e as contagens são mantidos
    para permitir auditoria agregada; os indicadores epidemiológicos são
    substituídos por None.
    """
    indicadores = (
        "e0", "e0_80", "e15", "e40", "e60", "q0", "q1_4", "q15_60",
        "e0_ic_inf", "e0_ic_sup", "e0_80_ic_inf", "e0_80_ic_sup",
        "e0_sem_causa", "ganho_e0", "e0_sem_causa_ic_inf", "e0_sem_causa_ic_sup",
        "ganho_e0_ic_inf", "ganho_e0_ic_sup",
        "e0_cenario", "ganho_e0_cenario", "e0_cenario_ic_inf", "e0_cenario_ic_sup",
        "ganho_e0_cenario_ic_inf", "ganho_e0_cenario_ic_sup",
    )
    saida = []
    for original in resultados:
        linha = dict(original)
        motivos = []
        obitos = linha.get("obitos")
        populacao = linha.get("pessoas_ano", linha.get("populacao"))
        if obitos is None or obitos < minimo_obitos:
            motivos.append("obitos")
        if populacao is None or populacao < minimo_populacao:
            motivos.append("populacao")
        if motivos:
            for campo in indicadores:
                if campo in linha:
                    linha[campo] = None
            linha["suprimido_por"] = "+".join(motivos)
        else:
            linha["suprimido_por"] = ""
        saida.append(linha)
    return saida
