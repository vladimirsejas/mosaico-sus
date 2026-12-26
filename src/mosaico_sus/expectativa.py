"""Interface de alto nível para calcular indicadores territoriais do SUS."""

import csv
import gzip
import hashlib
import json
import logging
import tempfile
import warnings
import zlib
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date
from pathlib import Path

from .arquivos import gravar_atomico
from .datasus import (
    CAMINHO_CADMUN, CAMINHO_POP, CAMINHO_SIM, SERVIDOR, baixar, contar_obitos,
    ErroSemDados, conferir_dbf, dbc_para_dbf, ler_cadmun, ler_populacao,
)
from .cobertura import verificar_cobertura
from .causas import filtrar_por_causa, tamanho_da_causa, validar_causa
from .perfil import contar_perfil
from .privacidade import MINIMO_OBITOS, MINIMO_POPULACAO, suprimir
from .regioes import NIVEL as NIVEL_REGIAO, ORIGEM as ORIGEM_REGIOES
from .territorio import (
    SEMENTE, SIMULACOES, agregar, periodos_incompletos_dos_anos,
    validar_periodos_incompletos, validar_simulacoes,
    _esvaziar_implausiveis,
)

COD_UF = {
    "RO": "11", "AC": "12", "AM": "13", "RR": "14", "PA": "15", "AP": "16", "TO": "17",
    "MA": "21", "PI": "22", "CE": "23", "RN": "24", "PB": "25", "PE": "26", "AL": "27",
    "SE": "28", "BA": "29", "MG": "31", "ES": "32", "RJ": "33", "SP": "35", "PR": "41",
    "SC": "42", "RS": "43", "MS": "50", "MT": "51", "GO": "52", "DF": "53",
}


def _anos(valor):
    """Converte "2015-2019", "2015" ou uma sequência de anos em tupla.

    Anos repetidos (por exemplo [2015, 2015]) são rejeitados com ValueError:
    cada ano deve ser pedido uma única vez.
    """
    if isinstance(valor, str):
        partes = valor.split("-", 1)
        if len(partes) == 2:
            faixa = partes
        else:
            faixa = [valor, valor]
        try:
            inicio, fim = int(faixa[0]), int(faixa[1])
        except ValueError:
            raise ValueError("anos inválidos: %r (escreva um ano, como 2019, ou uma faixa, "
                             "como 2015-2019)" % valor)
        return tuple(range(inicio, fim + 1))
    anos = tuple(int(x) for x in valor)
    repetidos = sorted({a for a in anos if anos.count(a) > 1})
    if repetidos:
        raise ValueError("anos repetidos: " + ", ".join(map(str, repetidos))
                         + " (informe cada ano uma única vez)")
    return anos


CAMPOS_DESCARTE = ("sexo", "idade", "municipio")


def _novo_descarte():
    return {"lidos": 0, "sexo": 0, "idade": 0, "municipio": 0,
            "municipio_fora_das_ufs": 0, "descartados": 0, "por_arquivo": []}


def _registrar_descarte(resumo, uf, ano, ignorados, fora):
    """Soma os contadores de contar_obitos de um arquivo do SIM ao resumo."""
    item = {"uf": uf, "ano": ano, "lidos": ignorados["total"]}
    for campo in CAMPOS_DESCARTE:
        item[campo] = ignorados[campo]
    item["municipio_fora_das_ufs"] = fora
    item["descartados"] = sum(ignorados[c] for c in CAMPOS_DESCARTE) + fora
    resumo["por_arquivo"].append(item)
    for campo in ("lidos", "municipio_fora_das_ufs", "descartados") + CAMPOS_DESCARTE:
        resumo[campo] += item[campo]


_PROGRESSO = logging.getLogger("mosaico_sus.progresso")


def _descricao(caminho):
    """Nome legível de um arquivo do DATASUS, para as mensagens de progresso."""
    nome = caminho.rsplit("/", 1)[-1]
    if nome.startswith("DO") and len(nome) == 12:
        return "óbitos (SIM) %s %s" % (nome[2:4], nome[4:8])
    if nome.startswith("POPSBR"):
        return "população 20%s" % nome[6:8]
    if nome == "CADMUN.DBF":
        return "cadastro de municípios"
    return nome


