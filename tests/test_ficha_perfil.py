"""Ficha, etapa 3: campos do SIM somados sem registro individual."""
from mosaico_sus.perfil import contar_perfil
from test_dbc import dbf_minimo

CAMPOS = [("SEXO", "C", 1), ("IDADE", "C", 3), ("CODMUNRES", "C", 6), ("CAUSABAS", "C", 4),
          ("LOCOCOR", "C", 1), ("RACACOR", "C", 1), ("ACIDTRAB", "C", 1),
          ("OBITOGRAV", "C", 1), ("CODMUNOCOR", "C", 7)]


def test_somas_base_e_ignorados():
    dbf = dbf_minimo(CAMPOS, [
        ("1", "420", "120040", "X954", "4", "4", "1", "", "1200401"),
        ("1", "420", "120040", "X954", "9", "", "9", "", "000000"),
        ("2", "430", "120040", "O720", "1", "1", "", "1", "1200708"),
        ("1", "999", "120040", "I219", "1", "1", "", "", "1200401"),
    ])
    somas, presentes = contar_perfil(dbf)
    assert somas[("120040", "LOCOCOR", "", "4")] == 1
    assert somas[("120040", "LOCOCOR", "", "")] == 1
    assert somas[("120040", "RACACOR", "1|15-29|homicidios", "4")] == 1
    assert somas[("120040", "ACIDTRAB", "", "1")] == 1  # só causas externas
    assert somas[("120040", "OBITOGRAV", "", "1")] == 1  # só mulheres de 10 a 49
    assert somas[("120040", "CODMUNOCOR", "", "120040")] == 1
    assert somas[("120040", "MATERNA", "", "1")] == 1
    assert sum(n for (m, c, e, v), n in somas.items() if c == "LOCOCOR") == 3  # idade inválida fora
    assert "ASSISTMED" not in presentes
