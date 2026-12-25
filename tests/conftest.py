"""Testes marcados com "rede" são pulados, com aviso, quando o servidor não responde."""
import socket
from functools import lru_cache

import pytest

FTP_DATASUS = ("ftp.datasus.gov.br", 21)


@lru_cache(maxsize=None)
def _responde(servidor, porta):
    try:
        with socket.create_connection((servidor, porta), timeout=8):
            return True
    except OSError:
        return False


def pytest_runtest_setup(item):
    """@pytest.mark.rede("host", ...) lista os servidores; sem nomes, o FTP do DATASUS."""
    marca = item.get_closest_marker("rede")
    if marca is None:
        return
    servidores = [(h, 443) for h in marca.args] or [FTP_DATASUS]
    fora = [host for host, porta in servidores if not _responde(host, porta)]
    if fora:
        pytest.skip("sem acesso a %s: teste com dados reais NÃO executado" % ", ".join(fora))
