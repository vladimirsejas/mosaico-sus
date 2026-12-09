"""Robustez e propriedades da análise espacial (malha, Moran global e LISA).

Os valores esperados vêm de contas à mão e de identidades exatas (por exemplo,
a soma dos Moran locais é (n - 1) vezes o Moran global com pesos padronizados
na linha). A malha de teste é sintética.
"""
import copy
import itertools
import json
import math

import pytest

from mosaico_sus import espacial
from test_espacial import LINHA, TOPO


def simetrica(viz):
    return all(a in viz[b] for a in viz for b in viz[a])


def malha_grade(n):
    """Grade n x n de quadrados com um arco por aresta; devolve a topologia e as coordenadas."""
    arcos, indice = [], {}

    def arco(p, q):
        chave = (p, q) if (p, q) in indice else ((q, p) if (q, p) in indice else None)
        if chave is None:
            indice[(p, q)] = len(arcos)
            arcos.append([list(p), list(q)])
            return indice[(p, q)]
        return indice[chave] if chave == (p, q) else ~indice[chave]

    geometrias = []
    for r in range(n):
        for c in range(n):
            a, b, c2, d = (c, r), (c + 1, r), (c + 1, r + 1), (c, r + 1)
            anel = [arco(a, b), arco(b, c2), arco(c2, d), arco(d, a)]
            geometrias.append({"type": "Polygon", "arcs": [anel], "properties": {"codarea": "%d%d" % (r, c)}})
    return {"type": "Topology", "arcs": arcos,
            "objects": {"g": {"type": "GeometryCollection", "geometries": geometrias}}}


# ---------------------------------------------------------------- malha

def test_grade_torre_tem_quatro_vizinhos_e_rainha_oito_no_miolo():
    topo = malha_grade(5)
    torre = espacial.vizinhos_da_malha(topo, "torre")
    rainha = espacial.vizinhos_da_malha(topo, "rainha")
    assert len(torre["22"]) == 4 and len(rainha["22"]) == 8
    assert len(torre["00"]) == 2 and len(rainha["00"]) == 3
    assert torre["22"] == {"12", "32", "21", "23"}
    for k in torre:
        assert torre[k] < rainha[k] and k not in rainha[k]
    assert simetrica(torre) and simetrica(rainha)


def test_vizinhanca_nao_depende_da_ordem_das_geometrias_nem_do_nome_dos_arcos():
    topo = malha_grade(4)
    esperado = espacial.vizinhos_da_malha(topo, "rainha")
    geometrias = topo["objects"]["g"]["geometries"]
    for ordem in (list(reversed(geometrias)), geometrias[5:] + geometrias[:5]):
        embaralhada = copy.deepcopy(topo)
        embaralhada["objects"]["g"]["geometries"] = copy.deepcopy(ordem)
        assert espacial.vizinhos_da_malha(embaralhada, "rainha") == esperado
    # renumera os arcos (permutação) e ajusta as referências, inclusive as invertidas
    n = len(topo["arcs"])
    perm = list(reversed(range(n)))
    nova = copy.deepcopy(topo)
    nova["arcs"] = [None] * n
    for antigo, novo in enumerate(perm):
        nova["arcs"][novo] = topo["arcs"][antigo]
    for g in nova["objects"]["g"]["geometries"]:
        g["arcs"] = [[perm[a] if a >= 0 else ~perm[~a] for a in anel] for anel in g["arcs"]]
    assert espacial.vizinhos_da_malha(nova, "rainha") == esperado
    assert espacial.vizinhos_da_malha(nova, "torre") == espacial.vizinhos_da_malha(topo, "torre")


