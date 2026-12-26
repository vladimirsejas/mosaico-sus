"""Acesso e leitura agregada de arquivos públicos do DATASUS."""

import ftplib
import io
import math
import time
import zipfile
import zlib
from collections import defaultdict

from .dbc import dbc_para_dbf, ler_dbf
from .idades import NG, grupo_da_idade

SERVIDOR = "ftp.datasus.gov.br"
CAMINHO_POP = "/dissemin/publicos/IBGE/POPSVS/POPSBR%02d.zip"
CAMINHO_SIM = "/dissemin/publicos/SIM/CID10/DORES/DO%s%d.dbc"
CAMINHO_CADMUN = "/dissemin/publicos/SIM/CID10/TABELAS/CADMUN.DBF"


class ErroDownload(RuntimeError):
    """Um servidor público não respondeu ou entregou o arquivo incompleto."""


class ErroSemDados(RuntimeError):
    """O arquivo pedido não existe no servidor."""


def _tamanho_remoto(ftp, caminho):
    """Tamanho do arquivo no servidor; None se o servidor não informar."""
    try:
        ftp.voidcmd("TYPE I")
        tamanho = ftp.size(caminho)
    except ftplib.error_perm:
        return None
    return tamanho if isinstance(tamanho, int) else None


def conferir_dbf(dbf):
    """Devolve o DBF; ValueError se cabeçalho e conteúdo não baterem (ver ler_dbf)."""
    ler_dbf(dbf)
    return dbf


def baixar(caminho, timeout=300, tentativas=4, espera_base=5):
    """Baixa um arquivo do FTP do DATASUS, repetindo falhas transitórias.

    Cada tentativa abre uma conexão FTP independente. Arquivos inexistentes
    (erro FTP 550) retornam None imediatamente.
    """
    ultimo_erro = None
    for tentativa in range(1, tentativas + 1):
        ftp = None
        try:
            ftp = ftplib.FTP(SERVIDOR, timeout=timeout)
            ftp.login()
            ftp.set_pasv(True)
            buffer = io.BytesIO()
            esperado = _tamanho_remoto(ftp, caminho)
            ftp.retrbinary("RETR " + caminho, buffer.write)
            recebido = len(buffer.getvalue())
            if esperado is not None and recebido != esperado:
                raise OSError("download incompleto: %d de %d bytes" % (recebido, esperado))
            ftp.quit()
            return buffer.getvalue()
        except Exception as erro:
            ultimo_erro = erro
            if isinstance(erro, ftplib.error_perm) and str(erro).startswith("550"):
                if ftp is not None:
                    try:
                        ftp.close()
                    except Exception:
                        pass
                return None
            if ftp is not None:
                try:
                    ftp.close()
                except Exception:
                    pass
            if tentativa < tentativas:
                time.sleep(espera_base * tentativa
                )
    raise ErroDownload(
        "Falha ao baixar %s após %d tentativas: %s"
        % (caminho, tentativas, ultimo_erro)
    ) from ultimo_erro


# Limites do subcampo de quantidade nas unidades menores que 1 ano: 0 minutos,
# 1 horas (até 59 porque o layout publicado chama a unidade 1 de minutos),
# 2 dias (ou horas, no layout), 3 meses.
_LIMITES_MENOR_DE_1 = {"0": (1, 59), "1": (0, 59), "2": (0, 29), "3": (0, 11)}


def _idade_em_anos(texto):
    """Anos completos de um código IDADE do SIM; None se ignorado ou inválido."""
    if len(texto) != 3 or any(c not in "0123456789" for c in texto):
        return None
    unidade, valor = texto[0], int(texto[1:])
    if unidade == "4":
        return valor
    if unidade == "5":
        return 100 + valor
    limites = _LIMITES_MENOR_DE_1.get(unidade)
    if limites is None or not limites[0] <= valor <= limites[1]:
        return None
    return 0


def _grupo_bytes(idade_bytes):
    """Converte a idade codificada no SIM em grupo etário."""
    anos = _idade_em_anos(idade_bytes.decode("latin-1").strip())
    return None if anos is None else grupo_da_idade(anos)


