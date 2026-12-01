"""Grupos de causa de morte pelos capítulos da CID-10."""

# Intervalos de categorias de três caracteres, inclusive nos dois extremos.
CAUSAS = {
    "neoplasias": ("C00", "D48"),
    "circulatorias": ("I00", "I99"),
    "respiratorias": ("J00", "J99"),
    "externas": ("V01", "Y98"),
}


def intervalo_da_causa(causa):
    """Devolve (inicio, fim) para um nome de grupo ou um intervalo 'I00-I99'."""
    if causa in CAUSAS:
        return CAUSAS[causa]
    partes = str(causa).upper().split("-")
    if len(partes) == 2 and all(len(p) == 3 for p in partes):
        inicio, fim = partes
        if inicio <= fim:
            return inicio, fim
    raise ValueError(
        "grupo de causa inválido: %r (use %s ou um intervalo como 'I00-I99')"
        % (causa, ", ".join(sorted(CAUSAS)))
    )


def causa_no_intervalo(codigo, intervalo):
    """Diz se um código de CAUSABAS cai no intervalo (compara 3 caracteres)."""
    inicio, fim = intervalo
    return inicio <= str(codigo).upper()[:3] <= fim


def filtrar_por_causa(contagens, causa):
    """Soma as contagens com causa no grupo e devolve chaves (município, sexo, grupo).

    contagens deve ter chaves (município, sexo, grupo, causa), como as de
    contar_obitos(..., preservar_causa=True).
    """
    intervalo = intervalo_da_causa(causa)
    saida = {}
    for (municipio, sexo, grupo, codigo), total in contagens.items():
        if causa_no_intervalo(codigo, intervalo):
            chave = (municipio, sexo, grupo)
            saida[chave] = saida.get(chave, 0) + total
    return saida