def test_arcos_invertidos_dao_a_mesma_vizinhanca():
    base = espacial.vizinhos_da_malha(TOPO, "rainha")
    invertida = copy.deepcopy(TOPO)
    invertida["arcs"] = [list(reversed(a)) for a in TOPO["arcs"]]  # pontas trocadas
    for g in invertida["objects"]["micro"]["geometries"]:
        g["arcs"] = json.loads(json.dumps(g["arcs"]))

        def inverte(item):
            return [inverte(x) for x in item] if isinstance(item, list) else ~item

        g["arcs"] = inverte(g["arcs"])
    assert espacial.vizinhos_da_malha(invertida, "rainha") == base
    assert espacial.vizinhos_da_malha(invertida, "torre") == espacial.vizinhos_da_malha(TOPO, "torre")


def test_quantizada_so_com_vertice_em_comum_e_vizinha_na_rainha_e_nao_na_torre():
    topo = {"type": "Topology", "transform": {"scale": [0.5, 0.5], "translate": [-60, -10]},
            "arcs": [[[0, 0], [2, 0], [0, 2]],      # de (0,0) a (2,2)
                     [[2, 2], [2, 0], [0, 2]],      # de (2,2) a (4,4)
                     [[10, 10], [1, 0], [0, 1]]],   # distante
            "objects": {"m": {"geometries": [
                {"type": "Polygon", "arcs": [[0]], "properties": {"codarea": "P"}},
                {"type": "Polygon", "arcs": [[1]], "properties": {"codarea": "Q"}},
                {"type": "Polygon", "arcs": [[2]], "properties": {"codarea": "R"}}]}}}
    assert espacial.vizinhos_da_malha(topo, "rainha") == {"P": {"Q"}, "Q": {"P"}, "R": set()}
    assert espacial.vizinhos_da_malha(topo, "torre") == {"P": set(), "Q": set(), "R": set()}


def test_quantizada_decodifica_a_ponta_final_somando_todos_os_deltas():
    arco = [[3, 4], [1, 1], [-2, 5], [0, -1]]
    assert espacial._pontas(arco, True) == ((3, 4), (2, 9))
    assert espacial._pontas(arco, False) == ((3, 4), (0, -1))


def test_geometrias_sem_codigo_ou_sem_arcos_nao_quebram():
    topo = copy.deepcopy(TOPO)
    geometrias = topo["objects"]["micro"]["geometries"]
    geometrias.append({"type": "Polygon", "arcs": [[3, 0]], "properties": {}})        # sem codarea
    geometrias.append({"type": "Polygon", "arcs": [[3, 0]]})                            # sem properties
    geometrias.append({"type": "Polygon", "arcs": [], "properties": {"codarea": "V"}})  # sem arcos
    geometrias.append({"type": None, "properties": {"codarea": "N"}})                   # geometria nula
    viz = espacial.vizinhos_da_malha(topo, "rainha")
    assert viz["V"] == set() and viz["N"] == set() and "" not in viz
    assert {k: viz[k] for k in "ABCDE"} == espacial.vizinhos_da_malha(TOPO, "rainha")


def test_ilha_e_unidade_isolada_ficam_sem_vizinhos_nas_duas_contiguidades():
    for tipo in ("torre", "rainha"):
        assert espacial.vizinhos_da_malha(TOPO, tipo)["E"] == set()


def test_multipoligono_com_buraco_usa_todos_os_aneis():
    topo = {"type": "Topology",
            "arcs": [[[0, 0], [4, 0], [4, 4], [0, 4], [0, 0]],     # 0: anel externo de H
                     [[1, 1], [1, 2], [2, 2], [2, 1], [1, 1]],     # 1: buraco de H, ocupado por I
                     [[10, 10], [11, 10], [10, 11], [10, 10]]],    # 2: J, separado
            "objects": {"m": {"geometries": [
                {"type": "Polygon", "arcs": [[0], [1]], "properties": {"codarea": "H"}},
                {"type": "Polygon", "arcs": [[~1]], "properties": {"codarea": "I"}},
                {"type": "MultiPolygon", "arcs": [[[2]]], "properties": {"codarea": "J"}}]}}}
    viz = espacial.vizinhos_da_malha(topo, "torre")
    assert viz == {"H": {"I"}, "I": {"H"}, "J": set()}


