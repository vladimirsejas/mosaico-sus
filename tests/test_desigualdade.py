"""Índices de desigualdade, persistência, convergência e contribuição das causas."""

import json
import math
import random

import pytest

from mosaico_sus import desigualdade as d


def _linhas(n=200, semente=3, ruido=True):
    rng = random.Random(semente)
    linhas = []
    for k in range(n):
        t1 = rng.gauss(72, 3)
        t2 = 20 + 0.75 * t1 + rng.gauss(0, 0.5)
        se = rng.uniform(0.3, 2.0) if ruido else 0.0
        for periodo, v in (("2000-2004", t1 + rng.gauss(0, se)), ("2022-2024", t2 + rng.gauss(0, se))):
            linhas.append({"codigo": "%04d" % k, "periodo": periodo, "sexo": "0", "e0": v,
                           "e0_ic_inf": v - 1.96 * se, "e0_ic_sup": v + 1.96 * se,
                           "pessoas_ano": 1000.0 + k})
    return linhas


def test_indices_conferidos_a_mao():
    linhas = [{"periodo": "p", "sexo": "0", "e0": v, "pessoas_ano": 1} for v in (70, 72, 74, 76, 78)]
    r = d.indices_desigualdade(linhas, "e0")[0]
    assert r["n"] == 5 and r["media"] == pytest.approx(74)
    assert r["dp"] == pytest.approx(math.sqrt(8))
    theil = sum(0.2 * (v / 74) * math.log(v / 74) for v in (70, 72, 74, 76, 78))
    assert r["theil"] == pytest.approx(theil)
    assert r["media_quintil_inferior"] == pytest.approx(70)
    assert r["media_quintil_superior"] == pytest.approx(78)
    assert r["diferenca_quintis"] == pytest.approx(8)
    assert "dp_corrigido" not in r          # sem intervalos, sem correção


def test_quintis_ponderados_pela_populacao():
    linhas = [{"periodo": "p", "sexo": "0", "e0": v, "pessoas_ano": p}
              for v, p in ((60, 10), (70, 10), (80, 30), (81, 25), (82, 25))]
    r = d.indices_desigualdade(linhas, "e0")[0]
    assert r["media_quintil_inferior"] == pytest.approx((60 * 10 + 70 * 10) / 20)
    assert r["media_quintil_superior"] == pytest.approx(82)


def test_dp_corrigido_e_intervalo_com_ruido():
    r = d.indices_desigualdade(_linhas(), "e0", simulacoes=300)
    inicial = [x for x in r if x["periodo"] == "2000-2004"][0]
    assert inicial["dp_corrigido"] < inicial["dp"]
    assert 0 < inicial["parcela_ruido_variancia"] < 1
    assert inicial["dp_ic_inf"] < inicial["dp_corrigido"] < inicial["dp_ic_sup"]
    assert d.indices_desigualdade(_linhas(), "e0", simulacoes=300) == r     # semente fixa


def test_postos_com_empates():
    assert d._postos([3, 1, 3, 2]) == [3.5, 1.0, 3.5, 2.0]


def test_persistencia_e_convergencia():
    r = d.persistencia(_linhas(ruido=False), "e0", "2000-2004", "2022-2024")
    assert r["n"] == 200
    assert r["spearman_ic_inf"] < r["spearman"] < r["spearman_ic_sup"]
    assert r["beta_ic_inf"] < -0.25 < r["beta_ic_sup"]      # beta verdadeiro = -0,25
    assert sum(sum(linha) for linha in r["matriz_quintis"]) == 200
    assert r["dp_final"] < r["dp_inicial"]                  # convergência sigma


def test_correcao_da_regressao_a_media():
    r = d.persistencia(_linhas(n=500), "e0", "2000-2004", "2022-2024")
    assert r["beta"] < -0.30                                # ingênuo: convergência exagerada
    assert r["beta_corrigido"] == pytest.approx(-0.25, abs=0.04)
    assert 0 < r["confiabilidade_inicial"] < 1


def test_persistencia_exige_territorios():
    with pytest.raises(ValueError):
        d.persistencia(_linhas(n=5), "e0", "2000-2004", "2022-2024")


def test_contribuicao_das_causas_soma_um():
    rng = random.Random(1)
    linhas = []
    for k in range(50):
        h, c, r = rng.gauss(-0.5, 1.0), rng.gauss(0, 0.3), rng.gauss(0, 0.01)
        linhas.append({"periodo": "p", "sexo": "0", "pessoas_ano": 1, "contrib_homicidios": h,
                       "contrib_circulatorias": c, "residuo": r, "diferenca_e0": h + c + r})
    res = d.contribuicao_para_desigualdade(linhas, grupos=("homicidios", "circulatorias"))[0]
    soma = res["parcela_homicidios"] + res["parcela_circulatorias"] + res["parcela_residuo"]
    assert soma == pytest.approx(1.0)
    assert res["parcela_homicidios"] > 0.8


def test_linha_de_comando(tmp_path):
    entrada = tmp_path / "e0.csv"
    linhas = _linhas(n=60)
    campos = list(linhas[0])
    entrada.write_text(";".join(campos) + "\n" + "\n".join(
        ";".join(str(l[c]) for c in campos) for l in linhas) + "\n", encoding="utf-8")
    d.main(["indices", "--entrada", str(entrada), "--saida", str(tmp_path / "i.csv")])
    assert "dp_corrigido" in (tmp_path / "i.csv").read_text(encoding="utf-8")
    d.main(["persistencia", "--entrada", str(entrada), "--inicial", "2000-2004",
            "--final", "2022-2024", "--saida", str(tmp_path / "p.json")])
    assert json.loads((tmp_path / "p.json").read_text(encoding="utf-8"))["n"] == 60
