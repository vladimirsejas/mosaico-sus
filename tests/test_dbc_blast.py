"""Descompactação BLAST/DBC com fluxos válidos de conteúdo conhecido.

Os fluxos vêm de um codificador de referência escrito nos testes
(blast_referencia.py) ou de um vetor publicado. Cada teste de erro
parte de um fluxo válido e o corrompe de um jeito específico.
"""
import random
import struct

import pytest

import blast_referencia as ref
from mosaico_sus import dbc
from mosaico_sus.datasus import contar_obitos
from test_dbc import dbf_minimo

# Vetor de teste da implementação de referência de Mark Adler (blast.c).
VETOR_ADLER = bytes.fromhex("000482242" "58f807f")


def descompacta(dados, **opcoes):
    return dbc.blast(ref.comprimir(dados, **opcoes))


# ---------------------------------------------------------------- vetor publicado

def test_vetor_publicado_de_referencia():
    assert dbc.blast(VETOR_ADLER) == b"AIAIAIAIAIAIA"


def test_vetor_publicado_com_posicao_inicial():
    assert dbc.blast(b"\xff\xff\xff" + VETOR_ADLER, 3) == b"AIAIAIAIAIAIA"


def test_codificador_de_referencia_reproduz_o_vetor_publicado():
    # A, I e duas cópias (comprimento 11, distância 2): bytes idênticos aos do vetor.
    fluxo = ref.montar([("L", ord("A")), ("L", ord("I")), ("M", 11, 2)], lit=0, dic=4)
    assert fluxo == VETOR_ADLER


# ---------------------------------------------------------------- tabelas de Huffman

@pytest.mark.parametrize("rep,n", [(dbc._LITLEN, 256), (dbc._LENLEN, 16), (dbc._DISTLEN, 64)])
def test_tabelas_formam_codigos_completos(rep, n):
    """Soma de 2**-comprimento igual a 1: código de prefixo sem lacunas nem excesso."""
    comp = ref.comprimentos(rep, n)
    assert all(1 <= c <= 13 for c in comp)
    assert sum(2.0 ** -c for c in comp) == 1.0


@pytest.mark.parametrize("rep,n", [(dbc._LITLEN, 256), (dbc._LENLEN, 16), (dbc._DISTLEN, 64)])
def test_tabela_lenta_e_rapida_decodificam_todos_os_simbolos(rep, n):
    """Os dois decodificadores do módulo concordam com os códigos canônicos do teste."""
    tabela = {256: ref.LIT, 16: ref.LEN, 64: ref.DIST}[n]
    estruturas = {256: dbc._LIT, 16: dbc._LEN, 64: dbc._DIST}[n]
    rapida = {256: (dbc._T_LIT, dbc._M_LIT), 16: (dbc._T_LEN, dbc._M_LEN), 64: (dbc._T_DIST, dbc._M_DIST)}[n]
    for simbolo in range(n):
        e = ref.Escritor()
        e.huffman(tabela, simbolo)
        e.valor(0, 16)
        dados = e.bytes()
        assert dbc._Bits(dados, 0).decode(estruturas) == simbolo
        bits = int.from_bytes(dados, "little")
        entrada = rapida[0][bits & rapida[1]]
        assert entrada >> 4 == simbolo
        assert entrada & 15 == tabela[simbolo][1]


# ---------------------------------------------------------------- ida e volta

@pytest.mark.parametrize("lit", [0, 1])
@pytest.mark.parametrize("dic", [4, 5, 6])
def test_ida_e_volta_de_texto_repetitivo(lit, dic):
    dados = (b"OBITOS 12 1 400 120001; " * 40) + b"fim"
    assert descompacta(dados, lit=lit, dic=dic) == dados


@pytest.mark.parametrize("lit", [0, 1])
def test_ida_e_volta_todos_os_valores_de_byte(lit):
    dados = bytes(range(256)) + bytes(reversed(range(256)))
    fluxo = ref.comprimir(dados, lit=lit)
    assert dbc.blast(fluxo) == dados


@pytest.mark.parametrize("lit,dic", [(0, 4), (1, 5), (1, 6)])
def test_ida_e_volta_de_dados_aleatorios_com_repeticoes(lit, dic):
    rng = random.Random(20261209)
    pedacos = [bytes(rng.randrange(256) for _ in range(rng.randrange(1, 40))) for _ in range(12)]
    dados = b"".join(rng.choice(pedacos) for _ in range(120))
    fluxo = ref.comprimir(dados, lit=lit, dic=dic)
    assert len(fluxo) < len(dados)  # as repetições foram realmente usadas
    assert dbc.blast(fluxo) == dados


def test_entrada_vazia_so_com_marcador_de_fim():
    assert dbc.blast(ref.montar([], lit=0, dic=4)) == b""
    assert dbc.blast(ref.montar([], lit=1, dic=6)) == b""


