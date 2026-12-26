"""Covariáveis por período: PIB per capita (IBGE) e estrutura etária (POPSVS)."""

import io
import zipfile

import pytest

from test_dbc import dbf_minimo
from mosaico_sus import covariaveis, expectativa

CAB = {"NC": "Nível Territorial (Código)", "V": "Valor", "D1C": "Município (Código)",
       "D1N": "Município", "D2C": "Variável (Código)", "D3C": "Ano (Código)"}

# PIB em mil reais por município (código de 7 dígitos) e ano.
PIB = {"1200013": 30000, "1200054": 10000, "1300029": 60000}
# População por município, sexo e idade: valores simples para conferir a conta.
POP = [("120001", "1", "020", "300"), ("120001", "2", "050", "700"),
       ("120005", "1", "010", "500"), ("120005", "2", "070", "500"),
       ("130002", "1", "025", "1000"), ("130002", "2", "025", "1000"),
       ("120099", "1", "030", "999")]   # sem PIB: fica fora do PIB per capita


@pytest.fixture
def ambiente(monkeypatch):
    cad = dbf_minimo([("MUNCOD", "C", 6), ("UFCOD", "C", 2), ("MICROCOD", "C", 4)],
                     [("120001", "12", "1201"), ("120005", "12", "1202"),
                      ("130002", "13", "1301"), ("120099", "12", "1202")])
    pop_dbf = dbf_minimo([("COD_MUN", "C", 6), ("SEXO", "C", 1), ("IDADE", "N", 3), ("POP", "N", 8)], POP)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("pop.dbf", pop_dbf)
    chamadas = []

    def falso_cache(caminho, cache):
        return cad if caminho.endswith("CADMUN.DBF") else buf.getvalue()

    def falso_sidra(consulta, *a, **k):
        chamadas.append(consulta)
        return [CAB] + [{"NC": "6", "V": str(v), "D1C": m, "D1N": "x", "D2C": "37", "D3C": "2010"}
                        for m, v in PIB.items()] + [{"NC": "6", "V": "...", "D1C": "1200104",
                                                     "D1N": "x", "D2C": "37", "D3C": "2010"}]

    monkeypatch.setattr(expectativa, "_ler_cache", falso_cache)
    monkeypatch.setattr(covariaveis, "baixar_sidra", falso_sidra)
    return chamadas


def test_ler_pib_ignora_ausentes():
    linhas = [CAB, {"V": "123", "D1C": "3543907"}, {"V": "...", "D1C": "1200104"}]
    assert covariaveis.ler_pib(linhas) == {"354390": 123}


def test_pib_per_capita_por_municipio_e_relativo(ambiente, tmp_path):
    linhas = covariaveis.pib_per_capita("AC", "2010", "municipio", pasta_cache=tmp_path,
                                        periodos_incompletos="incluir")
    por = {l["codigo"]: l for l in linhas}
    assert set(por) == {"120001", "120005"}
    assert por["120001"]["pib_per_capita"] == pytest.approx(30000 * 1000 / 1000)
    assert por["120005"]["pib_per_capita"] == pytest.approx(10000 * 1000 / 1000)
    # Brasil: todos os municípios com PIB e população (AC e AM), em 2010.
    brasil = (30000 + 10000 + 60000) * 1000 / 4000
    assert por["120001"]["pib_per_capita_brasil"] == pytest.approx(brasil)
    assert por["120001"]["pib_per_capita_relativo_brasil"] == pytest.approx(30000 / brasil)


def test_pib_soma_anos_do_periodo_e_usa_cache(ambiente, tmp_path):
    linhas = covariaveis.pib_per_capita("AC", "2010-2014", "uf", pasta_cache=tmp_path)
    assert len(linhas) == 1 and linhas[0]["periodo"] == "2010-2014"
    assert linhas[0]["pib_mil_reais"] == 5 * 40000
    assert linhas[0]["pessoas_ano"] == pytest.approx(5 * 2000)
    covariaveis.pib_per_capita("AC", "2010-2014", "uf", pasta_cache=tmp_path)
    assert len(ambiente) == 5          # um download por ano, só na primeira vez


def test_pib_antes_de_2002_recusado(ambiente, tmp_path):
    with pytest.raises(ValueError, match="2002"):
        covariaveis.pib_per_capita("AC", "2000-2004", "uf", pasta_cache=tmp_path)


def test_estrutura_etaria(ambiente, tmp_path):
    linhas = covariaveis.estrutura_etaria(["AC", "AM"], "2010", "microrregiao", pasta_cache=tmp_path,
                                          periodos_incompletos="incluir")
    por = {l["codigo"]: l for l in linhas}
    assert por["1201"]["prop_15_29"] == pytest.approx(300 / 1000)
    assert por["1201"]["prop_homens_15_29"] == pytest.approx(300 / 1000)
    assert por["1301"]["prop_15_29"] == pytest.approx(1.0)
    assert por["1301"]["prop_homens_15_29"] == pytest.approx(0.5)
    assert por["1202"]["pessoas_ano"] == pytest.approx(1999)
    assert por["1202"]["prop_15_29"] == pytest.approx(0.0)


def test_cli(ambiente, tmp_path):
    from mosaico_sus.__main__ import main
    saida = tmp_path / "p.csv"
    main(["--uf", "AC", "--anos", "2010-2014", "--nivel", "uf", "--pib", "--cache", str(tmp_path),
          "--saida", str(saida)])
    assert "pib_per_capita_relativo_brasil" in saida.read_text(encoding="utf-8")
    with pytest.raises(SystemExit):
        main(["--uf", "AC", "--anos", "2010-2014", "--nivel", "uf", "--pib", "--qualidade",
              "--saida", str(saida)])


@pytest.mark.rede("apisidra.ibge.gov.br")
def test_pib_rio_claro_confere_com_o_sidra(tmp_path):
    """PIB a preços correntes de Rio Claro (SP) publicado pelo IBGE, em mil reais."""
    assert covariaveis._pib_do_ano(2010, expectativa._pasta_cache(None))["354390"] == 5639384
    assert covariaveis._pib_do_ano(2021, expectativa._pasta_cache(None))["354390"] == 13245336
