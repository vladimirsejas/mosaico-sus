"""Indicadores de desigualdade territorial: valores conferidos à mão e casos de borda."""
import json
import math

import pytest

from mosaico_sus import desigualdade as dsg


def linhas_de(valores, pesos=None, periodo="P", sexo="0", **extra):
    pesos = pesos or [1.0] * len(valores)
    return [dict({"periodo": periodo, "sexo": sexo, "codigo": str(i), "e0": v, "pessoas_ano": p}, **extra)
            for i, (v, p) in enumerate(zip(valores, pesos))]


def test_indices_conferidos_a_mao_com_pesos_iguais():
    r, = dsg.indices_desigualdade(linhas_de([60, 70, 80, 70, 70]), "e0")
    assert r["n"] == 5 and r["media"] == pytest.approx(70)
    assert r["dp"] == pytest.approx(math.sqrt(40)) and r["cv"] == pytest.approx(math.sqrt(40) / 70)
    esperado = sum((v / 70) * math.log(v / 70) for v in (60, 70, 80, 70, 70)) / 5
    assert r["theil"] == pytest.approx(esperado)
    assert r["media_quintil_inferior"] == 60 and r["media_quintil_superior"] == 80
    assert r["diferenca_quintis"] == 20 and r["razao_quintis"] == pytest.approx(80 / 60)
    assert r["amplitude_p90_p10"] == r["p90"] - r["p10"] == 20
    assert "dp_corrigido" not in r


def test_igualdade_perfeita_zera_dispersao_e_theil():
    r, = dsg.indices_desigualdade(linhas_de([75.0] * 6), "e0")
    assert r["dp"] == 0 and r["cv"] == 0 and r["theil"] == pytest.approx(0, abs=1e-15)
    assert r["diferenca_quintis"] == 0 and r["razao_quintis"] == 1


def test_peso_grande_puxa_a_media_e_peso_nulo_exclui_o_territorio():
    r, = dsg.indices_desigualdade(linhas_de([60, 70, 80, 90, 100, 10], [1, 1, 1, 1, 6, 0]), "e0")
    assert r["n"] == 5 and r["media"] == pytest.approx((60 + 70 + 80 + 90 + 600) / 10)
    sem, = dsg.indices_desigualdade(linhas_de([60, 70, 80, 90, 100]), "e0", peso=None)
    assert sem["media"] == pytest.approx(80)


def test_grupo_com_menos_de_cinco_territorios_e_valores_ausentes_sao_omitidos():
    assert dsg.indices_desigualdade(linhas_de([1, 2, 3, 4]), "e0") == []
    valores = linhas_de([60, 70, 80, 90, 100, 110])
    valores[0]["e0"] = ""
    valores[1]["e0"] = None
    valores[2]["e0"] = "nan"
    assert dsg.indices_desigualdade(valores, "e0") == []
    separados = linhas_de([60, 70, 80, 90, 100], sexo="1") + linhas_de([5, 6, 7], sexo="2")
    assert [l["sexo"] for l in dsg.indices_desigualdade(separados, "e0")] == ["1"]


def test_valores_nao_positivos_deixam_theil_e_razao_indefinidos():
    r, = dsg.indices_desigualdade(linhas_de([0, 0, 0, 5, 10]), "e0")
    assert r["theil"] is None and r["razao_quintis"] is None
    r, = dsg.indices_desigualdade(linhas_de([-1, 1, -1, 1, 0]), "e0")
    assert r["cv"] is None and r["theil"] is None


def ic(valores, erro):
    return linhas_de(valores, **{}) and [dict(l, e0_ic_inf=l["e0"] - 1.96 * erro, e0_ic_sup=l["e0"] + 1.96 * erro)
                                         for l in linhas_de(valores)]


def test_correcao_por_ruido_desconta_a_variancia_do_erro_e_gera_intervalos():
    linhas = ic([60, 70, 80, 70, 70], 1.0)
    r, = dsg.indices_desigualdade(linhas, "e0", simulacoes=300)
    assert r["dp_corrigido"] == pytest.approx(math.sqrt(40 - 1), rel=1e-3)
    assert r["parcela_ruido_variancia"] == pytest.approx(1 / 40, rel=1e-3)
    assert r["dp_ic_inf"] < r["dp_corrigido"] + 1 and r["dp_ic_inf"] <= r["dp_ic_sup"]
    assert r["media_ic_inf"] < r["media"] < r["media_ic_sup"]
    assert dsg.indices_desigualdade(linhas, "e0", simulacoes=300) == [r]


