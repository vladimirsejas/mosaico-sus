"""Problema 6 da auditoria: número de simulações configurável, padrão intacto."""
import pytest

from mosaico_sus import __main__ as cli
from mosaico_sus.expectativa import expectativa_de_vida, procedencia
from mosaico_sus.idades import NG
from mosaico_sus.territorio import SIMULACOES, agregar

CAD = {"120001": {"micro": "1201", "uf": "12"}}
PY = [100000.0 * (0.9 ** i) for i in range(NG)]
TOTAL = [max(1, int(p * (0.001 + i * 0.001))) for i, p in enumerate(PY)]
CONT = {("120001", "1", g): TOTAL[g] for g in range(NG)}
POP = {("120001", "1"): PY}


def test_padrao_continua_200():
    assert SIMULACOES == 200
    assert agregar(CONT, POP, CAD, "municipio") == agregar(CONT, POP, CAD, "municipio", simulacoes=200)
    assert procedencia("AC", "2015-2019", "uf")["simulacoes"] == 200


def test_outro_numero_muda_so_o_intervalo():
    base = agregar(CONT, POP, CAD, "municipio")[0]
    mais = agregar(CONT, POP, CAD, "municipio", simulacoes=1000)[0]
    assert mais["e0"] == base["e0"]
    assert mais["e0_ic_inf"] < mais["e0"] < mais["e0_ic_sup"]
    assert (mais["e0_ic_inf"], mais["e0_ic_sup"]) != (base["e0_ic_inf"], base["e0_ic_sup"])


def test_simulacoes_tambem_no_intervalo_da_causa():
    cc = {("120001", "1", g): TOTAL[g] // 3 for g in range(NG)}
    a = agregar(CONT, POP, CAD, "municipio", cc, simulacoes=500)[0]
    b = agregar(CONT, POP, CAD, "municipio", cc, simulacoes=500)[0]
    assert a == b and a["ganho_e0_ic_inf"] <= a["ganho_e0"] <= a["ganho_e0_ic_sup"]


@pytest.mark.parametrize("valor", [0, 19, -5, 200.0, "200", True, None])
def test_valores_invalidos(valor):
    with pytest.raises(ValueError, match="simulacoes"):
        agregar(CONT, POP, CAD, "municipio", simulacoes=valor)
    with pytest.raises(ValueError, match="simulacoes"):
        expectativa_de_vida("AC", "2015-2019", "uf", simulacoes=valor)


def test_procedencia_registra_o_valor_usado():
    assert procedencia("AC", "2015-2019", "uf", simulacoes=1000)["simulacoes"] == 1000


def test_cli_passa_simulacoes_e_periodos(monkeypatch, tmp_path):
    chamadas = []
    monkeypatch.setattr(cli, "expectativa_de_vida",
                        lambda *a, **k: chamadas.append((a, k)) or [{"codigo": "12", "e0": 70.0}])
    cli.main(["--uf", "AC", "--nivel", "uf", "--anos", "2019", "--simulacoes", "1000",
              "--incluir-periodos-incompletos", "--saida", str(tmp_path / "a.csv")])
    assert chamadas[0][1] == {"simulacoes": 1000, "periodos_incompletos": "incluir"}


def test_cli_sem_resultado_sugere_a_opcao(monkeypatch, tmp_path):
    monkeypatch.setattr(cli, "expectativa_de_vida", lambda *a, **k: [])
    with pytest.raises(SystemExit, match="--incluir-periodos-incompletos"):
        cli.main(["--uf", "AC", "--nivel", "uf", "--anos", "2019", "--saida", str(tmp_path / "a.csv")])
