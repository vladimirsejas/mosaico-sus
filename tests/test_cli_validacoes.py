import pytest

from mosaico_sus.__main__ import main


BASE = ["--uf", "AC", "--anos", "2015", "--nivel", "municipio", "--saida", "saida.csv"]


@pytest.mark.parametrize("extras, mensagem", [
    (["--nivel", "porte"], "porte só funciona"),
    (["--taxa"], "--taxa precisa de --causa"),
    (["--pib", "--qualidade"], "use só uma"),
    (["--qualidade", "--causa", "homicidios"], "--qualidade não aceita"),
    (["--decomposicao", "--causa", "homicidios"], "--decomposicao não aceita"),
    (["--pib", "--sexo", "1"], "--pib e --estrutura-etaria não aceitam"),
    (["--urbanizacao", "--sexo", "1"], "--urbanizacao não aceita"),
    (["--ano-inicial", "2015", "--ano-final", "2019"], "use --anos ou"),
])
def test_cli_rejeita_combinacoes_incompativeis(extras, mensagem):
    args = list(BASE)
    if "--nivel" in extras:
        args[args.index("--nivel") + 1] = extras[extras.index("--nivel") + 1]
        extras = [x for x in extras if x not in ("--nivel", "porte")]
    with pytest.raises(SystemExit):
        main(args + extras)


def test_cli_exige_periodo():
    args = ["--uf", "AC", "--nivel", "municipio", "--saida", "saida.csv"]
    with pytest.raises(SystemExit):
        main(args)


def test_cli_rejeita_dois_formatos_de_periodo():
    args = BASE + ["--ano-inicial", "2015", "--ano-final", "2019"]
    with pytest.raises(SystemExit):
        main(args)


def test_gravar_rejeita_resultado_vazio(tmp_path):
    from argparse import Namespace
    from mosaico_sus.__main__ import _gravar

    args = Namespace(incluir_periodos_incompletos=False, saida=str(tmp_path / "vazio.csv"), json=None)
    with pytest.raises(SystemExit, match="Nenhum resultado calculável"):
        _gravar([], args)
