from test_dbc import dbf_minimo
from mosaico_sus.datasus import contar_obitos, ler_cadmun, ler_populacao


def test_contar_obitos_agrega_e_conta_ignorados():
    dbf = dbf_minimo(
        [("SEXO", "C", 1), ("IDADE", "C", 3), ("CODMUNRES", "C", 6)],
        [("1", "400", "120001"), ("2", "405", "120001"), ("9", "400", "120001"),
         ("1", "999", "120001"), ("1", "400", "000000")],
    )
    contagens, ignorados = contar_obitos(dbf)
    assert contagens == {("120001", "1", 0): 1, ("120001", "2", 2): 1}
    assert ignorados == {"total": 5, "sexo": 1, "idade": 1, "municipio": 1}


def test_ler_cadmun():
    dbf = dbf_minimo(
        [("MUNCOD", "C", 6), ("UFCOD", "C", 2), ("MICROCOD", "C", 4)],
        [("120001", "12", "1201"), ("120005", "12", "1201"), ("350010", "35", "3501")],
    )
    cad = ler_cadmun(dbf)
    assert cad["120001"] == {"micro": "1201", "uf": "12"}
    assert cad["350010"]["uf"] == "35"


def test_ler_populacao_zip():
    import io
    import zipfile
    dbf = dbf_minimo(
        [("COD_MUN", "C", 6), ("SEXO", "C", 1), ("IDADE", "N", 3), ("POP", "N", 8)],
        [("120001", "1", "000", "00100"), ("120001", "1", "001", "00080")],
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as arquivo:
        arquivo.writestr("pop.dbf", dbf)
    pop = ler_populacao(buffer.getvalue())
    assert pop[("120001", "1")][0] == 100
    assert pop[("120001", "1")][1] == 80
