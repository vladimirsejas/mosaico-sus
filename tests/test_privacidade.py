from mosaico_sus.privacidade import suprimir


def linha(obitos, populacao):
    return {"codigo": "123456", "obitos": obitos, "pessoas_ano": populacao,
            "e0": 75.2, "e0_ic_inf": 74.0, "e0_ic_sup": 76.0}


def test_acima_dos_limites_preserva_indicadores():
    r = suprimir([linha(101, 1001)])[0]
    assert r["e0"] == 75.2
    assert r["suprimido_por"] == ""


def test_exatamente_no_limite_preserva_indicadores():
    r = suprimir([linha(100, 1000)])[0]
    assert r["e0"] == 75.2
    assert r["suprimido_por"] == ""


def test_abaixo_do_limite_suprime_indicadores():
    r = suprimir([linha(99, 1000)])[0]
    assert r["e0"] is None
    assert r["e0_ic_inf"] is None
    assert r["suprimido_por"] == "obitos"


def test_registra_os_dois_motivos():
    r = suprimir([linha(99, 999)])[0]
    assert r["suprimido_por"] == "obitos+populacao"


def test_nao_altera_a_entrada():
    original = linha(10, 100)
    suprimir([original])
    assert original["e0"] == 75.2
