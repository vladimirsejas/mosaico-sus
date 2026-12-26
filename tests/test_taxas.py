"""Taxas por causa: bruta e padronizada por idade, com IC; nível porte."""

import io
import math
import zipfile

import pytest

from test_dbc import dbf_minimo
from mosaico_sus import expectativa
from mosaico_sus.idades import NG
from mosaico_sus.taxas import limites_poisson, padronizar, taxa_por_causa

# Valores de referência: quantis da qui-quadrado (Garwood), conferidos no SciPy.
REFERENCIA_POISSON = {0: (0.0, 3.6889), 1: (0.0253, 5.5716), 10: (4.7954, 18.3904),
                      100: (81.3640, 121.6268), 5000: (4862.359, 5140.549)}


@pytest.mark.parametrize("o", sorted(REFERENCIA_POISSON))
def test_limites_de_poisson(o):
    inf, sup = limites_poisson(o)
    assert inf == pytest.approx(REFERENCIA_POISSON[o][0], abs=1e-3)
    assert sup == pytest.approx(REFERENCIA_POISSON[o][1], abs=1e-3)


def test_padronizacao_direta_e_dobson_a_mao():
    obitos = [10, 30]
    pessoas = [10000.0, 20000.0]
    pesos = [3, 1]
    taxa, inf, sup = padronizar(obitos, pessoas, pesos)
    esperado = 0.75 * 10 / 10000 + 0.25 * 30 / 20000
    assert taxa == pytest.approx(esperado * 1e5)
    var = (0.75 / 10000) ** 2 * 10 + (0.25 / 20000) ** 2 * 30
    lo, hi = limites_poisson(40)
    assert inf == pytest.approx((esperado + math.sqrt(var / 40) * (lo - 40)) * 1e5)
    assert sup == pytest.approx((esperado + math.sqrt(var / 40) * (hi - 40)) * 1e5)
    # Mesma estrutura etária da padrão: padronizada igual à bruta.
    t, _, _ = padronizar([5, 15], [1000.0, 3000.0], [1000, 3000])
    assert t == pytest.approx(20 / 4000 * 1e5)
    assert padronizar([0, 0], [10.0, 10.0], [1, 1]) == (0.0, None, None)


def _ambiente(monkeypatch, pop_por_mun):
    """pop_por_mun: {município: habitantes em cada faixa etária e sexo}."""
    cad = dbf_minimo([("MUNCOD", "C", 6), ("UFCOD", "C", 2), ("MICROCOD", "C", 4)],
                     [(m, "12", "1201") for m in pop_por_mun])
    registros = []
    for m, n in pop_por_mun.items():
        for sexo in ("1", "2"):
            for idade in (0, 1, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80):
                registros.append((m, sexo, "%03d" % idade, "%d" % n))
    pop_dbf = dbf_minimo([("COD_MUN", "C", 6), ("SEXO", "C", 1), ("IDADE", "N", 3), ("POP", "N", 8)],
                         registros)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("pop.dbf", pop_dbf)
    sim = []
    for m in pop_por_mun:
        sim += [("1", "425", m, "X954")] * 20     # homicídio, 25 anos
        sim += [("1", "470", m, "I219")] * 100    # outras causas
        sim += [("2", "470", m, "Y249")] * 5      # arma de fogo, intenção indeterminada
    sim_dbf = dbf_minimo([("SEXO", "C", 1), ("IDADE", "C", 3), ("CODMUNRES", "C", 6),
                          ("CAUSABAS", "C", 4)], sim)

    def falso(caminho, cache):
        if caminho.endswith("CADMUN.DBF"):
            return cad
        if "POPSBR" in caminho:
            return buf.getvalue()
        return sim_dbf

    monkeypatch.setattr(expectativa, "_ler_cache", falso)
    monkeypatch.setattr(expectativa, "dbc_para_dbf", lambda b: b)


