"""Leitura do SIM, do POPSVS e do CADMUN, e download por FTP: casos de borda.

As contagens esperadas são conhecidas porque os DBF são montados nos testes.
"""
import ftplib
import io
import zipfile
from unittest.mock import Mock, call, patch

import pytest

from mosaico_sus import datasus
from mosaico_sus.idades import NG
from test_dbc import dbf_minimo

CAMPOS_SIM = [("SEXO", "C", 1), ("IDADE", "C", 3), ("CODMUNRES", "C", 6), ("CAUSABAS", "C", 4)]


def sim(registros):
    return dbf_minimo(CAMPOS_SIM, registros)


# ---------------------------------------------------------------- download

def test_falha_ao_conectar_repete_sem_tentar_fechar_conexao_inexistente():
    conexao = Mock()
    conexao.retrbinary.side_effect = lambda comando, gravar: gravar(b"ok")
    with patch("mosaico_sus.datasus.ftplib.FTP", side_effect=[OSError("recusada"), conexao]) as ftp:
        with patch("mosaico_sus.datasus.time.sleep") as dormir:
            assert datasus.baixar("/a.dbc") == b"ok"
    assert ftp.call_count == 2 and dormir.call_args_list == [call(5)]
    conexao.retrbinary.assert_called_once()
    assert conexao.retrbinary.call_args[0][0] == "RETR /a.dbc"
    conexao.set_pasv.assert_called_once_with(True)


def test_erro_550_na_conexao_devolve_none_sem_conexao_para_fechar():
    with patch("mosaico_sus.datasus.ftplib.FTP", side_effect=ftplib.error_perm("550 sem acesso")):
        with patch("mosaico_sus.datasus.time.sleep") as dormir:
            assert datasus.baixar("/a.dbc") is None
    dormir.assert_not_called()


def test_close_que_falha_nao_esconde_o_resultado_no_550_nem_nas_repeticoes():
    c550 = Mock()
    c550.retrbinary.side_effect = ftplib.error_perm("550 inexistente")
    c550.close.side_effect = OSError("já fechada")
    with patch("mosaico_sus.datasus.ftplib.FTP", return_value=c550):
        assert datasus.baixar("/ausente.dbc") is None
    falha, boa = Mock(), Mock()
    falha.login.side_effect = OSError("queda")
    falha.close.side_effect = OSError("já fechada")
    boa.retrbinary.side_effect = lambda comando, gravar: gravar(b"dados")
    with patch("mosaico_sus.datasus.ftplib.FTP", side_effect=[falha, boa]):
        with patch("mosaico_sus.datasus.time.sleep"):
            assert datasus.baixar("/a.dbc") == b"dados"


@pytest.mark.parametrize("mensagem", ["530 login incorreto", "450 ocupado", "Erro 550 no meio"])
def test_erros_permanentes_que_nao_sao_550_sao_repetidos_e_depois_falham(mensagem):
    conexoes = [Mock() for _ in range(2)]
    for c in conexoes:
        c.retrbinary.side_effect = ftplib.error_perm(mensagem)
    with patch("mosaico_sus.datasus.ftplib.FTP", side_effect=conexoes):
        with patch("mosaico_sus.datasus.time.sleep") as dormir:
            with pytest.raises(RuntimeError, match="após 2 tentativas"):
                datasus.baixar("/a.dbc", tentativas=2, espera_base=1)
    assert dormir.call_args_list == [call(1)]


# ---------------------------------------------------------------- idade do SIM

@pytest.mark.parametrize("codigo,grupo", [
    (b"001", 0), (b"130", 0), (b"229", 0), (b"311", 0),                    # minutos, horas, dias, meses
    (b"400", 0), (b"401", 1), (b"404", 1), (b"405", 2), (b"409", 2), (b"410", 3), (b"479", 16),
    (b"480", 17), (b"499", 17), (b"500", 17), (b"501", 17),              # 80+ e centenários
])
def test_codigo_de_idade_para_grupo(codigo, grupo):
    assert datasus._grupo_bytes(codigo) == grupo


@pytest.mark.parametrize("codigo", [b"999", b"900", b"40", b"4000", b"4a0", b"", b"   ", b"-40", b"4.0",
                                    b"000", b"230", b"330", b"399", b"612"])
def test_codigo_de_idade_invalido_ou_ignorado_vira_none(codigo):
    assert datasus._grupo_bytes(codigo) is None


def test_codigo_de_idade_com_bytes_fora_do_ascii_nao_e_digito():
    assert datasus._grupo_bytes(bytes([0xFF, 0xFE, 0x30])) is None


# ---------------------------------------------------------------- contar_obitos

