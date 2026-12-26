"""Propriedades matemáticas da decomposição de Arriaga, por idade e por causa.

Os resultados esperados vêm de identidades que valem para qualquer tábua
(fechamento da soma, anti-simetria do total, contribuição nula antes da
faixa alterada) e não de números empíricos. As tábuas são sintéticas.

A alocação por causa é descritiva: os testes verificam fechamento e
aritmética, nunca um efeito causal.
"""
import math
import random

import pytest

from mosaico_sus.arriaga import decompor
from mosaico_sus.arriaga_causas import CAUSAS, CAUSAS_CONHECIDAS, decompor_por_causa
from mosaico_sus.idades import NG, ROTULOS
from mosaico_sus.tabua import tabua_de_vida

# Taxas por faixa (0, 1-4, 5-9, ..., 80+) de ordem de grandeza brasileira.
MX = [0.0125, 0.0004, 0.0002, 0.0003, 0.0010, 0.0014, 0.0016, 0.0020, 0.0027,
      0.0038, 0.0055, 0.0085, 0.0125, 0.0190, 0.0290, 0.0450, 0.0700, 0.1100]
PY = [1e5] * NG


def tabua_de(m, sexo="1"):
    return tabua_de_vida([x * p for x, p in zip(m, PY)], PY, sexo)


def tabua_aleatoria(rng):
    fator = math.exp(rng.uniform(math.log(0.3), math.log(3.0)))  # mortalidade de ~3x menor a 3x maior
    m = [x * fator * rng.uniform(0.7, 1.4) for x in MX]
    return tabua_de(m, rng.choice("120"))


def e0_de(m, sexo="1"):
    return tabua_de(m, sexo)["e0"]


# ---------------------------------------------------------------- Arriaga por idade

def test_soma_das_contribuicoes_fecha_com_a_diferenca_de_e0_em_300_pares_aleatorios():
    rng = random.Random(20261209)
    n = 0
    while n < 300:
        sexo = rng.choice("12")
        fa, fb = (math.exp(rng.uniform(math.log(0.3), math.log(3.0))) for _ in range(2))
        ma = [x * fa * rng.uniform(0.7, 1.4) for x in MX]
        mb = [x * fb * rng.uniform(0.7, 1.4) for x in MX]
        a, b = tabua_de(ma, sexo), tabua_de(mb, sexo)
        partes = decompor(a, b)
        total = math.fsum(p["contribuicao"] for p in partes)
        assert total == pytest.approx(b["e0"] - a["e0"], abs=1e-9)
        for p in partes:
            assert p["contribuicao"] == pytest.approx(p["direta"] + p["indireta_interacao"], abs=1e-15)
        assert [p["faixa"] for p in partes] == ROTULOS
        n += 1


def test_total_troca_de_sinal_ao_inverter_a_comparacao():
    rng = random.Random(7)
    for _ in range(40):
        a, b = tabua_aleatoria(rng), tabua_aleatoria(rng)
        ab = math.fsum(p["contribuicao"] for p in decompor(a, b))
        ba = math.fsum(p["contribuicao"] for p in decompor(b, a))
        assert ab == pytest.approx(-ba, abs=1e-9)


def test_mortalidade_menor_em_todas_as_faixas_so_gera_contribuicoes_positivas():
    a, b = tabua_de(MX), tabua_de([x * 0.7 for x in MX])
    partes = decompor(a, b)
    assert all(p["direta"] >= 0 for p in partes)
    assert all(p["contribuicao"] > 0 for p in partes[:-1])
    assert math.fsum(p["contribuicao"] for p in partes) == pytest.approx(b["e0"] - a["e0"], abs=1e-9)


def test_mortalidade_mista_gera_contribuicoes_negativas_e_o_total_continua_fechando():
    mb = list(MX)
    mb[0] *= 0.5            # menos mortes no primeiro ano de vida
    mb[12] *= 2.5           # mais mortes aos 60-64
    a, b = tabua_de(MX), tabua_de(mb)
    partes = decompor(a, b)
    assert partes[0]["contribuicao"] > 0 > partes[12]["contribuicao"]
    assert math.fsum(p["contribuicao"] for p in partes) == pytest.approx(b["e0"] - a["e0"], abs=1e-9)