def test_copia_sobreposta_repete_o_padrao():
    # comprimento maior que a distância: o trecho copiado inclui bytes recém-copiados
    fluxo = ref.montar([("L", 1), ("L", 2), ("L", 3), ("M", 50, 3)], dic=4)
    assert dbc.blast(fluxo) == bytes([1, 2, 3] * 18)[:53]
    assert dbc.blast(ref.montar([("L", 7), ("M", 200, 1)], dic=5)) == b"\x07" * 201


def test_copia_sem_sobreposicao_e_de_comprimento_igual_a_distancia():
    fluxo = ref.montar([("L", 1), ("L", 2), ("L", 3), ("M", 3, 3), ("M", 6, 6)], dic=4)
    assert dbc.blast(fluxo) == bytes([1, 2, 3] * 4)


def test_comprimento_dois_usa_distancia_de_ate_256():
    base = bytes((i * 3 + 1) % 256 for i in range(255))
    fluxo = ref.montar([("L", b) for b in base] + [("M", 2, 255)], dic=6)
    assert dbc.blast(fluxo) == base + base[0:2]
    fluxo = ref.montar([("L", b) for b in base[:3]] + [("M", 2, 3)], dic=4)
    assert dbc.blast(fluxo) == base[:3] + base[0:2]


@pytest.mark.parametrize("comp", [3, 4, 5, 9, 10, 11, 17, 24, 25, 40, 72, 136, 263, 264, 400, 518])
def test_todos_os_intervalos_de_comprimento(comp):
    base = bytes(range(1, 10))
    esperado = bytearray(base)
    for _ in range(comp):
        esperado.append(esperado[-9])
    fluxo = ref.montar([("L", b) for b in base] + [("M", comp, 9)], dic=4)
    assert dbc.blast(fluxo) == bytes(esperado)


@pytest.mark.parametrize("dic", [4, 5, 6])
def test_distancias_minima_e_maxima_do_dicionario(dic):
    janela = 64 << dic
    base = bytes((i * 7 + 3) % 251 for i in range(janela))
    for dist in (1, 2, 1 << dic, (1 << dic) + 1, janela):
        fluxo = ref.montar([("L", b) for b in base] + [("M", 5, dist)], dic=dic)
        saida = dbc.blast(fluxo)
        assert saida[:janela] == base
        inicio = janela - dist
        assert saida[janela:] == (base[inicio:] * 5)[:5]


# ---------------------------------------------------------------- erros

def test_distancia_maior_que_a_saida_e_rejeitada():
    with pytest.raises(ValueError, match="distancia invalida"):
        dbc.blast(ref.montar([("M", 3, 1)]))
    with pytest.raises(ValueError, match="distancia invalida"):
        dbc.blast(ref.montar([("L", 1), ("L", 2), ("M", 4, 3)]))


@pytest.mark.parametrize("lit", [0, 1])
def test_fluxo_truncado_em_qualquer_ponto_e_rejeitado(lit):
    dados = b"ABCABCABC" * 5 + bytes(range(30))
    fluxo = ref.comprimir(dados, lit=lit)
    assert dbc.blast(fluxo) == dados
    for corte in range(2, len(fluxo)):
        with pytest.raises(ValueError):
            dbc.blast(fluxo[:corte])


def test_fluxo_sem_marcador_de_fim_e_rejeitado():
    with pytest.raises(ValueError, match="incompleto"):
        dbc.blast(ref.montar([("L", 65), ("L", 66)], fim=False))


def test_codigo_de_huffman_invalido_e_rejeitado(monkeypatch):
    # As tabelas reais são códigos completos; uma tabela com lacuna simula dado corrompido.
    vazia = [0] * len(dbc._T_LEN)
    monkeypatch.setattr(dbc, "_T_LEN", vazia)
    with pytest.raises(ValueError, match="codigo invalido"):
        dbc.blast(VETOR_ADLER)


def test_codigo_de_distancia_invalido_e_rejeitado(monkeypatch):
    monkeypatch.setattr(dbc, "_T_DIST", [0] * len(dbc._T_DIST))
    with pytest.raises(ValueError, match="codigo invalido"):
        dbc.blast(VETOR_ADLER)


def test_codigo_de_literal_invalido_e_rejeitado(monkeypatch):
    monkeypatch.setattr(dbc, "_T_LIT", [0] * len(dbc._T_LIT))
    with pytest.raises(ValueError, match="codigo invalido"):
        dbc.blast(ref.montar([("L", 65)], lit=1))


def test_decodificador_lento_rejeita_codigo_fora_da_tabela():
    # Tabela incompleta construída à mão: só o código "0" (invertido: bit 1) existe.
    tabela = ([0, 1] + [0] * 14, [5] + [0] * 15)
    leitor = dbc._Bits(bytes([0b00000000, 0xFF]), 0)
    with pytest.raises(ValueError, match="codigo invalido"):
        leitor.decode(tabela)


