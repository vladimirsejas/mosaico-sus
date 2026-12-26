"""Diferenças entre períodos e entre territórios, com intervalo."""

import csv
import math

import pytest

from mosaico_sus.comparar import (comparar_com_referencia, comparar_periodos,
                                  diferenca_com_intervalo, main)


def linha(codigo, periodo, e0, inf="", sup="", sexo="1", **extra):
    base = {"nivel": "municipio", "codigo": codigo, "periodo": periodo, "sexo": sexo,
            "e0": e0, "e0_ic_inf": inf, "e0_ic_sup": sup}
    base.update(extra)
    return base


def test_intervalo_simetrico_e_a_raiz_da_soma_dos_quadrados():
    d, inf, sup = diferenca_com_intervalo((70, 67, 73), (75, 71, 79))
    assert d == 5 and math.isclose(inf, 0) and math.isclose(sup, 10)


def test_intervalo_assimetrico_usa_o_lado_certo():
    # d = 2; inferior usa (para - inf_para, sup_de - de) = (1, 4); superior, (5, 2)
    d, inf, sup = diferenca_com_intervalo((10, 8, 14), (12, 11, 17))
    assert math.isclose(inf, 2 - math.hypot(1, 4)) and math.isclose(sup, 2 + math.hypot(5, 2))


def test_periodos_por_territorio_e_sexo():
    linhas = [linha("1", "A", "70", "69", "71", nome="Um"), linha("1", "B", "75", "74", "76", nome="Um"),
              linha("1", "A", "80", "70", "90", sexo="2"), linha("1", "B", "81", "71", "91", sexo="2"),
              linha("2", "A", "60", instavel="True")]
    um, outro_sexo, so_antes = comparar_periodos(linhas, "A", "B")
    assert (um["diferenca"], um["distinguivel"], um["nome"]) == (5, True, "Um")
    assert outro_sexo["diferenca"] == 1 and outro_sexo["distinguivel"] is False
    assert so_antes["diferenca"] is None and so_antes["observacao"] == "instável em A; sem linha em B"


def test_contra_um_territorio_de_referencia():
    linhas = [linha("1", "A", "70", "69", "71"), linha("2", "A", "67", "66", "68"),
              linha("1", "B", "72"), linha("2", "B", "")]
    primeiro, segundo = comparar_com_referencia(linhas, "1")
    assert primeiro["diferenca"] == -3 and primeiro["distinguivel"] is True
    assert (primeiro["de"], primeiro["para"]) == ("1 A", "2 A")
    assert segundo["diferenca"] is None and "sem valor em 2" in segundo["observacao"]


@pytest.mark.parametrize("chamada", [
    lambda l: comparar_periodos(l, "A", "A"),
    lambda l: comparar_periodos(l, "A", "Z"),
    lambda l: comparar_periodos(l, "A", "B", campo="nada"),
    lambda l: comparar_com_referencia(l, "9"),
    lambda l: comparar_periodos(l + l, "A", "B"),
    lambda l: comparar_periodos([], "A", "B"),
])
def test_entradas_erradas_dao_erro_claro(chamada):
    with pytest.raises(ValueError):
        chamada([linha("1", "A", "70"), linha("1", "B", "71")])


def test_linha_de_comando(tmp_path):
    entrada, saida = tmp_path / "a.csv", tmp_path / "b.csv"
    entrada.write_text("codigo;periodo;sexo;e0;e0_ic_inf;e0_ic_sup\n1;A;0;70;69;71\n1;B;0;73;72;74\n",
                       encoding="utf-8")
    main(["--entrada", str(entrada), "--inicial", "A", "--final", "B", "--saida", str(saida)])
    with open(saida, encoding="utf-8", newline="") as arquivo:
        (resultado,) = csv.DictReader(arquivo, delimiter=";")
    assert resultado["diferenca"] == "3.0" and resultado["distinguivel"] == "True"
    for extra in ([], ["--inicial", "A"], ["--inicial", "A", "--final", "B", "--referencia", "1"],
                  ["--referencia", "9"]):
        with pytest.raises(SystemExit):
            main(["--entrada", str(entrada), "--saida", str(saida)] + extra)
