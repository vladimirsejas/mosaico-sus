"""Linha de comando: erros previsíveis viram uma frase clara; progresso no erro padrão.

Vale só para os comandos (python -m ...). Quem usa a biblioteca continua
recebendo as exceções. Com a variável de ambiente MOSAICO_DEBUG=1 o
traceback volta a aparecer.
"""

import logging
import os
import sys
import warnings

from .datasus import ErroDownload, ErroSemDados

OPCOES_DE_SAIDA = ("--saida", "--json", "--metadados", "--serie")


def conferir_saidas(argv):
    """Falha antes de baixar qualquer coisa se um arquivo de saída não puder ser gravado."""
    for i, item in enumerate(argv):
        opcao, igual, valor = item.partition("=")
        if opcao not in OPCOES_DE_SAIDA:
            continue
        if not igual:
            valor = argv[i + 1] if i + 1 < len(argv) else ""
        if not valor:
            continue
        pasta = os.path.dirname(os.path.abspath(valor))
        if not os.path.isdir(pasta):
            raise FileNotFoundError(2, "pasta inexistente", pasta)
        if os.path.exists(valor):
            with open(valor, "a"):
                pass


def mensagem(erro):
    """Frase em português para um erro previsível."""
    if isinstance(erro, ErroSemDados):
        return ("o servidor não tem um dos arquivos pedidos (ano ainda não publicado ou fora "
                "da série). Escolha anos anteriores em --anos. Detalhe: %s" % erro)
    if isinstance(erro, ErroDownload):
        return ("não consegui baixar os dados. Confira a internet e rode o mesmo comando de "
                "novo; o que já foi baixado fica guardado. Detalhe: %s" % erro)
    if isinstance(erro, PermissionError):
        return ("sem permissão para abrir %s. Se o arquivo está aberto no Excel, feche-o e rode "
                "de novo, ou use outro nome." % (erro.filename or "o arquivo"))
    if isinstance(erro, FileNotFoundError):
        return ("não encontrei o arquivo ou a pasta %s. Confira o caminho."
                % (erro.filename or ""))
    if isinstance(erro, OSError):
        return "problema de arquivo ou disco (confira o espaço livre). Detalhe: %s" % erro
    texto = str(erro)
    if "UF inválida" in texto:
        texto += ". Use a sigla de duas letras (por exemplo AC ou SP) ou BR."
    return texto


def _aviso(mensagem_, categoria, arquivo, linha, file=None, line=None):
    print("Aviso: %s" % mensagem_, file=sys.stderr)


def executar(main, argv=None):
    """Roda o main de um comando com mensagens claras; erro previsível sai com código 1."""
    argv = sys.argv[1:] if argv is None else list(argv)
    registro = logging.getLogger("mosaico_sus")
    saida = logging.StreamHandler(sys.stderr)
    nivel_anterior = registro.level
    registro.addHandler(saida)
    registro.setLevel(logging.INFO)
    mostrar_aviso = warnings.showwarning
    warnings.showwarning = _aviso
    try:
        conferir_saidas(argv)
        main(argv)
    except KeyboardInterrupt:
        print("Interrompido. Rode o mesmo comando de novo para continuar.", file=sys.stderr)
        raise SystemExit(1)
    except (ErroDownload, ErroSemDados, ValueError, OSError) as erro:
        if os.environ.get("MOSAICO_DEBUG"):
            raise
        print("Erro: " + mensagem(erro), file=sys.stderr)
        raise SystemExit(1)
    finally:
        warnings.showwarning = mostrar_aviso
        registro.removeHandler(saida)
        registro.setLevel(nivel_anterior)
