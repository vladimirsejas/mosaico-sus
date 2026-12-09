"""Ambiente sintético de SIM, POPSVS e CADMUN para os testes de integração.

Substitui só o download: os DBF são montados em memória com contagens
conhecidas, e o restante do pacote (leitura de DBF, agregação, tábua de
vida, supressão, decomposição) roda de verdade. Os números não são dados
brasileiros e não servem de evidência sobre a mortalidade real.
"""
import io
import zipfile

from test_dbc import dbf_minimo
from mosaico_sus import expectativa
from mosaico_sus.idades import INICIO, NG

IDADES = INICIO  # início de cada faixa: 0, 1, 5, ..., 80
# Taxas anuais por faixa de ordem de grandeza brasileira (as mesmas dos testes da tábua).
MX = [0.0125, 0.0004, 0.0002, 0.0003, 0.0010, 0.0014, 0.0016, 0.0020, 0.0027,
      0.0038, 0.0055, 0.0085, 0.0125, 0.0190, 0.0290, 0.0450, 0.0700, 0.1100]


def codigo_idade(inicio):
    """Código de idade do SIM em anos completos (4 + dois dígitos)."""
    return "4%02d" % min(inicio, 99)


def instalar(monkeypatch, municipios, populacao, obitos, com_causa=True, cabecalho_pop=None):
    """Instala o ambiente sintético no módulo expectativa.

    municipios: lista de (código, UF numérica, microrregião).
    populacao: {(município, sexo): [18 valores]} ou {(município, sexo): número}
        (o número vale para as 18 faixas).
    obitos: {(município, sexo, faixa, causa): contagem}; faixa é o índice 0..17.
    Cada arquivo de óbitos (UF, ano) traz os registros dos municípios daquela UF,
    e todos os anos têm os mesmos arquivos de população e de óbitos.
    """
    cad = dbf_minimo(
        [("MUNCOD", "C", 6), ("UFCOD", "C", 2), ("MICROCOD", "C", 4)],
        [(m, uf, micro) for m, uf, micro in municipios],
    )
    linhas_pop = []
    for (m, sexo), valor in populacao.items():
        valores = valor if isinstance(valor, (list, tuple)) else [valor] * NG
        linhas_pop += [(m, sexo, "%03d" % ini, str(int(v))) for ini, v in zip(IDADES, valores)]
    pop_dbf = dbf_minimo([("COD_MUN", "C", 6), ("SEXO", "C", 1), ("IDADE", "N", 3), ("POP", "N", 12)],
                         linhas_pop)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("pop.dbf", pop_dbf)
    uf_de = {m: uf for m, uf, _ in municipios}
    campos = [("SEXO", "C", 1), ("IDADE", "C", 3), ("CODMUNRES", "C", 6)]
    if com_causa:
        campos.append(("CAUSABAS", "C", 4))
    por_uf = {}
    for (m, sexo, faixa, causa), n in obitos.items():
        reg = (sexo, codigo_idade(IDADES[faixa]), m) + ((causa,) if com_causa else ())
        por_uf.setdefault(uf_de.get(m, "00"), []).extend([reg] * n)
    sim = {uf: dbf_minimo(campos, regs) for uf, regs in por_uf.items()}
    vazio = dbf_minimo(campos, [])
    sigla = {v: k for k, v in expectativa.COD_UF.items()}

    def falso(caminho, cache):
        if caminho.endswith("CADMUN.DBF"):
            return cad
        if "POPSBR" in caminho:
            return buf.getvalue()
        uf = caminho.split("/")[-1][2:4]  # DO<UF><ano>.dbc
        codigo = expectativa.COD_UF[uf]
        return sim.get(codigo, vazio)

    monkeypatch.setattr(expectativa, "_ler_cache", falso)
    monkeypatch.setattr(expectativa, "dbc_para_dbf", lambda b: b)
    return sigla


def obitos_por_taxa(municipio, sexo, populacao_por_faixa, taxas, causa="I219"):
    """Contagens (uma causa) que reproduzem exatamente as taxas dadas, ano a ano."""
    return {(municipio, sexo, g, causa): int(round(taxas[g] * populacao_por_faixa[g]))
            for g in range(NG)}


def unir(*dicionarios):
    saida = {}
    for d in dicionarios:
        for k, v in d.items():
            saida[k] = saida.get(k, 0) + v
    return saida


def obitos_multicausa(municipio, sexo, populacao_por_faixa, taxas, fracoes, resto="E149"):
    """Óbitos por faixa e causa: a taxa total é repartida pelas frações (o resto vai para `resto`).

    fracoes: {código de causa: fração do total, igual em todas as faixas} ou
    {código: [18 frações]}. O total por faixa é round(taxa * população).
    """
    saida = {}
    for g in range(NG):
        total = int(round(taxas[g] * populacao_por_faixa[g]))
        usado = 0
        for causa, fr in fracoes.items():
            f = fr[g] if isinstance(fr, (list, tuple)) else fr
            n = int(total * f)
            if n:
                saida[(municipio, sexo, g, causa)] = n
                usado += n
        if total - usado:
            saida[(municipio, sexo, g, resto)] = total - usado
    return saida