# Arquivos já atualizados nesta execução; None quando não se pediu atualização.
_ATUALIZADOS = ContextVar("mosaico_sus_atualizados", default=None)


@contextmanager
def atualizando(ligado=True):
    """Dentro deste bloco, cada arquivo do cache é baixado de novo (uma vez).

    Vale para todas as funções do pacote que usam o cache. Se o download
    falhar, há erro: a cópia antiga não é usada no lugar.
    """
    atual = _ATUALIZADOS.get()
    token = _ATUALIZADOS.set(set() if ligado and atual is None else atual)
    try:
        yield
    finally:
        _ATUALIZADOS.reset(token)


def _ligar_atualizacao():
    """Para a linha de comando, dentro de um bloco atualizando(False)."""
    if _ATUALIZADOS.get() is None:
        _ATUALIZADOS.set(set())


def _pedir_atualizacao(destino):
    feitos = _ATUALIZADOS.get()
    return feitos is not None and str(destino) not in feitos


def _marcar_atualizado(destino):
    feitos = _ATUALIZADOS.get()
    if feitos is not None:
        feitos.add(str(destino))


def _resumo(bruto):
    return {"tamanho": len(bruto), "sha256": hashlib.sha256(bruto).hexdigest()}


def _registro_de(destino):
    """Arquivo que guarda tamanho, SHA-256 e data de um download."""
    return destino.with_name(destino.name + ".sha256")


def _confere_registro(destino, bruto):
    """False se o arquivo não é o que foi baixado. Sem registro, não há o que conferir."""
    try:
        registro = json.loads(_registro_de(destino).read_text(encoding="utf-8"))
        esperado = {"tamanho": registro["tamanho"], "sha256": registro["sha256"]}
    except FileNotFoundError:
        return True
    except (OSError, ValueError, KeyError, TypeError):
        return False
    return esperado == _resumo(bruto)


def _baixar_e_gravar(caminho, destino):
    _PROGRESSO.info("Baixando %s...", _descricao(caminho))
    bruto = baixar(caminho)
    if bruto is None:
        raise ErroSemDados("arquivo não encontrado no DATASUS: %s (%s)"
                           % (caminho, _descricao(caminho)))
    gravar_atomico(destino, bruto)
    registro = dict(_resumo(bruto), baixado_em=date.today().isoformat(), origem=caminho)
    gravar_atomico(_registro_de(destino), json.dumps(registro).encode("utf-8"))
    _marcar_atualizado(destino)
    return bruto


def _ler_cache(caminho, cache):
    """Lê arquivo do cache ou baixa e grava fora do repositório."""
    destino = cache / caminho.rsplit("/", 1)[-1]
    if _pedir_atualizacao(destino):
        return _baixar_e_gravar(caminho, destino)
    try:
        bruto = destino.read_bytes()
    except (FileNotFoundError, PermissionError):
        # PermissionError: no Windows, outra execução está apagando ou trocando o arquivo.
        return _baixar_e_gravar(caminho, destino)
    if not _confere_registro(destino, bruto):
        _PROGRESSO.info("Arquivo do cache alterado ou incompleto: %s", destino.name)
        return _baixar_e_gravar(caminho, destino)
    return bruto


def _ler_e_interpretar(caminho, cache, interpretar):
    """interpretar(bytes do arquivo); se o do cache estiver corrompido, baixa de novo uma vez."""
    destino = Path(cache) / caminho.rsplit("/", 1)[-1]
    existia = destino.exists()
    bruto = _ler_cache(caminho, cache)
    try:
        return interpretar(bruto)
    except Exception:
        if not existia:
            raise
    _PROGRESSO.info("Arquivo do cache corrompido: %s", destino.name)
    return interpretar(_baixar_e_gravar(caminho, destino))


def _cadastro(cache):
    """Cadastro de municípios (CADMUN) lido do cache ou do DATASUS."""
    return _ler_e_interpretar(CAMINHO_CADMUN, cache, lambda b: ler_cadmun(conferir_dbf(b)))


# Cache agregado: em vez de guardar o arquivo bruto do DATASUS (dezenas de
# megabytes por UF e ano), guarda só as contagens já somadas, comprimidas.
# Os resultados são idênticos aos calculados a partir do arquivo bruto.
# 2: códigos de idade inválidos deixaram de contar como menores de 1 ano.
# 3: o agregado leva o SHA-256 do próprio conteúdo e do arquivo de origem.
VERSAO_AGREGADO = 4
TAMANHO_CAUSA_AGREGADO = 4


