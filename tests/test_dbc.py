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
        blast(b"\\x00")
    with pytest.raises(ValueError, match="cabecalho"):
        blast(b"\\x02\\x04")
    with pytest.raises(ValueError, match="cabecalho"):
        blast(b"\\x00\\x03")
    with pytest.raises(ValueError, match="cabecalho"):
        blast(b"\\x00\\x07")


def test_blast_detecta_fluxo_literal_truncado():
    import pytest
    from mosaico_sus.dbc import blast

    # Cabeçalho válido sem Huffman para literais; o fluxo termina antes do
    # marcador final obrigatório e não pode ser aceito como DBF íntegro.
    with pytest.raises(ValueError, match="incompleto"):
        blast(b"\\x00\\x04")


def test_le_dbf_rejeita_descritor_sem_terminador():
    import pytest
    from mosaico_sus.dbc import ler_dbf

    dados = bytearray(dbf_minimo([("COD", "C", 6)], [("123456",)]))
    dados[32 + 32] = 0x00
    with pytest.raises((IndexError, struct.error, ValueError)):
        ler_dbf(bytes(dados))
