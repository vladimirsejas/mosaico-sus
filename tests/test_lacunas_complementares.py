"""Caminhos de erro e de borda dos módulos de uso geral (CLI, agregação, cache, qualidade).

Cada teste afirma um resultado ou uma mensagem concreta; não há asserções
vazias só para executar linhas.
"""
import gzip
import json
import math
import runpy
import sys
import warnings

import pytest

from mosaico_sus import __main__ as cli
from mosaico_sus import expectativa as exp
from mosaico_sus import incerteza
from mosaico_sus.idades import INICIO, NG
from mosaico_sus.qualidade import qualidade_do_registro
from mosaico_sus.tabua import _tabua_referencia, tabua_de_vida
from mosaico_sus.territorio import agregar
from sintetico_sus import MX, instalar, obitos_multicausa, unir

# ---------------------------------------------------------------- linha de comando

LINHAS = [{"nivel": "uf", "codigo": "12", "periodo": "2015-2019", "e0": 70.5}]


def rodar_cli(monkeypatch, tmp_path, capsys, alvo, argumentos):
    chamadas = []
    monkeypatch.setattr(cli, alvo, lambda *a, **k: chamadas.append((a, k)) or [dict(x) for x in LINHAS])
    saida = tmp_path / "s.csv"
    cli.main(["--uf", "AC", "--nivel", "uf", "--saida", str(saida)] + argumentos)
    assert saida.read_text(encoding="utf-8").splitlines()[1].startswith("uf;12;2015-2019")
    assert "Arquivo gravado: " + str(saida) in capsys.readouterr().out
    return chamadas


def test_roteamento_da_decomposicao_territorial(monkeypatch, tmp_path, capsys):
    (args, kwargs), = rodar_cli(monkeypatch, tmp_path, capsys, "decomposicao_territorial",
                                ["--anos", "2015-2019", "--decomposicao"])
    assert args == (["AC"], "2015-2019", "uf", "0")
    assert kwargs == {"pasta_cache": None, "periodos_incompletos": "excluir"}
    (args, kwargs), = rodar_cli(monkeypatch, tmp_path, capsys, "decomposicao_territorial",
                                ["--ano-inicial", "2020", "--ano-final", "2021", "--decomposicao", "--sexo", "1",
                                 "--cache", str(tmp_path), "--incluir-periodos-incompletos"])
    assert args == (["AC"], "2020-2021", "uf", "1")
    assert kwargs == {"pasta_cache": str(tmp_path), "periodos_incompletos": "incluir"}


@pytest.mark.parametrize("opcao,alvo", [("--qualidade", "qualidade_do_registro"), ("--pib", "pib_per_capita"),
                                        ("--estrutura-etaria", "estrutura_etaria")])
def test_roteamento_das_demais_tabelas(monkeypatch, tmp_path, capsys, opcao, alvo):
    (args, kwargs), = rodar_cli(monkeypatch, tmp_path, capsys, alvo,
                                ["--anos", "2015-2019", opcao, "--incluir-periodos-incompletos"])
    assert args[0] == ["AC"] and args[1] == "2015-2019"
    assert kwargs["periodos_incompletos"] == "incluir"


def test_roteamento_da_taxa_e_da_urbanizacao(monkeypatch, tmp_path, capsys):
    (args, kwargs), = rodar_cli(monkeypatch, tmp_path, capsys, "taxa_por_causa",
                                ["--anos", "2015-2019", "--taxa", "--causa", "homicidios", "--sexo", "2"])
    assert args == (["AC"], "2015-2019", "uf", "homicidios", "2")
    (args, kwargs), = rodar_cli(monkeypatch, tmp_path, capsys, "urbanizacao", ["--urbanizacao"])
    assert args == (["AC"], "uf")


@pytest.mark.parametrize("extras,mensagem", [
    (["--taxa", "--causa", "homicidios", "--simulacoes", "50"], "--taxa não aceita --simulacoes nem --metadados"),
    (["--taxa", "--causa", "homicidios", "--metadados", "m.json"], "--taxa não aceita --simulacoes nem --metadados"),
    (["--pib", "--metadados", "m.json"], "--pib e --estrutura-etaria não aceitam"),
    (["--decomposicao", "--simulacoes", "50"], "--decomposicao não aceita"),
    (["--qualidade", "--simulacoes", "50"], "--qualidade não aceita"),
    (["--taxa", "--qualidade"], "use só uma"),
])
def test_combinacoes_invalidas_dizem_o_motivo(extras, mensagem, capsys, tmp_path):
    with pytest.raises(SystemExit) as saida:
        cli.main(["--uf", "AC", "--nivel", "uf", "--anos", "2015-2019", "--saida", str(tmp_path / "s.csv")] + extras)
    assert saida.value.code == 2
    assert mensagem in capsys.readouterr().err


