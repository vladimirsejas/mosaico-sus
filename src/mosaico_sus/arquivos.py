"""Gravação segura no cache, inclusive com duas execuções ao mesmo tempo."""

import os
import tempfile
import time
from pathlib import Path


def gravar_atomico(destino, conteudo, tentativas=10):
    """Grava bytes num temporário de nome único e só então renomeia para destino.

    Uma interrupção não deixa arquivo pela metade. No Windows a troca falha
    enquanto outra execução lê o destino: tenta de novo e, se o destino já
    tem o mesmo conteúdo, fica com ele.
    """
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    descritor, temporario = tempfile.mkstemp(prefix=destino.name + ".", suffix=".tmp",
                                             dir=str(destino.parent))
    try:
        with os.fdopen(descritor, "wb") as arquivo:
            arquivo.write(conteudo)
        for tentativa in range(1, tentativas + 1):
            try:
                os.replace(temporario, str(destino))
                return
            except PermissionError:
                try:
                    if destino.read_bytes() == conteudo:
                        return
                except OSError:
                    pass
                if tentativa == tentativas:
                    raise
                time.sleep(0.05 * tentativa)
    finally:
        try:
            os.remove(temporario)
        except OSError:
            pass
