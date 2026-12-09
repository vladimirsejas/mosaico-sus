"""Codificador PKWARE DCL ("implode") de referência, só para os testes.

Gera fluxos BLAST válidos e conhecidos para verificar o decodificador de
mosaico_sus.dbc. Foi escrito a partir da especificação do formato, e não
reaproveita as tabelas de consulta do decodificador:

* byte 0: 0 = literais de 8 bits; 1 = literais com código de Huffman;
* byte 1: 4, 5 ou 6 = bits do dicionário (janela de 1024, 2048 ou 4096);
* depois, bits na ordem do menos significativo: bit 0 = literal, bit 1 =
  par (comprimento, distância); o comprimento 519 é o marcador de fim;
* códigos de Huffman canônicos (do comprimento mais curto ao mais longo e,
  dentro do mesmo comprimento, pelo símbolo), gravados bit a bit com o bit
  invertido, do mais significativo para o menos significativo.

Apenas as listas de comprimentos de código (as tabelas do próprio formato)
são importadas do módulo testado; a conferência de que elas formam códigos
completos é feita à parte, em test_dbc_blast.py.
"""
from mosaico_sus import dbc

BASE = [3, 2, 4, 5, 6, 7, 8, 9, 10, 12, 16, 24, 40, 72, 136, 264]
EXTRA = [0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8]
FIM = 519
COMP_MAX = 518


def comprimentos(rep, n):
    """Expande a lista (repetições << 4 | comprimento) em um comprimento por símbolo."""
    saida = []
    for b in rep:
        saida += [b & 15] * ((b >> 4) + 1)
    assert len(saida) == n
    return saida


def codigos(rep, n):
    """Códigos canônicos: símbolo -> (código, comprimento)."""
    comp = comprimentos(rep, n)
    tabela, codigo = {}, 0
    for L in range(1, 16):
        for simbolo in range(n):
            if comp[simbolo] == L:
                tabela[simbolo] = (codigo, L)
                codigo += 1
        codigo <<= 1
    return tabela


LIT = codigos(dbc._LITLEN, 256)
LEN = codigos(dbc._LENLEN, 16)
DIST = codigos(dbc._DISTLEN, 64)


class Escritor:
    def __init__(self):
        self.bits = []

    def valor(self, v, n):
        for i in range(n):
            self.bits.append((v >> i) & 1)

    def huffman(self, tabela, simbolo):
        codigo, L = tabela[simbolo]
        for i in range(L - 1, -1, -1):
            self.bits.append(((codigo >> i) & 1) ^ 1)

    def bytes(self):
        bits = self.bits + [0] * (-len(self.bits) % 8)
        return bytes(sum(bits[i + k] << k for k in range(8)) for i in range(0, len(bits), 8))


def _simbolo_comprimento(comp):
    """Símbolo cujo intervalo [BASE, BASE + 2**EXTRA) contém o comprimento.

    BASE não é monotônica (o símbolo 1 vale 2 e o símbolo 0 vale 3), então a
    busca é pelo intervalo exato.
    """
    for s in range(16):
        if BASE[s] <= comp < BASE[s] + (1 << EXTRA[s]):
            return s
    raise ValueError(comp)


def montar(tokens, lit=0, dic=4, fim=True):
    """Monta o fluxo a partir de ("L", byte), ("M", comprimento, distância) e o fim."""
    e = Escritor()
    for t in tokens:
        if t[0] == "L":
            e.valor(0, 1)
            if lit:
                e.huffman(LIT, t[1])
            else:
                e.valor(t[1], 8)
        else:
            _, comp, dist = t
            e.valor(1, 1)
            s = _simbolo_comprimento(comp)
            e.huffman(LEN, s)
            e.valor(comp - BASE[s], EXTRA[s])
            sh = 2 if comp == 2 else dic
            e.huffman(DIST, (dist - 1) >> sh)
            e.valor((dist - 1) & ((1 << sh) - 1), sh)
    if fim:
        e.valor(1, 1)
        s = _simbolo_comprimento(FIM)
        e.huffman(LEN, s)
        e.valor(FIM - BASE[s], EXTRA[s])
    return bytes([lit, dic]) + e.bytes()


def distancia_maxima(comp, dic):
    return 256 if comp == 2 else 64 << dic


def tokenizar(dados, dic=4):
    """Escolhe, de forma gulosa, o par mais longo (e mais próximo) em cada posição."""
    tokens, i, n = [], 0, len(dados)
    posicoes = {}
    while i < n:
        melhor = (0, 0)
        for j in reversed(posicoes.get(dados[i], [])):
            d = i - j
            if d > (64 << dic):
                break
            comp = 0
            while i + comp < n and comp < COMP_MAX and dados[i + comp] == dados[i + comp - d]:
                comp += 1
            if comp >= 2 and d <= distancia_maxima(comp, dic) and comp > melhor[0]:
                melhor = (comp, d)
                if comp == COMP_MAX:
                    break
        if melhor[0]:
            tokens.append(("M",) + melhor)
            avanco = melhor[0]
        else:
            tokens.append(("L", dados[i]))
            avanco = 1
        for k in range(i, i + avanco):
            posicoes.setdefault(dados[k], []).append(k)
        i += avanco
    return tokens


def comprimir(dados, lit=0, dic=4):
    return montar(tokenizar(bytes(dados), dic), lit, dic)