def test_resultado_vazio_com_opcao_de_incompletos_nao_repete_a_sugestao(tmp_path):
    class Args:
        incluir_periodos_incompletos = True
        saida = str(tmp_path / "s.csv")
        json = None

    with pytest.raises(SystemExit) as com:
        cli._gravar([], Args)
    assert str(com.value) == "Nenhum resultado calculável para os filtros informados."
    Args.incluir_periodos_incompletos = False
    with pytest.raises(SystemExit) as sem:
        cli._gravar([], Args)
    assert "--incluir-periodos-incompletos" in str(sem.value)
    assert not (tmp_path / "s.csv").exists()


@pytest.mark.filterwarnings("ignore:.*found in sys.modules:RuntimeWarning")
def test_modulo_principal_executavel_mostra_a_ajuda(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["mosaico_sus", "--help"])
    with pytest.raises(SystemExit) as saida:
        runpy.run_module("mosaico_sus", run_name="__main__")
    assert saida.value.code == 0
    assert "--decomposicao" in capsys.readouterr().out


# ---------------------------------------------------------------- agregação

CAD = {"120001": {"micro": "1201", "uf": "12"}, "120002": {"micro": "", "uf": "12"}}
PY = [1e5] * NG
TOTAL = [m * p for m, p in zip(MX, PY)]


def dados_sem_ano(sexos="12"):
    cont, pop = {}, {}
    for m in CAD:
        for s in sexos:
            pop[(m, s)] = PY
            for g in range(NG):
                cont[(m, s, g)] = int(TOTAL[g] * (1.0 if s == "1" else 0.7))
    return cont, pop


def test_agregar_rejeita_nivel_invalido():
    cont, pop = dados_sem_ano()
    with pytest.raises(ValueError, match="nível territorial inválido"):
        agregar(cont, pop, CAD, "regiao")


def test_municipio_sem_microrregiao_fica_fora_do_nivel_microrregiao_mas_entra_no_municipal():
    cont, pop = dados_sem_ano()
    micro = agregar(cont, pop, CAD, "microrregiao")
    assert {l["codigo"] for l in micro} == {"1201"}
    assert {l["codigo"] for l in agregar(cont, pop, CAD, "municipio")} == {"120001", "120002"}
    # o nível Brasil soma os dois municípios, com ou sem microrregião
    brasil = agregar(cont, pop, CAD, "brasil")
    assert {l["codigo"] for l in brasil} == {"BR"}
    por_municipio = {l["codigo"]: l for l in agregar(cont, pop, CAD, "municipio") if l["sexo"] == "1"}
    assert [l for l in brasil if l["sexo"] == "1"][0]["obitos"] == sum(l["obitos"] for l in por_municipio.values())


