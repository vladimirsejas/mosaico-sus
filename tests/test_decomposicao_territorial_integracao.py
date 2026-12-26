"""Decomposição territorial por causa com ambiente sintético de contagens conhecidas.

Verifica fechamento, comparabilidade entre períodos, supressão, filtro de
sexo e a sensibilidade do resultado aos denominadores e à composição das
causas. Os números são sintéticos e não dizem nada sobre o Brasil.
"""
import math
import warnings

import pytest

from mosaico_sus.decomposicao_territorial import GRUPOS, decomposicao_territorial
from mosaico_sus.idades import NG
from sintetico_sus import MX, instalar, obitos_multicausa, unir

POP = 3000
MUNICIPIOS = [("120001", "12", "1201"), ("120002", "12", "1202"), ("120003", "12", ""),
              ("130001", "13", "1301")]
FRACOES = {"I219": 0.25, "C349": 0.15, "J189": 0.05}


def cenario(fatores=None, fracoes=None, pop=POP, fracoes_por_municipio=None):
    """População igual em todos os municípios e mortalidade MX * fator de cada um."""
    fatores = fatores or {"120001": 1.4, "120002": 0.8, "120003": 1.0, "130001": 1.1}
    populacao, obitos = {}, {}
    for m, _, _ in MUNICIPIOS:
        for sexo in "12":
            f = fatores[m] * (1.0 if sexo == "1" else 0.7)
            pops = [pop] * NG
            populacao[(m, sexo)] = pops
            fr = (fracoes_por_municipio or {}).get(m, fracoes or FRACOES)
            obitos = unir(obitos, obitos_multicausa(m, sexo, pops, [x * f for x in MX], fr))
    return populacao, obitos


@pytest.fixture
def instalado(monkeypatch):
    def _instalar(**opcoes):
        populacao, obitos = cenario(**opcoes)
        instalar(monkeypatch, MUNICIPIOS, populacao, obitos)
    return _instalar


def rodar(tmp_path, nome, ufs="AC", anos="2015-2019", nivel="microrregiao", sexo="0", **opcoes):
    return decomposicao_territorial(ufs, anos, nivel, sexo, pasta_cache=tmp_path / nome, **opcoes)


def por_codigo(linhas):
    return {l["codigo"]: l for l in linhas}


def fecha(l):
    soma = math.fsum(l["contrib_" + g] for g in GRUPOS) + l["residuo"]
    return soma == pytest.approx(l["diferenca_e0"], abs=1e-9)


def test_cada_territorio_fecha_com_a_diferenca_para_a_referencia(instalado, tmp_path):
    instalado()
    linhas = rodar(tmp_path, "a")
    assert {l["codigo"] for l in linhas} == {"1201", "1202"}  # o município sem microrregião fica fora
    assert all(l["suprimido_por"] == "" and l["periodo_completo"] for l in linhas)
    assert all(fecha(l) for l in linhas)
    por = por_codigo(linhas)
    assert por["1201"]["diferenca_e0"] < 0 < por["1202"]["diferenca_e0"]
    assert por["1201"]["e0_referencia"] == por["1202"]["e0_referencia"]
    assert por["1201"]["anos_periodo"] == "2015,2016,2017,2018,2019"


def test_municipio_sem_microrregiao_so_aparece_no_nivel_municipal(instalado, tmp_path):
    instalado()
    municipal = rodar(tmp_path, "m", nivel="municipio")
    assert {l["codigo"] for l in municipal} == {"120001", "120002", "120003"}
    assert all(fecha(l) for l in municipal)
    # a referência passa a incluir o município sem microrregião: muda e0_referencia
    micro = rodar(tmp_path, "r")
    assert municipal[0]["e0_referencia"] != micro[0]["e0_referencia"]


def test_varias_ufs_em_lista_e_minusculas(instalado, tmp_path):
    instalado()
    linhas = rodar(tmp_path, "uf", ufs=["ac", "am"], nivel="uf")
    assert {l["codigo"] for l in linhas} == {"12", "13"}
    assert all(fecha(l) for l in linhas)
    por = por_codigo(linhas)
    assert por["12"]["e0"] < por["13"]["e0"] or por["12"]["e0"] > por["13"]["e0"]
    # a referência é a soma das duas UFs: e0 fica entre os extremos
    ref = por["12"]["e0_referencia"]
    assert min(por["12"]["e0"], por["13"]["e0"]) < ref < max(por["12"]["e0"], por["13"]["e0"])


