import math

import pytest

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


def test_sortear_poisson_cobre_regimes_e_limites():
    from mosaico_sus.incerteza import sortear_poisson

    class RNG:
        def __init__(self, aleatorio=0.5, normal=40.0):
            self.aleatorio = aleatorio
            self.normal = normal

        def random(self):
            return self.aleatorio

        def gauss(self, media, desvio):
            self.parametros = (media, desvio)
            return self.normal

    rng = RNG()
    assert sortear_poisson(0, rng) == 0
    with pytest.raises(ValueError, match="Poisson"):
        sortear_poisson(-2, rng)
    assert sortear_poisson(1, RNG(aleatorio=0.0)) == 0
    assert sortear_poisson(1, RNG(aleatorio=0.5)) == 1
    grande = RNG(normal=35.6)
    assert sortear_poisson(40, grande) == 36
    assert grande.parametros == (40, 40 ** 0.5)


def test_intervalo_95_ignora_nan_e_exige_vinte_observacoes():
    from mosaico_sus.incerteza import intervalo_95

    assert all(math.isnan(x) for x in intervalo_95([1.0] * 19))
    inferior, superior = intervalo_95([float("nan")] + list(range(20)))
    assert inferior == 0
    assert superior == 18


def test_intervalo_causa_reproduzivel_e_fechamento():
    from mosaico_sus.incerteza import intervalo_causa

    d, py = dados()
    causa = [max(0, int(x * 0.2)) for x in d]
    a = intervalo_causa(causa, d, py, "1", simulacoes=100, semente=91)
    b = intervalo_causa(causa, d, py, "1", simulacoes=100, semente=91)
    assert a == b
    assert a["e0_sem_causa"] > a["e0_total"]
    assert a["ganho_e0"] == pytest.approx(a["e0_sem_causa"] - a["e0_total"])
    assert a["ganho_e0_ic_inf"] <= a["ganho_e0_ic_sup"]


def test_intervalo_e0_retorna_none_para_tabua_nao_calculavel():
    from mosaico_sus.incerteza import intervalo_e0

    assert intervalo_e0([0] * NG, [0] * NG, "1", simulacoes=20) is None
