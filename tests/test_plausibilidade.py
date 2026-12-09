import csv

from mosaico_sus.desigualdade import main as desigualdade
from mosaico_sus.plausibilidade import excluir_territorios, main, territorios_implausiveis


def _l(codigo, periodo, sexo, e0):
    return {"codigo": codigo, "periodo": periodo, "sexo": sexo, "e0": e0}


def _base():
    return [
        _l("A", "p1", "1", "70"), _l("A", "p1", "2", "77"),
        _l("A", "p2", "1", "71"), _l("A", "p2", "2", "78"),
        _l("B", "p1", "1", "72"), _l("B", "p1", "2", "95.2"),
        _l("B", "p2", "1", "72"), _l("B", "p2", "2", "79"),
        _l("C", "p1", "1", ""), _l("C", "p1", "2", ""),
        _l("D", "p1", "1", "70"), _l("D", "p1", "2", "68"),
    ]


def test_marca_e0_acima_do_limite_so_em_uma_combinacao():
    marcados = {m["codigo"]: m for m in territorios_implausiveis(_base())}
    assert marcados["B"]["n_periodos_sexos"] >= 1
    assert "e0_acima_do_limite" in marcados["B"]["motivos"]
    assert marcados["B"]["e0_maximo"] == 95.2


def test_marca_diferenca_negativa_e_nao_marca_territorio_normal_nem_suprimido():
    marcados = {m["codigo"]: m for m in territorios_implausiveis(_base())}
    assert "diferenca_entre_sexos" in marcados["D"]["motivos"]
    assert "A" not in marcados
    assert "C" not in marcados


def test_limites_podem_ser_apertados():
    apertado = {m["codigo"] for m in territorios_implausiveis(_base(), limite_mulheres=77.5)}
    assert {"A", "B"} <= apertado


def test_diferenca_grande_marca_ambos_os_sexos():
    linhas = [_l("E", "p1", "1", "60"), _l("E", "p1", "2", "80")]
    m = territorios_implausiveis(linhas)
    assert m[0]["codigo"] == "E" and m[0]["n_periodos_sexos"] == 2


def test_excluir_territorios():
    marcados = territorios_implausiveis(_base())
    restantes = {l["codigo"] for l in excluir_territorios(_base(), marcados)}
    assert restantes == {"A", "C"}


def test_cli_e_exclusao_na_desigualdade(tmp_path):
    entrada = tmp_path / "e.csv"
    with open(entrada, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["codigo", "periodo", "sexo", "e0", "pessoas_ano"], delimiter=";")
        w.writeheader()
        extras = [_l(c, p, "1", str(70 + i)) for i, c in enumerate("FGHIJK") for p in ("p1", "p2")]
        for l in _base() + extras:
            w.writerow({**l, "pessoas_ano": "1000"})
    lista = tmp_path / "marcados.csv"
    main(["--entrada", str(entrada), "--saida", str(lista)])
    with open(lista, newline="", encoding="utf-8") as f:
        assert {r["codigo"] for r in csv.DictReader(f, delimiter=";")} == {"B", "D"}
    saida = tmp_path / "ind.csv"
    desigualdade(["indices", "--entrada", str(entrada), "--excluir", str(lista), "--saida", str(saida)])
    with open(saida, newline="", encoding="utf-8") as f:
        linhas = list(csv.DictReader(f, delimiter=";"))
    com = {(l["periodo"], l["sexo"]): int(l["n"]) for l in linhas}
    assert com[("p1", "1")] == 7
    completo = tmp_path / "todos.csv"
    desigualdade(["indices", "--entrada", str(entrada), "--saida", str(completo)])
    with open(completo, newline="", encoding="utf-8") as f:
        sem = {(l["periodo"], l["sexo"]): int(l["n"]) for l in csv.DictReader(f, delimiter=";")}
    assert sem[("p1", "1")] == 9