def test_filtro_de_sexo_usa_so_o_sexo_pedido(instalado, tmp_path):
    instalado()
    ambos = por_codigo(rodar(tmp_path, "0"))
    homens = por_codigo(rodar(tmp_path, "1", sexo="1"))
    mulheres = por_codigo(rodar(tmp_path, "2", sexo="2"))
    for cod in ("1201", "1202"):
        assert homens[cod]["obitos"] + mulheres[cod]["obitos"] == ambos[cod]["obitos"]
        assert homens[cod]["pessoas_ano"] + mulheres[cod]["pessoas_ano"] == ambos[cod]["pessoas_ano"]
        assert homens[cod]["sexo"] == "1" and mulheres[cod]["sexo"] == "2"
        assert fecha(homens[cod]) and fecha(mulheres[cod])
        assert homens[cod]["e0"] < mulheres[cod]["e0"]  # sobremortalidade masculina embutida no cenário


def test_periodos_diferentes_com_as_mesmas_taxas_dao_o_mesmo_e0(instalado, tmp_path):
    """Comparabilidade: somar 5 anos ou 2 anos de dados idênticos não muda taxas nem e0."""
    instalado()
    linhas = rodar(tmp_path, "p", anos="2015-2021")
    periodos = {}
    for l in linhas:
        periodos.setdefault(l["periodo"], {})[l["codigo"]] = l
    assert set(periodos) == {"2015-2019", "2020-2021 pandemia"}
    for cod in ("1201", "1202"):
        longo, curto = periodos["2015-2019"][cod], periodos["2020-2021 pandemia"][cod]
        assert longo["obitos"] * 2 == curto["obitos"] * 5
        assert longo["e0"] == pytest.approx(curto["e0"], abs=1e-9)
        for g in GRUPOS:
            assert longo["contrib_" + g] == pytest.approx(curto["contrib_" + g], abs=1e-9)


def test_periodo_pandemico_e_posterior_sao_separados(instalado, tmp_path):
    instalado()
    linhas = rodar(tmp_path, "pp", anos="2020-2024")
    assert {l["periodo"] for l in linhas} == {"2020-2021 pandemia", "2022-2024"}
    assert all(fecha(l) for l in linhas)


def test_periodo_incompleto_e_descartado_com_aviso_ou_marcado(instalado, tmp_path):
    instalado()
    with pytest.warns(UserWarning, match="períodos incompletos não calculados: 2015-2019"):
        assert rodar(tmp_path, "i1", anos="2015") == []
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        linhas = rodar(tmp_path, "i2", anos="2015", periodos_incompletos="incluir")
    assert linhas and all(l["periodo_completo"] is False and l["anos_periodo"] == "2015" for l in linhas)
    assert all(fecha(l) for l in linhas)


def test_territorio_unico_coincide_com_a_referencia_e_nao_tem_contribuicoes(monkeypatch, tmp_path):
    populacao, obitos = cenario()
    unico = [m for m in MUNICIPIOS if m[0] == "120001"]
    instalar(monkeypatch, unico, {k: v for k, v in populacao.items() if k[0] == "120001"},
             {k: v for k, v in obitos.items() if k[0] == "120001"})
    (linha,) = rodar(tmp_path, "u", anos="2015-2019")
    assert linha["diferenca_e0"] == pytest.approx(0, abs=1e-12)
    assert linha["e0"] == pytest.approx(linha["e0_referencia"], abs=1e-12)
    assert all(abs(linha["contrib_" + g]) < 1e-12 for g in GRUPOS) and abs(linha["residuo"]) < 1e-12


def test_dobrar_a_populacao_mantendo_os_obitos_reduz_as_taxas_e_eleva_e0(monkeypatch, tmp_path):
    populacao, obitos = cenario()
    instalar(monkeypatch, MUNICIPIOS, populacao, obitos)
    base = por_codigo(rodar(tmp_path, "b"))
    dobro = {k: [2 * x for x in v] for k, v in populacao.items()}
    instalar(monkeypatch, MUNICIPIOS, dobro, obitos)
    maior = por_codigo(rodar(tmp_path, "d"))
    for cod in ("1201", "1202"):
        assert maior[cod]["e0"] > base[cod]["e0"] + 3
        assert maior[cod]["pessoas_ano"] == 2 * base[cod]["pessoas_ano"]
        assert maior[cod]["obitos"] == base[cod]["obitos"]
        assert fecha(maior[cod])
    # a ordem dos territórios não muda: só a escala dos denominadores
    assert (maior["1201"]["e0"] < maior["1202"]["e0"]) == (base["1201"]["e0"] < base["1202"]["e0"])


