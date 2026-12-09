"""Decomposição de Arriaga por causa de cada território contra a referência."""

import io
import zipfile

import pytest

from test_dbc import dbf_minimo
from mosaico_sus import expectativa
from mosaico_sus.arriaga import decompor
from mosaico_sus.arriaga_causas import decompor_por_causa
from mosaico_sus.decomposicao_territorial import (
    GRUPOS, alocar_por_grupos, decomposicao_territorial, grupo_da_causa,
)
from mosaico_sus.idades import NG
from mosaico_sus.tabua import tabua_de_vida

IDADES = (0, 1, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80)


def test_grupos_da_causa():
    casos = {"B342": "covid", "U071": "covid", "B349": "infecciosas", "A09": "infecciosas",
             "C349": "neoplasias", "D489": "neoplasias", "I219": "circulatorias",
             "J189": "respiratorias", "R99": "mal_definidas", "V892": "transporte",
             "X954": "homicidios", "Y249": "homicidios", "Y35": "homicidios",
             "Y349": "outras_externas", "X700": "outras_externas", "W19": "outras_externas",
             "E149": "outras", "D50": "outras", "Y99": "outras"}
    for codigo, grupo in casos.items():
        assert grupo_da_causa(codigo) == grupo, codigo


def test_alocacao_igual_a_decompor_por_causa_com_os_mesmos_grupos():
    import random
    rng = random.Random(5)
    grupos = ("neoplasias", "circulatorias", "respiratorias", "externas", "outras")
    taxas = {}
    for lado in "ab":
        taxas[lado] = {g: [rng.uniform(1e-4, 5e-3) * (1 + i / 3) for i in range(NG)] for g in grupos}
    totais = {lado: [sum(taxas[lado][g][i] for g in grupos) for i in range(NG)] for lado in "ab"}
    tab = {lado: tabua_de_vida([t * 1e5 for t in totais[lado]], [1e5] * NG, "1") for lado in "ab"}
    contribuicoes = decompor(tab["a"], tab["b"])
    nosso, residuo = alocar_por_grupos(contribuicoes, taxas["a"], taxas["b"], totais["a"],
                                       totais["b"], grupos=grupos)
    ref = decompor_por_causa(contribuicoes, {g: taxas["a"][g] for g in grupos[:4]},
                             {g: taxas["b"][g] for g in grupos[:4]}, totais["a"], totais["b"])
    for g in grupos:
        assert nosso[g] == pytest.approx(ref["totais_por_causa"][g], abs=1e-12)
    assert residuo == pytest.approx(ref["residuo_total"])


