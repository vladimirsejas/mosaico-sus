"""Estimativa de incerteza por simulação de Poisson."""

import math
import random

from .tabua import tabua_de_vida


def sortear_poisson(lam, rng):
    """Sorteia uma contagem de Poisson usando o gerador recebido."""
    if lam <= 0:
        return 0
    if lam < 30:
        limite, k, p = math.exp(-lam), 0, 1.0
        while True:
            p *= rng.random()
            if p <= limite:
                return k
            k += 1
    return max(0, int(round(rng.gauss(lam, math.sqrt(lam)))))


def intervalo_95(valores):
    """Devolve os percentis 2,5% e 97,5% da lista."""
    v = sorted(x for x in valores if x == x)
    if len(v) < 20:
        return (float("nan"), float("nan"))
    return (v[int(0.025 * (len(v) - 1))], v[int(0.975 * (len(v) - 1))])


def intervalo_e0(obitos, pessoas_ano, sexo, simulacoes=200, semente=20261124):
    """Calcula e0 e seu intervalo de 95% por simulação dos óbitos."""
    pontual = tabua_de_vida(obitos, pessoas_ano, sexo)
    if pontual is None:
        return None
    rng = random.Random(semente)
    valores = []
    for _ in range(simulacoes):
        sorteados = [sortear_poisson(x, rng) for x in obitos]
        resultado = tabua_de_vida(sorteados, pessoas_ano, sexo)
        if resultado is not None and resultado["e0"] == resultado["e0"]:
            valores.append(resultado["e0"])
    inferior, superior = intervalo_95(valores)
    return {"e0": pontual["e0"], "inferior": inferior, "superior": superior}
