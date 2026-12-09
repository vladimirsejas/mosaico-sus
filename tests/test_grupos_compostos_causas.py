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