def test_dp_corrigido_nunca_e_negativo_nem_sobrescrito_pela_simulacao():
    """Regressão: a simulação sobrescrevia dp_corrigido por 2*dp - média simulada, que pode ser < 0."""
    r, = dsg.indices_desigualdade(ic([70, 70.1, 70, 69.9, 70], 5.0), "e0", simulacoes=30)
    assert r["dp_corrigido"] == 0.0


def test_poucas_simulacoes_nao_produzem_intervalos_e_theil_negativo_simulado_e_descartado():
    r, = dsg.indices_desigualdade(ic([60, 70, 80, 70, 70], 1.0), "e0", simulacoes=10)
    assert "dp_corrigido" in r and "dp_ic_inf" not in r
    # erro enorme: parte dos sorteios fica não positiva e o Theil deixa de existir naquele sorteio
    r, = dsg.indices_desigualdade(ic([1, 2, 3, 2, 2], 3.0), "e0", simulacoes=60)
    assert "dp_ic_inf" in r


def test_erros_ausentes_em_algum_territorio_desativam_a_correcao():
    linhas = ic([60, 70, 80, 70, 70], 1.0)
    del linhas[0]["e0_ic_sup"]
    r, = dsg.indices_desigualdade(linhas, "e0")
    assert "dp_corrigido" not in r and "dp_ic_inf" not in r


def test_postos_com_empates_e_correlacao():
    assert dsg._postos([3, 1, 2, 2]) == [4.0, 1.0, 2.5, 2.5]
    assert dsg._correlacao([1, 2, 3], [2, 4, 6]) == pytest.approx(1)
    assert dsg._correlacao([1, 2, 3], [3, 2, 1]) == pytest.approx(-1)
    assert dsg._quintil([10, 20, 30, 40, 50]) == [0, 1, 2, 3, 4]


def test_quantil_ponderado_usa_o_menor_valor_cujo_peso_acumulado_alcanca_p():
    assert dsg._quantil_ponderado([1, 2, 3], [1, 1, 8], 0.5) == 3
    assert dsg._quantil_ponderado([1, 2, 3], [5, 1, 1], 0.5) == 1
    assert dsg._quantil_ponderado([1, 2, 3], [1, 1, 1], 1.0) == 3


def base_persistencia(n=20):
    ini = [60 + i for i in range(n)]
    return ini, [v + 0.5 * (80 - v) for v in ini]  # a metade da distância até 80: beta = -0.5 exato


def test_persistencia_beta_exato_e_filtros_de_periodo_e_sexo():
    ini, fim = base_persistencia()
    linhas = (linhas_de(ini, periodo="A", sexo="1") + linhas_de(fim, periodo="B", sexo="1")
              + linhas_de([0] * 20, periodo="A", sexo="2") + linhas_de([0] * 20, periodo="C", sexo="1"))
    r = dsg.persistencia(linhas, "e0", "A", "B", sexo="1")
    assert r["n"] == 20 and r["beta"] == pytest.approx(-0.5, abs=1e-12)
    assert r["beta_ic_inf"] <= -0.5 <= r["beta_ic_sup"]
    assert r["spearman"] == pytest.approx(1) and r["proporcao_mesmo_quintil"] == 1
    assert r["dp_final"] == pytest.approx(r["dp_inicial"] / 2)
    assert sum(map(sum, r["matriz_quintis"])) == 20
    assert "beta_corrigido" not in r