def test_causa_com_ambos_os_sexos_soma_causa_e_total_juntos():
    cont, pop = dados_sem_ano()
    causa = {k: v // 4 for k, v in cont.items()}
    linha, = [l for l in agregar(cont, pop, CAD, "microrregiao", causa, ambos_sexos=True)]
    assert linha["sexo"] == "0"
    assert linha["obitos_causa"] == sum(v for (m, s, g), v in causa.items() if m == "120001")
    assert linha["obitos"] == sum(v for (m, s, g), v in cont.items() if m == "120001")
    assert linha["e0_sem_causa"] > linha["e0"] and linha["ganho_e0"] == pytest.approx(linha["e0_sem_causa"] - linha["e0"])
    assert linha["ganho_e0_ic_inf"] <= linha["ganho_e0"] <= linha["ganho_e0_ic_sup"]


def test_tabua_nao_calculavel_deixa_indicadores_e_campos_de_causa_em_none():
    cont, pop = dados_sem_ano("1")
    pop = {k: v[:-1] + [0.0] for k, v in pop.items()}
    causa = {k: v // 4 for k, v in cont.items()}
    linha = agregar(cont, pop, CAD, "microrregiao", causa)[0]
    assert linha["e0"] is None and linha["e0_ic_inf"] is None and linha["ganho_e0"] is None
    assert linha["e0_sem_causa_ic_sup"] is None and linha["obitos_causa"] > 0


def test_aviso_de_periodo_incompleto_so_no_modo_excluir():
    cont = {(2015, "120001", "1", g): 100 for g in range(NG)}
    pop = {(2015, "120001", "1"): PY}
    with pytest.warns(UserWarning, match="2015-2019 .anos presentes: 2015"):
        assert agregar(cont, pop, CAD, "municipio") == []
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert len(agregar(cont, pop, CAD, "municipio", periodos_incompletos="incluir")) == 1


# ---------------------------------------------------------------- tábua e incerteza

def test_tabua_de_referencia_devolve_none_com_pessoas_ano_nao_positivas():
    for indice in (0, 7, NG - 1):
        py = list(PY)
        py[indice] = 0
        assert _tabua_referencia([1] * NG, py, "1") is None
    assert _tabua_referencia([1] * NG, [-5.0] + PY[1:], "2") is None


def test_intervalo_da_causa_descarta_sorteios_sem_tabua_ou_com_e0_nao_numerico(monkeypatch):
    real = incerteza.tabua_de_vida
    estado = {"n": 0}

    def instavel(obitos, pessoas, sexo, faixa_final=80):
        estado["n"] += 1
        if estado["n"] > 2:                      # as duas primeiras chamadas são as tábuas pontuais
            if estado["n"] % 5 == 0:
                return None
            if estado["n"] % 7 == 0:
                resultado = dict(real(obitos, pessoas, sexo, faixa_final))
                resultado["e0"] = float("nan")
                return resultado
        return real(obitos, pessoas, sexo, faixa_final)

    monkeypatch.setattr(incerteza, "tabua_de_vida", instavel)
    total = [int(t) for t in TOTAL]
    causa = [t // 5 for t in total]
    r = incerteza.intervalo_causa(causa, total, PY, "1", simulacoes=200)
    # Muito mais de 2,5% dos sorteios sem valor: há estimativa pontual, sem intervalo.
    assert math.isfinite(r["e0_sem_causa"]) and math.isfinite(r["ganho_e0"])
    assert r["ganho_e0_ic_inf"] is None and r["ganho_e0_ic_sup"] is None


def test_intervalo_da_causa_sem_tabua_pontual_devolve_none():
    total = [int(t) for t in TOTAL]
    assert incerteza.intervalo_causa([0] * NG, total, [0.0] + PY[1:], "1") is None


def test_largura_do_intervalo_cai_com_a_raiz_do_tamanho_da_populacao():
    """Quadruplicar óbitos e população (mesmas taxas) deve reduzir a largura do IC a cerca da metade."""
    d = [max(5, int(t / 20)) for t in TOTAL]
    pequena = incerteza.intervalo_e0(d, [p / 20 for p in PY], "1", simulacoes=1000)
    grande = incerteza.intervalo_e0([4 * x for x in d], [p / 5 for p in PY], "1", simulacoes=1000)
    assert pequena["e0"] == pytest.approx(grande["e0"], abs=0.05)
    largura = lambda r: r["superior"] - r["inferior"]
    assert 1.6 < largura(pequena) / largura(grande) < 2.5


# ---------------------------------------------------------------- cache e validações de expectativa

def test_ler_cache_baixa_uma_vez_e_depois_usa_o_arquivo(monkeypatch, tmp_path):
    chamadas = []
    monkeypatch.setattr(exp, "baixar", lambda caminho: chamadas.append(caminho) or b"conteudo")
    assert exp._ler_cache("/pasta/ARQ.dbc", tmp_path) == b"conteudo"
    assert exp._ler_cache("/pasta/ARQ.dbc", tmp_path) == b"conteudo"
    assert chamadas == ["/pasta/ARQ.dbc"] and (tmp_path / "ARQ.dbc").read_bytes() == b"conteudo"


def test_ler_cache_com_arquivo_ausente_no_servidor(monkeypatch, tmp_path):
    monkeypatch.setattr(exp, "baixar", lambda caminho: None)
    with pytest.raises(RuntimeError, match="não encontrado no DATASUS: /pasta/X.dbc"):
        exp._ler_cache("/pasta/X.dbc", tmp_path)
    assert not (tmp_path / "X.dbc").exists()


def test_ler_agregado_devolve_none_para_arquivo_ausente_corrompido_ou_de_outra_versao(tmp_path):
    caminho = tmp_path / "a.json.gz"
    assert exp._ler_agregado(caminho) is None
    caminho.write_bytes(b"isto nao e gzip")
    assert exp._ler_agregado(caminho) is None
    for conteudo in ('{"versao": 999}', "[1, 2]", '{"sem_versao": 1}', "nao e json"):
        with gzip.open(caminho, "wt", encoding="utf-8") as f:
            f.write(conteudo)
        assert exp._ler_agregado(caminho) is None
    exp._gravar_agregado(caminho, {"versao": exp.VERSAO_AGREGADO, "x": [1]})
    assert exp._ler_agregado(caminho) == {"versao": exp.VERSAO_AGREGADO, "x": [1]}
    assert not list(tmp_path.glob("*.tmp"))


def test_contagens_sim_repassa_erro_de_dbf_que_nao_e_falta_de_causabas(monkeypatch, tmp_path):
    from test_dbc import dbf_minimo
    sem_sexo = dbf_minimo([("IDADE", "C", 3), ("CODMUNRES", "C", 6)], [("400", "120001")])
    monkeypatch.setattr(exp, "_ler_cache", lambda caminho, cache: sem_sexo)
    monkeypatch.setattr(exp, "dbc_para_dbf", lambda b: b)
    with pytest.raises(ValueError, match="sem os campos necessários"):
        exp._contagens_sim("/pasta/DOAC2015.dbc", tmp_path)


@pytest.mark.parametrize("ufs,anos,trecho", [
    ("XX", "2015-2019", "UF inválida: XX"),
    (["AC", "ZZ"], "2015-2019", "UF inválida: ZZ"),
    ("AC", "1978", "faixa de anos inválida"),
    ("AC", "2101", "faixa de anos inválida"),
    ("AC", "2019-2015", "faixa de anos inválida"),
])
def test_expectativa_rejeita_uf_e_anos_invalidos_antes_de_baixar(ufs, anos, trecho, tmp_path):
    with pytest.raises(ValueError, match=trecho):
        exp.expectativa_de_vida(ufs, anos, "uf", pasta_cache=tmp_path)


# ---------------------------------------------------------------- qualidade do registro

MUNICIPIOS = [("120001", "12", "1201"), ("120002", "12", ""), ("130001", "13", "1301")]


def cenario_qualidade(monkeypatch, com_causa=True):
    populacao, obitos = {}, {}
    for m, _, _ in MUNICIPIOS:
        for s in "12":
            populacao[(m, s)] = [2000] * NG
            obitos = unir(obitos, obitos_multicausa(m, s, [2000] * NG, MX, {"R99": 0.2, "I219": 0.3}))
    instalar(monkeypatch, MUNICIPIOS, populacao, obitos, com_causa=com_causa)


def test_qualidade_ignora_municipio_sem_microrregiao_e_filtra_sexo(monkeypatch, tmp_path):
    cenario_qualidade(monkeypatch)
    linhas = qualidade_do_registro("AC", "2015-2019", "microrregiao", "1", pasta_cache=tmp_path)
    assert {l["codigo"] for l in linhas} == {"1201"} and {l["sexo"] for l in linhas} == {"1"}
    ambos = qualidade_do_registro("AC", "2015-2019", "microrregiao", "0", pasta_cache=tmp_path / "x")
    assert {l["sexo"] for l in ambos} == {"0"}


def test_qualidade_rejeita_sexo_nivel_anos_e_arquivo_sem_causa(monkeypatch, tmp_path):
    cenario_qualidade(monkeypatch)
    with pytest.raises(ValueError, match="sexo deve ser"):
        qualidade_do_registro("AC", "2015-2019", "uf", "3", pasta_cache=tmp_path)
    with pytest.raises(ValueError, match="nível territorial"):
        qualidade_do_registro("AC", "2015-2019", "regiao", None, pasta_cache=tmp_path)
    with pytest.raises(ValueError, match="começa em 1996"):
        qualidade_do_registro("AC", "1995", "uf", None, pasta_cache=tmp_path)
    cenario_qualidade(monkeypatch, com_causa=False)
    with pytest.raises(ValueError, match="CAUSABAS"):
        qualidade_do_registro("AC", "2015-2019", "uf", None, pasta_cache=tmp_path / "sem")
