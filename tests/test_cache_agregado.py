"""O cache agregado guarda só contagens somadas e não muda nenhum resultado."""

import gzip

import pytest

from test_causas import CAMPOS, REGISTROS, _ambiente
from test_dbc import dbf_minimo
from mosaico_sus import expectativa
from mosaico_sus.datasus import CAMINHO_SIM

CAUSAS_TESTADAS = [None, "circulatorias", "homicidios", "externas", "I21", "I219", "C00-D48"]


def _calcular(exp, pasta, causa):
    return exp.expectativa_de_vida("AC", "2015", "municipio", "1", pasta_cache=pasta,
                                   periodos_incompletos="incluir", causa=causa,
                                   retornar_metadados=True)


@pytest.mark.parametrize("causa", CAUSAS_TESTADAS)
def test_resultado_lido_do_cache_e_identico(monkeypatch, tmp_path, causa):
    exp = _ambiente(monkeypatch)
    primeiro = _calcular(exp, tmp_path, causa)

    def proibido(caminho, cache):
        if caminho.endswith("CADMUN.DBF"):
            return dbf_minimo([("MUNCOD", "C", 6), ("UFCOD", "C", 2), ("MICROCOD", "C", 4)],
                              [("120001", "12", "1201")])
        raise AssertionError("não deveria ler o arquivo bruto de novo: " + caminho)

    monkeypatch.setattr(expectativa, "_ler_cache", proibido)
    segundo = _calcular(exp, tmp_path, causa)
    assert segundo == primeiro


def test_cache_de_uma_causa_serve_para_qualquer_outra(monkeypatch, tmp_path):
    exp = _ambiente(monkeypatch)
    _calcular(exp, tmp_path, None)
    sem_cache = _calcular(exp, tmp_path / "outro", "I219")
    com_cache = _calcular(exp, tmp_path, "I219")
    assert com_cache == sem_cache


def test_bruto_baixado_agora_e_apagado(monkeypatch, tmp_path):
    sim = dbf_minimo(CAMPOS, REGISTROS)
    monkeypatch.setattr(expectativa, "baixar", lambda caminho, *a, **k: sim)
    monkeypatch.setattr(expectativa, "dbc_para_dbf", lambda b: b)
    caminho = CAMINHO_SIM % ("AC", 2015)
    contagens, ignorados, tem_causa = expectativa._contagens_sim(caminho, tmp_path)
    assert tem_causa and ignorados["total"] == 7 and sum(contagens.values()) == 7
    assert contagens[("120001", "1", 0, "I219")] == 1
    assert not (tmp_path / "DOAC2015.dbc").exists()
    assert expectativa._arquivo_agregado(caminho, tmp_path).exists()


def test_bruto_que_ja_estava_no_cache_e_preservado(monkeypatch, tmp_path):
    sim = dbf_minimo(CAMPOS, REGISTROS)
    (tmp_path / "DOAC2015.dbc").write_bytes(sim)

    def nao_baixa(*a, **k):
        raise AssertionError("não deveria baixar")

    monkeypatch.setattr(expectativa, "baixar", nao_baixa)
    monkeypatch.setattr(expectativa, "dbc_para_dbf", lambda b: b)
    expectativa._contagens_sim(CAMINHO_SIM % ("AC", 2015), tmp_path)
    assert (tmp_path / "DOAC2015.dbc").read_bytes() == sim


def test_agregado_corrompido_e_refeito(monkeypatch, tmp_path):
    sim = dbf_minimo(CAMPOS, REGISTROS)
    monkeypatch.setattr(expectativa, "baixar", lambda caminho, *a, **k: sim)
    monkeypatch.setattr(expectativa, "dbc_para_dbf", lambda b: b)
    caminho = CAMINHO_SIM % ("AC", 2015)
    certo = expectativa._contagens_sim(caminho, tmp_path)
    agregado = expectativa._arquivo_agregado(caminho, tmp_path)
    agregado.write_bytes(b"lixo")
    assert expectativa._contagens_sim(caminho, tmp_path) == certo
    with gzip.open(agregado, "rt", encoding="utf-8") as f:
        assert '"versao":1' in f.read()


def test_arquivo_sem_causabas_funciona_sem_causa_e_recusa_com_causa(monkeypatch, tmp_path):
    exp = _ambiente(monkeypatch)
    sem = dbf_minimo(CAMPOS[:3], [r[:3] for r in REGISTROS])
    original = expectativa._ler_cache

    def sem_causabas(caminho, cache):
        return sem if "DOAC" in caminho else original(caminho, cache)

    monkeypatch.setattr(expectativa, "_ler_cache", sem_causabas)
    linhas = exp.expectativa_de_vida("AC", "2015", "municipio", "1", pasta_cache=tmp_path,
                                     periodos_incompletos="incluir")
    assert linhas[0]["obitos"] == 5
    with pytest.raises(ValueError, match="CAUSABAS"):
        exp.expectativa_de_vida("AC", "2015", "municipio", "1", pasta_cache=tmp_path,
                                periodos_incompletos="incluir", causa="circulatorias")