def _arquivo_agregado(caminho, cache):
    nome = caminho.rsplit("/", 1)[-1]
    return Path(cache) / "agregado" / ("%s.v%d.json.gz" % (nome, VERSAO_AGREGADO))


def _assinatura(dados):
    texto = json.dumps({k: v for k, v in dados.items() if k != "sha256"},
                       sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _gravar_agregado(destino, dados):
    dados = dict(dados, gravado_em=date.today().isoformat())
    dados["sha256"] = _assinatura(json.loads(json.dumps(dados)))
    texto = json.dumps(dados, separators=(",", ":"))
    gravar_atomico(destino, gzip.compress(texto.encode("utf-8")))
    _marcar_atualizado(destino)


def _ler_agregado(origem):
    """Lê um arquivo agregado; None se faltar, não conferir ou se for para atualizar."""
    if _pedir_atualizacao(origem) or not origem.exists():
        return None
    try:
        with gzip.open(origem, "rt", encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
    except (OSError, EOFError, ValueError, zlib.error):
        return None
    if not isinstance(dados, dict) or dados.get("versao") != VERSAO_AGREGADO:
        return None
    if dados.get("sha256") != _assinatura(dados):
        _PROGRESSO.info("Arquivo do cache alterado: %s", origem.name)
        return None
    return {k: v for k, v in dados.items() if k not in ("sha256", "gravado_em")}


def _origem_confere(dados, caminho, cache):
    """False se há no cache um bruto diferente daquele que gerou o agregado."""
    try:
        bruto = (Path(cache) / caminho.rsplit("/", 1)[-1]).read_bytes()
    except OSError:
        return True  # o bruto foi apagado depois de lido, que é o normal
    return dados.get("origem") == _resumo(bruto)



def _descartar_bruto(caminho, cache, existia):
    """Apaga o bruto baixado agora; arquivos que já estavam no cache ficam."""
    if not existia:
        destino = Path(cache) / caminho.rsplit("/", 1)[-1]
        for arquivo in (destino, _registro_de(destino)):
            try:
                arquivo.unlink()
            except OSError:
                pass  # outra execução já apagou ou ainda está lendo


def _contagens_sim(caminho, cache):
    """Contagens de um arquivo do SIM por (município, sexo, grupo, causa de 4 caracteres).

    Devolve (contagens, ignorados, tem_causa). tem_causa é False quando o
    arquivo não tem CAUSABAS; nesse caso a causa fica vazia.
    """
    agregado = _arquivo_agregado(caminho, cache)
    dados = _ler_agregado(agregado)
    if dados is None or not _origem_confere(dados, caminho, cache):
        existia = (Path(cache) / caminho.rsplit("/", 1)[-1]).exists()

        origem = {}

        extras = {}

        def interpretar(bruto):
            origem.update(_resumo(bruto))
            dbf = conferir_dbf(dbc_para_dbf(bruto))
            somas, presentes = contar_perfil(dbf)
            extras["perfil"] = [list(chave) + [n] for chave, n in sorted(somas.items())]
            extras["campos"] = presentes
            try:
                contagens, ignorados = contar_obitos(dbf, preservar_causa=True,
                                                     tamanho_causa=TAMANHO_CAUSA_AGREGADO)
                return contagens, ignorados, True
            except ValueError as erro:
                if "CAUSABAS" not in str(erro):
                    raise
                simples, ignorados = contar_obitos(dbf)
                return {chave + ("",): n for chave, n in simples.items()}, ignorados, False

        contagens, ignorados, tem_causa = _ler_e_interpretar(caminho, cache, interpretar)
        dados = {"versao": VERSAO_AGREGADO, "tem_causa": tem_causa,
                 "origem": origem, "ignorados": ignorados,
                 "contagens": [[m, s, g, c, n] for (m, s, g, c), n in sorted(contagens.items())]}
        dados.update(extras)
        _gravar_agregado(agregado, dados)
        _descartar_bruto(caminho, cache, existia)
    contagens = {(m, s, g, c): n for m, s, g, c, n in dados["contagens"]}
    return contagens, dict(dados["ignorados"]), dados["tem_causa"]


def _perfil_sim(caminho, cache):
    """Somas dos campos da ficha de um arquivo do SIM: (somas, campos presentes)."""
    _contagens_sim(caminho, cache)  # grava o agregado, se preciso
    dados = _ler_agregado(_arquivo_agregado(caminho, cache))
    return {(m, c, e, v): n for m, c, e, v, n in dados["perfil"]}, dados["campos"]


def _populacao_do_ano(caminho, cache):
    """População do POPSVS por (município, sexo), lida do cache agregado."""
    agregado = _arquivo_agregado(caminho, cache)
    dados = _ler_agregado(agregado)
    if dados is None or not _origem_confere(dados, caminho, cache):
        existia = (Path(cache) / caminho.rsplit("/", 1)[-1]).exists()
        origem = {}

        def interpretar_populacao(bruto):
            origem.update(_resumo(bruto))
            return ler_populacao(bruto)

        populacao = _ler_e_interpretar(caminho, cache, interpretar_populacao)
        dados = {"versao": VERSAO_AGREGADO, "origem": origem,
                 "populacao": [[m, s, grupos] for (m, s), grupos in sorted(populacao.items())]}
        _gravar_agregado(agregado, dados)
        _descartar_bruto(caminho, cache, existia)
    return {(m, s): list(grupos) for m, s, grupos in dados["populacao"]}


def _pasta_cache(pasta_cache):
    """Pasta do cache: a escolhida ou mosaico_sus_cache no diretório temporário."""
    cache = Path(pasta_cache) if pasta_cache else Path(tempfile.gettempdir()) / "mosaico_sus_cache"
    cache.mkdir(parents=True, exist_ok=True)
    return cache


def expectativa_de_vida(ufs, anos, nivel, sexo=None, pasta_cache=None, causa=None,
                        periodos_incompletos="excluir", simulacoes=SIMULACOES,
                        retornar_metadados=False, reducao=None, atualizar=False):
    """Baixa dados públicos e devolve indicadores agregados em linhas CSV.

    nivel: "municipio", "microrregiao", "regiao_saude", "uf" ou "brasil".
    Com "regiao_saude", óbitos e população dos municípios de cada Região de
    Saúde são somados antes da tábua de vida, e a coluna codigo traz o nome
    da região (ver regioes.py).

    ufs aceita uma sigla ou uma sequência de siglas. anos aceita uma faixa
    como "2015-2019" ou uma sequência de anos. O cache padrão fica no
    diretório temporário do sistema, nunca dentro do repositório. Do SIM e
    do POPSVS o cache guarda só as contagens somadas (subpasta "agregado",
    poucos megabytes); o arquivo bruto baixado é apagado depois de lido.

    causa (opcional) é um grupo de causa da CID-10: um nome de causas.CAUSAS
    ou causas.GRUPOS_COMPOSTOS (como "homicidios"), uma sequência de intervalos
    (por exemplo, (("X85", "Y09"), ("Y22", "Y24"), ("Y35", "Y35"))),
    um intervalo de categorias como "I00-I99" ou um prefixo de 3 ou 4
    caracteres como "B34" ou "B342" (todos os códigos que começam com ele). Com ela, o e0 e os demais indicadores
    continuam sendo os do total e as linhas ganham obitos_causa, e0_sem_causa
    (tábua com a causa eliminada: taxa total menos taxa da causa, nunca
    abaixo de zero) e ganho_e0 (e0 sem a causa menos e0 total), com
    intervalos de 95%. Sem causa, nada muda.

    reducao (0 a 1, exige causa) calcula um cenário com essa fração dos
    óbitos da causa a menos, nas colunas e0_cenario e ganho_e0_cenario. É um
    cenário matemático, não uma previsão.

    atualizar=True baixa de novo os arquivos usados em vez de confiar no
    cache (para outras funções, use o bloco "with atualizando():").

    sexo="0" soma os dois sexos e devolve uma linha por território com
    sexo "0" (ambos); None continua devolvendo uma linha por sexo.

    Os resultados saem pelos períodos de territorio.PERIODOS. Um período só
    é calculado quando todos os seus anos foram pedidos
    (periodos_incompletos="excluir", o padrão; os descartados geram um
    UserWarning). periodos_incompletos="incluir" volta ao comportamento
    anterior à 0.11.0, calculando também períodos com parte dos anos (por
    exemplo, anos="2019" sai com periodo "2015-2019"); as colunas
    anos_periodo e periodo_completo mostram os anos realmente usados.
    Anos repetidos são rejeitados.

    simulacoes (padrão 200, mínimo 20) é o número de sorteios de Poisson
    dos intervalos de 95%; a semente continua fixa.

    retornar_metadados=True devolve (linhas, metadados), em que metadados
    traz registros_descartados (registros do SIM lidos e descartados por
    sexo, idade, município inválido ou município fora das UFs pedidas, no
    total e por arquivo), periodos_incompletos, simulacoes e semente. O
    padrão (False) devolve só as linhas, como antes.
    """
    if isinstance(ufs, str):
        ufs = [ufs]
    ufs = [str(uf).upper() for uf in ufs]
    desconhecidas = [uf for uf in ufs if uf not in COD_UF]
    if desconhecidas:
        raise ValueError("UF inválida: " + ", ".join(desconhecidas))
    if sexo not in (None, "1", "2", "0"):
        raise ValueError("sexo deve ser None, '1', '2' ou '0' (ambos os sexos somados)")
    filtro_sexo = None if sexo in (None, "0") else sexo
    if causa is not None:
        validar_causa(causa)
    if reducao is not None:
        if causa is None:
            raise ValueError("a redução precisa de uma causa (opção --causa)")
        if not 0 <= reducao <= 1:
            raise ValueError("a redução deve estar entre 0% e 100%")
    validar_periodos_incompletos(periodos_incompletos)
    simulacoes = validar_simulacoes(simulacoes)
    lista_anos = _anos(anos)
    if not lista_anos or any(a < 1979 or a > 2100 for a in lista_anos):
        raise ValueError("faixa de anos inválida")
    cache = _pasta_cache(pasta_cache)
    if atualizar:
        with atualizando():
            return expectativa_de_vida(
                ufs, lista_anos, nivel, sexo, cache, causa, periodos_incompletos, simulacoes,
                retornar_metadados, reducao)

    cadastro = _cadastro(cache)
    codigos_uf = {COD_UF[uf] for uf in ufs}
    municipios = {mun for mun, item in cadastro.items() if item.get("uf") in codigos_uf}

    contagens = {}
    contagens_causa = {} if causa is not None else None
    populacao = {}
    com_obitos = {}
    com_populacao = {}
    descarte = _novo_descarte()
    for ano in lista_anos:
        pop_ano = _populacao_do_ano(CAMINHO_POP % (ano % 100), cache)
        com_populacao[ano] = {m for (m, _) in pop_ano if m in municipios}
        com_obitos[ano] = set()
        for (municipio, sx), grupos in pop_ano.items():
            if municipio in municipios and (filtro_sexo is None or sx == filtro_sexo):
                populacao[(ano, municipio, sx)] = grupos
        for uf in ufs:
            caminho = CAMINHO_SIM % (uf, ano)
            completas, ignorados, tem_causa = _contagens_sim(caminho, cache)
            if causa is None:
                cont_ano = {}
                for (m, sx, g, _c), n in completas.items():
                    cont_ano[(m, sx, g)] = cont_ano.get((m, sx, g), 0) + n
                com_obitos[ano] |= {k[0] for k in cont_ano if k[0] in municipios}
            else:
                if not tem_causa:
                    raise ValueError("DBF do SIM sem o campo CAUSABAS")
                tamanho = tamanho_da_causa(causa)
                bruto_causa = {}
                for (m, sx, g, c), n in completas.items():
                    chave = (m, sx, g, c[:tamanho])
                    bruto_causa[chave] = bruto_causa.get(chave, 0) + n
                com_obitos[ano] |= {k[0] for k in bruto_causa if k[0] in municipios}
                cont_causa = filtrar_por_causa(bruto_causa, causa)
                cont_ano = {}
                for (m, sx, g, _c), n in bruto_causa.items():
                    cont_ano[(m, sx, g)] = cont_ano.get((m, sx, g), 0) + n
                for (municipio, sx, grupo), total in cont_causa.items():
                    if municipio in municipios and (filtro_sexo is None or sx == filtro_sexo):
                        contagens_causa[(ano, municipio, sx, grupo)] = total
            fora = 0
            for (municipio, sx, grupo), total in cont_ano.items():
                if municipio not in municipios:
                    fora += total
                elif filtro_sexo is None or sx == filtro_sexo:
                    contagens[(ano, municipio, sx, grupo)] = total
            _registrar_descarte(descarte, uf, ano, ignorados, fora)

    for aviso in verificar_cobertura(lista_anos, len(municipios), com_obitos, com_populacao):
        warnings.warn("cobertura: " + aviso, UserWarning, stacklevel=2)

    with warnings.catch_warnings():
        # O aviso de períodos incompletos é emitido abaixo, já no nível desta função.
        warnings.filterwarnings("ignore", message="períodos incompletos", category=UserWarning)
        linhas = agregar(contagens, populacao, cadastro, nivel, contagens_causa,
                         ambos_sexos=(sexo == "0"), periodos_incompletos=periodos_incompletos,
                         simulacoes=simulacoes, reducao=reducao)
    incompletos = periodos_incompletos_dos_anos(lista_anos)
    if incompletos and periodos_incompletos == "excluir":
        warnings.warn(
            "períodos incompletos não calculados: "
            + "; ".join("%s (faltam %s)" % (nome, ", ".join(map(str, faltam)))
                        for nome, _, faltam in incompletos)
            + ". Peça todos os anos do período ou use periodos_incompletos='incluir'.",
            UserWarning, stacklevel=2)
    linhas = _esvaziar_implausiveis(suprimir(linhas))
    if causa is not None:
        for linha in linhas:
            linha["causa"] = causa
    campos_ocultos = {"l", "L", "T"}
    linhas = [{k: v for k, v in linha.items() if k not in campos_ocultos} for linha in linhas]
    if not retornar_metadados:
        return linhas
    metadados = {
        "registros_descartados": descarte,
        "periodos_incompletos": [
            {"periodo": nome, "anos_presentes": list(usados), "anos_faltantes": list(faltam),
             "calculado": periodos_incompletos == "incluir"}
            for nome, usados, faltam in incompletos
        ],
        "simulacoes": simulacoes,
        "semente": SEMENTE,
    }
    return linhas, metadados


def procedencia(ufs, anos, nivel, sexo=None, causa=None, periodos_incompletos="excluir",
                simulacoes=SIMULACOES):
    """Descreve de onde vieram os dados e com quais parâmetros foram calculados.

    Não baixa nada. Aceita os mesmos argumentos de expectativa_de_vida.
    """
    if isinstance(ufs, str):
        ufs = [ufs]
    validar_periodos_incompletos(periodos_incompletos)
    simulacoes = validar_simulacoes(simulacoes)
    descricao = {
        "fontes": {
            "SIM": {"servidor": SERVIDOR, "caminho": CAMINHO_SIM,
                    "campos": ["SEXO", "IDADE", "CODMUNRES"] + (["CAUSABAS"] if causa else [])},
            "POPSVS": {"servidor": SERVIDOR, "caminho": CAMINHO_POP,
                       "campos": ["COD_MUN", "SEXO", "IDADE", "POP"]},
            "CADMUN": {"servidor": SERVIDOR, "caminho": CAMINHO_CADMUN,
                       "campos": ["MUNCOD", "UFCOD", "MICROCOD"]},
        },
        "anos": list(_anos(anos)),
        "ufs": [str(uf).upper() for uf in ufs],
        "nivel": nivel,
        "sexo": sexo,
        "causa": causa,
        "metodo_causa": (
            "causa eliminada: em cada faixa etária, taxa total menos taxa da causa "
            "(nunca abaixo de zero); ganho_e0 = e0 sem a causa - e0 total"
            if causa else None
        ),
        "supressao": {"minimo_obitos": MINIMO_OBITOS, "minimo_populacao": MINIMO_POPULACAO},
        "periodos_incompletos": periodos_incompletos,
        "intervalos": (
            "95% por simulação de Poisson dos óbitos, condicionais à população "
            "observada: as pessoas-ano (denominadores) ficam fixas"
        ),
        "simulacoes": simulacoes,
        "semente": SEMENTE,
    }
    if nivel == NIVEL_REGIAO:
        descricao["fontes"]["REGIOES_DE_SAUDE"] = dict(ORIGEM_REGIOES)
    return descricao