def test_arco_inexistente_e_rejeitado_com_mensagem_clara():
    """Regressão: 'torre' aceitava arcos inexistentes e 'rainha' lançava IndexError."""
    topo = {"arcs": [[[0, 0], [1, 0]]], "objects": {"m": {"geometries": [
        {"arcs": [[99]], "properties": {"codarea": "A"}},
        {"arcs": [[99]], "properties": {"codarea": "B"}}]}}}
    for tipo in ("torre", "rainha"):
        with pytest.raises(ValueError, match="arco 99"):
            espacial.vizinhos_da_malha(topo, tipo)
    sem_arcos = {"objects": {"m": {"geometries": [{"arcs": [[0, 1]], "properties": {"codarea": "A"}}]}}}
    with pytest.raises(ValueError, match="arco"):
        espacial.vizinhos_da_malha(sem_arcos, "torre")
    invertido_inexistente = {"arcs": [], "objects": {"m": {"geometries": [
        {"arcs": [[~5]], "properties": {"codarea": "A"}}]}}}
    with pytest.raises(ValueError, match="arco 5"):
        espacial.vizinhos_da_malha(invertido_inexistente, "torre")


def test_vizinhos_microrregioes_usa_o_cache_e_nao_baixa_duas_vezes(monkeypatch, tmp_path):
    chamadas = []
    monkeypatch.setattr(espacial, "baixar_malha", lambda *a, **k: chamadas.append(1) or TOPO)
    primeira = espacial.vizinhos_microrregioes(tmp_path, "torre")
    segunda = espacial.vizinhos_microrregioes(tmp_path, "rainha")
    assert len(chamadas) == 1
    assert primeira["B"] == {"A", "C"} and segunda["B"] == {"A", "C", "D"}


# ---------------------------------------------------------------- download da malha

class RespostaFalsa:
    def __init__(self, conteudo):
        self.conteudo = conteudo

    def read(self):
        return self.conteudo

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_baixar_malha_decodifica_o_json(monkeypatch):
    monkeypatch.setattr(espacial.urllib.request, "urlopen",
                        lambda url, timeout: RespostaFalsa(json.dumps(TOPO).encode("utf-8")))
    assert espacial.baixar_malha() == TOPO


def test_baixar_malha_repete_com_espera_progressiva_e_depois_funciona(monkeypatch):
    esperas, tentativas = [], []

    def abrir(url, timeout):
        tentativas.append(url)
        if len(tentativas) < 3:
            raise OSError("rede fora")
        return RespostaFalsa(b'{"ok": true}')

    monkeypatch.setattr(espacial.urllib.request, "urlopen", abrir)
    monkeypatch.setattr(espacial.time, "sleep", esperas.append)
    assert espacial.baixar_malha(espera_base=5) == {"ok": True}
    assert len(tentativas) == 3 and esperas == [5, 10]
    assert "intrarregiao=microrregiao" in tentativas[0]


def test_baixar_malha_desiste_apos_as_tentativas(monkeypatch):
    esperas = []

    def abrir(url, timeout):
        raise OSError("sem rede")

    monkeypatch.setattr(espacial.urllib.request, "urlopen", abrir)
    monkeypatch.setattr(espacial.time, "sleep", esperas.append)
    with pytest.raises(RuntimeError, match="após 3 tentativas: sem rede"):
        espacial.baixar_malha(tentativas=3, espera_base=1)
    assert esperas == [1, 2]
    monkeypatch.setattr(espacial.urllib.request, "urlopen",
                        lambda url, timeout: RespostaFalsa(b"isto nao e json"))
    with pytest.raises(RuntimeError, match="Falha ao baixar a malha"):
        espacial.baixar_malha(tentativas=1)


# ---------------------------------------------------------------- Moran global

def anel(n):
    return {str(i): {str((i - 1) % n), str((i + 1) % n)} for i in range(n)}


def test_moran_de_anel_alternado_vale_menos_um_exatamente():
    g = espacial.moran_global({str(i): i % 2 for i in range(6)}, anel(6), permutacoes=99)
    assert g["I"] == pytest.approx(-1.0, abs=1e-12)


