"""Erros previsíveis na linha de comando: frase clara em português, sem traceback."""
import logging
import subprocess
import sys
import warnings

import pytest

from mosaico_sus import __main__ as cli
from mosaico_sus import datasus, expectativa
from mosaico_sus.erros import executar

BASE = ["--uf", "AC", "--anos", "2015-2019", "--nivel", "uf"]


def _mensagem(argv, capsys, main=cli.main):
    with pytest.raises(SystemExit) as saida:
        executar(main, argv)
    assert saida.value.code == 1
    texto = capsys.readouterr().err
    assert "Traceback" not in texto
    return texto


def _falhar(monkeypatch, erro):
    def falha(caminho, cache):
        raise erro

    monkeypatch.setattr(expectativa, "_ler_cache", falha)


def test_sem_internet(monkeypatch, tmp_path, capsys):
    _falhar(monkeypatch, datasus.ErroDownload("Falha ao baixar /x após 4 tentativas: timeout"))
    texto = _mensagem(BASE + ["--saida", str(tmp_path / "s.csv"), "--cache", str(tmp_path)], capsys)
    assert "Confira a internet" in texto


def test_ano_sem_dados(monkeypatch, tmp_path, capsys):
    _falhar(monkeypatch, datasus.ErroSemDados("arquivo não encontrado no DATASUS: DOAC2030"))
    texto = _mensagem(BASE + ["--saida", str(tmp_path / "s.csv"), "--cache", str(tmp_path)], capsys)
    assert "ainda não publicado" in texto and "DOAC2030" in texto


def test_uf_errada(tmp_path, capsys):
    argv = ["--uf", "XX", "--anos", "2015-2019", "--nivel", "uf", "--saida", str(tmp_path / "s.csv")]
    texto = _mensagem(argv, capsys)
    assert "UF inválida: XX" in texto and "sigla" in texto


def test_anos_mal_escritos(tmp_path, capsys):
    argv = ["--uf", "AC", "--anos", "2015a2019", "--nivel", "uf", "--saida", str(tmp_path / "s.csv")]
    assert "2015-2019" in _mensagem(argv, capsys)


def test_saida_aberta_no_excel_avisa_antes_de_baixar(monkeypatch, tmp_path, capsys):
    saida = tmp_path / "s.csv"
    saida.write_text("x")
    original = open

    def trancado(arquivo, modo="r", *a, **k):
        if str(arquivo) == str(saida) and "a" in modo:
            raise PermissionError(13, "negado", str(saida))
        return original(arquivo, modo, *a, **k)

    monkeypatch.setattr("builtins.open", trancado)
    _falhar(monkeypatch, AssertionError("não deveria baixar nada"))
    assert "Excel" in _mensagem(BASE + ["--saida", str(saida)], capsys)


def test_pasta_de_saida_que_nao_existe(tmp_path, capsys):
    texto = _mensagem(BASE + ["--saida", str(tmp_path / "nao" / "s.csv")], capsys)
    assert "pasta" in texto


def test_interrompido(monkeypatch, tmp_path, capsys):
    _falhar(monkeypatch, KeyboardInterrupt())
    assert "Interrompido" in _mensagem(BASE + ["--saida", str(tmp_path / "s.csv")], capsys)


def test_avisos_e_progresso_saem_no_erro_padrao(capsys):
    def main(argv):
        logging.getLogger("mosaico_sus.progresso").info("Baixando óbitos (SIM) AC 2015...")
        warnings.warn("cobertura: faltam dados", UserWarning)

    with warnings.catch_warnings():
        warnings.simplefilter("always")
        executar(main, [])
    saida = capsys.readouterr()
    assert saida.out == ""
    assert "Baixando óbitos (SIM) AC 2015..." in saida.err
    assert "Aviso: cobertura: faltam dados" in saida.err


@pytest.mark.parametrize("modulo", ["mosaico_sus", "mosaico_sus.comparar", "mosaico_sus.desigualdade",
                                    "mosaico_sus.espacial", "mosaico_sus.plausibilidade"])
def test_todo_comando_usa_o_tratamento_de_erros(modulo, tmp_path):
    ausente = str(tmp_path / "nao_existe.csv")
    saida = str(tmp_path / "s.csv")
    argv = {
        "mosaico_sus": ["--uf", "XX", "--anos", "2019", "--nivel", "uf", "--saida", saida],
        "mosaico_sus.comparar": ["--entrada", ausente, "--referencia", "12", "--saida", saida],
        "mosaico_sus.desigualdade": ["indices", "--entrada", ausente, "--saida", saida],
        "mosaico_sus.espacial": ["--entrada", ausente, "--campo", "e0", "--saida", saida],
        "mosaico_sus.plausibilidade": ["--entrada", ausente, "--saida", saida],
    }[modulo]
    processo = subprocess.run([sys.executable, "-m", modulo] + argv, capture_output=True, timeout=60)
    assert processo.returncode == 1
    assert b"Erro: " in processo.stderr and b"Traceback" not in processo.stderr
