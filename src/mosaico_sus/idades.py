"""Definições das faixas etárias usadas nas tábuas de vida."""

INICIO = [0, 1] + list(range(5, 85, 5))
LARG = [1, 4] + [5] * 15 + [None]       # None = intervalo aberto (80 e mais)
NG = len(INICIO)


ROTULOS = ["0", "1-4"] + ["%d-%d" % (a, a + 4) for a in range(5, 80, 5)] + ["80+"]


def grupo_da_idade(anos):
    if anos >= 80:
        return NG - 1
    if anos == 0:
        return 0
    if anos < 5:
        return 1
    return 2 + (anos - 5) // 5

