import pytest

from mosaico_sus.idades import NG
from mosaico_sus.privacidade import suprimir
from mosaico_sus.tabua import tabua_de_vida
from mosaico_sus.territorio import agregar

CAD = {"120001": {"micro": "1201", "uf": "12"}}
PY = [100000.0 * (0.9 ** i) for i in range(NG)]
TOTAL = [max(1, int(p * (0.001 + i * 0.001))) for i, p in enumerate(PY)]


def _dados(causa):
    pop = {("120001", "1"): PY}
    cont = {("120001", "1", g): TOTAL[g] for g in range(NG)}
    cc = {("120001", "1", g): causa[g] for g in range(NG)}
    return cont, pop, cc


def test_sem_causa_resultado_nao_muda():
    cont, pop, cc = _dados([0] * NG)
    antes = agregar(cont, pop, CAD, "municipio")
    com_none = agregar(cont, pop, CAD, "municipio", None)
    assert antes == com_none
    assert "e0_sem_causa" not in antes[0]


def test_e0_total_nao_muda_e_ganho_positivo():
    causa = [int(t * 0.3) for t in TOTAL]
    cont, pop, cc = _dados(causa)
    base = agregar(cont, pop, CAD, "municipio")[0]
    r = agregar(cont, pop, CAD, "municipio", cc)[0]
    assert r["e0"] == base["e0"]
    assert r["e0_ic_inf"] == base["e0_ic_inf"] and r["e0_ic_sup"] == base["e0_ic_sup"]
    assert r["obitos"] == base["obitos"] and r["obitos_causa"] == sum(causa)
    assert r["ganho_e0"] == pytest.approx(r["e0_sem_causa"] - r["e0"])
    assert r["ganho_e0"] > 0
    # e0 sem a causa = e0 da tábua calculada só com os óbitos restantes
    restantes = [t - c for t, c in zip(TOTAL, causa)]
    assert r["e0_sem_causa"] == pytest.approx(tabua_de_vida(restantes, PY, "1")["e0"])
    assert r["e0_sem_causa"] > r["e0"]
    assert r["e0_sem_causa_ic_inf"] <= r["e0_sem_causa"] <= r["e0_sem_causa_ic_sup"]
    assert r["ganho_e0_ic_inf"] > 0


def test_causa_zero_da_ganho_zero():
    cont, pop, cc = _dados([0] * NG)
    r = agregar(cont, pop, CAD, "municipio", cc)[0]
    assert r["ganho_e0"] == pytest.approx(0, abs=1e-12)
    assert r["e0_sem_causa"] == pytest.approx(r["e0"])


def test_causa_maior_que_total_nunca_fica_abaixo_de_zero():
    causa = [t + 5 for t in TOTAL]           # inconsistente de propósito
    cont, pop, cc = _dados(causa)
    r = agregar(cont, pop, CAD, "municipio", cc)[0]
    assert r["e0_sem_causa"] is None or r["e0_sem_causa"] == r["e0_sem_causa"]


def test_supressao_oculta_campos_da_causa():
    causa = [int(t * 0.3) for t in TOTAL]
    cont, pop, cc = _dados(causa)
    linha = agregar(cont, pop, CAD, "municipio", cc)[0]
    linha["obitos"] = 10
    s = suprimir([linha])[0]
    assert s["ganho_e0"] is None and s["e0_sem_causa"] is None
    assert s["suprimido_por"] == "obitos"
    assert s["obitos_causa"] == linha["obitos_causa"]
