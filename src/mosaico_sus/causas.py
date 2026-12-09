"""Grupos de causa de morte pelos capítulos da CID-10."""

import re

# Intervalos de categorias de três caracteres, inclusive nos dois extremos.
CAUSAS = {
    "neoplasias": ("C00", "D48"),
    "circulatorias": ("I00", "I99"),
    "respiratorias": ("J00", "J99"),
    "externas": ("V01", "Y98"),
    # Subgrupos das causas externas (capítulo XX da CID-10).
    "transporte": ("V01", "V99"),     # acidentes de transporte
    "suicidios": ("X60", "X84"),      # lesões autoprovocadas intencionalmente
    "agressoes": ("X85", "Y09"),      # agressões
}

# Grupos formados por mais de um intervalo. "homicidios" segue a definição
# usada em estudos brasileiros de homicídio (por exemplo, Soares Filho et al.,
# Ciência & Saúde Coletiva, 2020): agressões (X85-Y09), eventos de intenção
# indeterminada por arma de fogo (Y22-Y24) e intervenções legais (Y35).
GRUPOS_COMPOSTOS = {
    "homicidios": (("X85", "Y09"), ("Y22", "Y24"), ("Y35", "Y35")),
}


def _nomes_validos():
    return ", ".join(sorted(list(CAUSAS) + list(GRUPOS_COMPOSTOS)))


def intervalo_da_causa(causa):
    """Devolve (inicio, fim) para um nome de grupo ou um intervalo 'I00-I99'.

    Grupos compostos (como "homicidios") têm mais de um intervalo: use
    intervalos_da_causa para eles.
    """
    if isinstance(causa, str) and causa in CAUSAS:
        return CAUSAS[causa]
    if isinstance(causa, str) and causa in GRUPOS_COMPOSTOS:
        raise ValueError(
            "%r reúne mais de um intervalo; use intervalos_da_causa" % (causa,)
        )
    partes = str(causa).upper().split("-")
    if len(partes) == 2 and all(len(p) == 3 for p in partes):
        inicio, fim = partes
        if inicio <= fim:
            return inicio, fim
    raise ValueError(
        "grupo de causa inválido: %r (use %s ou um intervalo como 'I00-I99')"
        % (causa, _nomes_validos())
    )


def intervalos_da_causa(causa):
    """Devolve a lista de intervalos (inicio, fim) de um grupo ou intervalo."""
    if isinstance(causa, str) and causa in GRUPOS_COMPOSTOS:
        return list(GRUPOS_COMPOSTOS[causa])
    if isinstance(causa, (list, tuple)) and causa and all(
        isinstance(item, (list, tuple)) and len(item) == 2 for item in causa
    ):
        intervalos = []
        for inicio, fim in causa:
            inicio, fim = str(inicio).upper(), str(fim).upper()
            if (len(inicio) != 3 or len(fim) != 3 or inicio > fim
                    or not _PREFIXO.match(inicio) or not _PREFIXO.match(fim)):
                raise ValueError("intervalo CID-10 inválido: %r-%r" % (inicio, fim))
            intervalos.append((inicio, fim))
        ordenados = sorted(intervalos)
        for anterior, atual in zip(ordenados, ordenados[1:]):
            if atual[0] <= anterior[1]:
                raise ValueError("intervalos CID-10 sobrepostos em grupo composto")
        return tuple(intervalos)
    return (intervalo_da_causa(causa),)


_PREFIXO = re.compile(r"^[A-Z]\d{2,3}$")


def prefixo_da_causa(causa):
    """Devolve o prefixo de 3 ou 4 caracteres (como 'B342') ou None.

    Um prefixo escolhe todos os códigos de CAUSABAS que começam com ele:
    'B34' pega B340 a B349 e 'B342' pega só B342.
    """
    texto = str(causa).strip().upper()
    if isinstance(causa, str) and causa not in CAUSAS and causa not in GRUPOS_COMPOSTOS and _PREFIXO.match(texto):
        return texto
    return None


def tamanho_da_causa(causa):
    """Quantos caracteres de CAUSABAS precisam ser guardados para filtrar (3 ou 4)."""
    prefixo = prefixo_da_causa(causa)
    return 4 if prefixo is not None and len(prefixo) == 4 else 3


def validar_causa(causa):
    """Levanta ValueError se causa não for um grupo, um intervalo ou um prefixo."""
    if prefixo_da_causa(causa) is None:
        intervalos_da_causa(causa)


def causa_no_intervalo(codigo, intervalo):
    """Diz se um código de CAUSABAS cai no intervalo (compara 3 caracteres)."""
    inicio, fim = intervalo
    return inicio <= str(codigo).upper()[:3] <= fim


def filtrar_por_causa(contagens, causa):
    """Soma as contagens com causa no grupo e devolve chaves (município, sexo, grupo).

    contagens deve ter chaves (município, sexo, grupo, causa), como as de
    contar_obitos(..., preservar_causa=True). Com um prefixo de 4 caracteres
    (como 'B342'), contar_obitos precisa ter guardado 4 caracteres
    (tamanho_causa=4).
    """
    prefixo = prefixo_da_causa(causa)
    if prefixo is not None:
        saida = {}
        for (municipio, sexo, grupo, codigo), total in contagens.items():
            if str(codigo).upper().startswith(prefixo):
                chave = (municipio, sexo, grupo)
                saida[chave] = saida.get(chave, 0) + total
        return saida
    intervalos = intervalos_da_causa(causa)
    saida = {}
    for (municipio, sexo, grupo, codigo), total in contagens.items():
        if any(causa_no_intervalo(codigo, intervalo) for intervalo in intervalos):
            chave = (municipio, sexo, grupo)
            saida[chave] = saida.get(chave, 0) + total
    return saida
