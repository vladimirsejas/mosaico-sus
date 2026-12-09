
import json

import pytest

from mosaico_sus.arriaga_causas import CAUSAS, decompor_por_causa
from mosaico_sus.exportacao import exportar_json
from mosaico_sus.idades import ROTULOS


def vetor(valor=0.0):
    return [valor] * 18


def contribuicoes(valores=None):
    valores = valores or [0.0] * 18
    return [
        {"faixa": faixa, "contribuicao": valor}
        for faixa, valor in zip(ROTULOS, valores)
    ]


def taxas_base():
    return {
        "neoplasias": vetor(0.02),
        "circulatorias": vetor(0.02),
        "respiratorias": vetor(0.01),
        "externas": vetor(0.02),
    }


def calcular(partes, taxas_a, taxas_b, total_a, total_b):
    return decompor_por_causa(
        partes, taxas_a, taxas_b, total_a, total_b
    )


def test_soma_total_fecha_com_diferenca_e0():
    a = taxas_base()
    b = taxas_base()

    b["neoplasias"] = vetor(0.022)
    b["circulatorias"] = vetor(0.023)
    b["respiratorias"] = vetor(0.011)
    b["externas"] = vetor(0.021)

    total_a = vetor(0.10)
    total_b = vetor(0.107)

    partes = contribuicoes([0.0, 0.0, 2.5] + [0.0] * 15)

    resultado = calcular(partes, a, b, total_a, total_b)

    soma = sum(resultado["totais_por_causa"].values())
    soma += resultado["residuo_total"]

    assert soma == pytest.approx(2.5)
    assert resultado["diferenca_total_e0"] == pytest.approx(2.5)


def test_territorios_iguais_resultam_em_zero():
    taxas = taxas_base()
    total = vetor(0.10)

    resultado = calcular(
        contribuicoes(),
        taxas,
        taxas,
        total,
        total,
    )

    assert resultado["diferenca_total_e0"] == 0
    assert resultado["residuo_total"] == 0
    assert all(v == 0 for v in resultado["totais_por_causa"].values())


def test_uma_causa_responde_por_toda_a_diferenca():
    a = taxas_base()
    b = taxas_base()

    b["neoplasias"] = vetor(0.03)

    resultado = calcular(
        contribuicoes([1.0] + [0.0] * 17),
        a,
        b,
        vetor(0.10),
        vetor(0.11),
    )

    assert resultado["totais_por_causa"]["neoplasias"] == pytest.approx(1.0)
    assert resultado["totais_por_causa"]["outras"] == pytest.approx(0.0)


def test_causas_em_sentidos_opostos_mantem_fechamento():
    a = taxas_base()
    b = taxas_base()

    b["neoplasias"] = vetor(0.04)
    b["externas"] = vetor(0.01)

    resultado = calcular(
        contribuicoes([1.0] + [0.0] * 17),
        a,
        b,
        vetor(0.10),
        vetor(0.11),
    )

    totais = resultado["totais_por_causa"]

    assert totais["neoplasias"] == pytest.approx(2.0)
    assert totais["externas"] == pytest.approx(-1.0)
    assert sum(totais.values()) + resultado["residuo_total"] == pytest.approx(1.0)


def test_diferenca_de_taxa_zero_vai_para_residuo():
    a = taxas_base()
    b = taxas_base()

    b["neoplasias"] = vetor(0.03)
    b["externas"] = vetor(0.01)

    resultado = calcular(
        contribuicoes([1.5] + [0.0] * 17),
        a,
        b,
        vetor(0.10),
        vetor(0.10),
    )

    assert resultado["por_idade"][0]["residuo_alocacao"] == pytest.approx(1.5)
    assert resultado["residuo_total"] == pytest.approx(1.5)
    assert all(v == 0 for v in resultado["totais_por_causa"].values())


def test_json_serializado_preserva_fechamento(tmp_path):
    a = taxas_base()
    b = taxas_base()
    b["neoplasias"] = vetor(0.03)

    resultado = calcular(
        contribuicoes([1.25] + [0.0] * 17),
        a,
        b,
        vetor(0.10),
        vetor(0.11),
    )

    caminho = tmp_path / "resultado.json"
    exportar_json([resultado], caminho)

    dados = json.loads(caminho.read_text(encoding="utf-8"))[0]

    soma = sum(dados["totais_por_causa"].values())
    soma += dados["residuo_total"]

    assert soma == pytest.approx(dados["diferenca_total_e0"])
    assert tuple(dados["totais_por_causa"]) == CAUSAS


@pytest.mark.parametrize("alteracao, mensagem", [
    ("contribuicoes", "18 contribuições"),
    ("causa_ausente", "taxa ausente"),
    ("vetor_curto", "18 taxas"),
    ("taxa_negativa", "não negativas"),
    ("total_insuficiente", "supera a taxa total"),
    ("tolerancia", "tolerância"),
    ("faixa", "fora da ordem"),
    ("contribuicao_nan", "finita"),
])
def test_validacoes_de_entrada(alteracao, mensagem):
    import copy
    a = taxas_base()
    b = copy.deepcopy(a)
    total_a, total_b = vetor(0.10), vetor(0.11)
    partes = contribuicoes([1.0] + [0.0] * 17)
    tolerancia = 1e-12
    if alteracao == "contribuicoes":
        partes = partes[:17]
    elif alteracao == "causa_ausente":
        del a["neoplasias"]
    elif alteracao == "vetor_curto":
        a["neoplasias"] = [0.01]
    elif alteracao == "taxa_negativa":
        a["neoplasias"][0] = -0.1
    elif alteracao == "total_insuficiente":
        total_b = vetor(0.001)
    elif alteracao == "tolerancia":
        tolerancia = -1
    elif alteracao == "faixa":
        partes[0]["faixa"] = "faixa_errada"
    elif alteracao == "contribuicao_nan":
        partes[0]["contribuicao"] = float("nan")
    with pytest.raises(ValueError, match=mensagem):
        decompor_por_causa(partes, a, b, total_a, total_b, tolerancia=tolerancia)