def test_persistencia_corrige_beta_pela_confiabilidade_quando_ha_erro():
    ini, fim = base_persistencia()
    a = [dict(l, e0_ic_inf=l["e0"] - 1.96, e0_ic_sup=l["e0"] + 1.96) for l in linhas_de(ini, periodo="A")]
    r = dsg.persistencia(a + linhas_de(fim, periodo="B"), "e0", "A", "B")
    var_x = sum((v - 69.5) ** 2 for v in ini) / 19
    assert r["confiabilidade_inicial"] == pytest.approx((var_x - 1) / var_x, rel=1e-3)
    assert r["beta_corrigido"] == pytest.approx(0.5 / r["confiabilidade_inicial"] - 1)


def test_persistencia_exige_dez_territorios_comuns():
    ini, fim = base_persistencia(9)
    with pytest.raises(ValueError, match="menos de 10"):
        dsg.persistencia(linhas_de(ini, periodo="A") + linhas_de(fim, periodo="B"), "e0", "A", "B")


def linhas_decomposicao(n=8):
    linhas = []
    for i in range(n):
        c1, c2 = 0.1 * i, 0.3 - 0.05 * i
        linhas.append({"periodo": "P", "sexo": "0", "pessoas_ano": 100 + i, "diferenca_e0": c1 + c2 + 0.01 * i,
                       "contrib_cardiovasculares": c1, "contrib_externas": c2, "residuo": 0.01 * i})
    return linhas


def test_parcelas_da_variancia_somam_um_e_cada_uma_confere_com_a_covariancia():
    linhas = linhas_decomposicao()
    r, = dsg.contribuicao_para_desigualdade(linhas, grupos=("cardiovasculares", "externas"))
    soma = r["parcela_cardiovasculares"] + r["parcela_externas"] + r["parcela_residuo"]
    assert soma == pytest.approx(1, abs=1e-12) and r["n"] == 8 and r["variancia"] > 0
    assert r["parcela_externas"] < 0  # compensa: contribui com sinal oposto ao da diferença total
    sem_peso, = dsg.contribuicao_para_desigualdade(linhas, grupos=("cardiovasculares", "externas"), peso=None)
    assert (sem_peso["parcela_cardiovasculares"] + sem_peso["parcela_externas"] + sem_peso["parcela_residuo"]
            == pytest.approx(1, abs=1e-12))


def test_contribuicao_ignora_grupos_pequenos_peso_total_zero_e_variancia_zero():
    assert dsg.contribuicao_para_desigualdade(linhas_decomposicao(4)) == []
    zero = [dict(l, pessoas_ano=0) for l in linhas_decomposicao()]
    assert dsg.contribuicao_para_desigualdade(zero) == []
    iguais = [dict(l, diferenca_e0=1.0) for l in linhas_decomposicao()]
    r, = dsg.contribuicao_para_desigualdade(iguais, grupos=("cardiovasculares",))
    assert r["variancia"] == 0 and r["parcela_cardiovasculares"] is None and r["parcela_residuo"] is None


def escrever(caminho, linhas):
    campos = list(dict.fromkeys(k for l in linhas for k in l))
    caminho.write_text(";".join(campos) + "\n" + "\n".join(";".join(str(l.get(c, "")) for c in campos)
                                                          for l in linhas) + "\n", encoding="utf-8")


def test_linha_de_comando_dos_tres_subcomandos(tmp_path, capsys):
    ini, fim = base_persistencia()
    ent = tmp_path / "e.csv"
    escrever(ent, linhas_de(ini, periodo="A") + linhas_de(fim, periodo="B"))
    dsg.main(["indices", "--entrada", str(ent), "--saida", str(tmp_path / "i.csv"), "--sem-peso"])
    assert len((tmp_path / "i.csv").read_text(encoding="utf-8").splitlines()) == 3
    dsg.main(["persistencia", "--entrada", str(ent), "--inicial", "A", "--final", "B",
              "--saida", str(tmp_path / "p.json")])
    assert json.loads((tmp_path / "p.json").read_text(encoding="utf-8"))["beta"] == pytest.approx(-0.5)
    dec = tmp_path / "d.csv"
    escrever(dec, linhas_decomposicao())
    dsg.main(["contribuicao", "--entrada", str(dec), "--saida", str(tmp_path / "c.csv")])
    assert "parcela_residuo" in (tmp_path / "c.csv").read_text(encoding="utf-8")
    assert capsys.readouterr().out.count("Arquivo gravado") == 3
