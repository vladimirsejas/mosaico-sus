"""Ficha, etapa 1: estimativa instável e implausível fica vazia, com o motivo."""
import pytest

from mosaico_sus.territorio import _esvaziar_implausiveis


def linha(sexo, e0, instavel, codigo="120032"):
    return {"codigo": codigo, "periodo": "2010-2014", "sexo": sexo, "e0": e0,
            "e0_80": 1.0, "e15": 2.0, "e40": 3.0, "e60": 4.0, "e0_ic_inf": None,
            "e0_ic_sup": None, "instavel": instavel, "suprimido_por": ""}


@pytest.mark.parametrize("sexo,e0", [("0", 110.6), ("1", 85.1), ("2", 90.1)])
def test_instavel_e_implausivel_fica_vazia(sexo, e0):
    [l] = _esvaziar_implausiveis([linha(sexo, e0, True)])
    assert l["e0"] is None and l["e15"] is None and l["suprimido_por"] == "implausivel"


def test_so_uma_das_condicoes_nao_apaga():
    linhas = [linha("0", 110.6, False), linha("0", 75.0, True, "120043")]
    assert [l["e0"] for l in _esvaziar_implausiveis(linhas)] == [110.6, 75.0]


def test_diferenca_entre_sexos():
    homem, mulher = _esvaziar_implausiveis([linha("1", 80.0, True), linha("2", 70.0, False)])
    assert homem["e0"] is None and mulher["e0"] == 70.0
