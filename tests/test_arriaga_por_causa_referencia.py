"""Validação da decomposição por causa contra um método independente.

A decomposição de Arriaga por causa (Arriaga, 1989; Preston, Heuveline e
Guillot, 2001) é comparada com a decomposição contínua de Horiuchi, Wilmoth
e Pletcher (2008), calculada aqui por integração numérica direta sobre a
tábua de vida do pacote. Os dois métodos são independentes e, para
diferenças moderadas de mortalidade, devem chegar a parcelas por causa
muito próximas e à mesma diferença total de e0.
"""

import pytest

from mosaico_sus.arriaga import decompor
from mosaico_sus.arriaga_causas import CAUSAS, CAUSAS_CONHECIDAS, decompor_por_causa
from mosaico_sus.idades import NG
from mosaico_sus.tabua import tabua_de_vida

PY = [100000.0] * NG


def _taxas(fatores):
    """Taxas por causa e faixa com perfis etários diferentes por causa."""
    base = {
        "neoplasias": [0.00005 * (1.30 ** i) for i in range(NG)],
        "circulatorias": [0.00002 * (1.38 ** i) for i in range(NG)],
        "respiratorias": [0.0010 if i == 0 else 0.00002 * (1.33 ** i) for i in range(NG)],
        "externas": [0.0010 if 3 <= i <= 8 else 0.0003 for i in range(NG)],
        "outras": [0.012 if i == 0 else 0.0002 * (1.28 ** i) for i in range(NG)],
    }
    return {c: [2.0 * v * fatores[c] for v in base[c]] for c in CAUSAS}


A = _taxas({"neoplasias": 1.0, "circulatorias": 1.0, "respiratorias": 1.0,
            "externas": 1.0, "outras": 1.0})
B = _taxas({"neoplasias": 0.90, "circulatorias": 0.75, "respiratorias": 1.10,
            "externas": 1.40, "outras": 0.85})


def _total(taxas):
    return [sum(taxas[c][i] for c in CAUSAS) for i in range(NG)]


def _e0(total):
    obitos = [m * p for m, p in zip(total, PY)]
    return tabua_de_vida(obitos, PY, "1")["e0"]


def _horiuchi(a, b, passos=200):
    """Decomposição contínua por causa (Horiuchi et al., 2008)."""
    resultado = {c: 0.0 for c in CAUSAS}
    for k in range(passos):
        t = (k + 0.5) / passos
        meio = {c: [a[c][i] + (b[c][i] - a[c][i]) * t for i in range(NG)] for c in CAUSAS}
        for c in CAUSAS:
            for i in range(NG):
                passo = (b[c][i] - a[c][i]) / passos
                if passo == 0:
                    continue
                acima = {k2: list(v) for k2, v in meio.items()}
                abaixo = {k2: list(v) for k2, v in meio.items()}
                acima[c][i] += passo / 2
                abaixo[c][i] -= passo / 2
                resultado[c] += _e0(_total(acima)) - _e0(_total(abaixo))
    return resultado


def _arriaga_por_causa(a, b):
    total_a, total_b = _total(a), _total(b)
    tab_a = tabua_de_vida([m * p for m, p in zip(total_a, PY)], PY, "1")
    tab_b = tabua_de_vida([m * p for m, p in zip(total_b, PY)], PY, "1")
    partes = decompor(tab_a, tab_b)
    conhecidas_a = {c: a[c] for c in CAUSAS_CONHECIDAS}
    conhecidas_b = {c: b[c] for c in CAUSAS_CONHECIDAS}
    saida = decompor_por_causa(partes, conhecidas_a, conhecidas_b, total_a, total_b)
    return saida, tab_b["e0"] - tab_a["e0"]


def test_arriaga_por_causa_concorda_com_horiuchi():
    arriaga, diferenca = _arriaga_por_causa(A, B)
    horiuchi = _horiuchi(A, B)

    # A diferença total é a mesma nos dois métodos.
    assert sum(horiuchi.values()) == pytest.approx(diferenca, abs=1e-6)
    assert arriaga["diferenca_total_e0"] == pytest.approx(diferenca, abs=1e-9)
    assert arriaga["residuo_total"] == pytest.approx(0.0, abs=1e-12)

    # Os métodos não são idênticos (Arriaga é discreto, Horiuchi é contínuo),
    # mas, para uma diferença de cerca de 2 anos em e0, cada causa deve ficar
    # a menos de 0,05 ano (menos de três semanas) entre os dois.
    tolerancia = 0.05
    for causa in CAUSAS:
        assert arriaga["totais_por_causa"][causa] == pytest.approx(
            horiuchi[causa], abs=tolerancia
        ), causa


def test_sinais_das_causas_seguem_a_mudanca_das_taxas():
    arriaga, _ = _arriaga_por_causa(A, B)
    totais = arriaga["totais_por_causa"]
    # Taxas que caem em B aumentam e0 (parcela positiva); as que sobem reduzem.
    assert totais["circulatorias"] > 0
    assert totais["neoplasias"] > 0
    assert totais["outras"] > 0
    assert totais["externas"] < 0
    assert totais["respiratorias"] < 0