def test_campos_obrigatorios_ausentes_no_sim():
    dbf = dbf_minimo([("SEXO", "C", 1), ("IDADE", "C", 3)], [("1", "400")])
    with pytest.raises(ValueError, match="sem os campos necessários"):
        datasus.contar_obitos(dbf)


def test_registros_apagados_e_truncados_nao_entram_nem_na_contagem_de_lidos():
    dbf = bytearray(sim([("1", "400", "120001", "I219"), ("2", "405", "120001", "C349"),
                         ("1", "410", "120001", "J189")]))
    n, tam_cab, tam_reg, _ = datasus.ler_dbf(bytes(dbf))
    dbf[tam_cab + tam_reg] = ord("*")                  # segundo registro apagado
    contagens, ignorados = datasus.contar_obitos(bytes(dbf))
    assert contagens == {("120001", "1", 0): 1, ("120001", "1", 3): 1}
    assert ignorados == {"total": 2, "sexo": 0, "idade": 0, "municipio": 0}
    truncado = bytes(dbf[:tam_cab + 2 * tam_reg + 3])  # o terceiro registro fica incompleto
    contagens, ignorados = datasus.contar_obitos(truncado)
    assert contagens == {("120001", "1", 0): 1} and ignorados["total"] == 1


def test_motivos_de_descarte_sao_contados_na_ordem_sexo_idade_municipio():
    dbf = sim([("9", "999", "000000", "X"),       # sexo (a primeira regra que falha)
               ("1", "999", "000000", "X"),       # idade
               ("1", "400", "000000", "X"),       # município zero
               ("2", "400", "12000", "X"),        # município curto
               ("2", "400", "12A001", "X"),       # município com letra
               ("2", "400", "", "X"),             # município vazio
               ("", "400", "120001", "X"),        # sexo vazio
               ("2", "400", "120001", "X")])      # válido
    contagens, ignorados = datasus.contar_obitos(dbf)
    assert contagens == {("120001", "2", 0): 1}
    assert ignorados == {"total": 8, "sexo": 2, "idade": 1, "municipio": 4}


def test_municipio_de_sete_digitos_e_truncado_em_seis():
    contagens, _ = datasus.contar_obitos(dbf_minimo(
        [("SEXO", "C", 1), ("IDADE", "C", 3), ("CODMUNRES", "C", 7)], [("1", "400", "1200013")]))
    assert contagens == {("120001", "1", 0): 1}


def test_causa_com_tres_ou_quatro_caracteres_em_maiusculas_e_vazia():
    dbf = sim([("1", "400", "120001", "b342"), ("1", "400", "120001", "B349"),
               ("1", "400", "120001", ""), ("1", "400", "120001", "I2")])
    tres, _ = datasus.contar_obitos(dbf, preservar_causa=True)
    assert tres == {("120001", "1", 0, "B34"): 2, ("120001", "1", 0, ""): 1, ("120001", "1", 0, "I2"): 1}
    quatro, _ = datasus.contar_obitos(dbf, preservar_causa=True, tamanho_causa=4)
    assert quatro[("120001", "1", 0, "B342")] == 1 and quatro[("120001", "1", 0, "B349")] == 1
    um, _ = datasus.contar_obitos(dbf, preservar_causa=True, tamanho_causa=1)
    assert um == {("120001", "1", 0, "B"): 2, ("120001", "1", 0, ""): 1, ("120001", "1", 0, "I"): 1}


def test_preservar_causa_exige_o_campo_causabas():
    sem = dbf_minimo(CAMPOS_SIM[:3], [("1", "400", "120001")])
    with pytest.raises(ValueError, match="CAUSABAS"):
        datasus.contar_obitos(sem, preservar_causa=True)
    assert datasus.contar_obitos(sem)[0] == {("120001", "1", 0): 1}


def test_sim_sem_registros_devolve_dicionarios_vazios():
    assert datasus.contar_obitos(sim([])) == ({}, {"total": 0, "sexo": 0, "idade": 0, "municipio": 0})


def test_soma_das_contagens_mais_ignorados_fecha_com_os_lidos():
    registros = [(s, i, m, "I219") for s in "129" for i in ("400", "999", "430") for m in ("120001", "000000")] * 3
    contagens, ign = datasus.contar_obitos(sim(registros))
    assert sum(contagens.values()) + ign["sexo"] + ign["idade"] + ign["municipio"] == ign["total"] == len(registros)


# ---------------------------------------------------------------- POPSVS

CAMPOS_POP = [("COD_MUN", "C", 6), ("SEXO", "C", 1), ("IDADE", "N", 3), ("POP", "C", 10)]


def zip_de(dbf, nome="POPSBR15.DBF"):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(nome, dbf)
    return buf.getvalue()


