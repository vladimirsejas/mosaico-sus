import pytest

from mosaico_sus.idades import NG
from mosaico_sus.tabua import tabua_de_vida
from mosaico_sus.territorio import agregar

CAD = {"120001": {"micro": "1201", "uf": "12"}}
# Taxas de mortalidade por faixa (0, 1-4, 5-9, ..., 80+) parecidas com as do Brasil.
MX = [0.0125, 0.0004, 0.0002, 0.0003, 0.0010, 0.0014, 0.0016, 0.0020, 0.0027,
      0.0038, 0.0055, 0.0085, 0.0125, 0.0190, 0.0290, 0.0450, 0.0700, 0.1100]
PY = [1_000_000.0] * NG
TOTAL = [int(round(m * p)) for m, p in zip(MX, PY)]


def _agregar(causa):
    pop = {("120001", "1"): PY}
    cont = {("120001", "1", g): TOTAL[g] for g in range(NG)}
    cc = {("120001", "1", g): causa[g] for g in range(NG)}
    return agregar(cont, pop, CAD, "municipio", cc)[0]


def test_taxas_realistas_e0_plausivel():
    assert 70 <= tabua_de_vida(TOTAL, PY, "1")["e0"] <= 76


@pytest.mark.parametrize("parte", [0.2, 0.3])
def test_taxas_realistas_ganho_entre_3_e_8_anos(parte):
    r = _agregar([int(t * parte) for t in TOTAL])
    assert 3 <= r["ganho_e0"] <= 8


def test_maior_parcela_da_causa_gera_maior_ganho():
    ganhos = [_agregar([int(t * p) for t in TOTAL])["ganho_e0"] for p in (0.1, 0.2, 0.3, 0.5)]
    assert ganhos == sorted(ganhos) and len(set(ganhos)) == 4


def test_e0_sem_causa_nunca_menor_que_e0():
    for p in (0.0, 0.1, 0.5, 0.9):
        r = _agregar([int(t * p) for t in TOTAL])
        assert r["e0_sem_causa"] >= r["e0"] - 1e-9
        assert r["ganho_e0"] >= -1e-9


def test_mesma_semente_mesmo_resultado():
    causa = [int(t * 0.3) for t in TOTAL]
    assert _agregar(causa) == _agregar(causa)


def test_causa_concentrada_em_uma_faixa_nao_quebra():
    causa = [0] * NG
    causa[16] = TOTAL[16]            # toda a mortalidade de uma faixa
    r = _agregar(causa)
    assert r["ganho_e0"] > 0
    assert r["e0_sem_causa"] == r["e0_sem_causa"]   # não é NaN