def test_moran_de_dois_blocos_em_anel_conferido_a_mao():
    # valores 1,1,1,0,0,0 em anel de 6: z = +-0.5; lags 0, +-0.5 nas pontas; I = 1/3
    g = espacial.moran_global({str(i): 1 if i < 3 else 0 for i in range(6)}, anel(6), permutacoes=99)
    assert g["I"] == pytest.approx(1 / 3, abs=1e-12)


@pytest.mark.parametrize("a,b", [(1.0, 0.0), (3.7, -12.0), (1e-3, 5.0), (-2.0, 1.0)])
def test_moran_nao_muda_com_transformacao_afim_dos_valores(a, b):
    valores = {"1": 1, "2": 2, "3": 3.5, "4": 8}
    base = espacial.moran_global(valores, LINHA, permutacoes=99)["I"]
    transformado = {k: a * v + b for k, v in valores.items()}
    assert espacial.moran_global(transformado, LINHA, permutacoes=99)["I"] == pytest.approx(base, abs=1e-12)


def test_moran_nao_depende_dos_nomes_das_unidades():
    valores = {"1": 4.0, "2": 1.0, "3": 7.0, "4": 2.5}
    renomeado = {"x" + k: v for k, v in valores.items()}
    viz = {"x" + k: {"x" + n for n in v} for k, v in LINHA.items()}
    assert espacial.moran_global(renomeado, viz, permutacoes=99)["I"] == pytest.approx(
        espacial.moran_global(valores, LINHA, permutacoes=99)["I"], abs=1e-15)


def test_moran_com_valores_em_texto_numerico_e_inteiros():
    g = espacial.moran_global({"1": "1", "2": 2, "3": 3.0, "4": 4}, LINHA, permutacoes=9)
    assert g["I"] == pytest.approx(0.4)


def test_semente_reproduz_o_valor_p_e_sementes_diferentes_so_mudam_o_p():
    valores = {"%d%d" % (r, c): (r * 3 + c * 2) % 7 + (5 if r < 3 else 0) for r in range(6) for c in range(6)}
    viz = espacial.vizinhos_da_malha(malha_grade(6), "rainha")
    a = espacial.moran_global(valores, viz, permutacoes=199, semente=1)
    b = espacial.moran_global(valores, viz, permutacoes=199, semente=1)
    c = espacial.moran_global(valores, viz, permutacoes=199, semente=2)
    assert a == b
    assert c["I"] == a["I"] and c["n"] == a["n"]
    assert 1 / 200 <= a["p_permutacao"] <= 1 and 1 / 200 <= c["p_permutacao"] <= 1
    assert math.isfinite(a["I"]) and a["I"] > a["esperado"]


def test_padrao_espacial_forte_e_significante_e_ruido_nao():
    viz = espacial.vizinhos_da_malha(malha_grade(8), "rainha")
    gradiente = {"%d%d" % (r, c): float(r) for r in range(8) for c in range(8)}
    forte = espacial.moran_global(gradiente, viz, permutacoes=499)
    assert forte["I"] > 0.5 and forte["p_permutacao"] <= 0.01
    xadrez = {"%d%d" % (r, c): float((r + c) % 2) for r in range(8) for c in range(8)}
    # Na rainha as diagonais têm a mesma cor (I ~ 0 no miolo); na torre todos os vizinhos são opostos.
    torre = espacial.vizinhos_da_malha(malha_grade(8), "torre")
    negativo = espacial.moran_global(xadrez, torre, permutacoes=499)
    assert negativo["I"] < -0.8 and negativo["p_permutacao"] <= 0.01
    assert espacial.moran_global(xadrez, viz, permutacoes=99)["I"] == pytest.approx(-0.0958, abs=1e-3)
    import random
    rng = random.Random(4)
    ruido = {k: rng.random() for k in gradiente}
    assert espacial.moran_global(ruido, viz, permutacoes=499)["p_permutacao"] > 0.01