def test_mover_obitos_de_circulatorias_para_homicidios_muda_so_a_composicao(monkeypatch, tmp_path):
    """Mesmos óbitos totais por idade, outra composição: e0 não muda e as contribuições mudam."""
    base = {"I219": 0.30, "X954": 0.00, "C349": 0.15}
    trocada = {"I219": 0.15, "X954": 0.15, "C349": 0.15}
    resultados = []
    for nome, fr in (("base", base), ("trocada", trocada)):
        populacao, obitos = cenario(fracoes_por_municipio={"120001": fr})
        instalar(monkeypatch, MUNICIPIOS, populacao, obitos)
        resultados.append(por_codigo(rodar(tmp_path, nome))["1201"])
    antes, depois = resultados
    assert depois["obitos"] == antes["obitos"]
    assert depois["e0"] == pytest.approx(antes["e0"], abs=1e-12)
    assert depois["diferenca_e0"] == pytest.approx(antes["diferenca_e0"], abs=1e-9)
    assert fecha(antes) and fecha(depois)
    assert depois["contrib_homicidios"] < antes["contrib_homicidios"]
    assert depois["contrib_circulatorias"] > antes["contrib_circulatorias"]


def test_territorios_pequenos_sao_suprimidos_e_os_demais_seguem(monkeypatch, tmp_path):
    fatores = {"120001": 1.4, "120002": 0.0005, "120003": 1.0, "130001": 1.1}
    populacao, obitos = cenario(fatores=fatores)
    instalar(monkeypatch, MUNICIPIOS, populacao, obitos)
    linhas = por_codigo(rodar(tmp_path, "s"))
    assert linhas["1202"]["suprimido_por"] == "obitos"
    assert linhas["1202"]["e0"] is None and linhas["1202"]["contrib_homicidios"] is None
    assert linhas["1201"]["suprimido_por"] == "" and fecha(linhas["1201"])


def test_referencia_nao_calculavel_nao_gera_linhas(monkeypatch, tmp_path):
    populacao, obitos = cenario()
    sem_idosos = {k: v[:-1] + [0] for k, v in populacao.items()}
    instalar(monkeypatch, MUNICIPIOS, sem_idosos, obitos)
    assert rodar(tmp_path, "z") == []


def test_arquivo_do_sim_sem_causa_e_rejeitado(monkeypatch, tmp_path):
    populacao, obitos = cenario()
    instalar(monkeypatch, MUNICIPIOS, populacao, obitos, com_causa=False)
    with pytest.raises(ValueError, match="CAUSABAS"):
        rodar(tmp_path, "sc")


@pytest.mark.parametrize("ufs,anos,nivel,sexo,trecho", [
    ("XX", "2015-2019", "uf", "0", "UF inválida"),
    (["AC", "ZZ", "QQ"], "2015-2019", "uf", "0", "UF inválida: ZZ, QQ"),
    ("AC", "1995", "uf", "0", "faixa de anos"),
    ("AC", "2101", "uf", "0", "faixa de anos"),
    ("AC", "2019-2015", "uf", "0", "faixa de anos"),
    ("AC", "2015-2019", "regiao", "0", "nivel"),
    ("AC", "2015-2019", "uf", "3", "sexo"),
])
def test_entradas_invalidas_sao_rejeitadas_antes_de_baixar(ufs, anos, nivel, sexo, trecho, tmp_path):
    with pytest.raises(ValueError, match=trecho):
        decomposicao_territorial(ufs, anos, nivel, sexo, pasta_cache=tmp_path)


def test_opcao_de_periodos_invalida(tmp_path):
    with pytest.raises(ValueError, match="periodos_incompletos"):
        decomposicao_territorial("AC", "2015-2019", "uf", "0", pasta_cache=tmp_path,
                                 periodos_incompletos="talvez")
