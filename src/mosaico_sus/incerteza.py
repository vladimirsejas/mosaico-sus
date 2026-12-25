"""Estimativa de incerteza por simulação de Poisson.

Os intervalos são condicionais à população observada: só os óbitos são
sorteados; as pessoas-ano (denominadores) ficam fixas em todas as simulações.
Não incluem erro das estimativas populacionais, cobertura ou sub-registro.
"""

import math
import random

from .tabua import _validar_entrada, tabua_de_vida

# Fração das simulações sem tábua calculável a partir da qual não há intervalo:
# é o tamanho de uma cauda do intervalo de 95%.
MAXIMO_SEM_TABUA = 0.025


def sortear_poisson(lam, rng):
    """Sorteia uma contagem de Poisson usando o gerador recebido."""
    if not (math.isfinite(lam) and lam >= 0):
        raise ValueError("a média da Poisson deve ser finita e não negativa: %r" % (lam,))
    if lam == 0:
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


def _intervalo_de_simulacoes(valores, simulacoes):
    """intervalo_95, ou (None, None) se o intervalo não puder ser determinado.

    Simulações sem tábua (nenhum óbito sorteado na faixa aberta) equivalem a
    esperança de vida sem limite. Descartá-las em grande número estreitaria o
    intervalo e esconderia a instabilidade.
    """
    if simulacoes - len(valores) > MAXIMO_SEM_TABUA * simulacoes:
        return None, None
    inferior, superior = intervalo_95(valores)
    return (None, None) if inferior != inferior else (inferior, superior)


def intervalo_e0(obitos, pessoas_ano, sexo, simulacoes=200, semente=20261124, faixa_final=80):
    """Calcula e0 e seu intervalo de 95% por simulação dos óbitos.

    inferior e superior são None quando mais de 2,5% das simulações não
    permitem montar a tábua.
    """
    pontual = tabua_de_vida(obitos, pessoas_ano, sexo, faixa_final)
    if pontual is None:
        return None
    rng = random.Random(semente)
    valores = []
    for _ in range(simulacoes):
        sorteados = [sortear_poisson(x, rng) for x in obitos]
        resultado = tabua_de_vida(sorteados, pessoas_ano, sexo, faixa_final)
        if resultado is not None and resultado["e0"] == resultado["e0"]:
            valores.append(resultado["e0"])
    inferior, superior = _intervalo_de_simulacoes(valores, simulacoes)
    return {"e0": pontual["e0"], "inferior": inferior, "superior": superior}


def intervalo_causa(obitos_causa, obitos_total, pessoas_ano, sexo,
                    simulacoes=200, semente=20261124, reducao=1.0):
    """Calcula e0 total, e0 sem a causa e o ganho, com intervalos de 95%.

    reducao (0 a 1) é a fração dos óbitos da causa retirada; com 1 (padrão) é
    a causa eliminada. Com 0,2, "sem_causa" é o cenário com 20% a menos
    óbitos pela causa. É um cenário matemático, não uma previsão.

    A taxa sem a causa é a taxa total menos a taxa da causa, nunca abaixo de
    zero (como o denominador é o mesmo, equivale a subtrair os óbitos).
    Na simulação, óbitos da causa e das outras causas são sorteados por
    Poisson de forma independente.
    """
    total = tabua_de_vida(obitos_total, pessoas_ano, sexo)
    _validar_entrada(obitos_causa, "obitos_causa", "óbitos não podem ser negativos")
    # A causa nunca passa do total, no cálculo pontual e nos sorteios.
    obitos_causa = [min(c, t) for c, t in zip(obitos_causa, obitos_total)]
    outras = [t - c for t, c in zip(obitos_total, obitos_causa)]
    if not 0 <= reducao <= 1:
        raise ValueError("a redução deve estar entre 0 e 1 (0% a 100%)")
    resta = 1 - reducao
    sem = tabua_de_vida([o + resta * c for o, c in zip(outras, obitos_causa)],
                        pessoas_ano, sexo)
    if total is None or sem is None:
        return None
    rng = random.Random(semente)
    sem_v, ganho_v = [], []
    for _ in range(simulacoes):
        sc = [sortear_poisson(x, rng) for x in obitos_causa]
        so = [sortear_poisson(x, rng) for x in outras]
        r_tot = tabua_de_vida([a + b for a, b in zip(sc, so)], pessoas_ano, sexo)
        r_sem = tabua_de_vida([o + resta * c for o, c in zip(so, sc)], pessoas_ano, sexo)
        if r_tot is None or r_sem is None:
            continue
        if r_tot["e0"] != r_tot["e0"] or r_sem["e0"] != r_sem["e0"]:
            continue
        sem_v.append(r_sem["e0"])
        ganho_v.append(r_sem["e0"] - r_tot["e0"])
    sem_ic = _intervalo_de_simulacoes(sem_v, simulacoes)
    ganho_ic = _intervalo_de_simulacoes(ganho_v, simulacoes)
    return {
        "e0_total": total["e0"], "e0_sem_causa": sem["e0"],
        "ganho_e0": sem["e0"] - total["e0"],
        "e0_sem_causa_ic_inf": sem_ic[0], "e0_sem_causa_ic_sup": sem_ic[1],
        "ganho_e0_ic_inf": ganho_ic[0], "ganho_e0_ic_sup": ganho_ic[1],
    }