def test_p_do_moran_e_o_menor_possivel_quando_nenhuma_permutacao_supera():
    g = espacial.moran_global({str(i): i for i in range(30)}, {str(i): {str(max(i - 1, 0)) if i else "1",
                              str(min(i + 1, 29)) if i < 29 else "28"} - {str(i)} for i in range(30)},
                              permutacoes=99)
    assert g["p_permutacao"] == pytest.approx(1 / 100)


def test_valores_constantes_dao_moran_indefinido_e_nao_significante():
    """Regressão: antes saía I = NaN com p = 1/(permutações + 1), isto é, 'altamente significante'."""
    for constante in (5, 0, 0.1, 1e9):
        g = espacial.moran_global({k: constante for k in "1234"}, LINHA, permutacoes=99)
        assert math.isnan(g["I"]) and math.isnan(g["p_permutacao"])
        assert g["n"] == 4 and g["esperado"] == pytest.approx(-1 / 3)
    tres = espacial.moran_global({k: 0.1 for k in "123"}, {"1": {"2"}, "2": {"1", "3"}, "3": {"2"}}, permutacoes=9)
    assert math.isnan(tres["I"]) and math.isnan(tres["p_permutacao"])  # 0,1 + 0,1 + 0,1 não é 0,3 exato


def test_variancia_zero_so_nas_unidades_usadas():
    # a unidade 5, diferente, está isolada e sai da análise: sobram valores iguais
    viz = dict(LINHA, **{"5": set()})
    g = espacial.moran_global({"1": 2, "2": 2, "3": 2, "4": 2, "5": 9}, viz, permutacoes=9)
    assert g["excluidas"] == ["5"] and math.isnan(g["I"])


def test_filtragem_em_cascata_com_vizinhanca_assimetrica():
    # V só aponta para W, e W só aponta para um vizinho sem valor: W sai e V fica sem vizinhos
    viz = {"1": {"2"}, "2": {"1", "3"}, "3": {"2", "4"}, "4": {"3"}, "V": {"W"}, "W": {"X"}}
    valores = {"1": 1, "2": 2, "3": 3, "4": 4, "V": 5, "W": 6, "X": None}
    g = espacial.moran_global(valores, viz, permutacoes=99)
    assert g["n"] == 4 and g["excluidas"] == ["V", "W", "X"]
    assert g["I"] == pytest.approx(0.4)


def test_unidades_extras_na_vizinhanca_sao_ignoradas():
    viz = dict(LINHA, **{"fantasma": {"1"}})
    viz["1"] = {"2", "fantasma"}
    g = espacial.moran_global({"1": 1, "2": 2, "3": 3, "4": 4}, viz, permutacoes=9)
    assert g["I"] == pytest.approx(0.4) and g["excluidas"] == []


def test_valores_nao_finitos_sao_tratados_como_ausentes():
    g = espacial.moran_global({"1": 1, "2": 2, "3": 3, "4": 4, "5": float("nan")},
                              dict(LINHA, **{"5": {"4"}}), permutacoes=9)
    assert g["excluidas"] == ["5"] and g["n"] == 4


# ---------------------------------------------------------------- LISA

def test_soma_dos_moran_locais_e_n_menos_1_vezes_o_global():
    valores = {"%d%d" % (r, c): float((r * 5 + c * 3) % 11) for r in range(5) for c in range(5)}
    viz = espacial.vizinhos_da_malha(malha_grade(5), "torre")
    global_ = espacial.moran_global(valores, viz, permutacoes=9)
    locais, excluidas = espacial.lisa(valores, viz, permutacoes=9)
    assert excluidas == [] and len(locais) == 25
    assert math.fsum(l["I_local"] for l in locais) == pytest.approx((25 - 1) * global_["I"], abs=1e-9)


