"""Definições das faixas etárias usadas nas tábuas de vida."""

INICIO = [0, 1] + list(range(5, 85, 5))
LARG = [1, 4] + [5] * 15 + [None]       # None = intervalo aberto (80 e mais)
NG = len(INICIO)


ROTULOS = ["0", "1-4"] + ["%d-%d" % (a, a + 4) for a in range(5, 80, 5)] + ["80+"]


def grupo_da_idade(anos):
    if not anos >= 0:
        raise ValueError("idade inválida: %r" % (anos,))
    if anos >= 80:
        return NG - 1
    if anos == 0:
        return 0
    if anos < 5:
        return 1
    return 2 + (anos - 5) // 5



# Faixas opcionais com a última aberta em 90 e mais (0, 1-4, ..., 85-89, 90+).
# O POPSVS do DATASUS traz a população só até 80 e mais; para usar estas faixas
# a população por faixa precisa ser informada pelo usuário.
INICIO_90 = [0, 1] + list(range(5, 95, 5))
LARG_90 = [1, 4] + [5] * 17 + [None]
NG_90 = len(INICIO_90)
ROTULOS_90 = ["0", "1-4"] + ["%d-%d" % (a, a + 4) for a in range(5, 90, 5)] + ["90+"]
FAIXAS = {80: (INICIO, LARG), 90: (INICIO_90, LARG_90)}
