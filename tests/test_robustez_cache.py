"""Cache e download: arquivo truncado, interrupção, execuções simultâneas, FTP incompleto."""
import ftplib
import io
import logging
import struct
import threading
import zipfile
from unittest.mock import Mock, patch

import pytest

from test_causas import CAMPOS, REGISTROS
from test_dbc import dbf_minimo
from mosaico_sus import datasus, expectativa
from mosaico_sus.datasus import CAMINHO_CADMUN, CAMINHO_POP, CAMINHO_SIM

SIM = dbf_minimo(CAMPOS, REGISTROS)
CADMUN = dbf_minimo([("MUNCOD", "C", 6), ("UFCOD", "C", 2), ("MICROCOD", "C", 4)],
                    [("120001", "12", "1201"), ("120005", "12", "1201")])
CAMINHO = CAMINHO_SIM % ("AC", 2015)


def _populacao():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("p.dbf", dbf_minimo(
            [("COD_MUN", "C", 6), ("SEXO", "C", 1), ("IDADE", "N", 3), ("POP", "N", 6)],
            [("120001", "1", "010", "5")]))
    return buf.getvalue()


def _servidor(monkeypatch, conteudo):
    pedidos = []

    def baixar(caminho, *a, **k):
        pedidos.append(caminho)
        return conteudo

    monkeypatch.setattr(expectativa, "baixar", baixar)
    monkeypatch.setattr(expectativa, "dbc_para_dbf", lambda b: b)
    return pedidos


def test_interrupcao_na_gravacao_nao_deixa_arquivo_pela_metade(monkeypatch, tmp_path):
    _servidor(monkeypatch, SIM)

    def interromper(*a, **k):
        raise KeyboardInterrupt

    monkeypatch.setattr("os.replace", interromper)
    with pytest.raises(KeyboardInterrupt):
        expectativa._ler_cache(CAMINHO, tmp_path)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("corrompido", [b"", b"lixo", SIM[:-20]])
def test_sim_corrompido_no_cache_e_baixado_de_novo(monkeypatch, tmp_path, corrompido):
    pedidos = _servidor(monkeypatch, SIM)
    (tmp_path / "DOAC2015.dbc").write_bytes(corrompido)
    contagens, _ignorados, _ = expectativa._contagens_sim(CAMINHO, tmp_path)
    assert pedidos == [CAMINHO] and sum(contagens.values()) == 7


def test_populacao_e_cadastro_corrompidos_sao_baixados_de_novo(monkeypatch, tmp_path):
    caminho = CAMINHO_POP % 15
    (tmp_path / "POPSBR15.zip").write_bytes(_populacao()[:40])
    pedidos = _servidor(monkeypatch, _populacao())
    assert ("120001", "1") in expectativa._populacao_do_ano(caminho, tmp_path)
    assert pedidos == [caminho]
    (tmp_path / "CADMUN.DBF").write_bytes(CADMUN[:-10])
    pedidos = _servidor(monkeypatch, CADMUN)
    assert set(expectativa._cadastro(tmp_path)) == {"120001", "120005"}
    assert pedidos == [CAMINHO_CADMUN]


def test_so_baixa_de_novo_uma_vez(monkeypatch, tmp_path):
    (tmp_path / "DOAC2015.dbc").write_bytes(b"lixo")
    pedidos = _servidor(monkeypatch, b"lixo tambem")
    with pytest.raises(Exception):
        expectativa._contagens_sim(CAMINHO, tmp_path)
    assert pedidos == [CAMINHO]


def test_sem_internet_o_arquivo_do_cache_nao_e_apagado(monkeypatch, tmp_path):
    (tmp_path / "DOAC2015.dbc").write_bytes(b"lixo")

    def sem_rede(*a, **k):
        raise datasus.ErroDownload("sem rede")

    monkeypatch.setattr(expectativa, "baixar", sem_rede)
    with pytest.raises(datasus.ErroDownload):
        expectativa._contagens_sim(CAMINHO, tmp_path)
    assert (tmp_path / "DOAC2015.dbc").read_bytes() == b"lixo"


def test_temporario_nao_tem_nome_fixo(tmp_path):
    destino = tmp_path / "a.json.gz"
    (tmp_path / "a.json.gz.tmp").mkdir()  # ocupa o nome que era fixo
    expectativa._gravar_agregado(destino, {"versao": expectativa.VERSAO_AGREGADO})
    assert expectativa._ler_agregado(destino) is not None


def test_varias_execucoes_no_mesmo_cache(monkeypatch, tmp_path):
    _servidor(monkeypatch, SIM)
    somas, erros = [], []

    def rodar():
        try:
            somas.append(sum(expectativa._contagens_sim(CAMINHO, tmp_path)[0].values()))
        except Exception as erro:
            erros.append(erro)

    fios = [threading.Thread(target=rodar) for _ in range(12)]
    for f in fios:
        f.start()
    for f in fios:
        f.join()
    assert erros == [] and somas == [7] * 12
    assert not list(tmp_path.rglob("*.tmp"))


def _conexao(dados, tamanho):
    conexao = Mock()
    conexao.size.return_value = tamanho
    conexao.retrbinary.side_effect = lambda comando, gravar: gravar(dados)
    return conexao


def test_download_incompleto_e_repetido():
    conexoes = [_conexao(b"meta", 8), _conexao(b"metadado", 8)]
    with patch("mosaico_sus.datasus.ftplib.FTP", side_effect=conexoes):
        with patch("mosaico_sus.datasus.time.sleep"):
            assert datasus.baixar("/a.dbc") == b"metadado"


def test_download_sempre_incompleto_falha():
    with patch("mosaico_sus.datasus.ftplib.FTP", side_effect=lambda *a, **k: _conexao(b"x", 2)):
        with patch("mosaico_sus.datasus.time.sleep"):
            with pytest.raises(datasus.ErroDownload, match="incompleto"):
                datasus.baixar("/a.dbc")


def test_servidor_sem_o_comando_size_continua_funcionando():
    conexao = _conexao(b"ok", None)
    conexao.size.side_effect = ftplib.error_perm("502 nao implementado")
    with patch("mosaico_sus.datasus.ftplib.FTP", return_value=conexao):
        assert datasus.baixar("/a.dbc") == b"ok"


def test_progresso_diz_uf_e_ano(monkeypatch, tmp_path, caplog):
    _servidor(monkeypatch, SIM)
    with caplog.at_level(logging.INFO, logger="mosaico_sus"):
        expectativa._ler_cache(CAMINHO, tmp_path)
        expectativa._ler_cache(CAMINHO, tmp_path)  # já no cache: sem mensagem
        expectativa._ler_cache(CAMINHO_POP % 15, tmp_path)
    assert caplog.messages == ["Baixando óbitos (SIM) AC 2015...", "Baixando população 2015..."]
