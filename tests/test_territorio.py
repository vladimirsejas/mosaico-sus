from mosaico_sus.territorio import agregar


def teste_dados():
    cad = {
        "100001": {"micro": "M1", "uf": "11"},
        "100002": {"micro": "M1", "uf": "11"},
        "200001": {"micro": "M2", "uf": "12"},
    }
    cont = {}
    pop = {}
    for ano in (2015, 2016):
        for mun in cad:
            for sexo in ("1", "2"):
                pop[(ano, mun, sexo)] = [10000.0 * (0.9 ** i) for i in range(18)]
                for grupo in range(18):
                    cont[(ano, mun, sexo, grupo)] = 20 + grupo
    return cont, pop, cad


def test_agrega_municipios():
    cont, pop, cad = teste_dados()
    r = agregar(cont, pop, cad, "municipio")
    assert len(r) == 6
    assert {x["codigo"] for x in r} == set(cad)


def test_agrega_microrregioes():
    cont, pop, cad = teste_dados()
    r = agregar(cont, pop, cad, "microrregiao")
    assert {x["codigo"] for x in r} == {"M1", "M2"}
    assert all(x["obitos"] == sum(2 * (20 + i) for i in range(18)) for x in r if x["codigo"] == "M1")


def test_agrega_uf_e_brasil():
    cont, pop, cad = teste_dados()
    ufs = agregar(cont, pop, cad, "uf")
    brasil = agregar(cont, pop, cad, "brasil")
    assert {x["codigo"] for x in ufs} == {"11", "12"}
    assert {x["codigo"] for x in brasil} == {"BR"}


def test_marca_unidade_instavel():
    cont, pop, cad = teste_dados()
    for chave in list(cont):
        cont[chave] = 1
    r = agregar(cont, pop, cad, "municipio")
    assert all(x["instavel"] for x in r)