@pytest.mark.parametrize("k", range(2, NG))
def test_alterar_uma_unica_faixa_concentra_toda_a_diferenca_nela(k):
    """Com as demais taxas iguais, só a faixa alterada contribui (identidade exata)."""
    mb = list(MX)
    mb[k] *= 1.5
    a, b = tabua_de(MX), tabua_de(mb)
    partes = decompor(a, b)
    diferenca = b["e0"] - a["e0"]
    assert diferenca < 0
    assert partes[k]["contribuicao"] == pytest.approx(diferenca, abs=1e-12)
    for i, p in enumerate(partes):
        if i != k:
            assert p["contribuicao"] == pytest.approx(0, abs=1e-12), ROTULOS[i]


def test_tabuas_iguais_dao_contribuicoes_nulas_com_extremos():
    for fator in (0.05, 1.0, 4.0):
        t = tabua_de([x * fator for x in MX])
        assert all(abs(p["contribuicao"]) < 1e-15 for p in decompor(t, t))


def test_decompor_rejeita_sobrevivente_nulo_na_faixa_seguinte():
    a, b = tabua_de(MX), tabua_de(MX)
    b["l"] = list(b["l"])
    b["l"][17] = 0.0  # a última faixa fica sem sobreviventes em B
    with pytest.raises(ValueError, match="faixa seguinte"):
        decompor(a, b)
    a2 = dict(a, l=list(a["l"]))
    a2["l"][5] = 0.0  # a faixa anterior (4) já acusa a seguinte sem sobreviventes
    with pytest.raises(ValueError, match="faixa seguinte sem sobreviventes"):
        decompor(a2, tabua_de(MX))
    b0 = dict(tabua_de(MX), l=list(tabua_de(MX)["l"]))
    b0["l"][0] = 0.0  # só a faixa 0 de B nula chega à checagem da própria faixa
    with pytest.raises(ValueError, match="uma faixa sem sobreviventes"):
        decompor(a, b0)
    with pytest.raises(ValueError, match="l0 positivo"):
        decompor(b0, a)


def test_decompor_rejeita_tabuas_de_20_faixas_e_chaves_ausentes():
    t = tabua_de(MX)
    com_chave_a_menos = {k: v for k, v in t.items() if k != "T"}
    with pytest.raises(ValueError, match="18 grupos"):
        decompor(t, com_chave_a_menos)
    with pytest.raises(ValueError, match="18 grupos"):
        decompor(dict(t, l=t["l"] + [0.1, 0.1]), t)
    with pytest.raises(ValueError, match="18 grupos"):
        decompor(dict(t, L=tuple(t["L"])), t)  # tupla não é lista


def test_mortalidade_total_numa_faixa_zera_os_sobreviventes_e_a_decomposicao_e_rejeitada():
    """Com q = 1 numa faixa (taxa irreal de 1/ano aos 75-79), l seguinte é 0: Arriaga é indefinido."""
    extrema = list(MX)
    extrema[16] = 1.0
    t = tabua_de(extrema)
    assert t["l"][17] == 0.0
    with pytest.raises(ValueError, match="faixa seguinte sem sobreviventes"):
        decompor(tabua_de(MX), t)
    with pytest.raises(ValueError, match="sem sobreviventes"):
        decompor(t, tabua_de(MX))


def test_decompor_com_expectativa_muito_baixa_e_muito_alta_nao_perde_o_fechamento():
    baixa = tabua_de([x * 4 for x in MX])
    alta = tabua_de([x * 0.1 for x in MX])
    assert alta["e0"] - baixa["e0"] > 25
    partes = decompor(baixa, alta)
    assert math.fsum(p["contribuicao"] for p in partes) == pytest.approx(alta["e0"] - baixa["e0"], abs=1e-8)


# ---------------------------------------------------------------- Arriaga por causa

def taxas_por_causa(rng, escala=1.0):
    """Quatro causas conhecidas e o total, com 'outras' como o que sobra."""
    conhecidas = {c: [x * rng.uniform(0.05, 0.2) * escala for x in MX] for c in CAUSAS_CONHECIDAS}
    outras = [x * rng.uniform(0.1, 0.4) * escala for x in MX]
    total = [sum(conhecidas[c][i] for c in CAUSAS_CONHECIDAS) + outras[i] for i in range(NG)]
    return conhecidas, total


def contribuicoes_para(total_a, total_b):
    return decompor(tabua_de(total_a), tabua_de(total_b))


