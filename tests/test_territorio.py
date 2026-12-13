from mosaico_sus.territorio import agregar


# Os dados sintéticos têm só 2015 e 2016; estes testes tratam da agregação
# territorial e usam periodos_incompletos="incluir" para manter o período
# parcial (o padrão, desde a 0.11.0, só calcula períodos completos).
def _dados_sinteticos():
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
    cont, pop, cad = _dados_sinteticos()
    r = agregar(cont, pop, cad, "municipio", periodos_incompletos="incluir")
    assert len(r) == 6
    assert {x["codigo"] for x in r} == set(cad)


def test_agrega_microrregioes():
    cont, pop, cad = _dados_sinteticos()
    r = agregar(cont, pop, cad, "microrregiao", periodos_incompletos="incluir")
    assert {x["codigo"] for x in r} == {"M1", "M2"}
    assert all(x["obitos"] == sum(4 * (20 + i) for i in range(18)) for x in r if x["codigo"] == "M1")


def test_agrega_uf_e_brasil():
    cont, pop, cad = _dados_sinteticos()
    ufs = agregar(cont, pop, cad, "uf", periodos_incompletos="incluir")
    brasil = agregar(cont, pop, cad, "brasil", periodos_incompletos="incluir")
    assert {x["codigo"] for x in ufs} == {"11", "12"}
    assert {x["codigo"] for x in brasil} == {"BR"}


def test_marca_unidade_instavel():
    cont, pop, cad = _dados_sinteticos()
    for chave in list(cont):
        cont[chave] = 1
    r = agregar(cont, pop, cad, "municipio", periodos_incompletos="incluir")
    assert all(x["instavel"] for x in r)


def test_agrega_regioes_de_saude():
    cont, pop, cad = _dados_sinteticos()
    cad["100001"]["regiao_saude"] = "RS01"
    cad["100002"]["regiao_saude"] = "RS01"
    cad["200001"]["regiao_saude"] = "RS02"
    r = agregar(cont, pop, cad, "regiao_saude", periodos_incompletos="incluir")
    assert {x["codigo"] for x in r} == {"RS01", "RS02"}
    esperado = sum(4 * (20 + i) for i in range(18))
    assert next(x["obitos"] for x in r if x["codigo"] == "RS01") == esperado


def test_agrega_regiao_saude_omite_municipio_sem_vinculo():
    cont, pop, cad = _dados_sinteticos()
    cad["100001"]["regiao_saude"] = "RS01"
    cad["100002"]["regiao_saude"] = "RS01"
    r = agregar(cont, pop, cad, "regiao_saude", periodos_incompletos="incluir")
    assert {x["codigo"] for x in r} == {"RS01"}
