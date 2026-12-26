"""Campos do SIM usados na ficha: somas por município, sem registro individual.

Os códigos vêm do layout do SIM (Estrutura_do_SIM, atualizado em 07/2025).
Ignorado, vazio e código desconhecido contam como não preenchido (valor "").
"""

from collections import defaultdict

from .datasus import _idade_em_anos
from .dbc import ler_dbf
from .decomposicao_territorial import grupo_da_causa

VALORES = {
    "LOCOCOR": "123456", "ASSISTMED": "12", "RACACOR": "12345", "ESC2010": "012345",
    "CIRCOBITO": "1234", "ACIDTRAB": "12", "OBITOGRAV": "12", "OBITOPUERP": "123",
}
FAIXAS = ((0, "0-14"), (15, "15-29"), (30, "30-44"), (45, "45-59"), (60, "60-74"), (75, "75+"))
# Campos guardados por sexo, faixa de idade e grupo de causa (estrato "s|faixa|grupo").
ESTRATIFICADOS = ("RACACOR", "ESC2010")


def faixa_de(anos):
    return [nome for inicio, nome in FAIXAS if anos >= inicio][-1]


def _municipio(texto):
    codigo = texto[:6]
    if len(codigo) != 6 or not codigo.isdigit() or codigo.endswith("0000"):
        return ""
    return codigo


def contar_perfil(dbf):
    """Devolve ({(município, campo, estrato, valor): óbitos}, campos presentes).

    Entram os mesmos registros da tábua de vida (sexo, idade e município de
    residência válidos). Cada campo tem sua base: CIRCOBITO e ACIDTRAB só nas
    causas externas; OBITOGRAV e OBITOPUERP só em mulheres de 10 a 49 anos.
    "MATERNA" conta a causa básica do capítulo O, que não depende desses campos.
    """
    n_reg, cabecalho, tamanho, colunas = ler_dbf(dbf)
    pos = {nome: (inicio, fim) for nome, inicio, fim in colunas}
    presentes = sorted(c for c in list(VALORES) + ["CODMUNOCOR"] if c in pos)
    somas = defaultdict(int)

    for indice in range(n_reg):
        inicio = cabecalho + indice * tamanho
        registro = dbf[inicio:inicio + tamanho]
        if registro[:1] == b"*":
            continue

        def campo(nome):
            if nome not in pos:
                return ""
            return registro[pos[nome][0]:pos[nome][1]].decode("latin-1").strip()

        sexo = campo("SEXO")
        anos = _idade_em_anos(campo("IDADE"))
        municipio = campo("CODMUNRES")[:6]
        if (sexo not in ("1", "2") or anos is None or len(municipio) != 6
                or not municipio.isdigit() or municipio == "000000"):
            continue
        causa = campo("CAUSABAS").upper()
        estrato = "%s|%s|%s" % (sexo, faixa_de(anos), grupo_da_causa(causa) if causa else "")
        externa = "V01" <= causa[:3] <= "Y98"
        fertil = sexo == "2" and 10 <= anos <= 49
        if causa.startswith("O"):
            somas[(municipio, "MATERNA", "", "1")] += 1

        for nome in presentes:
            if nome in ("CIRCOBITO", "ACIDTRAB") and not externa:
                continue
            if nome in ("OBITOGRAV", "OBITOPUERP") and not fertil:
                continue
            if nome == "ESC2010" and anos < 15:
                continue
            bruto = campo(nome)
            if nome == "CODMUNOCOR":
                valor = _municipio(bruto)
            else:
                valor = bruto if len(bruto) == 1 and bruto in VALORES[nome] else ""
            somas[(municipio, nome, estrato if nome in ESTRATIFICADOS else "", valor)] += 1
    return dict(somas), presentes
