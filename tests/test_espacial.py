"""Moran global e LISA por microrregião (vizinhança pela malha do IBGE)."""

import pytest

from mosaico_sus import espacial

# Três quadrados em fila (A|B|C), D em cima de C (encosta em B só no vértice (2,1))
# e E, uma ilha. Arcos com coordenadas absolutas, sem transform.
TOPO = {
    "type": "Topology",
    "arcs": [
        [[1, 0], [1, 1]],                       # 0: A|B
        [[2, 0], [2, 1]],                       # 1: B|C
        [[2, 1], [3, 1]],                       # 2: C|D
        [[1, 1], [0, 1], [0, 0], [1, 0]],       # 3: resto de A
        [[1, 0], [2, 0]],                       # 4: base de B
        [[2, 1], [1, 1]],                       # 5: topo de B
        [[2, 0], [3, 0], [3, 1]],               # 6: resto de C
        [[3, 1], [3, 2], [2, 2], [2, 1]],       # 7: resto de D
        [[10, 10], [11, 10], [11, 11], [10, 10]],  # 8: ilha E
    ],
    "objects": {"micro": {"type": "GeometryCollection", "geometries": [
        {"type": "Polygon", "arcs": [[3, 0]], "properties": {"codarea": "A"}},
        {"type": "Polygon", "arcs": [[~0, 4, 1, 5]], "properties": {"codarea": "B"}},
        {"type": "MultiPolygon", "arcs": [[[~1, 6, ~2]]], "properties": {"codarea": "C"}},
        {"type": "Polygon", "arcs": [[2, 7]], "properties": {"codarea": "D"}},
        {"type": "Polygon", "arcs": [[8]], "properties": {"codarea": "E"}},
    ]}},
}

LINHA = {"1": {"2"}, "2": {"1", "3"}, "3": {"2", "4"}, "4": {"3"}}


def test_vizinhanca_torre_e_rainha():
    torre = espacial.vizinhos_da_malha(TOPO, "torre")
    assert torre == {"A": {"B"}, "B": {"A", "C"}, "C": {"B", "D"}, "D": {"C"}, "E": set()}
    rainha = espacial.vizinhos_da_malha(TOPO, "rainha")
    assert rainha["B"] == {"A", "C", "D"} and rainha["D"] == {"B", "C"}
    assert rainha["E"] == set()
    with pytest.raises(ValueError):
        espacial.vizinhos_da_malha(TOPO, "bispo")


def test_arcos_quantizados_decodificam_deltas():
    topo = {"type": "Topology", "transform": {"scale": [1, 1], "translate": [0, 0]},
            "arcs": [[[0, 0], [1, 0], [0, 1]], [[1, 1], [-1, 0], [0, -1]]],
            "objects": {"m": {"geometries": [
                {"type": "Polygon", "arcs": [[0]], "properties": {"codarea": "X"}},
                {"type": "Polygon", "arcs": [[1]], "properties": {"codarea": "Y"}}]}}}
    # Arco 0 vai de (0,0) a (1,1); arco 1 vai de (1,1) a (0,0): pontas em comum.
    assert espacial.vizinhos_da_malha(topo, "rainha") == {"X": {"Y"}, "Y": {"X"}}


def test_moran_global_conferido_a_mao():
    # Linha 1-2-3-4 com valores 1, 2, 3, 4: I = (n/S0) * 2,0 / 5 = 0,4.
    g = espacial.moran_global({"1": 1, "2": 2, "3": 3, "4": 4}, LINHA, permutacoes=99)
    assert g["I"] == pytest.approx(0.4)
    assert g["esperado"] == pytest.approx(-1 / 3)
    assert g["n"] == 4 and g["excluidas"] == []


def test_moran_padrao_alternado_e_negativo():
    g = espacial.moran_global({"1": 1, "2": 0, "3": 1, "4": 0}, LINHA, permutacoes=99)
    assert g["I"] < 0


def test_unidades_sem_valor_ou_sem_vizinho_ficam_de_fora():
    viz = dict(LINHA, **{"5": set()})
    g = espacial.moran_global({"1": 1, "2": 2, "3": 3, "4": 4, "5": 9}, viz, permutacoes=99)
    assert g["excluidas"] == ["5"] and g["n"] == 4
    g = espacial.moran_global({"1": 1, "2": None, "3": 3, "4": 4, "5": 2},
                              dict(LINHA, **{"5": {"4"}}), permutacoes=99)
    # Sem o 2, o 1 fica isolado e sai também.
    assert g["excluidas"] == ["1", "2"]


