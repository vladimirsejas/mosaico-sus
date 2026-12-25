"""Descompactação DBC e leitura de arquivos DBF do DATASUS.

O algoritmo de descompactação foi portado de EXPVIDA/inventario_sim_ac.py.
"""

import struct

_LITLEN = [11, 124, 8, 7, 28, 7, 188, 13, 76, 4, 10, 8, 12, 10, 12, 10, 8, 23, 8, 9, 7, 6, 7, 8,
           7, 6, 55, 8, 23, 24, 12, 11, 7, 9, 11, 12, 6, 7, 22, 5, 7, 24, 6, 11, 9, 6, 7, 22, 7,
           11, 38, 7, 9, 8, 25, 11, 8, 11, 9, 12, 8, 12, 5, 38, 5, 38, 5, 11, 7, 5, 6, 21, 6, 10,
           53, 8, 7, 24, 10, 27, 44, 253, 253, 253, 252, 252, 252, 13, 12, 45, 12, 45, 12, 61, 12,
           45, 44, 173]
_LENLEN = [2, 35, 36, 53, 38, 23]
_DISTLEN = [2, 20, 53, 230, 247, 151, 248]
_BASE = [3, 2, 4, 5, 6, 7, 8, 9, 10, 12, 16, 24, 40, 72, 136, 264]
_EXTRA = [0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8]


def _construir(rep, n):
    comprimentos = []
    for b in rep:
        repete = (b >> 4) + 1
        comp = b & 15
        comprimentos.extend([comp] * repete)
    assert len(comprimentos) == n
    count = [0] * 16
    for c in comprimentos:
        count[c] += 1
    offs = [0] * 16
    for i in range(1, 15):
        offs[i + 1] = offs[i] + count[i]
    simbolos = [0] * n
    for s, c in enumerate(comprimentos):
        if c:
            simbolos[offs[c]] = s
            offs[c] += 1
    return count, simbolos


_LIT = _construir(_LITLEN, 256)
_LEN = _construir(_LENLEN, 16)
_DIST = _construir(_DISTLEN, 64)


class _Bits:
    def __init__(self, dados, pos):
        self.d, self.p, self.buf, self.cnt = dados, pos, 0, 0

    def bits(self, need):
        val = self.buf
        while self.cnt < need:
            val |= self.d[self.p] << self.cnt
            self.p += 1
            self.cnt += 8
        self.buf = val >> need
        self.cnt -= need
        return val & ((1 << need) - 1)

    def decode(self, tabela):
        count, simbolos = tabela
        code = first = index = 0
        for comp in range(1, 16):
            code |= self.bits(1) ^ 1
            c = count[comp]
            if code < first + c:
                return simbolos[index + (code - first)]
            index += c
            first = (first + c) << 1
            code <<= 1
        raise ValueError("codigo invalido")


# --- descompactacao rapida (mesmo metodo, com tabelas de consulta em vez de leitura bit a bit)
def _tabela_rapida(tab):
    count, simbolos = tab
    comp_max = max(L for L in range(1, 16) if count[L])
    entradas = []
    first = index = 0
    for L in range(1, 16):
        c = count[L]
        for k in range(c):
            cod = first + k
            sym = simbolos[index + k]
            padrao = 0
            for i in range(L):
                padrao |= (((cod >> (L - 1 - i)) & 1) ^ 1) << i
            entradas.append((padrao, L, sym))
        index += c
        first = (first + c) << 1
    tamanho = 1 << comp_max
    t = [0] * tamanho
    for padrao, L, sym in entradas:
        for alto in range(1 << (comp_max - L)):
            t[padrao | (alto << L)] = (sym << 4) | L
    return t, tamanho - 1


_T_LIT, _M_LIT = _tabela_rapida(_LIT)
_T_LEN, _M_LEN = _tabela_rapida(_LEN)
_T_DIST, _M_DIST = _tabela_rapida(_DIST)


