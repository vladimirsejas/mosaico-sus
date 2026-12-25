"""Etapa 2: DBF, DBC e ZIP incompletos ou incoerentes são rejeitados."""
import io
import struct
import zipfile

import pytest

from test_dbc import dbf_minimo
from mosaico_sus.datasus import conferir_dbf, contar_obitos, ler_cadmun, ler_populacao
from mosaico_sus.dbc import dbc_para_dbf

SIM = [("SEXO", "C", 1), ("IDADE", "C", 3), ("CODMUNRES", "C", 6)]
POP = [("COD_MUN", "C", 6), ("SEXO", "C", 1), ("IDADE", "N", 3), ("POP", "N", 8)]
CAD = [("MUNCOD", "C", 6), ("UFCOD", "C", 2), ("MICROCOD", "C", 4)]


def _zip(dbf):
    saida = io.BytesIO()
    with zipfile.ZipFile(saida, "w") as arquivo:
        arquivo.writestr("POP.dbf", dbf)
    return saida.getvalue()


def _leitores():
    return [
        (dbf_minimo(SIM, [("1", "450", "120040")] * 3), contar_obitos),
        (dbf_minimo(POP, [("120040", "1", "30", "100")] * 3), lambda d: ler_populacao(_zip(d))),
        (dbf_minimo(CAD, [("120040", "12", "1200")] * 3), ler_cadmun),
    ]


def _mudar(dbf, posicao, formato, valor):
    novo = bytearray(dbf)
    struct.pack_into(formato, novo, posicao, valor)
    return bytes(novo)


DANOS = {
    "registro cortado": lambda d: d[:-6],
    "cabecalho cortado": lambda d: d[:20],
    "so o cabecalho fixo": lambda d: d[:40],
    "contagem menor que o conteudo": lambda d: _mudar(d, 4, "<I", 1),
    "contagem maior que o conteudo": lambda d: _mudar(d, 4, "<I", 9),
    "tamanho de registro incompativel": lambda d: _mudar(d, 10, "<H", struct.unpack_from("<H", d, 10)[0] - 1),
    "tamanho de cabecalho zero": lambda d: _mudar(d, 8, "<H", 0),
    "sem terminador dos campos": lambda d: d[:32] + d[32:].replace(b"\r", b"\x00"),
    "marca de registro invalida": lambda d: d.replace(b"\r ", b"\r#"),
}


@pytest.mark.parametrize("indice", range(3), ids=["SIM", "POPSVS", "CADMUN"])
def test_arquivo_valido_e_aceito(indice):
    dados, ler = _leitores()[indice]
    assert ler(dados)
    assert ler(dados[:-1])  # sem o marcador de fim 0x1A


@pytest.mark.parametrize("dano", DANOS)
@pytest.mark.parametrize("indice", range(3), ids=["SIM", "POPSVS", "CADMUN"])
def test_arquivo_danificado_e_recusado(indice, dano):
    dados, ler = _leitores()[indice]
    with pytest.raises(ValueError, match="DBF"):
        ler(DANOS[dano](dados))
    with pytest.raises(ValueError, match="DBF"):
        conferir_dbf(DANOS[dano](dados))


@pytest.mark.parametrize("bruto", [b"", b"123", bytes(9), bytes(40)])
def test_dbc_truncado_da_erro_claro(bruto):
    with pytest.raises(ValueError, match="DBC"):
        dbc_para_dbf(bruto)


def test_zip_truncado_da_erro_claro():
    inteiro = _zip(dbf_minimo(POP, [("120040", "1", "30", "100")]))
    with pytest.raises(ValueError, match="ZIP"):
        ler_populacao(inteiro[:-30])
