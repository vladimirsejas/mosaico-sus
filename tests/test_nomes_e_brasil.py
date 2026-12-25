"""Coluna nome nos resultados e --uf BR na linha de comando."""

import pytest

from mosaico_sus import __main__ as cli
from mosaico_sus.expectativa import COD_UF
from mosaico_sus.territorio import SIGLAS_UF, _identificacao, agregar


def test_siglas_conferem_com_os_codigos():
    assert SIGLAS_UF == {codigo: sigla for sigla, codigo in COD_UF.items()}


def test_identificacao_por_nivel():
    cadastro = {"120040": {"uf": "12", "nome": "Rio Branco"}, "120010": {"uf": "12"}}
    assert _identificacao("municipio", "120040", cadastro)["nome"] == "Rio Branco"
    assert "nome" not in _identificacao("municipio", "120010", cadastro)
    assert _identificacao("uf", "12", cadastro)["nome"] == "AC"
    assert "nome" not in _identificacao("brasil", "BR", cadastro)
    assert list(_identificacao("municipio", "120040", cadastro)) == ["nivel", "codigo", "nome"]


def test_nome_entra_na_linha_sem_mudar_os_numeros():
    contagens = {("120040", "1", g): 30 for g in range(18)}
    populacao = {("120040", "1"): [1000.0] * 18}
    sem = agregar(contagens, populacao, {"120040": {"uf": "12", "micro": "12004"}}, "municipio")[0]
    com = agregar(contagens, populacao, {"120040": {"uf": "12", "micro": "12004", "nome": "Rio Branco"}},
                  "municipio")[0]
    assert com.pop("nome") == "Rio Branco"
    assert com == sem


def _cadmun(nome):
    """DBF mínimo do CADMUN com um município."""
    colunas = [("MUNCOD", 7), ("UFCOD", 2), ("MICROCOD", 5), ("MUNNOME", 50)]
    tam_reg = 1 + sum(t for _, t in colunas)
    tam_cab = 32 + 32 * len(colunas) + 1
    cabecalho = bytearray(32)
    cabecalho[0] = 3
    cabecalho[4:8] = (1).to_bytes(4, "little")
    cabecalho[8:10] = tam_cab.to_bytes(2, "little")
    cabecalho[10:12] = tam_reg.to_bytes(2, "little")
    for coluna, tamanho in colunas:
        campo = bytearray(32)
        campo[:len(coluna)] = coluna.encode()
        campo[11] = ord("C")
        campo[16] = tamanho
        cabecalho += campo
    valores = [b"3550308", b"35", b"35061", nome.encode("cp850").ljust(50)]
    return bytes(cabecalho) + b"\r" + b" " + b"".join(valores)


def test_nome_com_acento_vem_certo_do_cadmun():
    from mosaico_sus.datasus import ler_cadmun

    assert ler_cadmun(_cadmun("São Paulo"))["355030"]["nome"] == "São Paulo"


def test_uf_br_pede_as_27(monkeypatch, tmp_path):
    pedidas = []

    def falso(ufs, anos, nivel, sexo=None, **opcoes):
        pedidas.extend(ufs)
        return [{"codigo": "BR"}]

    monkeypatch.setattr(cli, "expectativa_de_vida", falso)
    cli.main(["--uf", "br", "--anos", "2022-2024", "--nivel", "brasil", "--saida", str(tmp_path / "a.csv")])
    assert sorted(pedidas) == sorted(COD_UF) and len(pedidas) == 27


def test_uf_br_nao_se_mistura_com_outras(tmp_path, capsys):
    with pytest.raises(SystemExit):
        cli.main(["--uf", "BR", "AC", "--anos", "2022-2024", "--nivel", "uf", "--saida", str(tmp_path / "a.csv")])
    assert "já inclui todas" in capsys.readouterr().err
