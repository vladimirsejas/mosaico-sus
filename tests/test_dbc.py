import struct


def dbf_minimo(campos, registros):
    """Monta um DBF pequeno em memória para os testes."""
    descritores = b""
    for nome, tipo, tamanho in campos:
        descritores += nome.encode("ascii").ljust(11, b"\0")
        descritores += tipo.encode("ascii")
        descritores += bytes(4)
        descritores += bytes([tamanho, 0])
        descritores += bytes(14)
    tam_cab = 32 + len(descritores) + 1
    tam_reg = 1 + sum(c[2] for c in campos)
    corpo = b"".join(
        b" " + b"".join(v.encode("ascii").ljust(t, b" ")[:t] for v, (_, _, t) in zip(r, campos))
        for r in registros
    )
    cab = bytearray(32)
    cab[0] = 3
    struct.pack_into("<IHH", cab, 4, len(registros), tam_cab, tam_reg)
    return bytes(cab) + descritores + b"\r" + corpo + b"\x1a"


def test_le_dbf_montado_no_teste():
    from mosaico_sus.dbc import ler_dbf
    dados = dbf_minimo([("COD", "C", 6), ("N", "N", 3)], [("123456", "007")])
    n, cab, reg, colunas = ler_dbf(dados)
    assert (n, cab, reg) == (1, 32 + 2 * 32 + 1, 10)
    assert colunas == [("COD", 1, 7), ("N", 7, 10)]
    assert dados[cab + 1:cab + 7] == b"123456"


def test_blast_rejeita_entrada_curta_e_cabecalho_invalido():
    import pytest
    from mosaico_sus.dbc import blast

    with pytest.raises(ValueError, match="dados curtos"):
        blast(b"")
    with pytest.raises(ValueError, match="dados curtos"):
        blast(b"\x00")
    with pytest.raises(ValueError, match="cabecalho"):
        blast(b"\x02\x04")
    with pytest.raises(ValueError, match="cabecalho"):
        blast(b"\x00\x03")
    with pytest.raises(ValueError, match="cabecalho"):
        blast(b"\x00\x07")


def test_blast_detecta_fluxo_literal_truncado():
    import pytest
    from mosaico_sus.dbc import blast

    with pytest.raises(ValueError, match="incompleto"):
        blast(b"\x00\x04")


def test_le_dbf_rejeita_descritor_sem_terminador():
    import pytest
    from mosaico_sus.dbc import ler_dbf

    dados = bytearray(dbf_minimo([("COD", "C", 6)], [("123456",)]))
    dados[32 + 32] = 0x00
    with pytest.raises((IndexError, struct.error, ValueError)):
        ler_dbf(bytes(dados))


def test_bits_le_e_consume_bits_na_ordem_little_endian():
    from mosaico_sus.dbc import _Bits

    leitor = _Bits(bytes([0b11010110, 0b00000011]), 0)
    assert leitor.bits(3) == 0b110
    assert leitor.bits(4) == 0b1010
    assert leitor.bits(3) == 0b111


def test_bits_decode_retorna_simbolo_huffman_quando_codigo_e_valido():
    from mosaico_sus.dbc import _Bits, _LIT

    leitor = _Bits(bytes(16), 0)
    simbolo = leitor.decode(_LIT)
    assert 0 <= simbolo <= 255


def test_dbc_para_dbf_preserva_cabecalho_e_anexa_bloco_descompactado(monkeypatch):
    import mosaico_sus.dbc as dbc

    bruto = bytearray(20)
    struct.pack_into("<H", bruto, 8, 12)
    monkeypatch.setattr(dbc, "blast", lambda dados, pos: b"REGISTROS")
    resultado = dbc.dbc_para_dbf(bytes(bruto))
    assert resultado == bytes(bruto[:12]) + b"REGISTROS"


def test_ler_dbf_identifica_campos_sem_registros():
    from mosaico_sus.dbc import ler_dbf

    dados = dbf_minimo([("COD", "C", 6)], [])
    n, cab, reg, colunas = ler_dbf(dados)
    assert n == 0
    assert reg == 7
    assert colunas == [("COD", 1, 7)]


def test_blast_literal_e_marcador_de_fim_com_tabelas_controladas(monkeypatch):
    import mosaico_sus.dbc as dbc

    # Tabela sintética: qualquer código de 15 bits representa o marcador.
    # O teste exercita o caminho de literal e o encerramento do fluxo, sem
    # fingir que substitui um arquivo DBC real de referência.
    monkeypatch.setattr(dbc, "_T_LEN", [(15 << 4) | 15] * (1 << 15))
    monkeypatch.setattr(dbc, "_M_LEN", (1 << 15) - 1)
    base = list(dbc._BASE)
    extra = list(dbc._EXTRA)
    base[15] = 519
    extra[15] = 8
    monkeypatch.setattr(dbc, "_BASE", base)
    monkeypatch.setattr(dbc, "_EXTRA", extra)

    assert dbc.blast(bytes([0, 4, 1])) == b""
    assert dbc.blast(bytes([0, 4, 0, 1])) == b"\x00"