def test_lisa_quadrantes_seguem_os_sinais_de_z_e_do_lag():
    valores = {"1": 10.0, "2": 1.0, "3": 9.0, "4": 0.0}
    locais, _ = espacial.lisa(valores, LINHA, permutacoes=99, alfa=1.0)
    por = {l["codigo"]: l for l in locais}
    assert por["1"]["quadrante"] == "alto-baixo" and por["3"]["quadrante"] == "alto-baixo"
    assert por["2"]["quadrante"] == "baixo-alto" and por["4"]["quadrante"] == "baixo-alto"
    # com alfa = 1 todo p < 1 e a classe passa a seguir o quadrante (3 alto-baixo, 4 baixo-alto)
    assert {l["codigo"]: l["classe"] for l in locais if l["p_permutacao"] < 1} == {
        l["codigo"]: {"alto-baixo": 3, "baixo-alto": 4}[l["quadrante"]] for l in locais if l["p_permutacao"] < 1}
    assert all(l["classe_nome"] == espacial.CLASSES[l["classe"]] for l in locais)


def test_lisa_valores_constantes_nao_quebram_e_ficam_indefinidos():
    """Regressão: levantava ZeroDivisionError e derrubaria analisar_csv."""
    locais, excluidas = espacial.lisa({k: 3.0 for k in "1234"}, LINHA, permutacoes=99)
    assert excluidas == [] and len(locais) == 4
    for l in locais:
        assert math.isnan(l["I_local"]) and math.isnan(l["p_permutacao"])
        assert l["classe"] == 0 and l["classe_nome"] == "nao_significante"
        assert l["quadrante"] == "indefinido" and l["valor"] == 3.0


def test_lisa_exclui_unidades_e_mantem_so_as_usadas():
    viz = dict(LINHA, **{"9": set()})
    locais, excluidas = espacial.lisa({"1": 1, "2": 2, "3": 3, "4": 4, "9": 7}, viz, permutacoes=9)
    assert [l["codigo"] for l in locais] == ["1", "2", "3", "4"] and excluidas == ["9"]


def test_lisa_mesma_semente_mesmo_resultado_e_p_dentro_dos_limites():
    valores = {"%d%d" % (r, c): float((r * 7 + c * 5) % 9) for r in range(5) for c in range(5)}
    viz = espacial.vizinhos_da_malha(malha_grade(5), "rainha")
    a = espacial.lisa(valores, viz, permutacoes=99, semente=3)
    assert a == espacial.lisa(valores, viz, permutacoes=99, semente=3)
    assert all(1 / 100 <= l["p_permutacao"] <= 1 for l in a[0])
    b = espacial.lisa(valores, viz, permutacoes=99, semente=4)
    assert [l["I_local"] for l in b[0]] == [l["I_local"] for l in a[0]]  # só o p depende da semente


def test_lisa_com_menos_vizinhos_do_que_o_sorteio_nao_quebra():
    # unidade com um único vizinho: a permutação condicional sorteia 1 valor entre os demais
    locais, _ = espacial.lisa({"1": 1, "2": 5, "3": 2, "4": 9}, LINHA, permutacoes=49)
    assert len(locais) == 4 and all(math.isfinite(l["I_local"]) for l in locais)


def test_docstrings_de_moran_e_lisa_existem():
    """Regressão: a validação vinha antes da string e a docstring se perdia."""
    assert "Moran" in espacial.moran_global.__doc__ and "LISA" in espacial.lisa.__doc__


# ---------------------------------------------------------------- CSV e linha de comando

def escrever_csv(caminho, linhas):
    cab = "nivel;codigo;periodo;sexo;taxa"
    caminho.write_text("\n".join([cab] + linhas) + "\n", encoding="utf-8")