def test_lisa_quadrantes_classes_e_semente():
    # Grade 6x6 com canto alto e canto baixo bem marcados.
    viz, valores = {}, {}
    for r in range(6):
        for c in range(6):
            k = "%d%d" % (r, c)
            viz[k] = {"%d%d" % (r + a, c + b) for a in (-1, 0, 1) for b in (-1, 0, 1)
                      if (a or b) and 0 <= r + a < 6 and 0 <= c + b < 6}
            valores[k] = 10.0 if r < 2 and c < 2 else (0.0 if r > 3 and c > 3 else 5.0)
    resultado, excluidas = espacial.lisa(valores, viz, permutacoes=499)
    por = {r["codigo"]: r for r in resultado}
    assert excluidas == []
    assert por["00"]["quadrante"] == "alto-alto" and por["00"]["classe"] == 1
    assert por["55"]["quadrante"] == "baixo-baixo" and por["55"]["classe"] == 2
    assert all(r["classe"] == 0 for r in resultado if r["p_permutacao"] >= 0.05)
    assert espacial.lisa(valores, viz, permutacoes=499)[0] == resultado


def test_analisar_csv(monkeypatch, tmp_path):
    from mosaico_sus import expectativa
    monkeypatch.setattr(espacial, "baixar_malha", lambda *a, **k: TOPO)
    entrada = tmp_path / "taxas.csv"
    linhas = ["nivel;codigo;periodo;sexo;causa;taxa_padronizada"]
    for periodo in ("2010-2014", "2015-2019"):
        for codigo, valor in (("A", "10"), ("B", "20"), ("C", "30"), ("D", "40"), ("E", "")):
            linhas.append("microrregiao;%s;%s;0;homicidios;%s" % (codigo, periodo, valor))
    entrada.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    saida = tmp_path / "lisa.csv"
    globais = espacial.analisar_csv(str(entrada), "taxa_padronizada", str(saida),
                                    pasta_cache=tmp_path, permutacoes=99)
    assert [g["periodo"] for g in globais] == ["2010-2014", "2015-2019"]
    assert all(g["n"] == 4 and g["excluidas"] == 1 for g in globais)
    texto = saida.read_text(encoding="utf-8").splitlines()
    assert texto[0].startswith("periodo;sexo;causa;campo;codigo")
    assert len(texto) == 1 + 2 * 4
    with pytest.raises(ValueError, match="coluna"):
        espacial.analisar_csv(str(entrada), "nao_existe", str(saida), pasta_cache=tmp_path)


@pytest.mark.rede("servicodados.ibge.gov.br")
def test_malha_real_das_microrregioes():
    viz = espacial.vizinhos_microrregioes()
    assert 550 <= len(viz) <= 560                    # 558 microrregiões
    assert viz["26019"] == set()                     # Fernando de Noronha, ilha
    assert all(a in viz[b] for a in viz for b in viz[a])   # vizinhança simétrica
    media = sum(len(v) for v in viz.values()) / len(viz)
    assert 4 <= media <= 7


@pytest.mark.parametrize("valor", [0, -1, 1.5, True, None])
def test_moran_rejeita_numero_de_permutacoes_invalido(valor):
    with pytest.raises(ValueError, match="inteiro positivo"):
        espacial.moran_global({"1": 1, "2": 2, "3": 3}, {"1": {"2"}, "2": {"1", "3"}, "3": {"2"}},
                              permutacoes=valor)


@pytest.mark.parametrize("alfa", [0, -0.1, 1.1, float("nan"), None])
def test_lisa_rejeita_alfa_invalido(alfa):
    with pytest.raises(ValueError, match="alfa"):
        espacial.lisa({"1": 1, "2": 2, "3": 3}, {"1": {"2"}, "2": {"1", "3"}, "3": {"2"}},
                      permutacoes=9, alfa=alfa)


def test_moran_e_lisa_exigem_tres_unidades_conectadas():
    valores = {"1": 1, "2": 2, "3": None}
    viz = {"1": {"2"}, "2": {"1"}, "3": set()}
    with pytest.raises(ValueError, match="menos de 3"):
        espacial.moran_global(valores, viz, permutacoes=9)
    with pytest.raises(ValueError, match="menos de 3"):
        espacial.lisa(valores, viz, permutacoes=9)


def test_topojson_sem_objetos_e_contiguidade_invalida():
    with pytest.raises(ValueError, match="sem objects"):
        espacial.vizinhos_da_malha({"arcs": []})
    with pytest.raises(ValueError, match="contiguidade"):
        espacial.vizinhos_da_malha(TOPO, "diagonal")
