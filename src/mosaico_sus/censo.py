"""Urbanização pelos Censos Demográficos do IBGE (2000, 2010 e 2022).

Baixa do SIDRA (API pública do IBGE) a população residente por situação do
domicílio (urbana e rural) de todos os municípios e agrega por município,
microrregião, UF ou Brasil, com o mesmo cadastro de municípios (CADMUN) usado
na tábua de vida. Serve como covariável territorial: permite testar se
indicadores de mortalidade acompanham o grau de urbanização.

Fontes: tabela 202 do SIDRA (Censos 2000 e 2010) e tabela 9923 (Censo 2022),
variável 93 (população residente), classificação 1 (situação do domicílio:
0 ou 6795 total, 1 urbana, 2 rural). O cache guarda só os totais por município.
"""

import json
import logging
import time
import urllib.request

from .datasus import ErroDownload
from .regioes import avisar_sem_regiao

SIDRA = "https://apisidra.ibge.gov.br/values"
CONSULTAS = {
    2000: "/t/202/n6/all/v/93/p/2000/c1/all/c2/0",
    2010: "/t/202/n6/all/v/93/p/2010/c1/all/c2/0",
    2022: "/t/9923/n6/all/v/93/p/2022/c1/all",
}
ANOS_CENSO = tuple(sorted(CONSULTAS))
# Muda quando a leitura do SIDRA muda, para não reaproveitar cache antigo.
REVISAO_CACHE = 2
# Na tabela 202 o total da situação do domicílio tem código 0; na 9923
# (Censo 2022), código 6795. Urbana e rural são 1 e 2 nas duas.
SITUACAO = {"0": "total", "6795": "total", "1": "urbana", "2": "rural"}


def baixar_sidra(consulta, timeout=300, tentativas=4, espera_base=5):
    """Baixa uma consulta da API do SIDRA e devolve a lista JSON."""
    ultimo_erro = None
    logging.getLogger("mosaico_sus.progresso").info("Consultando o IBGE (SIDRA)...")
    for tentativa in range(1, tentativas + 1):
        try:
            with urllib.request.urlopen(SIDRA + consulta, timeout=timeout) as resposta:
                return json.loads(resposta.read().decode("utf-8"))
        except Exception as erro:
            ultimo_erro = erro
            if tentativa < tentativas:
                time.sleep(espera_base * tentativa)
    raise ErroDownload("Falha ao consultar o SIDRA %s após %d tentativas: %s"
                       % (consulta, tentativas, ultimo_erro)) from ultimo_erro


def _chave(cabecalho, inicio):
    for chave, rotulo in cabecalho.items():
        if str(rotulo).startswith(inicio):
            return chave
    raise ValueError("resposta do SIDRA sem a coluna " + inicio)


def ler_sidra(linhas):
    """Converte a resposta do SIDRA em {município de 6 dígitos: {situação: pessoas}}.

    A primeira linha da resposta é o cabeçalho. Valores ausentes do SIDRA
    ("-", "...", "X") são ignorados.
    """
    if not linhas:
        raise ValueError("resposta vazia do SIDRA")
    cabecalho, dados = linhas[0], linhas[1:]
    k_mun = _chave(cabecalho, "Município (Código)")
    k_sit = _chave(cabecalho, "Situação do domicílio (Código)")
    k_val = "V"
    saida = {}
    for linha in dados:
        situacao = SITUACAO.get(str(linha[k_sit]))
        valor = str(linha[k_val]).strip()
        if situacao is None or not valor.isdigit():
            continue
        municipio = str(linha[k_mun])[:6]
        saida.setdefault(municipio, {})[situacao] = int(valor)
    return saida


def _populacao_censo(ano, cache):
    from . import expectativa as exp

    agregado = exp._arquivo_agregado("SIDRA_CENSO_%d_R%d" % (ano, REVISAO_CACHE), cache)
    dados = exp._ler_agregado(agregado)
    if dados is None:
        por_municipio = ler_sidra(baixar_sidra(CONSULTAS[ano]))
        dados = {"versao": exp.VERSAO_AGREGADO, "ano": ano,
                 "municipios": [[m, v] for m, v in sorted(por_municipio.items())]}
        exp._gravar_agregado(agregado, dados)
    return {m: v for m, v in dados["municipios"]}


def urbanizacao(ufs, nivel, anos_censo=ANOS_CENSO, pasta_cache=None):
    """População residente total, urbana e rural e proporção urbana por território.

    ufs e nivel ("municipio", "microrregiao", "uf" ou "brasil") funcionam
    como em expectativa.expectativa_de_vida. anos_censo escolhe entre 2000,
    2010 e 2022. Municípios que não existiam num Censo simplesmente não
    entram nele; a agregação usa o cadastro de municípios atual do SIM.
    """
    from . import expectativa as exp
    from .territorio import _identificacao, _unidade

    if isinstance(ufs, str):
        ufs = [ufs]
    ufs = [str(uf).upper() for uf in ufs]
    desconhecidas = [uf for uf in ufs if uf not in exp.COD_UF]
    if desconhecidas:
        raise ValueError("UF inválida: " + ", ".join(desconhecidas))
    if nivel not in ("municipio", "microrregiao", "regiao_saude", "uf", "brasil"):
        raise ValueError("nível territorial inválido")
    anos_censo = tuple(int(a) for a in anos_censo)
    invalidos = [a for a in anos_censo if a not in CONSULTAS]
    if invalidos:
        raise ValueError("Censos disponíveis: " + ", ".join(map(str, ANOS_CENSO)))
    cache = exp._pasta_cache(pasta_cache)
    cadastro = exp._cadastro(cache)
    codigos_uf = {exp.COD_UF[uf] for uf in ufs}
    municipios = {m for m, item in cadastro.items() if item.get("uf") in codigos_uf}

    linhas = []
    for ano in anos_censo:
        soma = {}
        avisar_sem_regiao(nivel, set(_populacao_censo(ano, cache)) & municipios)
        for municipio, valores in _populacao_censo(ano, cache).items():
            if municipio not in municipios or "total" not in valores:
                continue
            unidade = _unidade(municipio, cadastro, nivel)
            if unidade is None:
                continue
            destino = soma.setdefault(unidade, {"total": 0, "urbana": 0, "rural": 0, "n": 0})
            for situacao in ("total", "urbana", "rural"):
                destino[situacao] += valores.get(situacao, 0)
            destino["n"] += 1
        for unidade, v in sorted(soma.items()):
            linhas.append({
                **_identificacao(nivel, unidade, cadastro), "ano_censo": ano,
                "municipios": v["n"], "populacao": v["total"],
                "populacao_urbana": v["urbana"], "populacao_rural": v["rural"],
                "prop_urbana": v["urbana"] / v["total"] if v["total"] else None,
            })
    return linhas
