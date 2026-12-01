"""Cálculo de tábuas de vida abreviadas."""

from .idades import INICIO, LARG, NG


def tabua_de_vida(obitos, pessoas_ano, sexo):
    """Calcula indicadores de uma tábua de vida para um sexo."""
    if sexo not in ("1", "2"):
        raise ValueError("sexo deve ser '1' (homens) ou '2' (mulheres)")
    D = list(obitos)
    PY = list(pessoas_ano)
    if len(D) != NG or len(PY) != NG:
        raise ValueError("obitos e pessoas_ano devem ter 18 grupos")
    if any(p <= 0 for p in PY):
        return None
    return _tabua_referencia(D, PY, sexo)


def _tabua_referencia(D, PY, sexo):
    """Implementação matemática portada sem alterações do EXPVIDA."""
    def tabua(D, PY, sexo):
        """D, PY: listas por grupo de idade. Devolve dict com indicadores, ou None se nao calculavel."""
        if PY[0] <= 0 or PY[-1] <= 0 or any(p <= 0 for p in PY):
            return None
        m = [D[i] / PY[i] for i in range(NG)]
        a = [None] * NG
        m0 = m[0]
        if sexo == "1":
            a[0] = 0.330 if m0 >= 0.107 else 0.045 + 2.684 * m0
            a[1] = 1.352 if m0 >= 0.107 else 1.651 - 2.816 * m0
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
            return T[i] / l[i] if l[i] > 0 else float("nan")
    
        i15, i40, i60 = INICIO.index(15), INICIO.index(40), INICIO.index(60)
        return {
            "e0_80": sum(L[:-1]) / l[0],                 # anos vividos entre 0 e 80 (nao depende da faixa 80+)
            "q0": q[0],                                  # probabilidade de morrer antes de 1 ano
            "q1_4": q[1],                                # entre 1 e 5 anos
            "q15_60": 1.0 - l[INICIO.index(60)] / l[i15],  # entre 15 e 60 anos
            "e0": e(0), "e15": e(i15), "e40": e(i40), "e60": e(i60),
        }