def test_leitor_de_bits_levanta_ao_passar_do_fim():
    leitor = dbc._Bits(b"\x01", 0)
    leitor.bits(8)
    with pytest.raises(IndexError):
        leitor.bits(1)


def test_cabecalho_de_compactacao_invalido_apos_posicao_inicial():
    with pytest.raises(ValueError, match="cabecalho"):
        dbc.blast(b"\x00\x00\x02\x04", 2)


# ---------------------------------------------------------------- DBC completo

def _como_dbc(dbf, **opcoes):
    """Monta um .dbc: cabeçalho do DBF, 4 bytes de CRC e o corpo compactado."""
    tam_cab = struct.unpack("<H", dbf[8:10])[0]
    return dbf[:tam_cab] + b"\x00\x00\x00\x00" + ref.comprimir(dbf[tam_cab:], **opcoes)


CAMPOS = [("SEXO", "C", 1), ("IDADE", "C", 3), ("CODMUNRES", "C", 6), ("CAUSABAS", "C", 4)]
REGISTROS = [
    ("1", "400", "120001", "I219"), ("2", "405", "120001", "X950"),
    ("1", "400", "120001", "C349"), ("2", "430", "120040", "J189"),
    ("9", "400", "120001", "I10"), ("1", "999", "120001", "I10"),
] * 25


@pytest.mark.parametrize("lit,dic", [(0, 4), (1, 4), (1, 6)])
def test_dbc_para_dbf_recupera_o_dbf_original(lit, dic):
    dbf = dbf_minimo(CAMPOS, REGISTROS)
    assert dbc.dbc_para_dbf(_como_dbc(dbf, lit=lit, dic=dic)) == dbf


def test_dbc_completo_alimenta_a_contagem_de_obitos():
    dbf = dbf_minimo(CAMPOS, REGISTROS)
    direta, ign_direta = contar_obitos(dbf)
    via_dbc, ign_dbc = contar_obitos(dbc.dbc_para_dbf(_como_dbc(dbf, lit=1)))
    assert via_dbc == direta and ign_dbc == ign_direta
    assert direta[("120001", "1", 0)] == 25 * 2  # dois registros "1/400/120001" por bloco de 6
    assert ign_direta == {"total": 150, "sexo": 25, "idade": 25, "municipio": 0}


def test_dbc_truncado_ou_adulterado_e_rejeitado():
    dbf = dbf_minimo(CAMPOS, REGISTROS)
    bruto = _como_dbc(dbf)
    with pytest.raises(ValueError):
        dbc.dbc_para_dbf(bruto[:-3])
    tam_cab = struct.unpack("<H", dbf[8:10])[0]
    ruim = bytearray(bruto)
    ruim[tam_cab + 4] = 7  # byte do tipo de literal inválido
    with pytest.raises(ValueError, match="cabecalho"):
        dbc.dbc_para_dbf(bytes(ruim))


def test_dbc_com_cabecalho_maior_que_o_arquivo_e_rejeitado():
    bruto = bytearray(40)
    struct.pack_into("<H", bruto, 8, 500)
    with pytest.raises(ValueError, match="dados curtos"):
        dbc.dbc_para_dbf(bytes(bruto))


def test_dbc_menor_que_o_cabecalho_minimo_levanta_erro_de_estrutura():
    with pytest.raises(ValueError, match="DBC"):
        dbc.dbc_para_dbf(b"\x03\x00\x00")


# ---------------------------------------------------------------- DBF malformado

def test_ler_dbf_rejeita_cabecalho_curto():
    with pytest.raises(ValueError, match="DBF"):
        dbc.ler_dbf(b"\x03" * 6)


def test_ler_dbf_com_varios_campos_calcula_posicoes_e_tamanho_do_registro():
    dbf = dbf_minimo([("A", "C", 2), ("B", "N", 5), ("C", "C", 1)], [("xx", "00042", "z")])
    n, tam_cab, tam_reg, cols = dbc.ler_dbf(dbf)
    assert (n, tam_reg) == (1, 1 + 2 + 5 + 1)
    assert cols == [("A", 1, 3), ("B", 3, 8), ("C", 8, 9)]
    registro = dbf[tam_cab:tam_cab + tam_reg]
    assert registro[3:8] == b"00042"


def test_ler_dbf_sem_terminador_de_descritores_da_erro_claro():
    dbf = dbf_minimo([("A", "C", 2)], [])
    cortado = dbf[:40]  # termina no meio do descritor, antes de 0x0D
    with pytest.raises(ValueError, match="DBF"):
        dbc.ler_dbf(cortado)


def test_ler_dbf_nome_de_campo_com_terminador_nulo_e_latin1():
    dbf = bytearray(dbf_minimo([("NOME", "C", 3)], [("abc",)]))
    dbf[32:43] = "CÓD".encode("latin-1").ljust(11, b"\x00")
    assert dbc.ler_dbf(bytes(dbf))[3] == [("CÓD", 1, 4)]
