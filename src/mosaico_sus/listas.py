"""Leitura conferida das listas que vêm com o pacote (pasta dados/).

Cada lista tem o SHA-256 esperado no código: um arquivo alterado ou cortado é
recusado em vez de mudar os resultados em silêncio. O fim de linha não conta,
porque o Git pode trocá-lo no Windows. Ao atualizar uma lista de propósito,
atualize também o SHA-256 no módulo que a lê.
"""

import hashlib
import io


def ler_lista(caminho, esperado):
    """Texto de uma lista do pacote; ValueError se o conteúdo não for o esperado."""
    with open(caminho, "rb") as arquivo:
        conteudo = arquivo.read().replace(b"\r\n", b"\n")
    if hashlib.sha256(conteudo).hexdigest() != esperado:
        raise ValueError("a lista %s foi alterada ou está incompleta; reinstale o pacote"
                         % caminho)
    return io.StringIO(conteudo.decode("utf-8-sig"))
