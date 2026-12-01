from test_dbc import dbf_minimo
import ftplib
from unittest.mock import Mock, call, patch
from mosaico_sus.datasus import contar_obitos, ler_cadmun, ler_populacao


def test_contar_obitos_agrega_e_conta_ignorados():
    dbf = dbf_minimo(
        [("SEXO", "C", 1), ("IDADE", "C", 3), ("CODMUNRES", "C", 6)],
        [("1", "400", "120001"), ("2", "405", "120001"), ("9", "400", "120001"),
         ("1", "999", "120001"), ("1", "400", "000000")],
    )
    contagens, ignorados = contar_obitos(dbf)
    assert contagens == {("120001", "1", 0): 1, ("120001", "2", 2): 1}
    assert ignorados == {"total": 5, "sexo": 1, "idade": 1, "municipio": 1}


def test_ler_cadmun():
    dbf = dbf_minimo(
        [("MUNCOD", "C", 6), ("UFCOD", "C", 2), ("MICROCOD", "C", 4)],
        [("120001", "12", "1201"), ("120005", "12", "1201"), ("350010", "35", "3501")],
    )
    cad = ler_cadmun(dbf)
    assert cad["120001"] == {"micro": "1201", "uf": "12"}
    assert cad["350010"]["uf"] == "35"


def test_ler_populacao_zip():
    import io
    import zipfile
    dbf = dbf_minimo(
        [("COD_MUN", "C", 6), ("SEXO", "C", 1), ("IDADE", "N", 3), ("POP", "N", 8)],
        [("120001", "1", "000", "00100"), ("120001", "1", "001", "00080")],
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as arquivo:
        arquivo.writestr("pop.dbf", dbf)
    pop = ler_populacao(buffer.getvalue())
    assert pop[("120001", "1")][0] == 100
    assert pop[("120001", "1")][1] == 80



def test_baixar_repete_duas_falhas_e_retorna_bytes_na_terceira():
    from mosaico_sus import datasus

    primeira, segunda, terceira = Mock(), Mock(), Mock()
    primeira.login.side_effect = OSError("conexão interrompida")
    segunda.login.side_effect = OSError("timeout")
    terceira.retrbinary.side_effect = lambda comando, gravar: gravar(b"conteudo")
    with patch("mosaico_sus.datasus.ftplib.FTP", side_effect=[primeira, segunda, terceira]) as ftp:
        with patch("mosaico_sus.datasus.time.sleep") as dormir:
            assert datasus.baixar("/arquivo.dbc") == b"conteudo"

    assert ftp.call_count == 3
    assert dormir.call_args_list == [call(5), call(10)]
    primeira.close.assert_called_once()
    segunda.close.assert_called_once()
    terceira.quit.assert_called_once()


def test_baixar_levanta_runtime_error_apos_quatro_falhas():
    from mosaico_sus import datasus

    conexoes = [Mock() for _ in range(4)]
    for conexao in conexoes:
        conexao.login.side_effect = OSError("falha de rede")
    with patch("mosaico_sus.datasus.ftplib.FTP", side_effect=conexoes) as ftp:
        with patch("mosaico_sus.datasus.time.sleep") as dormir:
            import pytest
            with pytest.raises(RuntimeError, match=r"/arquivo\.dbc.*falha de rede"):
                datasus.baixar("/arquivo.dbc")

    assert ftp.call_count == 4
    assert dormir.call_args_list == [call(5), call(10), call(15)]
    for conexao in conexoes:
        conexao.close.assert_called_once()


def test_baixar_erro_550_retorna_none_sem_repetir():
    from mosaico_sus import datasus

    conexao = Mock()
    conexao.retrbinary.side_effect = ftplib.error_perm("550 arquivo inexistente")
    with patch("mosaico_sus.datasus.ftplib.FTP", return_value=conexao) as ftp:
        with patch("mosaico_sus.datasus.time.sleep") as dormir:
            assert datasus.baixar("/ausente.dbc") is None

    ftp.assert_called_once()
    dormir.assert_not_called()
    conexao.close.assert_called_once()