def test_causas_fecham_por_idade_e_no_total_em_100_sorteios():
    rng = random.Random(11)
    for _ in range(100):
        ca, ta = taxas_por_causa(rng, rng.uniform(0.5, 3))
        cb, tb = taxas_por_causa(rng, rng.uniform(0.5, 3))
        contrib = contribuicoes_para(ta, tb)
        r = decompor_por_causa(contrib, ca, cb, ta, tb)
        for item, base in zip(r["por_idade"], contrib):
            soma = math.fsum(item[c] for c in CAUSAS) + item["residuo_alocacao"]
            assert soma == pytest.approx(base["contribuicao"], abs=1e-12)
        total = math.fsum(r["totais_por_causa"].values()) + r["residuo_total"]
        assert total == pytest.approx(r["diferenca_total_e0"], abs=1e-12)
        e0_a, e0_b = tabua_de(ta)["e0"], tabua_de(tb)["e0"]
        assert r["diferenca_total_e0"] == pytest.approx(e0_b - e0_a, abs=1e-9)


def test_causas_compensatorias_geram_parcelas_fora_de_0_a_100_por_cento_e_ainda_fecham():
    rng = random.Random(3)
    ca, ta = taxas_por_causa(rng)
    cb = {c: list(v) for c, v in ca.items()}
    tb = list(ta)
    i = 10  # faixa 45-49: neoplasias sobem e circulatórias caem quase o mesmo
    delta = ca["circulatorias"][i] * 0.5
    cb["neoplasias"][i] += delta
    cb["circulatorias"][i] -= delta * 0.999
    tb[i] += delta * 0.001
    contrib = contribuicoes_para(ta, tb)
    r = decompor_por_causa(contrib, ca, cb, ta, tb)
    item = r["por_idade"][i]
    base = contrib[i]["contribuicao"]
    assert abs(item["neoplasias"]) > 100 * abs(base)          # muito acima de 100%
    assert item["neoplasias"] * item["circulatorias"] < 0      # sentidos opostos
    assert math.fsum(item[c] for c in CAUSAS) == pytest.approx(base, abs=1e-9)
    assert sum(abs(c) for c in (item["neoplasias"], item["circulatorias"])) > abs(base)


def test_diferenca_total_nula_envia_a_contribuicao_ao_residuo():
    rng = random.Random(5)
    ca, ta = taxas_por_causa(rng)
    cb, tb = {c: list(v) for c, v in ca.items()}, list(ta)
    contrib = contribuicoes_para(ta, tb)  # tábuas idênticas: contribuições nulas
    r = decompor_por_causa(contrib, ca, cb, ta, tb)
    assert r["residuo_total"] == 0 and all(v == 0 for v in r["totais_por_causa"].values())
    # contribuição artificial numa faixa sem diferença de taxa: vai inteira para o resíduo
    forcada = [dict(c) for c in contrib]
    forcada[4]["contribuicao"] = 0.37
    r = decompor_por_causa(forcada, ca, cb, ta, tb)
    assert r["por_idade"][4]["residuo_alocacao"] == 0.37
    assert r["residuo_total"] == pytest.approx(0.37)
    assert all(r["por_idade"][4][c] == 0 for c in CAUSAS)
    assert r["diferenca_total_e0"] == pytest.approx(0.37)


def test_causas_conhecidas_acima_do_total_dentro_da_tolerancia_zeram_outras():
    rng = random.Random(9)
    ca, ta = taxas_por_causa(rng)
    cb, tb = taxas_por_causa(rng)
    # total de B igual à soma das conhecidas mais um excesso de 1e-14 (ruído de arredondamento)
    tb[3] = sum(cb[c][3] for c in CAUSAS_CONHECIDAS) - 1e-14
    contrib = contribuicoes_para(ta, tb)
    r = decompor_por_causa(contrib, ca, cb, ta, tb, tolerancia=1e-12)
    assert math.fsum(r["por_idade"][3][c] for c in CAUSAS) == pytest.approx(contrib[3]["contribuicao"], abs=1e-12)
    with pytest.raises(ValueError, match="supera a taxa total na faixa " + ROTULOS[3]):
        decompor_por_causa(contrib, ca, cb, ta, tb, tolerancia=1e-16)


def test_causas_conhecidas_muito_acima_do_total_sao_rejeitadas():
    rng = random.Random(10)
    ca, ta = taxas_por_causa(rng)
    cb, tb = taxas_por_causa(rng)
    tb[7] *= 0.5
    contrib = contribuicoes_para(ta, [x if i != 7 else x for i, x in enumerate(tb)])
    with pytest.raises(ValueError, match="supera a taxa total"):
        decompor_por_causa(contrib, ca, cb, ta, tb)