def test_taxa_de_homicidios_por_municipio(monkeypatch, tmp_path):
    _ambiente(monkeypatch, {"120001": 1000})
    linhas = taxa_por_causa("AC", "2015", "municipio", "homicidios", sexo="0", pasta_cache=tmp_path,
                            periodos_incompletos="incluir", padrao=[1] * NG)
    assert len(linhas) == 1
    l = linhas[0]
    assert l["obitos_causa"] == 25 and l["obitos"] == 125
    assert l["pessoas_ano"] == pytest.approx(2 * 18 * 1000)
    assert l["taxa_bruta"] == pytest.approx(25 / 36000 * 1e5)
    assert l["taxa_bruta_ic_inf"] < l["taxa_bruta"] < l["taxa_bruta_ic_sup"]
    # Pesos iguais e população igual em todas as faixas: padronizada = bruta.
    assert l["taxa_padronizada"] == pytest.approx(l["taxa_bruta"])
    assert l["suprimido_por"] == ""


def test_agressoes_nao_incluem_intencao_indeterminada(monkeypatch, tmp_path):
    _ambiente(monkeypatch, {"120001": 1000})
    l = taxa_por_causa("AC", "2015", "municipio", "agressoes", sexo="0", pasta_cache=tmp_path,
                       periodos_incompletos="incluir", padrao=[1] * NG)[0]
    assert l["obitos_causa"] == 20


def test_porte_agrupa_municipios_por_populacao(monkeypatch, tmp_path):
    # 120001: 36 mil habitantes; 120002: 72 mil; 120003: 180 mil.
    _ambiente(monkeypatch, {"120001": 1000, "120002": 2000, "120003": 5000})
    linhas = taxa_por_causa("AC", "2015", "porte", "homicidios", sexo="0", pasta_cache=tmp_path,
                            periodos_incompletos="incluir", padrao=[1] * NG)
    assert [l["codigo"] for l in linhas] == ["0-50000", "50000-100000", "mais_de_100000"]
    assert [l["obitos_causa"] for l in linhas] == [25, 25, 25]


def test_suprime_unidade_pequena(monkeypatch, tmp_path):
    _ambiente(monkeypatch, {"120001": 1000})
    linhas = taxa_por_causa("AC", "2015", "municipio", "homicidios", sexo="2", pasta_cache=tmp_path,
                            periodos_incompletos="incluir", padrao=[1] * NG)
    assert linhas[0]["obitos"] == 5 and linhas[0]["taxa_padronizada"] is None
    assert linhas[0]["suprimido_por"] == "obitos"


def test_padrao_brasil_2010_vem_do_popsvs(monkeypatch, tmp_path):
    _ambiente(monkeypatch, {"120001": 1000})
    l = taxa_por_causa("AC", "2015", "municipio", "homicidios", sexo="0", pasta_cache=tmp_path,
                       periodos_incompletos="incluir")[0]
    assert l["taxa_padronizada"] == pytest.approx(l["taxa_bruta"])


def test_entradas_invalidas(tmp_path):
    with pytest.raises(ValueError):
        taxa_por_causa("AC", "2015-2019", "municipio", None, pasta_cache=tmp_path)
    with pytest.raises(ValueError):
        taxa_por_causa("AC", "2015-2019", "bairro", "homicidios", pasta_cache=tmp_path)
    with pytest.raises(ValueError):
        taxa_por_causa("AC", "2015-2019", "uf", "homicidios", pasta_cache=tmp_path, padrao=[1, 2])


def test_cli_taxa(monkeypatch, tmp_path):
    from mosaico_sus.__main__ import main
    _ambiente(monkeypatch, {"120001": 1000})
    saida = tmp_path / "t.csv"
    main(["--uf", "AC", "--anos", "2015", "--nivel", "porte", "--sexo", "0", "--taxa",
          "--causa", "homicidios", "--incluir-periodos-incompletos", "--cache", str(tmp_path),
          "--saida", str(saida)])
    assert "taxa_padronizada_ic_sup" in saida.read_text(encoding="utf-8")
    with pytest.raises(SystemExit):
        main(["--uf", "AC", "--anos", "2015", "--nivel", "uf", "--taxa", "--saida", str(saida)])
    with pytest.raises(SystemExit):
        main(["--uf", "AC", "--anos", "2015", "--nivel", "porte", "--saida", str(saida)])