@pytest.fixture
def ambiente(monkeypatch):
    cad = dbf_minimo([("MUNCOD", "C", 6), ("UFCOD", "C", 2), ("MICROCOD", "C", 4)],
                     [("120001", "12", "1201"), ("120002", "12", "1202")])
    pop = [(m, s, "%03d" % i, "5000") for m in ("120001", "120002") for s in ("1", "2") for i in IDADES]
    pop_dbf = dbf_minimo([("COD_MUN", "C", 6), ("SEXO", "C", 1), ("IDADE", "N", 3), ("POP", "N", 8)], pop)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("pop.dbf", pop_dbf)
    sim = []
    for m, homicidios in (("120001", 60), ("120002", 5)):
        for s in ("1", "2"):
            for i in IDADES:
                sim += [(s, "4%02d" % min(i, 99), m, "I219")] * (2 + i // 10)
                sim += [(s, "4%02d" % min(i, 99), m, "C349")] * (1 + i // 20)
        sim += [("1", "425", m, "X954")] * homicidios
    sim_dbf = dbf_minimo([("SEXO", "C", 1), ("IDADE", "C", 3), ("CODMUNRES", "C", 6),
                          ("CAUSABAS", "C", 4)], sim)

    def falso(caminho, cache):
        if caminho.endswith("CADMUN.DBF"):
            return cad
        return buf.getvalue() if "POPSBR" in caminho else sim_dbf

    monkeypatch.setattr(expectativa, "_ler_cache", falso)
    monkeypatch.setattr(expectativa, "dbc_para_dbf", lambda b: b)


def test_decomposicao_fecha_e_aponta_o_homicidio(ambiente, tmp_path):
    linhas = decomposicao_territorial("AC", "2015", "microrregiao", "0", pasta_cache=tmp_path,
                                      periodos_incompletos="incluir")
    por = {l["codigo"]: l for l in linhas}
    assert set(por) == {"1201", "1202"}
    for l in linhas:
        soma = sum(l["contrib_" + g] for g in GRUPOS) + l["residuo"]
        assert soma == pytest.approx(l["diferenca_e0"], abs=1e-9)
        assert l["suprimido_por"] == ""
    # 1201 tem muito mais homicídios: fica abaixo da referência por causa deles.
    assert por["1201"]["diferenca_e0"] < 0 < por["1202"]["diferenca_e0"]
    assert por["1201"]["contrib_homicidios"] < 0 < por["1202"]["contrib_homicidios"]
    assert por["1201"]["contrib_circulatorias"] == pytest.approx(0, abs=0.05)


def test_entradas_invalidas(tmp_path):
    with pytest.raises(ValueError):
        decomposicao_territorial("AC", "2015-2019", "brasil", pasta_cache=tmp_path)
    with pytest.raises(ValueError):
        decomposicao_territorial("AC", "2015-2019", "uf", sexo=None, pasta_cache=tmp_path)


def test_suprime_territorios_abaixo_do_minimo_de_obitos(ambiente, tmp_path, monkeypatch):
    import mosaico_sus.decomposicao_territorial as modulo

    monkeypatch.setattr(modulo, "MINIMO_OBITOS", 10**9)
    linhas = decomposicao_territorial("AC", "2015", "microrregiao", "0", pasta_cache=tmp_path,
                                      periodos_incompletos="incluir")
    assert linhas
    assert all(l["suprimido_por"] == "obitos" for l in linhas)
    assert all(l["e0"] is None and l["diferenca_e0"] is None for l in linhas)
    assert all(l["contrib_homicidios"] is None for l in linhas)


def test_suprime_tabuas_nao_calculaveis(ambiente, tmp_path, monkeypatch):
    import mosaico_sus.decomposicao_territorial as modulo

    original = modulo.tabua_de_vida
    chamadas = {"n": 0}

    def alternada(obitos, populacao, sexo):
        chamadas["n"] += 1
        if chamadas["n"] == 1:
            return original(obitos, populacao, sexo)
        return None

    monkeypatch.setattr(modulo, "tabua_de_vida", alternada)
    linhas = decomposicao_territorial("AC", "2015", "microrregiao", "0", pasta_cache=tmp_path,
                                      periodos_incompletos="incluir")
    assert linhas
    assert all(l["suprimido_por"] == "tabua_nao_calculavel" for l in linhas)
    assert all(l["residuo"] is None for l in linhas)


@pytest.mark.parametrize("codigo, esperado", [
    ("B342", "covid"), ("B343", "infecciosas"), ("U071", "covid"),
    ("A00", "infecciosas"), ("B99", "infecciosas"), ("C00", "neoplasias"),
    ("D48", "neoplasias"), ("D49", "outras"), ("I00", "circulatorias"),
    ("I99", "circulatorias"), ("J00", "respiratorias"), ("J99", "respiratorias"),
    ("R00", "mal_definidas"), ("R99", "mal_definidas"), ("V01", "transporte"),
    ("V99", "transporte"), ("X84", "outras_externas"), ("X85", "homicidios"),
    ("Y09", "homicidios"), ("Y10", "outras_externas"), ("Y22", "homicidios"),
    ("Y24", "homicidios"), ("Y25", "outras_externas"), ("Y35", "homicidios"),
    ("Y36", "outras_externas"), ("Y98", "outras_externas"),
])
def test_fronteiras_de_classificacao_cid(codigo, esperado):
    assert grupo_da_causa(codigo) == esperado