def test_populacao_soma_idades_simples_nas_faixas_do_pacote():
    linhas = [("120001", "1", "%03d" % i, "10") for i in (0, 1, 2, 3, 4, 5, 9, 10, 79, 80, 95)]
    pop = datasus.ler_populacao(zip_de(dbf_minimo(CAMPOS_POP, linhas)))
    v = pop[("120001", "1")]
    assert v[0] == 10 and v[1] == 40 and v[2] == 20 and v[3] == 10 and v[16] == 10 and v[17] == 20
    assert sum(v) == 110 and len(v) == NG


def test_populacao_aceita_virgula_decimal_e_soma_linhas_repetidas():
    linhas = [("120001", "2", "030", "12,5"), ("120001", "2", "031", "7.25"), ("120001", "2", "030", "0")]
    pop = datasus.ler_populacao(zip_de(dbf_minimo(CAMPOS_POP, linhas)))
    assert pop[("120001", "2")][7] == pytest.approx(19.75)


def test_populacao_ignora_sexo_invalido_municipio_nao_numerico_e_registros_apagados():
    linhas = [("120001", "1", "010", "5"), ("120001", "9", "010", "100"), ("12AB01", "1", "010", "100"),
              ("120001", "1", "010", "300")]
    dbf = bytearray(dbf_minimo(CAMPOS_POP, linhas))
    _, tam_cab, tam_reg, _ = datasus.ler_dbf(bytes(dbf))
    dbf[tam_cab + 3 * tam_reg] = ord("*")
    pop = datasus.ler_populacao(zip_de(bytes(dbf)))
    assert set(pop) == {("120001", "1")} and pop[("120001", "1")][3] == 5
    truncado = bytes(dbf[:tam_cab + tam_reg + 2])
    assert datasus.ler_populacao(zip_de(truncado))[("120001", "1")][3] == 5


def test_populacao_negativa_e_rejeitada():
    with pytest.raises(ValueError, match="negativa"):
        datasus.ler_populacao(zip_de(dbf_minimo(CAMPOS_POP, [("120001", "1", "010", "-3")])))


def test_populacao_com_zip_sem_dbf_ou_sem_campos():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("LEIAME.txt", "nada")
    with pytest.raises(ValueError, match="não contém DBF"):
        datasus.ler_populacao(buf.getvalue())
    sem_pop = dbf_minimo([("COD_MUN", "C", 6), ("SEXO", "C", 1), ("IDADE", "N", 3)], [("120001", "1", "010")])
    with pytest.raises(ValueError, match="POPSVS sem os campos"):
        datasus.ler_populacao(zip_de(sem_pop))
    with pytest.raises(zipfile.BadZipFile):
        datasus.ler_populacao(b"isto nao e um zip")


def test_populacao_le_o_primeiro_dbf_e_aceita_extensao_em_qualquer_caixa():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("leia.txt", "x")
        z.writestr("pop.dbf", dbf_minimo(CAMPOS_POP, [("120001", "1", "010", "4")]))
        z.writestr("outra.dbf", dbf_minimo(CAMPOS_POP, [("120001", "1", "010", "999")]))
    assert datasus.ler_populacao(buf.getvalue())[("120001", "1")][3] == 4


# ---------------------------------------------------------------- CADMUN

CAMPOS_CAD = [("MUNCOD", "C", 6), ("UFCOD", "C", 2), ("MICROCOD", "C", 5)]


def test_cadmun_ignora_nao_numericos_apagados_e_trunca_para_seis_digitos():
    dbf = bytearray(dbf_minimo([("MUNCOD", "C", 7), ("UFCOD", "C", 2), ("MICROCOD", "C", 5)], [
        ("1200013", "12", "12001"), ("ABC123", "12", "12001"), ("3550308", "35", "35061"),
        ("2927408", "29", "29021")]))
    _, tam_cab, tam_reg, _ = datasus.ler_dbf(bytes(dbf))
    dbf[tam_cab + 3 * tam_reg] = ord("*")
    assert datasus.ler_cadmun(bytes(dbf)) == {"120001": {"micro": "12001", "uf": "12"},
                                              "355030": {"micro": "35061", "uf": "35"}}
    assert datasus.ler_cadmun(bytes(dbf[:tam_cab + tam_reg + 4])) == {"120001": {"micro": "12001", "uf": "12"}}


def test_cadmun_sem_campos_necessarios_e_micro_em_branco():
    with pytest.raises(ValueError, match="CADMUN sem os campos"):
        datasus.ler_cadmun(dbf_minimo([("MUNCOD", "C", 6), ("UFCOD", "C", 2)], [("120001", "12")]))
    cad = datasus.ler_cadmun(dbf_minimo(CAMPOS_CAD, [("120001", "12", "")]))
    assert cad == {"120001": {"micro": "", "uf": "12"}}