def contar_obitos(dbf, preservar_causa=False, tamanho_causa=3):
    """Conta óbitos por município, sexo e idade sem guardar registros individuais.

    Devolve (contagens, ignorados). A chave das contagens é (município, sexo,
    grupo_etário); ignorados informa totais e motivos de exclusão.

    Com preservar_causa=True, a chave passa a ser (município, sexo,
    grupo_etário, causa), em que causa são os primeiros tamanho_causa
    caracteres de CAUSABAS (3 = categoria da CID-10, como B34; 4 = subcategoria,
    como B342). O padrão não muda o resultado.
    """
    n_reg, tam_cab, tam_reg, colunas = ler_dbf(dbf)
    pos = {nome: (inicio, fim) for nome, inicio, fim in colunas}
    obrigatorios = ("SEXO", "IDADE", "CODMUNRES")
    if any(nome not in pos for nome in obrigatorios):
        raise ValueError("DBF do SIM sem os campos necessários")
    (s0, s1), (i0, i1), (m0, m1) = (pos[n] for n in obrigatorios)
    if preservar_causa:
        if "CAUSABAS" not in pos:
            raise ValueError("DBF do SIM sem o campo CAUSABAS")
        c0, c1 = pos["CAUSABAS"]
    contagens = defaultdict(int)
    ignorados = {"total": 0, "sexo": 0, "idade": 0, "municipio": 0}
    for indice in range(n_reg):
        inicio = tam_cab + indice * tam_reg
        registro = dbf[inicio:inicio + tam_reg]
        if len(registro) < tam_reg or registro[:1] == b"*":
            continue
        ignorados["total"] += 1
        sexo = registro[s0:s1].decode("latin-1").strip()
        grupo = _grupo_bytes(registro[i0:i1])
        municipio = registro[m0:m1].decode("latin-1").strip()[:6]
        if sexo not in ("1", "2"):
            ignorados["sexo"] += 1
            continue
        if grupo is None:
            ignorados["idade"] += 1
            continue
        if len(municipio) != 6 or not municipio.isdigit() or municipio == "000000":
            ignorados["municipio"] += 1
            continue
        if preservar_causa:
            causa = registro[c0:c1].decode("latin-1").strip().upper()[:tamanho_causa]
            contagens[(municipio, sexo, grupo, causa)] += 1
        else:
            contagens[(municipio, sexo, grupo)] += 1
    return dict(contagens), ignorados


def ler_populacao(zip_bytes):
    """Lê o ZIP do POPSVS e soma população por município, sexo e faixa etária."""
    try:
        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as arquivo:
            nomes = [n for n in arquivo.namelist() if n.lower().endswith(".dbf")]
            if not nomes:
                raise ValueError("ZIP do POPSVS não contém DBF")
            dados = arquivo.read(nomes[0])
    except (zipfile.BadZipFile, zlib.error, EOFError) as erro:
        raise ValueError("arquivo ZIP do POPSVS incompleto ou corrompido: %s" % erro) from erro
    n_reg, tam_cab, tam_reg, colunas = ler_dbf(dados)
    pos = {nome: (inicio, fim) for nome, inicio, fim in colunas}
    obrigatorios = ("COD_MUN", "SEXO", "IDADE", "POP")
    if any(nome not in pos for nome in obrigatorios):
        raise ValueError("DBF do POPSVS sem os campos necessários")
    pop = defaultdict(lambda: [0.0] * NG)
    for indice in range(n_reg):
        inicio = tam_cab + indice * tam_reg
        registro = dados[inicio:inicio + tam_reg]
        if len(registro) < tam_reg or registro[:1] == b"*":
            continue
        campo = lambda nome: registro[pos[nome][0]:pos[nome][1]].decode("latin-1").strip()
        municipio = campo("COD_MUN")[:6]
        sexo = campo("SEXO")
        if sexo not in ("1", "2") or not municipio.isdigit():
            continue
        idade = int(campo("IDADE"))
        pessoas = float(campo("POP").replace(",", "."))
        if pessoas < 0:
            raise ValueError("população não pode ser negativa")
        if not math.isfinite(pessoas):
            raise ValueError("população não é um número finito: %r" % campo("POP"))
        pop[(municipio, sexo)][grupo_da_idade(idade)] += pessoas
    return dict(pop)


def ler_cadmun(dbf):
    """Lê o cadastro municipal e devolve microrregião e UF por município."""
    n_reg, tam_cab, tam_reg, colunas = ler_dbf(dbf)
    pos = {nome: (inicio, fim) for nome, inicio, fim in colunas}
    obrigatorios = ("MUNCOD", "UFCOD", "MICROCOD")
    if any(nome not in pos for nome in obrigatorios):
        raise ValueError("DBF CADMUN sem os campos necessários")
    cadastro = {}
    for indice in range(n_reg):
        inicio = tam_cab + indice * tam_reg
        registro = dbf[inicio:inicio + tam_reg]
        if len(registro) < tam_reg or registro[:1] == b"*":
            continue
        campo = lambda nome: registro[pos[nome][0]:pos[nome][1]].decode("latin-1").strip()
        municipio = campo("MUNCOD")[:6]
        if municipio.isdigit():
            cadastro[municipio] = {"micro": campo("MICROCOD"), "uf": campo("UFCOD")}
            if "MUNNOME" in pos:
                # MUNNOME usa a página de código 850 (acentos); os demais campos são ASCII.
                nome = registro[pos["MUNNOME"][0]:pos["MUNNOME"][1]].decode("cp850").strip()
                if nome:
                    cadastro[municipio]["nome"] = nome
    return cadastro
