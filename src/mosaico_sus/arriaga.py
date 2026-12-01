"""Decomposição por faixa etária da diferença entre duas tábuas de vida."""

from .idades import ROTULOS


def decompor(tabua_a, tabua_b):
    """Devolve a contribuição de cada faixa para a diferença de e0.

    A contribuição é a diferença dos anos-pessoa vividos em cada faixa
    (L da tábua B menos L da tábua A). Como a raiz das duas tábuas é l0=1,
    a soma das contribuições reproduz exatamente e0(B) - e0(A).
    """
    if len(tabua_a.get("L", [])) != len(ROTULOS) or len(tabua_b.get("L", [])) != len(ROTULOS):
        raise ValueError("as tábuas precisam conter os 18 grupos em L")
    contrib = []
    for rotulo, la, lb in zip(ROTULOS, tabua_a["L"], tabua_b["L"]):
        contrib.append({"faixa": rotulo, "contribuicao": lb - la})
    return contrib
