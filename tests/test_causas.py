import pytest

from test_dbc import dbf_minimo
from mosaico_sus.causas import (
    CAUSAS, causa_no_intervalo, filtrar_por_causa, intervalo_da_causa,
)
from mosaico_sus.datasus import contar_obitos

CAMPOS = [("SEXO", "C", 1), ("IDADE", "C", 3), ("CODMUNRES", "C", 6), ("CAUSABAS", "C", 4)]
REGISTROS = [
    ("1", "400", "120001", "I219"),
    ("1", "400", "120001", "I10"),
    ("1", "400", "120001", "C349"),
    ("1", "400", "120001", "D480"),
    ("1", "400", "120001", "J189"),
    ("2", "405", "120001", "X950"),
    ("2", "405", "120001", "D50"),
]


def test_sem_opcao_resultado_identico_ao_de_antes():
    dbf = dbf_minimo(CAMPOS, REGISTROS)
    contagens, ignorados = contar_obitos(dbf)
    assert contagens == {("120001", "1", 0): 5, ("120001", "2", 2): 2}
    assert ignorados["total"] == 7
    # DBF sem CAUSABAS continua funcionando sem a opção
    sem = dbf_minimo(CAMPOS[:3], [r[:3] for r in REGISTROS])
    assert contar_obitos(sem)[0] == contagens


def test_preservar_causa_mantem_categoria_de_tres_caracteres():
    dbf = dbf_minimo(CAMPOS, REGISTROS)
    contagens, _ = contar_obitos(dbf, preservar_causa=True)
    assert contagens[("120001", "1", 0, "I21")] == 1
    assert contagens[("120001", "1", 0, "I10")] == 1
    assert sum(contagens.values()) == 7


def test_preservar_causa_exige_campo():
    sem = dbf_minimo(CAMPOS[:3], [r[:3] for r in REGISTROS])
    with pytest.raises(ValueError):
        contar_obitos(sem, preservar_causa=True)


def test_filtro_por_capitulo():
    dbf = dbf_minimo(CAMPOS, REGISTROS)
    contagens, _ = contar_obitos(dbf, preservar_causa=True)
    assert filtrar_por_causa(contagens, "circulatorias") == {("120001", "1", 0): 2}
    assert filtrar_por_causa(contagens, "neoplasias") == {("120001", "1", 0): 2}
    assert filtrar_por_causa(contagens, "externas") == {("120001", "2", 2): 1}
    assert filtrar_por_causa(contagens, "respiratorias") == {("120001", "1", 0): 1}
    assert filtrar_por_causa(contagens, "I00-I99") == filtrar_por_causa(contagens, "circulatorias")


def test_limites_do_intervalo_e_nome_invalido():
    assert causa_no_intervalo("D48", CAUSAS["neoplasias"])
    assert not causa_no_intervalo("D49", CAUSAS["neoplasias"])
    assert causa_no_intervalo("i99", CAUSAS["circulatorias"])
    with pytest.raises(ValueError):
        intervalo_da_causa("xyz")
    with pytest.raises(ValueError):
        intervalo_da_causa("J99-J00")


def _ambiente(monkeypatch):
    import io
    import zipfile
    from mosaico_sus import expectativa

    cad = dbf_minimo(
        [("MUNCOD", "C", 6), ("UFCOD", "C", 2), ("MICROCOD", "C", 4)],
        [("120001", "12", "1201")],
    )
    pop_dbf = dbf_minimo(
        [("COD_MUN", "C", 6), ("SEXO", "C", 1), ("IDADE", "N", 3), ("POP", "N", 8)],
        [("120001", "1", "%03d" % i, "00500") for i in (0, 1, 5, 10, 15, 20, 25, 30, 35,
                                                       40, 45, 50, 55, 60, 65, 70, 75, 80)],
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("pop.dbf", pop_dbf)
    sim = dbf_minimo(CAMPOS, REGISTROS)

    def falso(caminho, cache):
        if caminho.endswith("CADMUN.DBF"):
            return cad
        if "POPSBR" in caminho:
            return buf.getvalue()
        return sim

    monkeypatch.setattr(expectativa, "_ler_cache", falso)
    monkeypatch.setattr(expectativa, "dbc_para_dbf", lambda b: b)
    return expectativa


def test_expectativa_sem_causa_igual_e_com_causa_filtra(monkeypatch, tmp_path):
    exp = _ambiente(monkeypatch)
    todas = exp.expectativa_de_vida("AC", "2015", "municipio", "1", pasta_cache=tmp_path, periodos_incompletos="incluir")
    assert todas[0]["obitos"] == 5
    circ = exp.expectativa_de_vida("AC", "2015", "municipio", "1", pasta_cache=tmp_path, periodos_incompletos="incluir",
                                   causa="circulatorias")
    assert circ[0]["obitos"] == 5          # total de óbitos, não só da causa
    assert circ[0]["obitos_causa"] == 2
    assert circ[0]["causa"] == "circulatorias"
    with pytest.raises(ValueError):
        exp.expectativa_de_vida("AC", "2015", "municipio", causa="zzz", pasta_cache=tmp_path, periodos_incompletos="incluir")
