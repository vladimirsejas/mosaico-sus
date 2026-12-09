import csv
from pathlib import Path

import pytest

from mosaico_sus.idades import NG
from mosaico_sus.tabua import somar_sexos, tabua_de_vida
from mosaico_sus.territorio import agregar
from test_causas import _ambiente

ARQUIVO = Path(__file__).with_name("dados_expvida_ampliacao_brasil_2019.csv")


def _sexo(cod):
    with open(ARQUIVO, encoding="utf-8") as f:
        linhas = [r for r in csv.DictReader(f) if r["sexo"] == cod]
    d = [float(r["obitos"]) for r in linhas]
    p = [float(r["pessoas_ano"]) for r in linhas]
    return d[:17] + [sum(d[17:])], p[:17] + [sum(p[17:])]


def test_ambos_fica_entre_homens_e_mulheres():
    dh, ph = _sexo("1")
    dm, pm = _sexo("2")
    d, p = somar_sexos(dh, dm, ph, pm)
    ambos = tabua_de_vida(d, p, "0")["e0"]
    h = tabua_de_vida(dh, ph, "1")["e0"]
    m = tabua_de_vida(dm, pm, "2")["e0"]
    assert h < ambos < m
    # os sexos separados continuam exatamente como antes
    assert h == pytest.approx(73.4104, abs=1e-3)
    assert m == pytest.approx(80.4311, abs=1e-3)


def test_somar_sexos_exige_mesmo_tamanho():
    with pytest.raises(ValueError):
        somar_sexos([1], [1, 2], [1], [1, 2])


def test_sexo_invalido_continua_erro():
    dh, ph = _sexo("1")
    with pytest.raises(ValueError):
        tabua_de_vida(dh, ph, "3")


CAD = {"120001": {"micro": "1201", "uf": "12"}}


def _dados():
    dh, ph = _sexo("1")
    dm, pm = _sexo("2")
    cont = {}
    pop = {("120001", "1"): ph, ("120001", "2"): pm}
    for g in range(NG):
        cont[("120001", "1", g)] = dh[g]
        cont[("120001", "2", g)] = dm[g]
    return cont, pop, dh, dm, ph, pm


def test_agregar_padrao_nao_muda_e_ambos_soma_sexos():
    cont, pop, dh, dm, ph, pm = _dados()
    padrao = agregar(cont, pop, CAD, "municipio")
    assert sorted(l["sexo"] for l in padrao) == ["1", "2"]
    ambos = agregar(cont, pop, CAD, "municipio", ambos_sexos=True)
    assert len(ambos) == 1 and ambos[0]["sexo"] == "0"
    d, p = somar_sexos(dh, dm, ph, pm)
    assert ambos[0]["obitos"] == pytest.approx(sum(d))
    assert ambos[0]["pessoas_ano"] == pytest.approx(sum(p))
    assert ambos[0]["e0"] == pytest.approx(tabua_de_vida(d, p, "0")["e0"])


def test_expectativa_de_vida_sexo_zero(monkeypatch, tmp_path):
    exp = _ambiente(monkeypatch)
    linhas = exp.expectativa_de_vida("AC", "2015", "municipio", "0", pasta_cache=tmp_path, periodos_incompletos="incluir")
    assert [l["sexo"] for l in linhas] == ["0"]
    assert linhas[0]["obitos"] == 7        # 5 óbitos masculinos + 2 femininos
    with pytest.raises(ValueError):
        exp.expectativa_de_vida("AC", "2015", "municipio", "3", pasta_cache=tmp_path, periodos_incompletos="incluir")


def test_linha_de_comando_aceita_sexo_zero(monkeypatch, tmp_path):
    from mosaico_sus import __main__ as cli
    chamadas = []
    monkeypatch.setattr(cli, "expectativa_de_vida",
                        lambda *a, **k: chamadas.append(a) or [{"codigo": "BR", "sexo": "0"}])
    cli.main(["--uf", "AC", "--anos", "2019", "--nivel", "brasil", "--sexo", "0",
              "--saida", str(tmp_path / "a.csv")])
    assert chamadas[0][3] == "0"
