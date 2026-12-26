"""Redução parcial de causa: 0% é o observado, 100% é a causa eliminada."""
import pytest

from sintetico_sus import MX, instalar, obitos_multicausa
from mosaico_sus.expectativa import expectativa_de_vida
from mosaico_sus.idades import NG


def _ambiente(monkeypatch):
    populacao = {("120040", s): 100000 for s in ("1", "2")}
    obitos = {}
    for s in ("1", "2"):
        obitos.update(obitos_multicausa("120040", s, [100000] * NG, MX, {"I219": 0.3}))
    instalar(monkeypatch, [("120040", "12", "1200")], populacao, obitos)


def _linha(tmp_path, **k):
    return expectativa_de_vida("AC", "2022-2024", "uf", "1", pasta_cache=tmp_path,
                               causa="circulatorias", **k)[0]


def test_extremos_e_monotonia(monkeypatch, tmp_path):
    _ambiente(monkeypatch)
    eliminada = _linha(tmp_path)
    zero, cem = _linha(tmp_path, reducao=0), _linha(tmp_path, reducao=1)
    assert zero["e0_cenario"] == pytest.approx(zero["e0"]) and zero["ganho_e0_cenario"] == 0
    for antigo, novo in (("e0_sem_causa", "e0_cenario"), ("ganho_e0", "ganho_e0_cenario"),
                         ("e0_sem_causa_ic_inf", "e0_cenario_ic_inf"),
                         ("ganho_e0_ic_sup", "ganho_e0_cenario_ic_sup")):
        assert cem[novo] == eliminada[antigo]
    assert "e0_sem_causa" not in cem and "e0_cenario" not in eliminada
    valores = [_linha(tmp_path, reducao=r / 10)["e0_cenario"] for r in range(11)]
    assert valores == sorted(valores) and valores[0] < valores[-1]


@pytest.mark.parametrize("reducao", [-0.1, 1.1])
def test_reducao_fora_do_intervalo(tmp_path, reducao):
    with pytest.raises(ValueError, match="entre 0% e 100%"):
        _linha(tmp_path, reducao=reducao)


def test_reducao_sem_causa(tmp_path):
    with pytest.raises(ValueError, match="causa"):
        expectativa_de_vida("AC", "2022-2024", "uf", pasta_cache=tmp_path, reducao=0.1)
