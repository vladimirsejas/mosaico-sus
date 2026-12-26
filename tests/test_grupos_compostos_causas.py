import pytest

from test_causas import CAMPOS
from test_dbc import dbf_minimo
from mosaico_sus.datasus import contar_obitos
from mosaico_sus.causas import filtrar_por_causa


def test_grupo_composto_soma_intervalos_sem_duplicar():
    registros = [
        ("1", "400", "120001", "X850"),
        ("1", "400", "120001", "Y220"),
        ("1", "400", "120001", "Y350"),
        ("1", "400", "120001", "V010"),
        ("1", "400", "120001", "X600"),
    ]
    dbf = dbf_minimo(CAMPOS, registros)
    contagens, _ = contar_obitos(dbf, preservar_causa=True)
    homicidios = (("X85", "Y09"), ("Y22", "Y24"), ("Y35", "Y35"))
    assert filtrar_por_causa(contagens, homicidios) == {("120001", "1", 0): 3}


def test_grupo_composto_rejeita_intervalos_sobrepostos():
    dbf = dbf_minimo(CAMPOS, [("1", "400", "120001", "X850")])
    contagens, _ = contar_obitos(dbf, preservar_causa=True)
    with pytest.raises(ValueError, match="sobrepostos"):
        filtrar_por_causa(contagens, (("X85", "Y09"), ("Y09", "Y10")))


def test_grupo_composto_rejeita_intervalo_invertido():
    dbf = dbf_minimo(CAMPOS, [("1", "400", "120001", "X850")])
    contagens, _ = contar_obitos(dbf, preservar_causa=True)
    with pytest.raises(ValueError):
        filtrar_por_causa(contagens, (("Y09", "X85"),))



def test_expectativa_aceita_grupo_composto(monkeypatch, tmp_path):
    from test_causas import _ambiente
    exp = _ambiente(monkeypatch)
    resultado = exp.expectativa_de_vida(
        "AC", "2015", "municipio", "1",
        pasta_cache=tmp_path,
        periodos_incompletos="incluir",
        causa=(("I00", "I99"), ("C00", "D48")),
    )
    assert resultado[0]["obitos"] == 5
    assert resultado[0]["obitos_causa"] == 4
