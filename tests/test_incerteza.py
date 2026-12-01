import math

from mosaico_sus.idades import NG
from mosaico_sus.incerteza import intervalo_e0


def dados():
    py = [100000.0 * (0.9 ** i) for i in range(NG)]
    d = [max(1, int(p * (0.001 + i * 0.001))) for i, p in enumerate(py)]
    return d, py


def test_mesma_semente_mesmo_intervalo():
    d, py = dados()
    a = intervalo_e0(d, py, "1", simulacoes=200, semente=42)
    b = intervalo_e0(d, py, "1", simulacoes=200, semente=42)
    assert a == b


def test_e0_pontual_dentro_do_intervalo():
    d, py = dados()
    r = intervalo_e0(d, py, "2", simulacoes=200, semente=20261124)
    assert r["inferior"] <= r["e0"] <= r["superior"]