@pytest.mark.parametrize("ruim", [float("nan"), float("inf"), -1e-6])
def test_taxas_invalidas_sao_rejeitadas(ruim):
    rng = random.Random(12)
    ca, ta = taxas_por_causa(rng)
    cb, tb = taxas_por_causa(rng)
    contrib = contribuicoes_para(ta, tb)
    cb["externas"][2] = ruim
    with pytest.raises(ValueError, match=r"taxas_b\[externas\].*finitas e não negativas"):
        decompor_por_causa(contrib, ca, cb, ta, tb)
    cb, tb2 = taxas_por_causa(rng)
    tb2[5] = ruim
    with pytest.raises(ValueError, match="taxas_totais_b"):
        decompor_por_causa(contrib, ca, cb, ta, tb2)


def test_entradas_estruturais_invalidas():
    rng = random.Random(13)
    ca, ta = taxas_por_causa(rng)
    cb, tb = taxas_por_causa(rng)
    contrib = contribuicoes_para(ta, tb)
    with pytest.raises(ValueError, match="sequência"):
        decompor_por_causa({"a": 1}, ca, cb, ta, tb)
    with pytest.raises(ValueError, match="sequência"):
        decompor_por_causa(None, ca, cb, ta, tb)
    with pytest.raises(ValueError, match="18 contribuições"):
        decompor_por_causa(contrib[:17], ca, cb, ta, tb)
    with pytest.raises(ValueError, match="dicionários"):
        decompor_por_causa(contrib, [1, 2], cb, ta, tb)
    with pytest.raises(ValueError, match="dicionários"):
        decompor_por_causa(contrib, ca, None, ta, tb)
    with pytest.raises(ValueError, match="tolerância"):
        decompor_por_causa(contrib, ca, cb, ta, tb, tolerancia=-1)
    with pytest.raises(ValueError, match="tolerância"):
        decompor_por_causa(contrib, ca, cb, ta, tb, tolerancia=float("nan"))
    faltando = {k: v for k, v in cb.items() if k != "respiratorias"}
    with pytest.raises(ValueError, match="taxa ausente para a causa: respiratorias"):
        decompor_por_causa(contrib, ca, faltando, ta, tb)
    with pytest.raises(ValueError, match="18 taxas"):
        decompor_por_causa(contrib, ca, dict(cb, externas=cb["externas"][:17]), ta, tb)
    com_tupla = tuple(contrib)
    assert decompor_por_causa(com_tupla, ca, cb, ta, tb)["metodo"] == "alocacao_proporcional_descritiva"


def test_faixas_fora_de_ordem_e_contribuicao_nao_finita_sao_rejeitadas():
    rng = random.Random(14)
    ca, ta = taxas_por_causa(rng)
    cb, tb = taxas_por_causa(rng)
    contrib = contribuicoes_para(ta, tb)
    trocada = [dict(c) for c in contrib]
    trocada[0], trocada[1] = trocada[1], trocada[0]
    with pytest.raises(ValueError, match="fora da ordem"):
        decompor_por_causa(trocada, ca, cb, ta, tb)
    infinita = [dict(c) for c in contrib]
    infinita[6]["contribuicao"] = float("inf")
    with pytest.raises(ValueError, match="finita"):
        decompor_por_causa(infinita, ca, cb, ta, tb)


def test_dobrar_todas_as_taxas_de_um_lado_muda_o_total_mas_nao_o_fechamento():
    """Sensibilidade: o resultado depende das taxas, e o fechamento não depende da escala."""
    rng = random.Random(15)
    ca, ta = taxas_por_causa(rng)
    cb, tb = taxas_por_causa(rng)
    base = decompor_por_causa(contribuicoes_para(ta, tb), ca, cb, ta, tb)
    cb2 = {c: [2 * x for x in v] for c, v in cb.items()}
    tb2 = [2 * x for x in tb]
    dobrado = decompor_por_causa(contribuicoes_para(ta, tb2), ca, cb2, ta, tb2)
    assert dobrado["diferenca_total_e0"] < base["diferenca_total_e0"]
    soma = math.fsum(dobrado["totais_por_causa"].values()) + dobrado["residuo_total"]
    assert soma == pytest.approx(dobrado["diferenca_total_e0"], abs=1e-12)