def blast(dados, pos=0):
    data = bytes(dados[pos:])
    n = len(data)
    data += bytes(16)
    if n < 2:
        raise ValueError("dados curtos")
    lit, dic = data[0], data[1]
    if lit > 1 or dic < 4 or dic > 6:
        raise ValueError("cabecalho de compactacao invalido")
    TL, ML, TN, MN, TD, MD = _T_LIT, _M_LIT, _T_LEN, _M_LEN, _T_DIST, _M_DIST
    BASE, EXTRA = _BASE, _EXTRA
    out = bytearray()
    p = 2
    buf = 0
    cnt = 0
    try:
        while True:
            while cnt < 32:
                buf |= data[p] << cnt
                p += 1
                cnt += 8
            flag = buf & 1
            buf >>= 1
            cnt -= 1
            if flag:
                e = TN[buf & MN]
                L = e & 15
                if not L:
                    raise ValueError("codigo invalido")
                buf >>= L
                cnt -= L
                s = e >> 4
                ex = EXTRA[s]
                comp = BASE[s] + (buf & ((1 << ex) - 1))
                buf >>= ex
                cnt -= ex
                if comp == 519:
                    if p - (cnt >> 3) - 1 > n:
                        raise ValueError("fluxo compactado incompleto")
                    break
                sh = 2 if comp == 2 else dic
                while cnt < 32:
                    buf |= data[p] << cnt
                    p += 1
                    cnt += 8
                e = TD[buf & MD]
                L = e & 15
                if not L:
                    raise ValueError("codigo invalido")
                buf >>= L
                cnt -= L
                dist = ((e >> 4) << sh) + (buf & ((1 << sh) - 1)) + 1
                buf >>= sh
                cnt -= sh
                tam = len(out)
                if dist > tam:
                    raise ValueError("distancia invalida")
                ini = tam - dist
                if comp <= dist:
                    out += out[ini:ini + comp]
                else:
                    out += (out[ini:] * (comp // dist + 1))[:comp]
            else:
                if lit:
                    e = TL[buf & ML]
                    L = e & 15
                    if not L:
                        raise ValueError("codigo invalido")
                    buf >>= L
                    cnt -= L
                    out.append(e >> 4)
                else:
                    out.append(buf & 255)
                    buf >>= 8
                    cnt -= 8
    except IndexError:
        raise ValueError("fluxo compactado incompleto")
    return bytes(out)


def dbc_para_dbf(bruto):
    if len(bruto) < 10:
        raise ValueError("arquivo DBC incompleto: cabeçalho ausente")
    tam_cab = struct.unpack("<H", bruto[8:10])[0]
    try:
        return bruto[:tam_cab] + blast(bruto, tam_cab + 4)
    except ValueError as erro:
        raise ValueError("arquivo DBC incompleto ou corrompido: %s" % erro) from erro


def ler_dbf(dbf):
    """Cabeçalho do DBF: (registros, tamanho do cabeçalho, do registro, colunas).

    Recusa (ValueError) arquivos em que o cabeçalho não bate com o conteúdo:
    faltando ou sobrando registros, campos que não somam o tamanho do registro
    ou registros desalinhados. Depois do último registro só se aceita o
    marcador de fim de arquivo (0x1A).
    """
    if len(dbf) < 33:
        raise ValueError("arquivo DBF incompleto: cabeçalho ausente")
    n_reg, tam_cab, tam_reg = struct.unpack("<IHH", dbf[4:12])
    if tam_cab < 33 or tam_cab > len(dbf):
        raise ValueError("arquivo DBF incompleto ou com cabeçalho inválido")
    campos, p = [], 32
    while p < tam_cab and dbf[p] != 0x0D:
        if p + 32 > tam_cab:
            raise ValueError("cabeçalho do DBF inválido: descritor de campo cortado")
        nome = dbf[p:p + 11].split(b"\x00")[0].decode("latin-1")
        campos.append((nome, dbf[p + 16]))
        p += 32
    if p >= tam_cab:
        raise ValueError("cabeçalho do DBF inválido: sem o fim da lista de campos")
    pos, cols = 1, []
    for nome, tam in campos:
        cols.append((nome, pos, pos + tam))
        pos += tam
    if not campos or pos != tam_reg:
        raise ValueError("cabeçalho do DBF inválido: os campos não somam o tamanho do registro")
    fim = tam_cab + n_reg * tam_reg
    if len(dbf) < fim:
        raise ValueError("arquivo DBF incompleto: faltam registros")
    if dbf[fim:] not in (b"", b"\x1a"):
        raise ValueError("arquivo DBF incoerente: há mais dados do que o cabeçalho anuncia")
    if any(marca not in (0x20, 0x2A) for marca in dbf[tam_cab:fim:tam_reg]):
        raise ValueError("arquivo DBF corrompido: registros desalinhados")
    return n_reg, tam_cab, tam_reg, cols
