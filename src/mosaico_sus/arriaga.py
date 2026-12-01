"""Decomposição clássica de Arriaga da diferença entre duas tábuas de vida."""

from .idades import ROTULOS


def decompor(tabua_a, tabua_b):
    """Decompõe e0(B) - e0(A) em efeitos por faixa etária.

    Usa a fórmula discreta de Arriaga (1984), na forma apresentada por
    Preston, Heuveline e Guillot. A tábua A é a referência e B é a comparação.
    A segunda parcela reúne o efeito indireto e a interação.
    """
    la, lb = tabua_a.get("l"), tabua_b.get("l")
    La, Lb = tabua_a.get("L"), tabua_b.get("L")
    Tb = tabua_b.get("T")
    if not all(isinstance(v, list) and len(v) == 18 for v in (la, lb, La, Lb, Tb)):
        raise ValueError("as tábuas precisam conter 18 grupos em l, L e T")
    if la[0] <= 0:
        raise ValueError("a tábua de referência precisa ter l0 positivo")
    contribuicoes = []
    for i, faixa in enumerate(ROTULOS):
        if la[i] <= 0 or lb[i] <= 0:
            raise ValueError("não é possível decompor uma faixa sem sobreviventes")
        direta = (la[i] / la[0]) * (Lb[i] / lb[i] - La[i] / la[i])
        indireta_interacao = 0.0
        if i < 17:
            if la[i + 1] <= 0 or lb[i + 1] <= 0:
                raise ValueError("não é possível decompor a faixa seguinte sem sobreviventes")
            indireta_interacao = (Tb[i + 1] / la[0]) * (
                la[i] / lb[i] - la[i + 1] / lb[i + 1]
            )
        contribuicoes.append({
            "faixa": faixa,
            "direta": direta,
            "indireta_interacao": indireta_interacao,
            "contribuicao": direta + indireta_interacao,
        })
    return contribuicoes