def test_analisar_csv_com_grupo_constante_nao_derruba_os_demais(monkeypatch, tmp_path):
    monkeypatch.setattr(espacial, "baixar_malha", lambda *a, **k: TOPO)
    entrada, saida = tmp_path / "e.csv", tmp_path / "s.csv"
    linhas = ["microrregiao;%s;2010-2014;0;%s" % (c, v) for c, v in zip("ABCD", ("1", "2", "3", "5"))]
    linhas += ["microrregiao;%s;2015-2019;0;7" % c for c in "ABCD"]   # grupo constante
    escrever_csv(entrada, linhas)
    globais = espacial.analisar_csv(str(entrada), "taxa", str(saida), pasta_cache=tmp_path, permutacoes=9)
    assert [g["periodo"] for g in globais] == ["2010-2014", "2015-2019"]
    assert math.isfinite(globais[0]["I"]) and math.isnan(globais[1]["I"])
    texto = saida.read_text(encoding="utf-8")
    assert "indefinido" in texto and "nan" in texto.lower()


def test_analisar_csv_rejeita_nivel_errado_e_csv_vazio(monkeypatch, tmp_path):
    monkeypatch.setattr(espacial, "baixar_malha", lambda *a, **k: TOPO)
    entrada = tmp_path / "e.csv"
    entrada.write_text("nivel;codigo;periodo;sexo;taxa\nuf;12;p;0;1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="microrregiao"):
        espacial.analisar_csv(str(entrada), "taxa", str(tmp_path / "s.csv"), pasta_cache=tmp_path)
    entrada.write_text("nivel;codigo;periodo;sexo;taxa\n", encoding="utf-8")
    with pytest.raises(ValueError, match="coluna"):
        espacial.analisar_csv(str(entrada), "taxa", str(tmp_path / "s.csv"), pasta_cache=tmp_path)


def test_main_imprime_o_resumo_e_grava_o_lisa(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(espacial, "baixar_malha", lambda *a, **k: TOPO)
    entrada, saida = tmp_path / "e.csv", tmp_path / "s.csv"
    escrever_csv(entrada, ["microrregiao;%s;2015-2019;1;%s" % (c, v) for c, v in zip("ABCD", ("1", "2", "3", "5"))])
    espacial.main(["--entrada", str(entrada), "--campo", "taxa", "--saida", str(saida),
                   "--cache", str(tmp_path), "--contiguidade", "torre", "--permutacoes", "9"])
    impresso = capsys.readouterr().out
    assert "periodo 2015-2019 sexo 1 causa -: I de Moran = " in impresso and "n = 4" in impresso
    assert "Arquivo gravado: " + str(saida) in impresso
    assert len(saida.read_text(encoding="utf-8").splitlines()) == 1 + 4
    with pytest.raises(SystemExit):
        espacial.main(["--entrada", str(entrada), "--saida", str(saida)])  # falta --campo


def test_todas_as_ordens_de_quatro_valores_em_linha_dao_o_mesmo_conjunto_de_I():
    """Estabilidade: o I de Moran de uma linha depende só do arranjo dos valores, não da ordem de cálculo."""
    base = [3.0, 1.0, 4.0, 1.5]
    vistos = set()
    for perm in itertools.permutations(base):
        valores = dict(zip("1234", perm))
        vistos.add(round(espacial.moran_global(valores, LINHA, permutacoes=1)["I"], 12))
    # reflexão da linha (1234 -> 4321) não muda I: os arranjos vêm em pares
    assert len(vistos) <= 12


@pytest.mark.parametrize("valor", [0, -3, 2.5, True, "9", None])
def test_lisa_rejeita_numero_de_permutacoes_invalido(valor):
    with pytest.raises(ValueError, match="inteiro positivo"):
        espacial.lisa({"1": 1, "2": 2, "3": 3}, {"1": {"2"}, "2": {"1", "3"}, "3": {"2"}},
                      permutacoes=valor)


@pytest.mark.filterwarnings("ignore:.*found in sys.modules:RuntimeWarning")
def test_modulo_executavel_mostra_a_ajuda(monkeypatch, capsys):
    import runpy
    import sys

    monkeypatch.setattr(sys, "argv", ["espacial", "--help"])
    with pytest.raises(SystemExit) as saida:
        runpy.run_module("mosaico_sus.espacial", run_name="__main__")
    assert saida.value.code == 0
    assert "Moran global e LISA" in capsys.readouterr().out
