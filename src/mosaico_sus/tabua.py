"""Cálculo de tábuas de vida abreviadas."""

from math import isfinite
from numbers import Real

from .idades import FAIXAS, INICIO, LARG


def _validar_entrada(valores, nome, rotulo_negativo):
    """Rejeita valores não numéricos, NaN, infinitos e negativos com mensagem clara."""
    for indice, valor in enumerate(valores):
        if isinstance(valor, bool) or not isinstance(valor, Real):
            raise ValueError("%s[%d] não é numérico: %r" % (nome, indice, valor))
        if not isfinite(valor):
            raise ValueError("%s[%d] é %s; informe valores finitos"
                             % (nome, indice, "NaN" if valor != valor else "infinito"))
        if valor < 0:
            raise ValueError("%s[%d] = %r: %s" % (nome, indice, valor, rotulo_negativo))


def tabua_de_vida(obitos, pessoas_ano, sexo, faixa_final=80):
    """Calcula indicadores e componentes da tábua de vida para um sexo.

    faixa_final=80 (padrão) usa 18 grupos, com o último em 80 e mais.
    faixa_final=90 usa 20 grupos (0, 1-4, ..., 85-89, 90 e mais); nesse caso
    obitos e pessoas_ano precisam trazer 20 grupos, e a população dos grupos
    80-84, 85-89 e 90+ deve ser informada por quem chama.

    sexo="0" calcula para ambos os sexos: quem chama soma os óbitos e as
    pessoas-ano dos dois sexos, e os coeficientes de nax das faixas 0 e 1-4,
    que são definidos por sexo, entram como a média dos coeficientes de homens
    e mulheres (convenção deste pacote; não vem do EXPVIDA).

    Validação da entrada: óbitos e pessoas-ano precisam ser números finitos.
    NaN, infinito, valores não numéricos, óbitos negativos e população
    negativa levantam ValueError com a faixa problemática. População igual
    a zero em alguma faixa não é erro: a tábua não é calculável e o
    resultado é None (como antes; agregar() usa isso em áreas pequenas).
    """
    if sexo not in ("1", "2", "0"):
        raise ValueError("sexo deve ser '1' (homens), '2' (mulheres) ou '0' (ambos)")
    if faixa_final not in FAIXAS:
        raise ValueError("faixa_final deve ser 80 ou 90")
    inicio, larg = FAIXAS[faixa_final]
    D = list(obitos)
    PY = list(pessoas_ano)
    if len(D) != len(inicio) or len(PY) != len(inicio):
        raise ValueError("obitos e pessoas_ano devem ter %d grupos" % len(inicio))
    _validar_entrada(D, "obitos", "óbitos não podem ser negativos")
    _validar_entrada(PY, "pessoas_ano", "população não pode ser negativa")
    if any(p <= 0 for p in PY):
        return None
    return _tabua_referencia(D, PY, sexo, inicio, larg)


def _tabua_referencia(D, PY, sexo, INICIO=INICIO, LARG=LARG):
    """Implementação matemática portada sem alterações do EXPVIDA.

    INICIO e LARG permitem a versão de 20 grupos (faixa final em 90 e mais),
    com a mesma fórmula da ampliação do EXPVIDA: nax = n/2 nas faixas a partir
    de 5 anos e faixa aberta fechada por 1/m.
    """
    NG = len(INICIO)
    if PY[0] <= 0 or PY[-1] <= 0 or any(p <= 0 for p in PY):
        return None
    m = [D[i] / PY[i] for i in range(NG)]
    a = [None] * NG
    m0 = m[0]
    if sexo == "1":
        a[0] = 0.330 if m0 >= 0.107 else 0.045 + 2.684 * m0
        a[1] = 1.352 if m0 >= 0.107 else 1.651 - 2.816 * m0
    elif sexo == "0":
        a[0] = ((0.330 if m0 >= 0.107 else 0.045 + 2.684 * m0)
                + (0.350 if m0 >= 0.107 else 0.053 + 2.800 * m0)) / 2.0
        a[1] = ((1.352 if m0 >= 0.107 else 1.651 - 2.816 * m0)
                + (1.361 if m0 >= 0.107 else 1.522 - 1.518 * m0)) / 2.0
    else:
        a[0] = 0.350 if m0 >= 0.107 else 0.053 + 2.800 * m0
        a[1] = 1.361 if m0 >= 0.107 else 1.522 - 1.518 * m0
    for i in range(2, NG - 1):
        a[i] = LARG[i] / 2.0
    q = [0.0] * NG
    for i in range(NG - 1):
        n = LARG[i]
        q[i] = min(1.0, n * m[i] / (1.0 + (n - a[i]) * m[i]))
    q[-1] = 1.0
    l = [1.0] * NG
    for i in range(1, NG):
        l[i] = l[i - 1] * (1.0 - q[i - 1])
    L = [0.0] * NG
    for i in range(NG - 1):
        n = LARG[i]
        L[i] = n * l[i + 1] + a[i] * (l[i] - l[i + 1])
    if m[-1] <= 0:
        return None
    L[-1] = l[-1] / m[-1]
    T = [0.0] * NG
    T[-1] = L[-1]
    for i in range(NG - 2, -1, -1):
        T[i] = T[i + 1] + L[i]

    def e(i):
        return T[i] / l[i] if l[i] > 0 else None  # ninguém chega à idade

    i15, i40, i60 = INICIO.index(15), INICIO.index(40), INICIO.index(60)
    return {
        "e0_80": sum(L[:INICIO.index(80)]) / l[0],
        "q0": q[0],
        "q1_4": q[1],
        "q15_60": 1.0 - l[i60] / l[i15] if l[i15] > 0 else None,
        "e0": e(0), "e15": e(i15), "e40": e(i40), "e60": e(i60),
        "l": l, "L": L, "T": T,
    }


def somar_sexos(obitos_homens, obitos_mulheres, pessoas_ano_homens, pessoas_ano_mulheres):
    """Soma óbitos e pessoas-ano dos dois sexos, grupo a grupo.

    Devolve (obitos, pessoas_ano) prontos para tabua_de_vida(..., sexo="0").
    """
    if len(obitos_homens) != len(obitos_mulheres) or len(pessoas_ano_homens) != len(pessoas_ano_mulheres):
        raise ValueError("os dois sexos precisam ter o mesmo número de grupos")
    return ([a + b for a, b in zip(obitos_homens, obitos_mulheres)],
            [a + b for a, b in zip(pessoas_ano_homens, pessoas_ano_mulheres)])
