from mosaico_sus.expectativa import procedencia
from mosaico_sus.privacidade import suprimir
from mosaico_sus.territorio import SEMENTE, SIMULACOES


def test_procedencia_basica():
    p = procedencia("ac", "2015-2017", "uf")
    assert set(p["fontes"]) == {"SIM", "POPSVS", "CADMUN"}
    assert p["anos"] == [2015, 2016, 2017]
    assert p["ufs"] == ["AC"]
    assert p["nivel"] == "uf"
    assert p["supressao"] == {"minimo_obitos": 100, "minimo_populacao": 1000}
    assert (p["simulacoes"], p["semente"]) == (200, 20261124) == (SIMULACOES, SEMENTE)
    assert "CAUSABAS" not in p["fontes"]["SIM"]["campos"]


def test_procedencia_com_causa_e_padroes_da_supressao_intactos():
    p = procedencia(["AC", "AM"], [2019], "brasil", sexo="1", causa="neoplasias")
    assert p["causa"] == "neoplasias" and "CAUSABAS" in p["fontes"]["SIM"]["campos"]
    linha = {"obitos": 99, "pessoas_ano": 5000, "e0": 70.0}
    assert suprimir([linha])[0]["suprimido_por"] == "obitos"


def test_procedencia_explica_causa_eliminada():
    assert "causa eliminada" in procedencia("AC", "2015", "uf", causa="externas")["metodo_causa"]
    assert procedencia("AC", "2015", "uf")["metodo_causa"] is None
